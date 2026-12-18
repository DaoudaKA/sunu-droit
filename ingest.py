"""Étape 1 : lire les PDF, les découper en morceaux et construire l'index FAISS.

Usage :
    python ingest.py
"""
import json
import re
import sys
from pathlib import Path

import faiss
import numpy as np
from fastembed import TextEmbedding
from pypdf import PdfReader

import config


def clean(text: str) -> str:
    """Nettoie le texte extrait d'un PDF (espaces, mots coupés en fin de ligne)."""
    text = text.replace("\x00", " ")
    text = re.sub(r"-\n(\w)", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def read_pdf(path: Path):
    """Retourne (numéro de page, texte) pour chaque page exploitable."""
    reader = PdfReader(str(path))
    for number, page in enumerate(reader.pages, start=1):
        text = clean(page.extract_text() or "")
        if len(text) < 30:
            print(f"  [avertissement] {path.name} page {number} : presque vide "
                  "(PDF scanné ? une reconnaissance de caractères (OCR) est nécessaire)")
            continue
        yield number, text


def chunk(text: str, size: int, overlap: int):
    """Découpe un texte en morceaux d'environ `size` caractères, avec chevauchement."""
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            # Couper à la fin d'une phrase si possible
            cut = text.rfind(". ", start + size // 2, end)
            if cut != -1:
                end = cut + 1
        piece = text[start:end].strip()
        if piece:
            yield piece
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)


def build_index() -> None:
    pdfs = sorted(config.DATA_DIR.glob("*.pdf"))
    if not pdfs:
        sys.exit(f"Aucun PDF dans {config.DATA_DIR}. Déposez-y les textes juridiques.")

    records = []
    for pdf in pdfs:
        print(f"Lecture : {pdf.name}")
        for page_number, text in read_pdf(pdf):
            for piece in chunk(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP):
                records.append({"text": piece, "source": pdf.name, "page": page_number})

    if not records:
        sys.exit("Aucun texte extrait. Vérifiez que les PDF contiennent du texte et non uniquement des images.")

    print(f"{len(records)} morceaux créés. Calcul des embeddings avec {config.EMBED_MODEL}...")
    embedder = TextEmbedding(model_name=config.EMBED_MODEL)
    docs = [f"{config.PASSAGE_PREFIX}{r['text']}" for r in records]
    vectors = np.array(list(embedder.embed(docs, batch_size=32)), dtype="float32")
    faiss.normalize_L2(vectors)

    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)

    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(config.INDEX_DIR / "faiss.index"))
    with open(config.INDEX_DIR / "chunks.jsonl", "w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"Index créé : {index.ntotal} vecteurs de dimension {vectors.shape[1]} "
          f"dans {config.INDEX_DIR}")


if __name__ == "__main__":
    build_index()
