"""Configuration centrale : chemins et paramètres lus depuis le fichier .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "raw"          # PDF juridiques (vie-publique.sn)
INDEX_DIR = ROOT / "data" / "index"       # index FAISS + morceaux de texte
LOGO_DIR = ROOT / "assets" / "logos"      # logos IndabaX et ministère

# Endpoint compatible OpenAI (Muse Glimmer 30B hébergé)
BASE_URL = os.getenv("BASE_URL", "")
API_KEY = os.getenv("API_KEY", "")
MODEL_NAME = os.getenv("MODEL_NAME", "")  # vide = premier modèle listé par l'endpoint

# Llama Guard 4 (filtrage). Vide = filtrage désactivé.
GUARD_MODEL = os.getenv("GUARD_MODEL", "")

# Embeddings
EMBED_MODEL = os.getenv("EMBED_MODEL", "intfloat/multilingual-e5-large")
_IS_E5 = "e5" in EMBED_MODEL.lower()
PASSAGE_PREFIX = "passage: " if _IS_E5 else ""
QUERY_PREFIX = "query: " if _IS_E5 else ""

# Découpage et recherche
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "900"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))
TOP_K = int(os.getenv("TOP_K", "5"))
