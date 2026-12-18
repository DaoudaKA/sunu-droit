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
from rag import AVERTISSEMENT, DOSSIER_EXPORT, FICHIER_META, exporter_article, repondre

TITRE_PAR_DEFAUT = "Nouvelle conversation"
SUGGESTIONS = [
    "Quelles sont les conditions du mariage ?",
    "Qu'est-ce qu'une obligation ?",
    "Quels droits fondamentaux la Constitution garantit-elle ?",
    "Quelle est la durée du mandat du Président de la République ?",
    "Quelles sont les règles sur les successions ?",
    "Quel est le prix du riz au marché de Kaolack ?",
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
  --fond: #050f0a; --carte: #0c1d14; --carte2: #10261a; --bord: #1d3a2a; --texte: #eaf5ee; --sub: #9fb8a9;
  --vert: #2fbf71; --vert-s: #00853F; --jaune: #FDEF42; --rouge: #E31B23;
  --body-background-fill: var(--fond); --block-background-fill: var(--carte); --body-text-color: var(--texte);
  --body-text-color-subdued: var(--sub); --block-label-text-color: var(--sub); --block-border-color: var(--bord);
  --border-color-primary: var(--bord); --input-background-fill: #0a1a11; --input-border-color: var(--bord);
  --background-fill-primary: var(--carte); --background-fill-secondary: var(--carte2); --color-accent: var(--vert);
  --button-secondary-background-fill: var(--carte2); --button-secondary-text-color: var(--texte);
  --button-secondary-border-color: var(--bord); --block-title-text-color: var(--texte);
  --color-accent-soft: #163a27; --neutral-100: #163a27;
}
body { background: var(--fond) !important; }
body::before { content: ""; position: fixed; inset: 0; z-index: 0; pointer-events: none;
               background: url("__FOND_META__") no-repeat center 50% / min(880px, 96vw); opacity: .05; }
body::after { content: ""; position: fixed; inset: 0; z-index: 0; pointer-events: none;
              background: radial-gradient(circle at 15% 0%, rgba(0,133,63,.18), transparent 40%),
                          radial-gradient(circle at 90% 100%, rgba(253,239,66,.06), transparent 40%); }
.gradio-container { max-width: 960px !important; margin: 0 auto !important; background: transparent !important;
                    font-family: "Segoe UI", Arial, sans-serif !important; position: relative; z-index: 1; color: var(--texte); }
footer, .built-with { display: none !important; }

