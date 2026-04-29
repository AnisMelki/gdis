from __future__ import annotations
import json
from pathlib import Path
import logging
from historic.taxonomy import taxonomy

# from src.core.exception import DataLoadError
logger = logging.getLogger(__name__)


class AppError(Exception):
    def __init__(self, message: str, *, context: dict | None = None):
        super().__init__(message)
        self.context = context or {}

    def __str__(self):
        if self.context:
            return f"{super().__str__()} | context = {self.context}"
        return super().__str__()


class DataError(AppError):
    pass


class DataLoadError(AppError):
    pass


class DataSaveError(AppError):
    pass


class ExtractUnclassified:
    """Extraction document with allowed groups and document with allowed subject in two file stored in /cached

    this two files will be used  to evaluate  LLM classification  performance
    """

    taxonomy_groups: list
    taxonomy_subject: list
    historic: list

    def load(self, path_historic="data/historic.json") -> bool:
        taxonomy_data = taxonomy.load()
        group = taxonomy_data.get_groups()
        subject = taxonomy_data.get_subject()
        l_group = []
        l_subject = []
        for item in group:
            l_group.append(item["Name"].strip())
        self.taxonomy_groups = l_group

        for item in subject:
            l_subject.append(item["Name"].strip())
        self.taxonomy_subject = l_subject
        self.logger = logging.getLogger(self.__class__.__name__)
        self.logger.info("Loading historical Data %s", path_historic)
        self.path_historic = Path(path_historic)
        try:
            with open(path_historic, "r", encoding="utf-8") as f:
                self.historic = json.load(f)
            return True
            self.logger.info("Loaded JSON --->Historic<--- succeded")
        except FileNotFoundError as e:
            self.logger.error("File Not Found %s", path_historic, exc_info=True)
            raise DataLoadError(f"file not found in {path_historic}") from e

    def run_extraction(self) -> list:
        self.logger.info("Extraction  document Begin")
        allowed_groups = set(self.taxonomy_groups)
        allowed_subjects = set(self.taxonomy_subject)
        relevant_groups = []
        relevant_subject = []
        for item in self.historic:
            doc_groups = {
                group.strip() for group in item["Population groups_en"].split(",")
            }
            doc_subject = {subject.strip() for subject in item["Subject_en"].split(",")}
            if doc_groups.issubset(allowed_groups):
                relevant_groups.append(item)
            if doc_subject.issubset(allowed_subjects):
                relevant_subject.append(item)

        self.logger.info("Extraction Unclassified document END")

        self.logger.info(
            "Generating Unclassified.json in ./cached/Unclassified.json BEGIN"
        )
        with open("cached/groups_classified.json", "w", encoding="utf-8") as f:
            json.dump(relevant_groups, f, ensure_ascii=False, indent=2)
        self.logger.info(
            "Generating groups_classified.json in ./cached/groups_classified.json END"
        )

        with open("cached/subject_classified.json", "w", encoding="utf-8") as f:
            json.dump(relevant_subject, f, ensure_ascii=False, indent=2)

        self.logger.info(
            "Generating cached/subject_classified.json in ./cached/cached/subject_classified.json END"
        )

        return True


relevant = ExtractUnclassified()
file = relevant.load(path_historic="data/historic.json")
if relevant.run_extraction():
    print(" Creation des fichier est terminer")
