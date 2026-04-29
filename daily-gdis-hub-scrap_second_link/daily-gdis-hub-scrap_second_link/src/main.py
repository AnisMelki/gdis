from __future__ import annotations
from scraping.scrap import ScrapPDF
from prompt_llm.model_llm import Analyse_article
from emailing.generate_excel_attachment import GenerateExcel
from emailing.send_email_notification import send_mail_smtp
from pathlib import Path
import os
import json
import tempfile
import logging
from datetime import datetime
from scraping.scrap_infographic import scrap_infographic
import shutil

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = PROJECT_ROOT / "cached"
TEMPLATE_DIR = PROJECT_ROOT / "templates"
FULL_FILER_PATH = "/home/jovyan/filers/fld7filersvm/oid/BPTAS/Data_Testing/GDIS/"


def notification(excel_name: str):
    """
    Send mail via SMTP and  move Excel file to Filers
    """
    logging.info(f"sending mail, Attachement file {excel_name}")
    send_mail_smtp(yamlpath=PROJECT_ROOT /"tests/job.yaml")

    # send file to Filers
    logging.info(f"Move file: {excel_name} to filers {FULL_FILER_PATH}")
    file_excel = CACHE_DIR / excel_name
    file_filer = (
        FULL_FILER_PATH
        + f"{excel_name.split('.')[0]}_{datetime.now().strftime('%Y-%m-%d_%H:%M:%S')}.xlsx"
    )
    try:
        with open(file_excel, "rb") as fsrc:
            with open(file_filer, "wb") as fdst:
                shutil.copyfileobj(fsrc, fdst)
        logging.info(
            f"Success transfert file {excel_name.split('.')[0]}_{datetime.now().strftime('%Y-%m-%d_%H:%M:%S')}.xlsx to {FULL_FILER_PATH}"
        )
    except Exception:
        logging.exception("Fail to move File to Filer", exc_info=True)
        raise
    if (CACHE_DIR / excel_name).exists():
        (CACHE_DIR / excel_name).unlink()
        return True
    else:
        return False


def historic_notification(historic_name: str, excel_name: str, llm_answer: list):
    """
    Save Historic LLM answer
    Generate Excel File 
    if doc is relevant to GDIS, send Notification 
    """
    list_column = llm_answer[0].keys()
    excel_ouput = GenerateExcel(HEADERS_LLM=list_column)
    excel_ouput.add_record_to_df(llm_answer)
    historic = DATA_DIR / historic_name
    excel_ouput.write_historic(file_name=historic)
    if excel_ouput.write_df_to_excel(file_name=excel_name):
        notification(excel_name=excel_name)


def analyse_llm(list_pdf: str, json_answer: str):
    llm_answer = []
    if list_pdf:
        for doc in list_pdf:
            logging.info(
                f"**************Treatment of document :{doc['title']}***********************************"
            )
            url = doc["out_path"]
            analyseur = Analyse_article.load(url=url)
            result = analyseur.Call_LLM()
            doc["Traitement"] = result.classification
            doc["groups"] = [group.__dict__ for group in result.groups]
            doc["subject"] = [subject.__dict__ for subject in    result.subject]
            doc["Analyse_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            llm_answer.append(doc)

    try:
        with tempfile.NamedTemporaryFile("w", delete=False, dir="cached") as tmp:
            json.dump(llm_answer, tmp, indent=4)
            temp_name = tmp.name
        os.replace(temp_name, CACHE_DIR / json_answer)
        return True
    except Exception:
        logging.exception("Error to write File llm_answer.json")
        raise


# logging config
def main():
    """
    step1: scraping the new release
    step2: call LLM to analyse
    if the release id VALID so its add to excel output and genereate excel file and send it to hub
    save all LLM answer FILTRED and VALID to historic File

    """

    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    if (
        not (CACHE_DIR / "scraped_doc.json").exists()
        and not (CACHE_DIR / "llm_answer.json").exists()
    ):
        # begin scraping when file scraped_doc.json not generated

        sc = ScrapPDF()
        sc.scrap()
    else:
        logging.warning(
            "Scraping from scheduling is not available because there is Still File in the CACHE"
        )

    if (
        not (CACHE_DIR / "scraped_infographic_data.json").exists()
        and not (CACHE_DIR / "llm_answer_infographic.json").exists()
    ):
        # begin scraping when file scraped_doc.json not generated
        scrap_infographic()
    else:
        logging.warning(
            "Scraping from infographic is not available because Still File in the CACHE"
        )

    if not (CACHE_DIR / "llm_answer.json").exists():
        # if pipiline crash we begin in this step no need to go from begining
        # checkpoimt to know where is the crash and when to begin
        try:
            with open(CACHE_DIR / "scraped_doc.json", "r") as f:
                list_pdf = json.load(f)
        except FileNotFoundError:
            logging.error("file scraped_doc_scheduled.json not Found", exc_info=True)
            raise
        if list_pdf:
            analyse_llm(list_pdf=list_pdf, json_answer="llm_answer.json")

    if not (CACHE_DIR / "llm_answer_infographic.json").exists():
        # if pipiline crash we begin in this step no need to go from begining
        # checkpoint to know where is the crash and when to begin
        try:
            with open(CACHE_DIR / "scraped_infographic_data.json", "r") as f:
                list_pdf = json.load(f)
        except FileNotFoundError:
            logging.error(
                "file scraped_infographic_data.json not Found",
                exc_info={"path": CACHE_DIR / "scraped_infographic_data.json"},
            )
            raise

        if list_pdf:
            analyse_llm(list_pdf=list_pdf, json_answer="llm_answer_infographic.json")

    # clean file in  CACHED FOLDER

    if (CACHE_DIR / "scraped_doc.json").exists():
        (CACHE_DIR / "scraped_doc.json").unlink()

    if (CACHE_DIR / "scraped_infographic_data.json").exists():
        (CACHE_DIR / "scraped_infographic_data.json").unlink()

    for file in CACHE_DIR.glob("*.pdf"):
        if file.exists():
            file.unlink()

    if not (CACHE_DIR / "Analyse_release_articles.xlsx").exists():
        # checkpoint to know if all previous steps is okey and the crash is just here

        try:
            with open(CACHE_DIR / "llm_answer.json", "r") as f:
                llm_answer = json.load(f)
        except FileNotFoundError:
            llm_answer= False
        if llm_answer:
            historic_notification(
                historic_name="historic_scheduled.jsonl",
                excel_name="Analyse_release_articles.xlsx",
                llm_answer=llm_answer,
            )

        if (CACHE_DIR / "llm_answer.json").exists():
            (CACHE_DIR / "llm_answer.json").unlink()
    else:
        notification("Analyse_release_articles.xlsx")

    if not (CACHE_DIR / "Analyse_Infografic_release.xlsx").exists():
        # checkpoint to know if all previous steps is okey and the crash is just here
        try:
            with open(CACHE_DIR / "llm_answer_infographic.json", "r") as f:
                llm_answer = json.load(f)
        except FileNotFoundError:
            llm_answer =False
            
        if llm_answer:
            historic_notification(
                historic_name="historic_infographic.jsonl",
                excel_name="Analyse_Infografic_release.xlsx",
                llm_answer=llm_answer,
            )

        if (CACHE_DIR/"llm_answer_infographic.json").exists():
            (CACHE_DIR/"llm_answer_infographic.json").unlink()
    else:
        notification("Analyse_Infografic_release.xlsx")


if __name__ == "__main__":
    main()
