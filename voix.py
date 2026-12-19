"""Question vocale : l'audio du micro est envoyé à Muse Realtime Voice, qui renvoie la transcription.

La transcription n'est pas affichée : elle sert seulement à poser la question à l'assistant.
La réponse reste écrite : la réponse vocale du modèle est désactivée (create_response à false).
La clé est lue dans MODEL_API_KEY, dans le fichier .env, jamais dans le code.
"""
import asyncio
import base64
import json
import os
import uuid
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

URL = os.environ.get("MUSE_VOICE_URL", "wss://api.meta.ai/v1/voice/realtime")
MODELE = os.environ.get("MUSE_VOICE_MODEL", "muse-realtime-voice-1.0")
RATE = 24_000          # 24 kHz, 16 bits, mono : format attendu par la session
TRAME = RATE * 40 // 1000  # 40 ms d'audio par message
DELAI_MAX = 30         # secondes d'attente de la transcription


class ErreurVoix(Exception):
    """Erreur lisible par l'utilisateur (clé absente, serveur injoignable, pas de transcription)."""


def _pcm24k(audio) -> bytes:
    """Convertit (taux, tableau) de gr.Audio en PCM 16 bits mono à 24 kHz."""
    sr, data = audio
    data = np.asarray(data)
    if data.ndim > 1:
        data = data.mean(axis=1)
    if np.issubdtype(data.dtype, np.integer):
        data = data.astype(np.float32) / np.iinfo(data.dtype).max
    else:
        data = data.astype(np.float32)
    if sr != RATE and len(data) > 1:
        n = int(round(len(data) * RATE / sr))
        data = np.interp(np.linspace(0, len(data) - 1, n), np.arange(len(data)), data).astype(np.float32)
    return (np.clip(data, -1.0, 1.0) * 32767).astype("<i2").tobytes()


def _evenement(type_: str, **champs) -> str:
    return json.dumps({"event_id": f"evt_{uuid.uuid4().hex}", "type": type_,
                       "message": {"type": type_, **champs}})


def _poignee_de_main(cle: str) -> dict:
    return {
        "model": MODELE,
        "authorization": {"access_token": cle},
        "session": {
            "instructions": "Tu écoutes une question en français. Ne réponds pas à voix haute.",
            "audio": {
                "input": {
                    "format": {"type": "audio/pcm", "rate": RATE},
                    "turn_detection": {"create_response": False,
                                       "vad_settings": {"type": "manual_endpointing"}},
                },
                "output": {"format": {"type": "audio/pcm", "rate": RATE}},
            },
        },
    }


def _message_erreur(evenement: dict) -> str:
    try:
        return evenement["message"]["error"]["message"]
    except (KeyError, TypeError):
        return str(evenement)[:200]


async def _transcrire(pcm: bytes, cle: str) -> str:
    import websockets  # importé ici : l'app démarre même sans ce paquet

    async with websockets.connect(URL, open_timeout=DELAI_MAX, max_size=None) as ws:
        await ws.send(json.dumps(_poignee_de_main(cle)))
        premier = json.loads(await asyncio.wait_for(ws.recv(), DELAI_MAX))
        if premier.get("type") != "session.created":
            raise ErreurVoix(f"poignée de main refusée : {_message_erreur(premier)}")

        # Envoi en temps réel : le serveur ferme une session qui reçoit l'audio plus vite que le temps réel.
        for debut in range(0, len(pcm), TRAME * 2):
            morceau = pcm[debut:debut + TRAME * 2]
            await ws.send(_evenement("input_audio_buffer.append", audio=base64.b64encode(morceau).decode()))
            await asyncio.sleep(len(morceau) / 2 / RATE)

        await ws.send(_evenement("input_audio_buffer.commit"))

        async def attendre() -> str:
            async for brut in ws:
                evenement = json.loads(brut)
                type_ = evenement.get("type")
                if type_ == "conversation.item.input_audio_transcription.completed":
                    return evenement["message"].get("transcript", "")
                if type_ == "error":
                    raise ErreurVoix(_message_erreur(evenement))
                # Les autres événements (audio de réponse, etc.) sont ignorés : la réponse est écrite.
            raise ErreurVoix("connexion fermée avant la transcription")

        return await asyncio.wait_for(attendre(), DELAI_MAX)


def transcrire(audio) -> str:
    """Renvoie le texte de la question dite au micro. audio = (taux, tableau) fourni par gr.Audio."""
    cle = os.environ.get("MODEL_API_KEY", "").strip()
    if not cle:
        raise ErreurVoix("MODEL_API_KEY absente du fichier .env")
    # Un demi-seconde de silence pour que le serveur ferme bien le tour de parole
    pcm = _pcm24k(audio) + b"\x00" * RATE
    return (asyncio.run(_transcrire(pcm, cle)) or "").strip()
