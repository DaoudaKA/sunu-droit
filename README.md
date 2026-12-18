# Sunu Droit — Assistant juridique du Sénégal

Assistant de questions-réponses sur les textes officiels sénégalais (source : vie-publique.sn). Chaque réponse cite les extraits utilisés. Projet réalisé pendant IndabaX Sénégal 2026, thématique 1 : Assistant juridique local, avec les modèles Meta.

## Architecture

```
PDF ──► ingest.py ──► morceaux + embeddings (fastembed) ──► index FAISS
                                                              │
Question ──► Llama Guard 4 (filtre) ──► rag.py (top-k) ◄──────┘
                                           │
                                           ▼
                        Muse Glimmer 30B (réponse sourcée)
                                           │
                                           ▼
                        Llama Guard 4 (filtre réponse) ──► interface app.py
```

| Fichier | Rôle |
|---|---|
| `config.py` | Chemins et paramètres lus dans `.env` |
| `ingest.py` | Lecture des PDF, découpage, création de l'index FAISS |
| `rag.py` | Recherche des passages pertinents |
| `llm.py` | Appel à Muse Glimmer, filtrage Llama Guard 4, consignes système |
| `app.py` | Interface Gradio avec logos IndabaX et ministère |

## Installation

```bash
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # puis renseigner BASE_URL et API_KEY
```

## Utilisation

1. Déposer les PDF dans `data/raw/`.
2. Déposer les logos dans `assets/logos/` (`indabax.png`, `ministere.png`).
3. Construire l'index : `python ingest.py`
4. Lancer l'interface : `python app.py`, puis ouvrir http://localhost:7860

Pour vérifier le modèle disponible sur l'endpoint :

```bash
curl $BASE_URL/models -H "Authorization: Bearer $API_KEY"
```

## Modèles utilisés

| Rôle | Modèle | Accès |
|---|---|---|
| Raisonner et rédiger | Muse Glimmer 30B | API hébergée (pas de GPU 24 Go requis) |
| Protéger (filtre) | Llama Guard 4 | Sur demande, Hugging Face |
| Embeddings | multilingual-e5-large (fastembed) | Libre, téléchargé au premier lancement |

Pour activer le filtrage, renseigner `GUARD_MODEL` dans `.env` avec le nom du modèle Llama Guard 4 servi par l'endpoint.

## Limites à connaître

- **Mauvais extrait, mauvaise réponse** : la qualité dépend d'abord de la recherche. Vérifier la page citée, surtout pour une date ou un article.
- **PDF scanné** : sans texte, la page est ignorée. Il faut d'abord une reconnaissance de caractères (OCR).
- **Textes anciens ou modifiés** : l'assistant indique la source, mais ne sait pas si un texte est encore en vigueur.
- **Pas un avis juridique** : l'outil oriente, il ne remplace pas un avocat ou un juriste.

## Pistes d'amélioration

- Ajouter un OCR (Tesseract) pour les PDF scannés.
- Ajouter une option de filtre par année ou par type de texte.
- Comparer avant/après filtrage Llama Guard (scénario « sécuriser un assistant public »).
- Ajouter une évaluation avec quelques questions de référence.
