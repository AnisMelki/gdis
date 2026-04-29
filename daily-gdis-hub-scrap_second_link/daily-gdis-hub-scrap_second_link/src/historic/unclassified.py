import json
from pathlib import Path
import logging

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
    def __init__(self, path_historic: str | Path, path_release: str | Path):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.logger.info("Loading historical Data %s", path_historic)

        self.path_historic = Path(path_historic)
        self.path_release = Path(path_release)
        try:
            with open(path_historic, "r", encoding="utf-8") as f:
                self.historic = json.load(f)
            self.logger.info("Loaded JSON --->Historic<--- succeded")
        except FileNotFoundError as e:
            self.logger.error("File Not Found %s", path_historic, exc_info=True)
            raise DataLoadError(f"file not found in {path_historic}") from e
        try:
            with open(path_release, "r", encoding="utf-8") as f:
                self.released = json.load(f)
            self.logger.info("Loaded JSON ---->Release<--------- succeded")
        except FileNotFoundError as e:
            self.logger.error("File not Found in %s", path_release, exc_info=True)
            raise DataLoadError(f"file not found in {path_release}") from e

    def run_extraction(self) -> bool:
        self.logger.info("Extraction Unclassified document Begin")
        classified = []
        unclassified = []
        for item in self.released:
            for hist_item in self.historic:
                find = False
                name_r = Path(item["url"]).name
                name_h = Path(hist_item["URL_en"]).name
                if name_r == name_h:
                    classified.append(item)
                    find = True
                    break
            if not find:
                unclassified.append(item)
        self.logger.info("Extraction Unclassified document END")

        self.logger.info(
            "Generating Unclassified.json in ./cached/Unclassified.json BEGIN"
        )
        with open("cached/Unclassified.json", "w", encoding="utf-8") as f:
            json.dump(unclassified, f, ensure_ascii=False, indent=2)

        self.logger.info(
            "Generating Unclassified.json in ./cached/Unclassified.json END"
        )

        return True


if __name__ == "main":
    ex = ExtractUnclassified(
        path_historic="data/historic.json", path_release="cached/calendar_data.json"
    )
    rs = ex.run_extraction()
    print(rs)
