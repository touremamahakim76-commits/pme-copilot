"""Habillage « chantier » de l'appli : styles et petits composants HTML.

Uniquement de l'affichage (aucun calcul ici). Identité visuelle :
- béton (fond clair, encre presque noire), jaune signalisation en accent,
- typographie condensée façon panneau de chantier (Barlow Condensed),
- sections numérotées comme sur un plan, bandeau rubalise jaune/noir,
- chiffres qui défilent comme un compteur (CSS pur, sans JavaScript).
Sans Internet, les polices retombent sur Arial Narrow / Arial : rien ne casse.
"""

from __future__ import annotations

from html import escape

ENCRE = "#1d1d1b"
BETON = "#efede8"
BETON_FONCE = "#3b3a36"
JAUNE = "#f5b700"          # décor uniquement (bandeau, numéros) : jamais pour du texte sur blanc
OCRE = "#b37a00"           # accent des données (validé : contraste >= 3:1, CVD ok avec BLEU_PLAN)
BLEU_PLAN = "#2364aa"
BORDURE = "#d8d3c8"
ROUGE = "#c62828"
VERT = "#2e7d32"

POLICE_TITRE = "'Barlow Condensed', 'Arial Narrow', 'Roboto Condensed', Arial, sans-serif"
POLICE_TEXTE = "'IBM Plex Sans', 'Segoe UI', Arial, sans-serif"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');

/* Police du texte (pas sur les icônes : elles utilisent leur propre police) */
html, body, .stMarkdown, .stMarkdown p, li, label, input, textarea, [data-testid="stCaptionContainer"] { font-family: __TEXTE__; }
[data-testid="stIconMaterial"] { font-family: "Material Symbols Rounded" !important; }
.stApp { background: __BETON__; }
/* L'iframe invisible qui règle la langue ne doit pas laisser de trou */
.element-container:has(> iframe[height="0"]), [data-testid="stElementContainer"]:has(iframe[height="0"]) { display: none; }
h1, h2, h3, h4 { font-family: __TITRE__ !important; color: __ENCRE__ !important; letter-spacing: .01em; }
.block-container { padding-top: 3.4rem; max-width: 1280px; }

/* ---------- En-tête : bandeau rubalise + marque ---------- */
.rubalise { height: 10px; background: repeating-linear-gradient(-45deg, __JAUNE__ 0 14px, __ENCRE__ 14px 28px);
            animation: defile 18s linear infinite; background-size: 200% 100%; }
