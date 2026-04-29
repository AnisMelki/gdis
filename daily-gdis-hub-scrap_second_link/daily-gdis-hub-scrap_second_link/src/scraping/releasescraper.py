from __future__ import annotations
import os
import json
import logging
import random
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

# Tenacity: compat import selon versions
try:
    from tenacity import retry_if_exception
except ImportError:  # fallback rare
    from tenacity import retry_if_exception as retry_if_exception  # type: ignore


logger = logging.getLogger(__name__)


class ReleaseScraperError(RuntimeError):
    """Erreur fonctionnelle/contrôlée du scraper."""


class ReleaseScraperNetworkError(ReleaseScraperError):
    """Erreur réseau/HTTP persistante (après retries)."""


# Modèle endpoint
@dataclass(frozen=True)
class EndpointCandidate:
    url: str
    reason: str


# Config HTTP
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


# Retry predicate (requests)
def _is_retryable_requests_exc(exc: Exception) -> bool:
    # Retry uniquement sur erreurs temporaires
    if isinstance(exc, (requests.Timeout, requests.ConnectionError)):
        return True

    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return exc.response.status_code in (429, 500, 502, 503, 504)

    return False


@retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1.5, min=1, max=12),
    retry=retry_if_exception(_is_retryable_requests_exc),
)
def _get_text_with_retry(
    session: requests.Session, url: str, timeout: float, headers: dict[str, str]
) -> str:
    resp = session.get(url, timeout=timeout, headers=headers)
    resp.raise_for_status()
    return resp.text


@retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1.5, min=1, max=12),
    retry=retry_if_exception(_is_retryable_requests_exc),
)
def _get_json_with_retry(
    session: requests.Session, url: str, timeout: float, headers: dict[str, str]
) -> Any:
    resp = session.get(url, timeout=timeout, headers=headers)
    resp.raise_for_status()
    return resp.json()


# PVC-safe atomic write (succès uniquement)
def atomic_json_dump(data: Any, final_path: Path) -> None:
    final_path.parent.mkdir(parents=True, exist_ok=True)

    tmp_path = final_path.with_suffix(final_path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())

    tmp_path.replace(final_path)


def _is_json_payload_ok(data: Any) -> bool:
    # Validation minimale pour éviter d’écrire du vide ou du non-json
    if isinstance(data, list):
        return len(data) > 0
    if isinstance(data, dict):
        return len(data) > 0
    return False