/* En-tête : carte sombre, barre tricolore à gauche, logos à droite */
.hero { background: radial-gradient(circle at 90% 0%, rgba(253,239,66,.10), transparent 40%),
                    linear-gradient(135deg, #0f2a1b 0%, #0a1a12 100%) !important;
        border: 1px solid var(--bord) !important; border-radius: 16px !important; padding: 20px 22px 20px 26px !important;
        gap: 16px !important; position: relative; overflow: hidden; margin-top: 12px !important; align-items: center !important; }
.hero::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 5px;
                background: linear-gradient(180deg, #1fa55a 33%, #FDEF42 33% 66%, #E31B23 66%); }
.hero > .block { min-width: 0; }
.hero-titre .eyebrow { color: var(--jaune); font-size: .68rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
.hero-titre h1 { color: var(--texte); font-size: 1.9rem; font-weight: 800; margin: 8px 0 8px; letter-spacing: -.4px; line-height: 1.1; }
.hero-titre h1 span { color: #2fbf71; }
.hero-titre p { color: var(--sub); font-size: .9rem; line-height: 1.55; margin: 0 0 12px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chip { font-size: .72rem; color: var(--sub); border: 1px solid var(--bord); background: var(--carte2); border-radius: 999px; padding: 3px 9px; }
.chip.vert { color: #2fbf71; border-color: #245a3b; }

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
.etape-titre .num { width: 26px; height: 26px; border-radius: 50%; background: var(--vert); color: #04150c;
                    display: inline-flex; align-items: center; justify-content: center; font-size: .85rem; font-weight: 800; }
.sugg-titre { color: var(--sub); font-size: .8rem; font-weight: 600; margin: 6px 0 6px; }
.sugg { gap: 8px !important; background: transparent !important; flex-wrap: wrap !important; margin-bottom: 8px; }
.sugg button { font-size: .78rem !important; }

/* Boutons */
.btn-jaune, .btn-jaune button { background: var(--jaune) !important; border: none !important; color: #14202b !important;
                                font-weight: 800 !important; border-radius: 10px !important; }
.btn-jaune:hover, .btn-jaune button:hover { filter: brightness(1.06); }
.btn-principal, .btn-principal button { background: var(--vert-s) !important; border: none !important; color: #fff !important;
                                        font-weight: 700 !important; border-radius: 10px !important; }
.btn-principal:hover, .btn-principal button:hover { background: #00693a !important; }
.btn-exemple, .btn-exemple button { background: var(--carte2) !important; color: var(--texte) !important;
                                    border: 1px solid var(--bord) !important; border-radius: 999px !important; }
.btn-exemple:hover, .btn-exemple button:hover { border-color: var(--vert) !important; color: var(--vert) !important; }

/* Messages et badges */
.bandeau-jaune { background: rgba(253,239,66,.1); border: 1px solid rgba(253,239,66,.35); border-radius: 10px;
                 padding: 10px 14px; color: var(--jaune); font-weight: 600; margin-bottom: 12px; }
.badge { display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: .78rem; font-weight: 700; }
.badge-ok { background: rgba(47,191,113,.14); color: #6ee7a3; border: 1px solid rgba(47,191,113,.4); }
.badge-warn { background: rgba(253,239,66,.1); color: var(--jaune); border: 1px solid rgba(253,239,66,.4); }
.badge-neutre { background: var(--carte2); color: var(--sub); border: 1px solid var(--bord); }

/* Sources */
.src-head { font-weight: 700; color: var(--sub); margin: 14px 0 8px; font-size: .74rem; text-transform: uppercase; letter-spacing: .08em; }
.src-card { display: flex; gap: 12px; align-items: center; background: var(--carte2); border: 1px solid var(--bord);
            border-radius: 10px; padding: 10px 14px; margin-bottom: 8px; }
.src-num { flex: 0 0 28px; height: 28px; border-radius: 50%; background: var(--vert); color: #04150c; font-weight: 800;
           display: flex; align-items: center; justify-content: center; font-size: .85rem; }
.src-corps { flex: 1; min-width: 0; }
.src-titre { font-weight: 700; color: var(--texte); word-break: break-word; }
.src-meta { color: var(--sub); font-size: .82rem; margin-top: 2px; }
.src-pdf { flex: 0 0 auto; color: var(--vert) !important; border: 1px solid #245a3b; border-radius: 8px;
           padding: 6px 10px; font-size: .82rem; font-weight: 700; text-decoration: none !important; white-space: nowrap; }
.src-pdf:hover { background: rgba(47,191,113,.12); }
.web-lien { display: block; padding: 6px 0; color: var(--vert); font-weight: 600; }

.pied { text-align: center; color: var(--sub); font-size: .82rem; padding: 14px 10px 24px; line-height: 1.7; }
.pied strong { color: var(--texte); }
.filtre-resultat { max-height: 260px; overflow-y: auto; }
.tab-nav button { font-weight: 700 !important; }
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
    message = (message or "").strip()
    if not message:
        return gr.update(), cid, convs, gr.update(), "", "", ""
    convs = dict(convs)
    if cid not in convs:
        cid = uuid.uuid4().hex[:8]
        convs[cid] = {"titre": TITRE_PAR_DEFAUT, "messages": []}
    c = convs[cid]
    # Historique des échanges précédents (paires question/réponse) pour la mémoire de l'assistant
    msgs = c["messages"]
    historique = [(msgs[i]["content"], msgs[i + 1]["content"]) for i in range(0, len(msgs) - 1, 2)]
    try:
        res = repondre(message, historique)
    except (Exception, SystemExit) as e:  # SystemExit : index absent (message de rag.py)
        traceback.print_exc()
        res = {"statut": "erreur", "reponse": f"**Erreur :** {html.escape(str(e))}", "extraits": [], "web": [],
               "correction": None}
    reponse = res["reponse"]
    if res.get("correction"):
        reponse = (f"_Vouliez-vous dire : « {res['correction']} » ? "
                   "La recherche a été faite avec cette version._\n\n") + reponse
    c["messages"] += [{"role": "user", "content": message}, {"role": "assistant", "content": reponse}]
    if c["titre"] == TITRE_PAR_DEFAUT:
        c["titre"] = message[:55] + ("…" if len(message) > 55 else "")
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
    with gr.Row(elem_classes="hero"):
        with gr.Column(scale=3, min_width=260):
            gr.HTML(
                '<div class="hero-titre"><div class="eyebrow">Cas d\'usage · Sunu Droit · IndabaX Sénégal 2026</div>'
                '<h1>Assistant juridique <span>du Sénégal</span></h1>'
                '<p>Posez vos questions sur les textes officiels sénégalais : réponses sourcées '
                '(titre, article, date), passages téléchargeables et vérification hors corpus.</p>'
                '<div class="chips"><span class="chip vert">Textes officiels</span>'
                '<span class="chip">Recherche par article</span><span class="chip">Meta Llama</span></div></div>'
            )
        with gr.Column(scale=2, min_width=200):
            with gr.Row(elem_classes="logos-grid"):
                logo("indabax.png", "IndabaX", hauteur=40, nu=True, classe="logo-tuile-noire")
                logo("ministere.png", "MCTN", hauteur=40, nu=True)
                logo("new_deal.png", "New Deal", hauteur=40, nu=True, classe="logo-tuile-noire")
                logo("vision_2050.png", "Sénégal 2050", hauteur=40, nu=True, classe="logo-tuile-noire")
                logo("meta.png", "Meta", hauteur=40, nu=True, classe="logo-tuile-noire")

    convs = gr.State({})
    cid = gr.State(None)

    avertissement_index = ("" if statistiques() else
                           '<div class="bandeau-jaune">Index non construit : lancez <code>python rag.py index</code>.</div>')
    gr.HTML(avertissement_index)

    with gr.Accordion("Historique des conversations", open=True):
        with gr.Row():
            nouveau = gr.Button("＋ Nouvelle conversation", elem_classes="btn-exemple", scale=1)
        recherche = gr.Textbox(show_label=False, placeholder="Rechercher une conversation…")
        liste = gr.Radio(choices=[], value=None, show_label=False, interactive=True)

    with gr.Group(elem_classes="card"):
        gr.HTML('<div class="etape-titre"><span class="num">1</span> Poser une question</div>')
        question = gr.Textbox(
            show_label=False, lines=2,
            placeholder="Posez votre question sur les textes juridiques sénégalais…",
        )
        with gr.Row(elem_classes="sugg"):
            suggestions = [gr.Button(q, size="sm", elem_classes="btn-exemple") for q in SUGGESTIONS]
        envoi = gr.Button("Répondre", variant="primary", elem_classes="btn-jaune")

    with gr.Group(elem_classes="card"):
        chat = gr.Chatbot(show_label=False)
        statut = gr.HTML("")
        sources = gr.HTML("")

    with gr.Accordion("Filtrer dans cette conversation", open=False):
        filtre = gr.Textbox(show_label=False, placeholder="Mot ou expression à retrouver…")
        filtre_resultat = gr.Markdown(elem_classes="filtre-resultat")

    gr.HTML(f'<div class="pied"><strong>Information générale.</strong> {html.escape(AVERTISSEMENT)}<br>'
            'IndabaX Sénégal 2026 · Ministère de la Communication, des Télécommunications et du Numérique · Modèles Meta</div>')

    nouveau.click(nouvelle_conversation, inputs=convs,
                  outputs=[convs, cid, liste, chat, statut, sources, filtre_resultat])
    liste.input(charger_conversation, inputs=[liste, convs], outputs=[chat, cid, statut, sources])
    recherche.change(lambda f, c: gr.update(choices=choix_conversations(c, f)), inputs=[recherche, convs], outputs=liste)

    envoi.click(envoyer, inputs=[question, cid, convs], outputs=[chat, cid, convs, liste, statut, sources, question])
    question.submit(envoyer, inputs=[question, cid, convs], outputs=[chat, cid, convs, liste, statut, sources, question])

    for bouton, texte in zip(suggestions, SUGGESTIONS):
        bouton.click(lambda t=texte: t, outputs=question).then(
            envoyer, inputs=[question, cid, convs],
            outputs=[chat, cid, convs, liste, statut, sources, question])

    filtre.change(filtrer_conversation, inputs=[filtre, cid, convs], outputs=filtre_resultat)

if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        allowed_paths=[str(config.LOGO_DIR), str(DOSSIER_EXPORT)],
        css=CSS,
        theme=gr.themes.Soft(primary_hue="green"),
    )