@keyframes defile { to { background-position: -400px 0; } }
.entete { background: __ENCRE__; color: #fff; margin-bottom: 14px; }
.entete-corps { display: flex; justify-content: space-between; align-items: flex-end; gap: 12px;
                padding: 14px 20px 12px; flex-wrap: wrap; }
.marque { font-family: __TITRE__; font-weight: 700; font-size: 2.3rem; line-height: .9; letter-spacing: .02em; }
.marque span { color: __JAUNE__; margin-left: .25em; }
.entete-meta { font-family: __TITRE__; font-size: .95rem; letter-spacing: .12em; text-transform: uppercase;
               color: #cfcac0; text-align: right; line-height: 1.35; }
.entete-meta b { color: __JAUNE__; font-weight: 600; }

/* ---------- Sections numérotées (façon plan d'architecte) ---------- */
.section { display: flex; align-items: center; gap: 10px; margin: 22px 0 6px; }
.section .num { font-family: __TITRE__; font-weight: 700; background: __JAUNE__; color: __ENCRE__;
                padding: 1px 8px; font-size: 1.05rem; }
.section .titre { font-family: __TITRE__; font-weight: 700; font-size: 1.45rem; text-transform: uppercase;
                  letter-spacing: .06em; color: __ENCRE__; white-space: nowrap; }
.section .trait { flex: 1; height: 2px; background: __ENCRE__; opacity: .85; }
.sous-titre { color: #5b5850; margin: 0 0 10px; font-size: .95rem; }
.phrase, .stMarkdown .phrase { font-family: __TITRE__; font-size: 1.9rem; font-weight: 600; line-height: 1.15; color: __ENCRE__;
          margin: 6px 0 12px; }
.phrase em { font-style: normal; background: linear-gradient(transparent 62%, __JAUNE__ 62%); }

/* ---------- Compteur : les chiffres défilent ---------- */
.odo { display: inline-flex; align-items: flex-end; line-height: 1; font-variant-numeric: tabular-nums; }
.odo-c { display: inline-block; height: 1em; overflow: hidden; }
.odo-r { display: flex; flex-direction: column; transform: translateY(calc(var(--d) * -1em));
         animation: roule 1.5s cubic-bezier(.15,.85,.2,1) both; animation-delay: calc(var(--i) * 70ms); }
.odo-r i { font-style: normal; display: block; height: 1em; line-height: 1em; }
.odo-s { white-space: pre; }
@keyframes roule { from { transform: translateY(0); } }

/* ---------- Tuiles de chiffres ---------- */
.tuiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px; margin: 6px 0 14px; }
.tuile { background: #fff; border: 1px solid __BORDURE__; border-top: 5px solid __ENCRE__; padding: 10px 14px 12px;
         animation: monte .6s ease-out both; }
.tuile:nth-child(2) { animation-delay: .06s; } .tuile:nth-child(3) { animation-delay: .12s; }
.tuile:nth-child(4) { animation-delay: .18s; } .tuile:nth-child(5) { animation-delay: .24s; }
.tuile.alerte { border-top-color: __ROUGE__; } .tuile.accent { border-top-color: __JAUNE__; }
.tuile.ok { border-top-color: __VERT__; }
.t-lab { font-family: __TITRE__; font-size: .9rem; letter-spacing: .1em; text-transform: uppercase; color: #5b5850; }
.t-val { font-family: __TITRE__; font-weight: 700; font-size: 2.35rem; color: __ENCRE__; margin: 4px 0 2px; }
.tuile.alerte .t-val { color: __ROUGE__; }
.t-note { font-size: .85rem; color: #5b5850; }

/* ---------- Jauge rayée (part en retard) ---------- */
.jauge { height: 22px; background: #fff; border: 1.5px solid __ENCRE__; position: relative; margin: 6px 0 4px; }
.jauge > div { height: 100%; animation: remplit 1.4s cubic-bezier(.2,.8,.2,1) both;
               background: repeating-linear-gradient(-45deg, __ROUGE__ 0 8px, #a51f1f 8px 16px); }
@keyframes remplit { from { width: 0 !important; } }
.jauge-legende { display: flex; justify-content: space-between; font-size: .85rem; color: #5b5850; }

/* ---------- Cartes « à relancer » et étapes de l'histoire ---------- */
.fiche { background: #fff; border: 1px solid __BORDURE__; border-left: 6px solid __ROUGE__; padding: 10px 14px;
         margin-bottom: 8px; display: flex; justify-content: space-between; gap: 10px; align-items: baseline;
         animation: monte .5s ease-out both; }
.fiche b { font-family: __TITRE__; font-size: 1.25rem; }
.fiche .m { font-family: __TITRE__; font-size: 1.5rem; font-weight: 700; color: __ROUGE__; white-space: nowrap; }
.fiche small { color: #5b5850; display: block; }
.etapes { display: flex; gap: 6px; margin: 4px 0 14px; }
.etapes span { flex: 1; height: 6px; background: __BORDURE__; }
.etapes span.fait { background: __ENCRE__; } .etapes span.ici { background: __JAUNE__; }
.guide-num { font-family: __TITRE__; font-weight: 600; letter-spacing: .12em; text-transform: uppercase;
  font-size: .85rem; color: __BETON_FONCE__; }
.guide-titre { font-family: __TITRE__; font-weight: 700; font-size: 1.9rem; line-height: 1.1; color: __ENCRE__;
  margin: 2px 0 6px; }
.heure { font-family: __TITRE__; font-weight: 700; font-size: 1.1rem; letter-spacing: .14em; color: __OCRE__; }
.grand { font-family: __TITRE__; font-weight: 700; font-size: 4.2rem; color: __ENCRE__; line-height: 1; margin: 8px 0; }

@keyframes monte { from { opacity: 0; transform: translateY(10px); } }

/* ---------- Onglets, boutons, graphiques ---------- */
[role="tab"] p, [role="tab"] div { font-family: __TITRE__ !important; font-size: 1rem !important; font-weight: 600;
        letter-spacing: .045em; text-transform: uppercase; }
[role="tab"][aria-selected="true"] { box-shadow: inset 0 -4px 0 __JAUNE__; }
[data-baseweb="tab-highlight"] { background: __JAUNE__ !important; height: 4px !important; }
.stButton button, .stDownloadButton button { border-radius: 2px; border: 1.5px solid __ENCRE__;
        font-family: __TITRE__; letter-spacing: .06em; text-transform: uppercase; font-size: 1rem; }
.stButton button[kind="primary"], .stDownloadButton button[kind="primary"] {
        background: __ENCRE__; color: __JAUNE__; border-color: __ENCRE__; }
.stButton button[kind="primary"]:hover { background: #000; color: __JAUNE__; }
.stPlotlyChart { animation: monte .7s ease-out both; background: #fff; border: 1px solid __BORDURE__; padding: 4px; }
[class*="st-key-dessin"] .stPlotlyChart { animation: dessine 1.8s cubic-bezier(.3,.7,.2,1) both; }
@keyframes dessine { from { clip-path: inset(0 100% 0 0); } to { clip-path: inset(0 0 0 0); } }
[data-testid="stExpander"] details { border-radius: 2px; background: #fff; }
[data-testid="stSidebar"] { background: #e3dfd6; }

@media (prefers-reduced-motion: reduce) {
  .odo-r, .tuile, .fiche, .stPlotlyChart, .jauge > div, .rubalise { animation: none !important; }
}

/* ---------- Téléphone (écran étroit, ex. 390 px) ---------- */
@media (max-width: 640px) {
  .block-container { padding: 3.2rem 0.75rem 2rem; }
  .marque { font-size: 1.8rem; } .entete-meta { font-size: .75rem; text-align: left; }
  .entete-corps { padding: 10px 12px; }
  .tuiles { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .tuile { padding: 8px 10px; } .t-val { font-size: 1.6rem; } .t-lab { font-size: .75rem; }
  .section .titre { font-size: 1.15rem; white-space: normal; }
  .phrase { font-size: 1.45rem; } .grand { font-size: 2.9rem; }
  .fiche { flex-direction: column; } .fiche .m { font-size: 1.3rem; }
  [role="tab"] p, [role="tab"] div { font-size: .92rem !important; }
  .stButton button, .stDownloadButton button { width: 100%; min-height: 44px; }
}
</style>
"""

for cle, valeur in {"__TEXTE__": POLICE_TEXTE, "__TITRE__": POLICE_TITRE, "__BETON__": BETON, "__ENCRE__": ENCRE,
                    "__JAUNE__": JAUNE, "__OCRE__": OCRE, "__BORDURE__": BORDURE, "__ROUGE__": ROUGE,
                    "__VERT__": VERT, "__BETON_FONCE__": BETON_FONCE}.items():
    CSS = CSS.replace(cle, valeur)


# Streamlit déclare ses pages en anglais (lang="en"). Le navigateur voit du français et propose
# de « traduire » la page : le traducteur modifie la page en cachette, et Streamlit plante au
# rafraîchissement suivant (erreur « removeChild »). On déclare donc la page en français
# et on interdit la traduction automatique.
SCRIPT_LANGUE = """<script>
const d = window.parent.document;
d.documentElement.lang = "fr";
d.documentElement.setAttribute("translate", "no");
d.documentElement.classList.add("notranslate");
d.body && d.body.setAttribute("translate", "no");
if (!d.querySelector('meta[name="google"]')) {
  const m = d.createElement("meta"); m.name = "google"; m.content = "notranslate"; d.head.appendChild(m);
}
</script>"""


# ---------- Composants ----------

def compteur(texte: str) -> str:
    """« 1 277 851 € » -> chaque chiffre est un petit ruban 0-9 qui défile jusqu'à sa valeur.
    Le vrai texte reste lisible par les lecteurs d'écran (aria-label)."""
    morceaux, i = [], 0
    for car in str(texte):
        if car.isdigit():
            ruban = "".join(f"<i>{n}</i>" for n in range(10))
            morceaux.append(f'<span class="odo-c"><span class="odo-r" style="--d:{car};--i:{i}">{ruban}</span></span>')
            i += 1
        else:
            morceaux.append(f'<span class="odo-s">{escape(car)}</span>')
    return f'<span class="odo" role="img" aria-label="{escape(str(texte))}">{"".join(morceaux)}</span>'


def entete(meta_haut: str, meta_bas: str) -> str:
    return (f'<div class="entete"><div class="rubalise"></div><div class="entete-corps">'
            f'<div class="marque">PME<span>COPILOT</span></div>'
            f'<div class="entete-meta">{escape(meta_haut)}<br><b>{escape(meta_bas)}</b></div></div></div>')


def section(numero: str, titre: str, sous_titre: str | None = None) -> str:
    html = (f'<div class="section"><span class="num">{escape(numero)}</span>'
            f'<span class="titre">{escape(titre)}</span><span class="trait"></span></div>')
    return html + (f'<p class="sous-titre">{escape(sous_titre)}</p>' if sous_titre else "")


def tuiles(elements: list[dict]) -> str:
    """elements : [{"label", "valeur", "note", "ton" ("", "alerte", "accent", "ok")}]."""
    cartes = "".join(
        f'<div class="tuile {e.get("ton", "")}"><div class="t-lab">{escape(e["label"])}</div>'
        f'<div class="t-val">{compteur(e["valeur"])}</div>'
        f'<div class="t-note">{escape(e.get("note", ""))}</div></div>'
        for e in elements)
    return f'<div class="tuiles">{cartes}</div>'


def jauge(part: float, gauche: str, droite: str) -> str:
    largeur = max(0.0, min(1.0, part)) * 100
    return (f'<div class="jauge"><div style="width:{largeur:.1f}%"></div></div>'
            f'<div class="jauge-legende"><span>{escape(gauche)}</span><span>{escape(droite)}</span></div>')


def fiche(titre: str, detail: str, montant: str, delai_ms: int = 0) -> str:
    return (f'<div class="fiche" style="animation-delay:{delai_ms}ms"><div><b>{escape(titre)}</b>'
            f'<small>{escape(detail)}</small></div><div class="m">{escape(montant)}</div></div>')


def etapes(total: int, actuelle: int) -> str:
    barres = "".join(f'<span class="{"fait" if i < actuelle else "ici" if i == actuelle else ""}"></span>'
                     for i in range(total))
    return f'<div class="etapes">{barres}</div>'
