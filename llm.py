"""Étape 3 : génération de la réponse avec Muse Glimmer et filtrage avec Llama Guard 4."""
from openai import OpenAI

import config

SYSTEM_PROMPT = """Tu es un assistant juridique spécialisé dans les textes officiels du Sénégal.
Règles :
- Réponds uniquement à partir des extraits fournis dans le contexte.
- Cite la source de chaque affirmation sous la forme [n], où n est le numéro de l'extrait.
- Si le contexte ne contient pas la réponse, dis-le clairement et n'invente rien.
- Indique la date ou l'année du texte lorsqu'elle est disponible, et signale qu'un texte peut être ancien ou modifié.
- Tu ne remplaces pas l'avis d'un avocat ou d'un juriste.
Réponds en français."""


class LLM:
    def __init__(self) -> None:
        if not config.BASE_URL:
            raise RuntimeError("BASE_URL est vide : renseignez-le dans le fichier .env")
        self.client = OpenAI(base_url=config.BASE_URL, api_key=config.API_KEY or "EMPTY")
        self.model = config.MODEL_NAME or self._detect_model()

    def _detect_model(self) -> str:
        names = [m.id for m in self.client.models.list().data]
        if not names:
            raise RuntimeError("Aucun modèle disponible sur cet endpoint.")
        print(f"Modèles disponibles : {names}. Utilisation de : {names[0]}")
        return names[0]

    def is_safe(self, text: str) -> bool:
        """Vérifie un texte avec Llama Guard 4. Retourne True si le filtre est désactivé."""
        if not config.GUARD_MODEL:
            return True
        resp = self.client.chat.completions.create(
            model=config.GUARD_MODEL,
            messages=[{"role": "user", "content": text}],
            temperature=0,
            max_tokens=20,
        )
        verdict = (resp.choices[0].message.content or "").strip().lower()
        return not verdict.startswith("unsafe")

    def answer(self, question: str, passages: list[dict]) -> str:
        context = "\n\n".join(
            f"[{i}] (source : {p['source']}, page {p['page']})\n{p['text']}"
            for i, p in enumerate(passages, start=1)
        )
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Contexte :\n{context}\n\nQuestion : {question}"},
            ],
            temperature=0.1,
            max_tokens=700,
        )
        return (resp.choices[0].message.content or "").strip()