# Scraper (ENDPOINT-ONLY)
class ReleaseScraper:
    """
    Scraper endpoint-only:
    - Découvre des endpoints .json dans le HTML de `page_url`
    - Tente de télécharger un JSON exploitable depuis ces endpoints
    - Retourne uniquement le JSON obtenu via endpoint
    - N'utilise JAMAIS le cache comme fallback
    - N'utilise JAMAIS un parsing HTML comme fallback
    """

    def __init__(
        self,
        page_url: str,
        output_path: Path = Path("cached/calendar_data.json"),
        request_timeout: float = 20.0,
        max_candidates: int = 15,
        write_cache_on_success: bool = True,
        endpoint_rounds: int = 3,  # retry global
        round_base_sleep_s: float = 1.5,  # base backoff (exponentiel)
        round_max_sleep_s: float = 12.0,  # cap backoff
        headers: dict[str, str] | None = None,
    ) -> None:
        self.page_url = page_url
        self.output_path = output_path
        self.request_timeout = request_timeout
        self.max_candidates = max_candidates
        self.write_cache_on_success = write_cache_on_success
        self.endpoint_rounds = endpoint_rounds
        self.round_base_sleep_s = round_base_sleep_s
        self.round_max_sleep_s = round_max_sleep_s
        self.headers = headers or DEFAULT_HEADERS

        if self.endpoint_rounds < 1:
            raise ValueError("endpoint_rounds doit être >= 1")
        if self.max_candidates < 1:
            raise ValueError("max_candidates doit être >= 1")

    def fetch_text(self, session: requests.Session) -> str:
        try:
            return _get_text_with_retry(
                session,
                self.page_url,
                timeout=self.request_timeout,
                headers=self.headers,
            )
        except Exception as e:
            raise ReleaseScraperNetworkError(
                f"Impossible de récupérer la page HTML: {self.page_url}"
            ) from e

    def discover_json_endpoints(self, html: str) -> list[EndpointCandidate]:
        from urllib.parse import urljoin

        candidates: list[EndpointCandidate] = []

        # 1) href/src contenant .json
        pattern_attrs = re.compile(
            r"(?:src|href)=[\"']([^\"']+\.json[^\"']*)[\"']", re.I
        )
        for m in pattern_attrs.finditer(html):
            raw = m.group(1)
            candidates.append(
                EndpointCandidate(
                    url=urljoin(self.page_url, raw), reason="attr href/src .json"
                )
            )

        # 2) fetch("...json")
        pattern_fetch = re.compile(r"fetch\(\s*[\"']([^\"']+\.json[^\"']*)[\"']", re.I)
        for m in pattern_fetch.finditer(html):
            raw = m.group(1)
            candidates.append(
                EndpointCandidate(
                    url=urljoin(self.page_url, raw), reason="JS fetch .json"
                )
            )

        # 3) littéraux contenant .json (http(s) ou relatif)
        pattern_strings = re.compile(
            r"[\"']((?:https?:)?//?[^\"']+?\.json(?:\?[^\"']*)?)[\"']",
            re.I,
        )
        for m in pattern_strings.finditer(html):
            raw = m.group(1)
            candidates.append(
                EndpointCandidate(
                    url=urljoin(self.page_url, raw), reason="string literal .json"
                )
            )

        # Dedup (ordre conservé)
        seen: set[str] = set()
        uniq: list[EndpointCandidate] = []
        for c in candidates:
            if c.url in seen:
                continue
            seen.add(c.url)
            uniq.append(c)

        return uniq

    def try_get_json(self, session: requests.Session, url: str) -> Any:
        # Retry par requête déjà géré par tenacity
        return _get_json_with_retry(
            session, url, timeout=self.request_timeout, headers=self.headers
        )

    def _sleep_between_rounds(self, round_idx: int) -> None:
        # Backoff exponentiel + jitter (prod friendly)
        base = self.round_base_sleep_s * (2 ** (round_idx - 1))
        sleep_s = min(base, self.round_max_sleep_s)
        sleep_s = sleep_s * (0.7 + 0.6 * random.random())  # jitter ~[0.7, 1.3]
        logger.info("Retry global: sleep %.2fs (round %d)", sleep_s, round_idx)
        time.sleep(sleep_s)

    def run(self) -> Any:
        """
        Retourne UNIQUEMENT le JSON obtenu via endpoint (dict|list).

        - Si succès endpoint -> return data (+ écrit cache si write_cache_on_success=True)
        - Si échec complet (après rounds) -> lève ReleaseScraperNetworkError

        Aucun fallback HTML, aucun fallback cache.
        """
        with requests.Session() as session:
            last_error: Exception | None = None

            for round_idx in range(1, self.endpoint_rounds + 1):
                try:
                    logger.info(
                        "Round %d/%d: fetching HTML", round_idx, self.endpoint_rounds
                    )
                    html = self.fetch_text(session)

                    endpoints = self.discover_json_endpoints(html)
                    if not endpoints:
                        raise ReleaseScraperError(
                            "Aucun endpoint .json détecté dans le HTML."
                        )

                    logger.info(
                        "Round %d: %d endpoint(s) détecté(s)", round_idx, len(endpoints)
                    )

                    tried = 0
                    for cand in endpoints[: self.max_candidates]:
                        tried += 1
                        try:
                            data = self.try_get_json(session, cand.url)
                        except Exception as e:
                            last_error = e
                            logger.debug(
                                "Endpoint failed (%s) url=%s reason=%s err=%r",
                                type(e).__name__,
                                cand.url,
                                cand.reason,
                                e,
                            )
                            continue

                        if not _is_json_payload_ok(data):
                            logger.debug(
                                "Endpoint returned non-usable JSON url=%s", cand.url
                            )
                            continue

                        logger.info(
                            "SUCCESS endpoint url=%s source=%s", cand.url, cand.reason
                        )

                        if self.write_cache_on_success:
                            atomic_json_dump(data, self.output_path)
                            logger.info("Cache updated: %s", self.output_path)

                        return data

                    last_error = ReleaseScraperError(
                        f"Aucun JSON exploitable après {tried} endpoint(s) testés."
                    )

                except Exception as e:
                    last_error = e
                    logger.warning("Round %d failed: %s", round_idx, repr(e))

                if round_idx < self.endpoint_rounds:
                    self._sleep_between_rounds(round_idx)

            raise ReleaseScraperNetworkError(
                f"Échec après {self.endpoint_rounds} rounds: aucun endpoint JSON exploitable."
            ) from last_error
