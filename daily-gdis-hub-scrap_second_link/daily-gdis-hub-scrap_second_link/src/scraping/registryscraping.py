"""Registry scraping helper with cache-aware refresh logic."""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from scraping.releasescraper import ReleaseScraper

JsonDict = dict[str, Any]
logger = logging.getLogger(__name__)


class RegistryScraping:
    """Scrape a registry page while tracking new items via a JSON cache.

    Invariants:
      - cached_items and scraped_items are expected to be lists of dicts.
      - scraped_items order is assumed to be OLDEST -> NEWEST.
      - refresh_only_new() returns new items ordered NEWEST -> OLDEST.
    """

    __slots__ = ("page_url", "cache_path")

    def __init__(self, *, page_url: str, cache_path: str) -> None:
        self.page_url = page_url
        self.cache_path = cache_path

    # ---------- Cache ----------

    def _load_cache(self) -> list[JsonDict]:
        """Load cache content. Returns [] if cache does not exist."""
        if not self.cache_path.exists():
            return []

        try:
            with self.cache_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            logger.exception("Failed to load cache from %s", self.cache_path)
            raise

        if not isinstance(data, list):
            raise ValueError("Invalid cache: expected a JSON list.")

        out: list[JsonDict] = []
        dropped = 0
        for x in data:
            if isinstance(x, dict):
                out.append(x)
            else:
                dropped += 1
        if dropped:
            logger.warning(
                "Dropped %d non-dict items from cache %s", dropped, self.cache_path
            )

        return out

    def _replace_cache_atomic(self, new_data: list[JsonDict]) -> None:
        """Atomic cache write (PVC-safe)."""
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)

        tmp = self.cache_path.with_suffix(self.cache_path.suffix + ".tmp")
        try:
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(new_data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            tmp.replace(self.cache_path)
        except OSError:
            logger.exception("Failed to write cache to %s", self.cache_path)
            # Best effort cleanup
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                logger.debug("Failed to cleanup tmp file %s", tmp, exc_info=True)
            raise

    # ---------- Scrape ----------

    def _scrape(self) -> list[JsonDict]:
        """Scrape without writing the cache (Registry controls cache writes)."""
        scraper = ReleaseScraper(
            self.page_url,
            output_path=self.cache_path,
            write_cache_on_success=False,
        )

        try:
            data = scraper.run()
        except Exception:
            logger.exception("Scrape failed for %s", self.page_url)
            raise

        if not isinstance(data, list):
            raise TypeError(
                f"Invalid scraping result: expected list, got {type(data).__name__}"
            )

        out: list[JsonDict] = []
        dropped = 0
        for x in data:
            if isinstance(x, dict):
                out.append(x)
            else:
                dropped += 1
        if dropped:
            logger.warning(
                "Dropped %d non-dict items from scraped data (%s)",
                dropped,
                self.page_url,
            )

        return out

    # ---------- Helpers ----------

    @staticmethod
    def _has_url(item: JsonDict) -> bool:
        url = item.get("url")
        return isinstance(url, str) and bool(url.strip())

    @staticmethod
    def _latest_rid(items: list[JsonDict]) -> str | None:
        # Iterate from newest to oldest, including index 0
        for i in range(len(items) - 1, -1, -1):
            it = items[i]
            if RegistryScraping._has_url(it):
                rid = it.get("rid")
                return rid if isinstance(rid, str) and rid else None
        return None

    # ---------- API ----------

    def refresh_only_new(self) -> tuple[list[JsonDict], bool]:
        """Return only newly added items (NEWEST -> OLDEST) and whether cache changed.

        If there is no cache yet, all scraped items are considered "new" and cache is initialized.
        """
        logger.debug("Starting refresh for %s", self.page_url)
        cached_items = self._load_cache()
        scraped_items = self._scrape()

        logger.debug(
            "Loaded %d cached items, scraped %d items",
            len(cached_items),
            len(scraped_items),
        )

        ref_rid = self._latest_rid(cached_items)
        latest_scraped_rid = self._latest_rid(scraped_items)
        logger.debug(
            "Latest cached rid=%s, latest scraped rid=%s", ref_rid, latest_scraped_rid
        )

        # No cache -> initialize
        if not ref_rid:
            if scraped_items:
                self._replace_cache_atomic(scraped_items)
                logger.info("Cache initialized with %d items", len(scraped_items))
                # Return newest -> oldest among valid-url items (optional; keep full list if you prefer)
                if not cached_items:
                    return [], False
                new_items = [it for it in reversed(scraped_items) if self._has_url(it)]
                return new_items, True
            logger.info("No cache and no scraped items")
            return [], False

        # Collect new items by scanning from newest to oldest until we hit ref_rid.
        new_items: list[JsonDict] = []
        for i in range(len(scraped_items) - 1, -1, -1):
            it = scraped_items[i]
            if it.get("rid") == ref_rid:
                break
            if self._has_url(it):
                new_items.append(it)

        if new_items:
            # Full scrape becomes new cache
            self._replace_cache_atomic(scraped_items)
            logger.info("Detected %d new items", len(new_items))
            # new_items already newest -> oldest
            return new_items, True

        logger.info("No new items detected")
        return [], False
