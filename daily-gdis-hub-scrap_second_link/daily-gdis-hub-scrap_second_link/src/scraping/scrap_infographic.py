""" Scraping doc from Infographic Link"""
from pathlib import Path
import requests
from bs4 import BeautifulSoup
import logging
from urllib.parse import urljoin, urlparse
import pandas as pd
import json
import os
import tempfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CACHE_DIR = PROJECT_ROOT / "cached"
DATA_DIR = PROJECT_ROOT / "data"
logger = logging.getLogger(__name__)


class ScrapInfographicPdf:
    """
    Download PDF of the new release
    input : Dataframe of the new release
    return Dataframe with output path of PDF
    """

    def __init__(self, new_release: pd.DataFrame):
        self.new_release = new_release

    def download_pdf(self):

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0"
        }

        url = self.new_release["url"].tolist()
        list_output = []
        logger.info("Download of %d from infographic", len(url))
        for URL in url:
            # 1) HTML
            resp = requests.get(URL, headers=headers, timeout=300)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            # 2) Lien PDF
            a = soup.find("a", href=lambda h: h and h.lower().endswith(".pdf"))
            if not a:
                raise RuntimeError("Lien PDF introuvable")
            pdf_url = urljoin(URL, a["href"])

            # 3) Download -> PVC
            docname = Path(urlparse(pdf_url).path).name
            out_path = CACHE_DIR / docname
            list_output.append(out_path)
            with requests.get(pdf_url, headers=headers, stream=True, timeout=500) as r:
                r.raise_for_status()
                out_path.write_bytes(b"")  # reset file (optionnel)
                with open(out_path, "wb") as f:
                    for chunk in r.iter_content(8192):
                        if chunk:
                            f.write(chunk)
        self.new_release["out_path"] = [str(p) for p in list_output]
        self.new_release.drop("hash", axis=1, inplace=True)
        try:
            with tempfile.NamedTemporaryFile("w", delete=False, dir="cached") as tmp:
                self.new_release.to_json(tmp, orient="records", indent=4)
                temp_name = tmp.name
            os.replace(temp_name, CACHE_DIR / "scraped_infographic_data.json")
        except Exception:
            logger.info("Erreur de genertion de fichier scraped_infographic_data.json")
            raise

        logger.info("%d PDF file Saved in cached", len(list_output))
        return True


class Inforgraphic:
    def __init__(self, register: pd.DataFrame,url:str="https://www150.statcan.gc.ca/n1/en/catalogue/11-627-M",base :str ="https://www150.statcan.gc.ca"):
        self.register = register
        self.url=url
        self.base=base

    @staticmethod
    def initialise_registry():
        headers = {"User-Agent": "Mozilla/5.0 (compatible; StatCanScraper/1.0)"}
        r = requests.get(self.url, headers=headers, timeout=30)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        # StatCan utilise généralement un tableau HTML standard sur cette page
        table = soup.find("table")
        if table is None:
            raise RuntimeError(
                "Aucun <table> trouvé sur la page (structure possiblement modifiée)."
            )
        rows = table.find_all("tr")
        data = []
        for tr in rows[1:]:  # skip header
            tds = tr.find_all(["td", "th"])
            if len(tds) < 2:
                continue
            # 1) Title + lien
            title_a = tds[0].find("a")
            title = (
                title_a.get_text(strip=True) if title_a else tds[0].get_text(strip=True)
            )
            title_url = (
                urljoin(self.base, title_a["href"])
                if title_a and title_a.get("href")
                else None
            )
            # 2) Release date (texte)
            release_date = tds[1].get_text(" ", strip=True)
            data.append(
                {
                    "title": title,
                    "release_date": release_date,
                    "url": title_url,
                }
            )
        try:
            with tempfile.NamedTemporaryFile("w", delete=False, dir="data") as tmp:
                json.dump(data, tmp, indent=4)
                temp_name = tmp.name
            os.replace(temp_name, DATA_DIR / "infographic_data.json")
            return data
        except Exception:
            logger.info("Erreur de genertion de fichier infographic_data.json")
            raise

    @classmethod
    def load_registry(cls):
        try:
            with open(DATA_DIR / "infographic_data.json", "r") as f:
                register = json.load(f)
                return cls(pd.DataFrame(register))
        except FileNotFoundError:
            logger.warning(
                "file infographic_data.json not Found ------- Generation OF new File ----------"
            )
            register = cls.initialise_registry()
            return cls(pd.DataFrame(register))

    def load_new(self):
        

        headers = {"User-Agent": "Mozilla/5.0 (compatible; StatCanScraper/1.0)"}

        r = requests.get(self.url, headers=headers, timeout=30)
        r.raise_for_status()

        soup = BeautifulSoup(r.text, "html.parser")

        # StatCan utilise généralement un tableau HTML standard sur cette page
        table = soup.find("table")
        if table is None:
            raise RuntimeError(
                "Aucun <table> trouvé sur la page (structure possiblement modifiée)."
            )

        rows = table.find_all("tr")
        data = []

        for tr in rows[1:]:  # skip header
            tds = tr.find_all(["td", "th"])
            if len(tds) < 2:
                continue
            # 1) Title + lien
            title_a = tds[0].find("a")
            title = (
                title_a.get_text(strip=True) if title_a else tds[0].get_text(strip=True)
            )
            title_url = (
                urljoin(self.base, title_a["href"])
                if title_a and title_a.get("href")
                else None
            )
            # 2) Release date (texte)
            release_date = tds[1].get_text(" ", strip=True)

            data.append(
                {
                    "title": title,
                    "release_date": release_date,
                    "url": title_url,
                }
            )
        new = pd.DataFrame(data)
        self.register["hash"] = pd.util.hash_pandas_object(self.register, index=False)
        new["hash"] = pd.util.hash_pandas_object(new, index=False)
        update_doc = new[~new["hash"].isin(self.register["hash"])]
        new.drop(columns=["hash"], axis=1, inplace=True)
        if not update_doc.empty:
            # Replace the new updated Data
            try:
                with tempfile.NamedTemporaryFile("w", delete=False, dir="data") as tmp:
                    new.to_json(tmp, orient="records", indent=4)
                    temp_name = tmp.name
                os.replace(temp_name, DATA_DIR / "infographic_data.json")
            except Exception:
                logger.info("Erreur de genertion de fichier infographic_data.json")
                raise
        return update_doc


def scrap_infographic():
    registre = Inforgraphic.load_registry()
    new_release = registre.load_new()
    if not new_release.empty:
        logger.info(
            "Scrap new Release From Infographic",
            extra={"url": new_release.url},
        )
        info = ScrapInfographicPdf(new_release=new_release)
        info.download_pdf()
        return True

    logger.info(
        "NO New Release From Infographic",
        extra={"url": "https://www150.statcan.gc.ca/n1/en/catalogue/11-627-M"},
    )
    # generation of empty file scraped_infographic_data.json to handle crash
    try:
        with tempfile.NamedTemporaryFile("w", delete=False, dir="cached") as tmp:
            new_release.to_json(tmp, orient="records", indent=4)
            temp_name = tmp.name
        os.replace(temp_name, CACHE_DIR / "scraped_infographic_data.json")
    except Exception:
        logger.info("Erreur de genertion de fichier scraped_infographic_data.json")
        raise

    return False
