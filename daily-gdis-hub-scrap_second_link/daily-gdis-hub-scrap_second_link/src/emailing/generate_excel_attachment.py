from __future__ import annotations
import pandas as pd
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

"""
Class to store response LLM  into dataframe
filtred realese and generate excel file for VALID release 
Save ALL FILTRED and VALID to historic_llm.json
"""
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = PROJECT_ROOT / "cached"


class GenerateExcel:
    def __init__(self, HEADERS_LLM: list):
        # MAP headers to LLM response, use one line per population group and justification
        self.df = pd.DataFrame(columns=HEADERS_LLM).drop(columns=["out_path"])

    def add_record_to_df(self, records: list) -> bool:
        """
        Return a new DataFrame with an appended record, preserving header order.
        Notes:
        - Use ISO date (YYYY-MM-DD) for Release_date when possible.
        - Pass the entire record dictionary. See record={"ID": "1", "Title_en": "Test", "URL_en": "http://example.com", "Title_fr": "Test FR", "URL_fr": "http://example.com/fr"})
        """
        # Create a one-row DF with the exact column order
        try:
            for record in records:
                new_row_df = pd.DataFrame([record], columns=self.df.columns)
                self.df = pd.concat([self.df, new_row_df], ignore_index=True)
        except Exception:
            logger.warning("Fail to ADD Release")
            return False
        return True

    def write_df_to_excel(
        self,
        file_name: str,
        mode: str = "w",
        startrow: int = 0,
        index: bool = False,
    ):

        file_path = CACHE_DIR / file_name
        filtred_df = self.df[self.df["Traitement"] == "VALID"]

        if not filtred_df.empty:
            try:
                logger.info("Generation de fichier Excel", extra={"Path": file_path})
                writer = pd.ExcelWriter(
                    file_path,
                    engine="openpyxl",
                    mode="w",
                    if_sheet_exists="replace" if mode == "a" else None,
                )

                with writer:
                    # LLM justification sheet
                    filtred_df.to_excel(
                        writer,
                        sheet_name="LLM Analysis",
                        startrow=startrow,
                        index=index,
                    )

            except IOError:
                logger.exception(
                    "Failed to generate Excel File", extra={"Path": file_path}
                )
                raise
            logger.info("Success  To Generate Excel File ", extra={"Path": file_path})
            return True
        else:
            logger.info("NO Classification Documents  for GDIS")
            return False

    def write_historic(self, file_name: Path):
        logger.info("Save analyse LLM to historic_LLM.json")
        try:
            data = self.df.to_json(orient="records", lines=True, force_ascii=False)
            with open(file_name, "a", encoding="utf-8") as f:
                f.write(data)
                return True
        except FileNotFoundError:
            self.df.to_json(
                str(file_name),
                orient="records",
                lines=True,
                force_ascii=False,
            )
            return True
        except Exception:
            logger.warning(
                "Failed to create Historic of LLM responses, unexpected error"
            )
            return False
