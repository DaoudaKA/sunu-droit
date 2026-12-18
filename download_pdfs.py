import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

BASE = "https://www.vie-publique.sn/documents/annee/{year}"
OUT = Path("data/raw")
OUT.mkdir(parents=True, exist_ok=True)
HEADERS = {"User-Agent": "Mozilla/5.0 (projet pédagogique bootcamp)"}


def pdf_links(url):
    for attempt in range(1, 4):
        try:
            r = requests.get(url, headers=HEADERS, timeout=90)
            r.raise_for_status()
            break
        except requests.RequestException as e:
            print(f"  tentative {attempt}/3 échouée : {e}")
            if attempt == 3:
                raise
            time.sleep(5 * attempt)
    soup = BeautifulSoup(r.text, "html.parser")
    links = set()
    for a in soup.find_all("a", href=True):
        href = urljoin(url, a["href"])
        if urlparse(href).path.lower().endswith(".pdf"):
            links.add(href)
    return links


def download(url):
    name = Path(urlparse(url).path).name
    target = OUT / name
    if target.exists():
        return
    r = requests.get(url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    target.write_bytes(r.content)
    print("OK", name)


for year in range(1960, 2027):
    seen = set()
    page = 0
    while True:
        url = BASE.format(year=year) + (f"?page={page}" if page else "")
        try:
            links = pdf_links(url)
        except requests.RequestException as e:
            print("Erreur", url, e)
            break
        new = links - seen
        if not new:
            break  # plus de nouveaux PDF : fin de la pagination
        seen |= new
        for link in new:
            try:
                download(link)
            except requests.RequestException as e:
                print("Erreur PDF", link, e)
            time.sleep(1)
        page += 1