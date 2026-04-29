from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Union


logger = logging.getLogger("io.json")


# -----------------------------
# Exceptions métier
# -----------------------------
class JsonLoadError(RuntimeError):
    """Erreur contrôlée lors du chargement d'un JSON."""


class JSONDecodeError(RuntimeError):
    """Formar invalide"""


class JsonFileNotFoundError(JsonLoadError):
    """Fichier JSON introuvable."""


# -----------------------------
# Loader réutilisable
# -----------------------------
def load_json(
    path: Union[str, Path],
    *,
    encoding: str = "utf-8",
) -> list:
    """
    Charge un fichier JSON et retourne un dict.

    Args:
        path: chemin vers le fichier .json
        encoding: encoding du fichier
        required_keys: clés minimales attendues (validation légère)

    Raises:
        JsonFileNotFoundError: si le fichier n'existe pas
        JsonDecodeError: si le JSON est invalide
        JsonSchemaError: si required_keys n'est pas respecté
    """
    p = Path(path)

    if not p.exists():
        logger.error("JSON file not found: %s", p)
        raise JsonFileNotFoundError(f"JSON file not found: {p}")

    try:
        logger.info("Loading JSON: %s", p)
        with p.open("r", encoding=encoding) as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        logger.exception("Invalid JSON in file: %s", p)
        raise JSONDecodeError(f"Invalid JSON in file {p}: {e}") from e
    except OSError as e:
        logger.exception("OS error while reading JSON: %s", p)
        raise JsonLoadError(f"OS error while reading {p}: {e}") from e

    logger.info("Loaded JSON OK: %s (keys=%d)", p, len(data))
    return data
