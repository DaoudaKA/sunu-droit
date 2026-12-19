"""Sunu Droit — assistant juridique à conversations multiples, avec sources téléchargeables."""
import base64
import html
import io
import json
import traceback
import uuid
from urllib.parse import quote

import gradio as gr
from PIL import Image

import config
import voix
from rag import AVERTISSEMENT, DOSSIER_EXPORT, FICHIER_META, exporter_article, repondre

TITRE_PAR_DEFAUT = "Nouvelle conversation"
SUGGESTIONS = [
    "Qu'est-ce qu'une obligation ?",
    "Quels droits fondamentaux la Constitution garantit-elle ?",
    "Quel est le prix du riz au marché de Kaolack ?",
    "Quelle est la recette du thiéboudienne ?",
]


def _fond_meta():
    """Logo Meta en filigrane de fond, encodé en data URI (réduit pour rester léger)."""
    chemin = config.LOGO_DIR / "meta.png"
    if not chemin.exists():
        return ""
    image = Image.open(chemin).convert("RGBA")
    image.thumbnail((900, 900))
    tampon = io.BytesIO()
    image.save(tampon, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(tampon.getvalue()).decode("ascii")


FOND_META = _fond_meta()

CSS = """
:root, .gradio-container {
  --fond: #0a1812; --carte: #0f2119; --carte2: #15301f; --bord: #22422f; --texte: #eef7f1; --sub: #d9efe2;
  --vert: #6fe0a0; --vert-s: #0a7a3a; --rouge: #E31B23;
  --body-background-fill: var(--fond); --block-background-fill: var(--carte); --body-text-color: var(--texte);
  --body-text-color-subdued: var(--sub); --block-label-text-color: var(--sub); --block-border-color: var(--bord);
  --border-color-primary: var(--bord); --input-background-fill: #0b1d14; --input-border-color: var(--bord);
  --background-fill-primary: var(--carte); --background-fill-secondary: var(--carte2); --color-accent: var(--vert);
  --button-secondary-background-fill: var(--carte2); --button-secondary-text-color: var(--texte);
  --button-secondary-border-color: var(--bord); --block-title-text-color: var(--texte);
  --color-accent-soft: #1d4a31; --neutral-100: #15301f;
}
body { background: var(--fond) !important; }
body::before { content: ""; position: fixed; inset: 0; z-index: 0; pointer-events: none;
               background: url("__FOND_META__") no-repeat center 50% / min(880px, 96vw); opacity: .05; }
body::after { content: ""; position: fixed; inset: 0; z-index: 0; pointer-events: none;
              background: radial-gradient(circle at 15% 0%, rgba(70,210,147,.06), transparent 40%),
                          radial-gradient(circle at 90% 100%, rgba(70,210,147,.10), transparent 40%); }
.gradio-container { max-width: 960px !important; margin: 0 auto !important; background: transparent !important;
                    font-family: "Segoe UI", Arial, sans-serif !important; position: relative; z-index: 1; color: var(--texte); }
footer, .built-with { display: none !important; }

/* En-tête : carte sombre, barre tricolore à gauche, logos à droite */
.hero { background: #0c3d2a !important; border: none !important; border-radius: 16px !important;
        padding: 28px 30px !important; gap: 16px !important; position: relative; overflow: hidden; margin-top: 12px !important; }
.hero::before { display: none; }
.tricolore { display: flex; gap: 8px; margin-bottom: 26px; }
.tricolore span { display: block; width: 76px; height: 16px; border-radius: 999px; }
.t-vert { background: #00853F; } .t-rouge { background: #E31B23; }
.t-jaune { background: #FDEF42; position: relative; }
.t-jaune::after { content: "★"; color: #00853F; font-size: 13px; position: absolute; left: 50%; top: 50%;
                  transform: translate(-50%, -50%); line-height: 1; }
.tricolore span { position: relative; }
.hero > .block { min-width: 0; }
.hero-atelier { color: #9ff5b5; font-weight: 700; font-size: 1rem; margin-top: 26px; }
.hero-titre h1 { color: #ffffff; font-size: 3.6rem; font-weight: 700; margin: 0 0 14px; letter-spacing: -.5px; line-height: 1.05; }
.hero-sous { color: #ffffff; font-size: 1.35rem !important; line-height: 1.4 !important; margin: 0 !important; }

.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chip { font-size: .72rem; color: var(--sub); border: 1px solid var(--bord); background: var(--carte2); border-radius: 999px; padding: 3px 9px; }
.chip.vert { color: #9fe8c0; border-color: #3f8a68; }

.logos-grid { display: grid !important; grid-template-columns: repeat(2, 1fr) !important; gap: 8px !important; background: transparent !important; }
.logos-grid > .block { min-width: 0 !important; min-height: 50px; width: auto !important; background: transparent !important;
                       border: none !important; box-shadow: none !important; padding: 0 !important; display: flex !important; align-items: center !important; }
.logo-box, .logo-nu { background: #fff !important; border-radius: 10px !important; padding: 6px 8px !important; border: none !important; box-shadow: none !important; width: 100% !important; }
.logo-box img, .logo-nu img { object-fit: contain !important; }
.logos-grid > .block.logo-box, .logos-grid > .block.logo-nu { background: #fff !important; border-radius: 10px !important; padding: 6px 8px !important; }
.logos-grid > .block.logo-tuile-noire { background: #000 !important; }
.logos-grid img { width: 100% !important; height: 40px !important; max-height: 40px !important; object-fit: contain !important; }
.logos-grid .image-container, .logos-grid .image-frame { height: 40px !important; width: 100% !important; }
.logo-tuile-noire { background: #000 !important; }
.logo-box button:not(:has(img)), .logo-box .icon-buttons, .logo-nu button:not(:has(img)), .logo-nu .icon-buttons,
.logo-box .icon-button-wrapper, .logo-nu .icon-button-wrapper { display: none !important; }
.logo-manquant { background: rgba(255,255,255,.12); border: 1px dashed rgba(255,255,255,.5); color: #e8f2ec; border-radius: 10px;
                 padding: 6px; text-align: center; font-size: .7rem; }

/* Cartes et blocs */
.card { background: var(--carte) !important; border: 1px solid var(--bord) !important; border-radius: 14px !important;
        box-shadow: none !important; padding: 20px !important; }
.card .styler, .card .block, .card .prose, .card .html-container, .card .form { background: transparent !important; box-shadow: none !important; border: none !important; }
.etape-titre { display: flex; align-items: center; gap: 10px; font-weight: 700; color: var(--texte); margin-bottom: 8px; }
.etape-titre .num { width: 26px; height: 26px; border-radius: 50%; background: var(--vert); color: #ffffff;
                    display: inline-flex; align-items: center; justify-content: center; font-size: .85rem; font-weight: 800; }
.sugg-titre { color: var(--sub); font-size: .8rem; font-weight: 600; margin: 6px 0 6px; }
.sugg { gap: 8px !important; background: transparent !important; flex-wrap: wrap !important; margin-bottom: 8px; }
.sugg button { font-size: .88rem !important; }

/* Boutons */
.btn-jaune, .btn-jaune button { background: #ffffff !important; border: none !important; color: #0a1812 !important;
                                font-weight: 800 !important; border-radius: 10px !important; }
.btn-jaune:hover, .btn-jaune button:hover { filter: brightness(1.06); }
.btn-principal, .btn-principal button { background: var(--vert-s) !important; border: none !important; color: #fff !important;
                                        font-weight: 700 !important; border-radius: 10px !important; }
.btn-principal:hover, .btn-principal button:hover { background: #00693a !important; }
.btn-exemple, .btn-exemple button { background: var(--carte2) !important; color: var(--texte) !important;
                                    border: 1px solid var(--bord) !important; border-radius: 999px !important; }
.btn-exemple:hover, .btn-exemple button:hover { border-color: var(--vert) !important; color: var(--vert) !important; }

/* Messages et badges */
.bandeau-jaune { background: rgba(227,27,35,.18); border: 1px solid rgba(227,27,35,.55); border-radius: 10px;
                 padding: 10px 14px; color: #ffd6d3; font-weight: 600; margin-bottom: 12px; }
.badge { display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: .78rem; font-weight: 700; }
.badge-ok { background: rgba(70,210,147,.16); color: #9fe8c0; border: 1px solid rgba(70,210,147,.45); }
.badge-warn { background: rgba(227,27,35,.18); color: #ffd6d3; border: 1px solid rgba(227,27,35,.55); }
.badge-neutre { background: var(--carte2); color: var(--sub); border: 1px solid var(--bord); }

/* Sources */
.src-head { font-weight: 700; color: var(--sub); margin: 14px 0 8px; font-size: .74rem; text-transform: uppercase; letter-spacing: .08em; }
.src-card { display: flex; gap: 12px; align-items: center; background: var(--carte2); border: 1px solid var(--bord);
            border-radius: 10px; padding: 10px 14px; margin-bottom: 8px; }
.src-num { flex: 0 0 28px; height: 28px; border-radius: 50%; background: var(--vert); color: #ffffff; font-weight: 800;
           display: flex; align-items: center; justify-content: center; font-size: .85rem; }
.src-corps { flex: 1; min-width: 0; }
.src-titre { font-weight: 700; color: var(--texte); word-break: break-word; }
.src-meta { color: var(--sub); font-size: .82rem; margin-top: 2px; }
.src-pdf { flex: 0 0 auto; color: #9fe8c0 !important; border: 1px solid #3f8a68; border-radius: 8px;
           padding: 6px 10px; font-size: .82rem; font-weight: 700; text-decoration: none !important; white-space: nowrap; }
.src-pdf:hover { background: rgba(47,191,113,.12); }
.web-lien { display: block; padding: 6px 0; color: var(--vert); font-weight: 600; }

.pied { text-align: center; color: var(--sub); font-size: .92rem; padding: 14px 10px 24px; line-height: 1.7; }
.pied strong { color: var(--texte); }
.filtre-resultat { max-height: 260px; overflow-y: auto; }
.tab-nav button { font-weight: 700 !important; }
.composer { align-items: center !important; gap: 8px !important; background: var(--carte2) !important;
              border: 1px solid var(--bord) !important; border-radius: 26px !important; padding: 6px 8px 6px 18px !important;
              box-shadow: 0 8px 24px rgba(0,0,0,.18) !important; margin-bottom: 10px; }
.composer textarea { background: transparent !important; border: none !important; box-shadow: none !important;
                     color: var(--texte) !important; font-size: 1rem !important; }
.composer .btn-jaune, .composer .btn-jaune button { border-radius: 999px !important; }
.logo-cercle, .logo-cercle > .block, .logo-cercle .image-container { border-radius: 50% !important; }
.logo-cercle { width: 240px !important; height: 240px !important; margin-left: auto !important; background: #ffffff !important;
               border: none !important; box-shadow: none !important; overflow: hidden !important; padding: 0 !important; }
.logo-cercle img { width: 100% !important; height: 100% !important; object-fit: contain !important; padding: 18px !important; }
.logo-cercle-noir, .logo-cercle-noir > .block { background: #000000 !important; }
.logo-cercle { aspect-ratio: 1 / 1 !important; height: auto !important; }
.logos-bas { grid-template-columns: repeat(4, 1fr) !important; margin-top: 18px !important; }
/* Accordéons : flèche à gauche, pointant vers la droite quand fermé */
.label-wrap { flex-direction: row-reverse !important; justify-content: flex-end !important; gap: 10px !important; }
.label-wrap .icon { transform: rotate(-90deg) !important; }
.label-wrap.open .icon { transform: rotate(0deg) !important; }
.logos-bas img { height: 56px !important; max-height: 56px !important; width: 100% !important; object-fit: contain !important; }
@media (max-width: 760px) {
  .gradio-container { max-width: 100% !important; padding: 0 10px !important; }
  .hero { padding: 20px 18px !important; }
  .hero > .block, .hero .row { flex-wrap: wrap !important; }
  .hero .column { min-width: 100% !important; }
  .hero-titre h1 { font-size: 2.5rem !important; }
  .hero-sous { font-size: 1.1rem !important; }
  .logo-cercle { width: 170px !important; height: 170px !important; margin: 16px auto 0 !important; }
  .logos-bas { grid-template-columns: repeat(2, 1fr) !important; }
  .composer { flex-wrap: wrap !important; }
  .composer > :first-child { flex: 1 1 100% !important; min-width: 100% !important; }
  .composer textarea { min-width: 0 !important; width: 100% !important; }
}
.voix-micro { border: none !important; background: transparent !important; box-shadow: none !important;
              min-height: 0 !important; padding: 0 !important; width: 56px !important; flex: 0 0 56px !important; }
.voix-micro .block, .voix-micro .wrap { padding: 0 !important; border: none !important; background: transparent !important; min-height: 0 !important; }
.voix-micro label, .voix-micro .mic-select, .voix-micro .icon-button-wrapper, .voix-micro .pause-button,
.voix-micro .resume-button, .voix-micro .stop-button-paused, .voix-micro .microphone, .voix-micro .audio-container > .icon-button-wrapper { display: none !important; }
.voix-micro .component-wrapper, .voix-micro .audio-container, .voix-micro .controls, .voix-micro .wrapper {
  padding: 0 !important; background: transparent !important; border: none !important; }
.voix-micro .wrapper { display: flex !important; justify-content: center !important; }
.voix-micro .component-wrapper > div:not(.controls) { display: none !important; }
.voix-micro .record-button > *, .voix-micro .stop-button > * { display: none !important; }
.voix-micro .record-button::after, .voix-micro .stop-button::after { content: none !important; display: none !important; }
.voix-micro .record-button { overflow: hidden !important; }
.voix-micro .record-button, .voix-micro .stop-button {
  width: 44px !important; height: 44px !important; min-width: 44px !important; border-radius: 999px !important;
  font-size: 0 !important; color: transparent !important; border: none !important; padding: 0 !important;
  background: var(--vert-s) !important; position: relative; }
.voix-micro .record-button::before { content: "🎤"; font-size: 18px; position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center; }
.voix-micro .stop-button { background: var(--rouge) !important; }
.voix-micro .stop-button::before { content: "■"; color: #fff; font-size: 14px; position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center; }
.voix-micro .record-button, .voix-micro .stop-button {
  background-color: transparent !important; background-repeat: no-repeat !important; background-position: center !important;
  background-size: 24px 24px !important; width: 42px !important; height: 42px !important; min-width: 42px !important;
  border-radius: 999px !important; }
.voix-micro .record-button { background-image: url("data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='9' y='2' width='6' height='12' rx='3'/%3E%3Cpath d='M5 10a7 7 0 0 0 14 0'/%3E%3Cline x1='12' y1='19' x2='12' y2='22'/%3E%3C/svg%3E") !important; }
.voix-micro .stop-button { background-image: url("data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M4 10v4'/%3E%3Cpath d='M8 7v10'/%3E%3Cpath d='M12 3v18'/%3E%3Cpath d='M16 7v10'/%3E%3Cpath d='M20 10v4'/%3E%3C/svg%3E") !important; }
.voix-micro .record-button:hover, .voix-micro .stop-button:hover { background-color: rgba(255,255,255,.14) !important; }
.voix-micro .record-button::before, .voix-micro .stop-button::before,
.voix-micro .record-button::after, .voix-micro .stop-button::after { content: none !important; display: none !important; }
"""


def logo(filename: str, label: str, hauteur: int = 74, nu: bool = False, largeur=None, classe=""):
    """Logo s'il existe dans assets/logos, sinon un emplacement en pointillés.
    nu=True : logo détouré (fond transparent), affiché sans cadre."""
    path = config.LOGO_DIR / filename
    if path.exists():
        return gr.Image(value=str(path), show_label=False, interactive=False, height=hauteur, width=largeur,
                        container=False, elem_classes=f"{'logo-nu' if nu else 'logo-box'} {classe}".strip())
    return gr.HTML(f'<div class="logo-manquant">{label}<br><small>({filename})</small></div>')


def statistiques():
    """Nombre de textes et d'articles réellement indexés (lu dans l'index construit par rag.py)."""
    try:
        meta = json.loads(FICHIER_META.read_text(encoding="utf-8"))
    except Exception:
        return None
    return len({m["fichier"] for m in meta}), len({(m["fichier"], m["article"]) for m in meta}), len(meta)


def statut_html(statut):
    if statut == "ok":
        return '<span class="badge badge-ok">Réponse sourcée à partir des textes</span>'
    if statut == "hors_corpus":
        return '<span class="badge badge-warn">Réponse hors corpus, à vérifier</span>'
    if statut == "extraits_seuls":
        return '<span class="badge badge-warn">Serveur de génération indisponible : extraits seuls</span>'
    if statut == "securite":
        return '<span class="badge badge-neutre">Demande refusée : consignes conservées</span>'
    if statut == "erreur":
        return '<span class="badge badge-warn">Erreur technique : voir le terminal</span>'
    return '<span class="badge badge-neutre">Aucune réponse trouvée dans les textes</span>'


def lien_article(extrait):
    """Lien vers le PDF de l'article cité (généré à partir du texte officiel). None si impossible."""
    try:
        chemin = exporter_article(extrait)
    except Exception as err:
        print(f"PDF de l'article non généré : {err}")
        return None
    return f"/gradio_api/file={quote(str(chemin))}"


def sources_html(res):
    cartes = []
    for i, e in enumerate(res.get("extraits", []), start=1):
        lien = lien_article(e)
        bouton = (f'<a class="src-pdf" href="{lien}" download>Télécharger l\'article</a>' if lien else "")
        cartes.append(
            f'<div class="src-card"><div class="src-num">{i}</div><div class="src-corps">'
            f'<div class="src-titre">{html.escape(e["titre"])} — {html.escape(e["article"])}</div>'
            f'<div class="src-meta">{html.escape(e["date"])} · pertinence {e["score"]:.0%}</div>'
            f'</div>{bouton}</div>'
        )
    bloc = ('<div class="src-head">Sources consultées</div>' + "".join(cartes)) if cartes else ""
    if res.get("web"):
        liens = "".join(
            f'<a class="web-lien" href="{html.escape(w["url"])}" target="_blank" rel="noopener">'
            f'{html.escape(w["titre"])}</a>' for w in res["web"])
        bloc += '<div class="src-head">Pages officielles à vérifier</div>' + liens
    return bloc


# ----- Conversations ---------------------------------------------------------
def choix_conversations(convs, filtre=""):
    f = (filtre or "").lower().strip()
    items = []
    for cid, c in convs.items():
        texte = c["titre"] + " " + " ".join(m["content"] for m in c["messages"])
        if f and f not in texte.lower():
            continue
        items.append((c["titre"], cid))
    return items


def nouvelle_conversation(convs):
    convs = dict(convs)
    cid = uuid.uuid4().hex[:8]
    convs[cid] = {"titre": TITRE_PAR_DEFAUT, "messages": []}
    return convs, cid, gr.update(choices=choix_conversations(convs), value=cid), [], "", "", ""


def charger_conversation(cid, convs):
    if cid not in convs:
        return [], cid, "", ""
    return convs[cid]["messages"], cid, "", ""


def envoyer(message, cid, convs):
    """Envoi de la question (texte ou transcription). La question s'affiche tout de suite,
    puis la réponse remplace le message d'attente. La zone de texte garde le texte pendant le chargement."""
    message = (message or "").strip()
    if not message:
        yield gr.update(), cid, convs, gr.update(), "", "", gr.update()
        return
    attente = list(convs[cid]["messages"]) if cid in convs else []
    attente += [{"role": "user", "content": message},
                {"role": "assistant", "content": "⏳ Recherche dans les textes…"}]
    yield attente, cid, convs, gr.update(), gr.update(), gr.update(), gr.update()
    yield _traiter(message, message, cid, convs)


def question_vocale(audio, texte_actuel):
    """Question dite au micro : la transcription remplit la zone de texte. L'utilisateur clique ensuite sur Répondre."""
    if audio is None:
        return gr.update(), "", gr.update()
    try:
        texte = voix.transcrire(audio)
    except Exception as e:  # clé absente, réseau, délai : message lisible
        traceback.print_exc()
        erreur = f'<div class="bandeau-jaune">Question vocale impossible : {html.escape(str(e))}</div>'
        return gr.update(), erreur, gr.update(value=None)
    if not texte:
        erreur = '<div class="bandeau-jaune">Aucune parole reconnue. Parlez plus près du micro, puis réessayez.</div>'
        return gr.update(), erreur, gr.update(value=None)
    actuel = (texte_actuel or "").strip()
    return (f"{actuel} {texte}".strip() if actuel else texte), "", gr.update(value=None)


def _traiter(texte, affichage, cid, convs):
    """texte : ce que l'assistant reçoit. affichage : ce qui apparaît dans la conversation."""
    convs = dict(convs)
    if cid not in convs:
        cid = uuid.uuid4().hex[:8]
        convs[cid] = {"titre": TITRE_PAR_DEFAUT, "messages": [], "textes": []}
    c = convs[cid]
    # Historique (paires question/réponse) pour la mémoire de l'assistant, avec les textes réels
    textes = c.setdefault("textes", [m["content"] for m in c["messages"]])
    historique = [(textes[i], textes[i + 1]) for i in range(0, len(textes) - 1, 2)]
    try:
        res = repondre(texte, historique)
    except (Exception, SystemExit) as e:  # SystemExit : index absent (message de rag.py)
        traceback.print_exc()
        res = {"statut": "erreur", "reponse": f"**Erreur :** {html.escape(str(e))}", "extraits": [], "web": [],
               "correction": None}
    reponse = res["reponse"]
    if res.get("correction"):
        reponse = (f"_Vouliez-vous dire : « {res['correction']} » ? "
                   "La recherche a été faite avec cette version._\n\n") + reponse
    affiche = f"**Votre question :** {texte}\n\n{reponse}"
    c["messages"] += [{"role": "user", "content": affichage}, {"role": "assistant", "content": affiche}]
    textes += [texte, reponse]
    if c["titre"] == TITRE_PAR_DEFAUT:
        c["titre"] = affichage[:55] + ("…" if len(affichage) > 55 else "")
    return (c["messages"], cid, convs, gr.update(choices=choix_conversations(convs), value=cid),
            statut_html(res["statut"]), sources_html(res), "")


def filtrer_conversation(mot, cid, convs):
    mot = (mot or "").strip()
    if not mot or cid not in convs:
        return ""
    f = mot.lower()
    trouves = [m for m in convs[cid]["messages"] if f in m["content"].lower()]
    if not trouves:
        return f"Aucun message ne contient « {html.escape(mot)} »."
    lignes = [f"**{'Vous' if m['role'] == 'user' else 'Assistant'}** : {m['content']}" for m in trouves]
    return f"{len(trouves)} message(s) trouvé(s) :\n\n" + "\n\n---\n\n".join(lignes)


# ----- Interface -------------------------------------------------------------
with gr.Blocks(title="Sunu Droit — Assistant juridique du Sénégal") as demo:
    with gr.Column(elem_classes="hero"):
        with gr.Row(equal_height=True):
            with gr.Column(scale=3, min_width=260):
                gr.HTML(
                    '<div class="tricolore"><span class="t-vert"></span><span class="t-jaune"></span>'
                    '<span class="t-rouge"></span></div>'
                    '<div class="hero-titre"><h1>Sunu Droit</h1>'
                    '<p class="hero-sous">Assistant juridique du Sénégal : des réponses sourcées à partir des '
                    'textes officiels</p>'
                    '<div class="hero-atelier">Atelier pratique · Bootcamp IndabaX Sénégal 2026 · Thématique 1</div></div>'
                )
            with gr.Column(scale=2, min_width=200):
                logo("meta.png", "Meta", hauteur=240, nu=True, classe="logo-cercle logo-cercle-noir")
        with gr.Row(elem_classes="logos-grid logos-bas"):
            logo("indabax.png", "IndabaX", hauteur=56, nu=True, classe="logo-tuile-noire")
            logo("new_deal.png", "New Deal", hauteur=56, nu=True, classe="logo-tuile-noire")
            logo("vision_2050.png", "Sénégal 2050", hauteur=56, nu=True, classe="logo-tuile-noire")
            logo("ministere.png", "MCTN", hauteur=56, nu=False)

    convs = gr.State({})
    cid = gr.State(None)

    avertissement_index = ("" if statistiques() else
                           '<div class="bandeau-jaune">Index non construit : lancez <code>python rag.py index</code>.</div>')
    gr.HTML(avertissement_index)

    with gr.Group(elem_classes="card"):
        gr.HTML('<div class="etape-titre"><span class="num">1</span> Poser une question</div>')
        with gr.Row(elem_classes="composer", equal_height=True):
            question = gr.Textbox(
                show_label=False, lines=1, max_lines=4, scale=8, container=False,
                placeholder="Tapez votre question sur les textes juridiques sénégalais…",
            )
            micro = gr.Audio(
                sources=["microphone"], type="numpy", show_label=False, editable=False, scale=0, min_width=56,
                waveform_options=gr.WaveformOptions(show_recording_waveform=False),
                elem_classes="voix-micro",
            )
            envoi = gr.Button("Répondre", variant="primary", scale=1, min_width=110, elem_classes="btn-jaune")
        with gr.Row(elem_classes="sugg"):
            suggestions = [gr.Button(q, size="sm", elem_classes="btn-exemple") for q in SUGGESTIONS]

    carte_chat = gr.Group(elem_classes="card", visible=False)
    with carte_chat:
        chat = gr.Chatbot(
            show_label=False,
            buttons=["copy", "copy_all"],
            placeholder="**Bienvenue.** Posez une question sur les textes officiels, ou appuyez sur le micro. "
                        "Chaque réponse cite ses articles, et vous pouvez télécharger le texte exact.",
        )
        statut = gr.HTML("")
        sources = gr.HTML("")

    with gr.Accordion("Historique des conversations", open=False):
        with gr.Row():
            nouveau = gr.Button("＋ Nouvelle conversation", elem_classes="btn-exemple", scale=1)
        recherche = gr.Textbox(show_label=False, placeholder="Rechercher une conversation…")
        liste = gr.Radio(choices=[], value=None, show_label=False, interactive=True)

    filtre_acc = gr.Accordion("Filtrer dans cette conversation", open=False, visible=False)
    with filtre_acc:
        filtre = gr.Textbox(show_label=False, placeholder="Mot ou expression à retrouver…")
        filtre_resultat = gr.Markdown(elem_classes="filtre-resultat")

    gr.HTML(f'<div class="pied"><strong>Information générale.</strong> {html.escape(AVERTISSEMENT)}<br>'
            'IndabaX Sénégal 2026 · Ministère de la Communication, des Télécommunications et du Numérique · Modèles Meta</div>')

    nouveau.click(nouvelle_conversation, inputs=convs,
                  outputs=[convs, cid, liste, chat, statut, sources, filtre_resultat])
    liste.input(charger_conversation, inputs=[liste, convs], outputs=[chat, cid, statut, sources])
    recherche.change(lambda f, c: gr.update(choices=choix_conversations(c, f)), inputs=[recherche, convs], outputs=liste)

    envoi.click(envoyer, inputs=[question, cid, convs], outputs=[chat, cid, convs, liste, statut, sources, question])
    # Si l'enregistrement vocal est en cours, Répondre l'arrête : la transcription part alors toute seule
    envoi.click(None, None, None,
                js="() => { const b = document.querySelector('.voix-micro .stop-button'); if (b) b.click(); }")
    question.submit(envoyer, inputs=[question, cid, convs], outputs=[chat, cid, convs, liste, statut, sources, question])
    micro.stop_recording(question_vocale, inputs=[micro, question], outputs=[question, statut, micro]).then(
        envoyer, inputs=[question, cid, convs],
        outputs=[chat, cid, convs, liste, statut, sources, question])

    for bouton, texte in zip(suggestions, SUGGESTIONS):
        bouton.click(lambda t=texte: t, outputs=question).then(
            envoyer, inputs=[question, cid, convs],
            outputs=[chat, cid, convs, liste, statut, sources, question])

    # Zone de réponse et filtre masqués tant qu'il n'y a aucun message
    chat.change(lambda m: (gr.update(visible=bool(m)), gr.update(visible=bool(m))), inputs=chat,
                outputs=[carte_chat, filtre_acc])
    filtre.change(filtrer_conversation, inputs=[filtre, cid, convs], outputs=filtre_resultat)

if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        allowed_paths=[str(config.LOGO_DIR), str(DOSSIER_EXPORT)],
        css=CSS,
        theme=gr.themes.Soft(primary_hue="green"),
    )
