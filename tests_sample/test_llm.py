"""Test de l'endpoint sans index : envoie un texte fictif directement au modèle.

Usage (depuis le dossier sunu-droit) :
    python tests_sample\\test_llm.py
Ne nécessite pas le téléchargement du modèle d'embeddings.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from llm import LLM  # noqa: E402

PASSAGES = [
    {"source": "texte_test.pdf", "page": 1,
     "text": ("Article 1. Toute personne qui exploite un point d'eau public doit tenir un registre "
              "des volumes distribués. Ce registre est conservé pendant trois ans.\n"
              "Article 2. Le non-respect de l'article 1 est puni d'une amende de 100 000 à 500 000 "
              "francs CFA.\n"
              "Article 3. La présente loi entre en vigueur le jour de sa publication au Journal officiel.")},
]

QUESTIONS = [
    "Pendant combien de temps faut-il conserver le registre ?",
    "Quelle est l'amende en cas de non-respect ?",
    "Quand la loi entre-t-elle en vigueur ?",
    "Quelle est la capitale du Sénégal ?",
]

llm = LLM()
for q in QUESTIONS:
    print("=" * 70)
    print("Question :", q)
    print("Réponse  :", llm.answer(q, PASSAGES))
