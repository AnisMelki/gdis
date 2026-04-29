from pathlib import Path
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from scraping.registryscraping import RegistryScraping
from typing import Any
import logging
import tempfile
import json
import os

logger = logging.getLogger(__name__)
JsonDict = dict[str, Any]
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CACHE_DIR = PROJECT_ROOT / "cached"
DATA_DIR = PROJECT_ROOT / "data"


class ScrapPDF:
    """
    class for  scrap all Updated  PDF from web page ,  save these PDF in Data Folder and return a list of metadata of documents scraped
    """

    def __init__(self, path_cached=DATA_DIR / "calendar_data.json"):
        self.url = "https://www150.statcan.gc.ca/n1/dai-quo/cal3-eng.htm"
        self.path_cached = path_cached

    def scrap(self) -> list[JsonDict]:
        Rs = RegistryScraping(page_url=self.url, cache_path=self.path_cached)
        data, Updated = Rs.refresh_only_new()

        if Updated:
            logger.info(
                "Scraping from Release Schedule",
                extra={"url": "https://www150.statcan.gc.ca/n1/dai-quo/cal3-eng.htm"},
            )
            PVC_DIR = CACHE_DIR  # <-- change vers ton chemin PVC
            PVC_DIR.mkdir(parents=True, exist_ok=True)
            doc_scraped = []
            for item in data:
                rid = item["rid"]
                URL = item["url"]
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0"
                }
                URL = "https://www150.statcan.gc.ca/n1" + URL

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
                docname = Path(rid).with_suffix(".pdf")
                out_path = PVC_DIR / docname

                with requests.get(
                    pdf_url, headers=headers, stream=True, timeout=500
                ) as r:
                    r.raise_for_status()
                    out_path.write_bytes(b"")  # reset file (optionnel)
                    with open(out_path, "wb") as f:
                        for chunk in r.iter_content(8192):
                            if chunk:
                                f.write(chunk)
                item["out_path"] = str(out_path)
                item["Source"] = "Scheduled Release"
                doc_scraped.append(item)
                logger.info("PDF sauvegardé dans le PVC :%s", out_path)

            with tempfile.NamedTemporaryFile("w", delete=False, dir="cached") as tmp:
                json.dump(doc_scraped, tmp, indent=4)
                temp_name = tmp.name
            os.replace(
                temp_name, CACHE_DIR / "scraped_doc.json"
            )  # scaped_doc.json contain just the new realeases to be treated by LLM
        else:
            logger.info("NO new Release from Scheduled Releases")
            with tempfile.NamedTemporaryFile("w", delete=False, dir="cached") as tmp:
                json.dump(data, tmp, indent=4)
                temp_name = tmp.name
            os.replace(temp_name, CACHE_DIR / "scraped_doc.json")
