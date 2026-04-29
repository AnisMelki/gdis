from __future__ import annotations
from dataclasses import dataclass
from historic.loader import load_json
import json
import logging
from pathlib import Path


logger = logging.getLogger(__name__)


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"


@dataclass
class taxonomy:
    """
    list of Groups and Subject of Taxonomy
    """

    data: list

    @classmethod
    def load(cls, path: str = str(DATA_DIR / "taxonomy.json")):
        data = load_json(path)
        return cls(data=data)

    def get_groups(self) -> list:
        group = [
            item for item in self.data if item["Types"] == "Population Identity Groups"
        ]
        return group

    def get_subject(self) -> list:
        subject = [
            item
            for item in self.data
            if item["Types"] == "Social and Economic Characteristics"
        ]
        return subject


@dataclass
class References:
    data: list

    def load_references():
        try:
            with open(
                str(DATA_DIR / "example.json"),
                "r",
                encoding="utf-8",
            ) as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning("Few shot example not loaded, File example.json NOT FOUND")
            return None
