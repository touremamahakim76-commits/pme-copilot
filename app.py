"""Interface Streamlit de PME Copilot (habillage « chantier »).

Ce fichier ne fait QUE de l'affichage : tous les calculs viennent de src/,
et l'habillage (styles, compteurs animés) vient de interface/composants.py.
Lancement : streamlit run app.py
"""

from io import BytesIO

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from interface import composants as ui
from interface.confidentialite import empreinte, memo_session, oublier
from interface.guide import afficher_guide_si_besoin, ouvrir_guide
from src.assistant import preparer_contexte, repondre, repondre_avec_ia
from src.automatisation import emails_relance
from src.cleaning import clean_invoices, load_invoices, normaliser_numero
from src.export import DATE_REFERENCE_DEMO, FICHIER_DEMO, to_powerbi_csv
from src.features import construire_dataset, date_arrete
from src.forecast import backtest, factures_ouvertes, prevoir, resume_backtest
from src.gain import TACHES, Hypotheses, calculer_gain
from src.geo import clients_sur_carte
from src.kpis import STATUTS_ORDRE, add_columns, compute_kpis, filtrer
from src.llm import MODELE, ollama_disponible
from src.model import risques_a_venir
from src.rag import charger_base
from src.simulation import simuler

MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin",
               "juil.", "août", "sept.", "oct.", "nov.", "déc."]
# Couleurs validées (outil de contrôle des palettes : contraste, daltonisme)
COULEURS_STATUT = {"payée": ui.VERT, "en attente": "#c98a00", "en retard": ui.ROUGE}
COULEURS_TRANCHE = {"Non échue": "#9aa7b8", "1-30 j": "#e48a85", "31-60 j": "#d35650",
                    "61-90 j": "#ad2e2e", "> 90 j": "#701818"}
ROUGES = ["#f6d5d2", "#e48a85", "#d35650", "#ad2e2e", "#701818"]       # rampe séquentielle (un seul ton)
DATES = ["date_facture", "date_echeance", "date_paiement"]

st.set_page_config(page_title="PME Copilot", page_icon=":material/construction:", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)
components.html(ui.SCRIPT_LANGUE, height=0)      # page en français, sans traduction automatique


# ---------- Format français ----------

def nombre(x, decimales=0) -> str:
    """8357364.03 -> '8 357 364' (espace fine insécable)."""
    return f"{x:,.{decimales}f}".replace(",", " ").replace(".", ",")


def euros(x) -> str:
    return f"{nombre(x)} €"


def euros_court(x) -> str:
    """8 357 364 -> '8,36 M€', 826 205 -> '826 k€'."""
    if abs(x) >= 1_000_000:
        return f"{nombre(x / 1_000_000, 2)} M€"
    if abs(x) >= 10_000:
        return f"{nombre(x / 1_000)} k€"
    return euros(x)


def pourcent(x) -> str:
    return "—" if x is None else f"{nombre(x * 100)} %"


def colonne_euros(titre: str):
    return st.column_config.NumberColumn(f"{titre} (€)", format="localized")


def html(contenu: str) -> None:
    st.markdown(contenu, unsafe_allow_html=True)


# ---------- Graphiques : hauteur fixe, sans barre d'outils (lisibles sur téléphone) ----------

CONFIG_GRAPHIQUE = {"displayModeBar": False, "scrollZoom": False, "responsive": True}


def style_graphique(fig, hauteur=340, legende=False):
    fig.update_layout(height=hauteur, margin=dict(l=8, r=12, t=10 if not legende else 36, b=8),
                      plot_bgcolor="#ffffff", paper_bgcolor="#ffffff", separators=", ",
                      font=dict(family="IBM Plex Sans, Segoe UI, Arial", color=ui.ENCRE, size=13),
                      hoverlabel=dict(bgcolor="#ffffff", font_family="IBM Plex Sans, Arial"),
                      showlegend=legende,
                      legend=dict(orientation="h", y=1.12, x=0, title=None, font=dict(size=13)))
    fig.update_xaxes(showgrid=False, linecolor=ui.ENCRE, linewidth=1.5, title=None, ticks="outside",
                     tickcolor=ui.ENCRE)
    fig.update_yaxes(gridcolor="#ebe8e1", zeroline=False, title=None)
    return fig


def afficher_graphique(fig, hauteur=340, legende=False) -> None:
    st.plotly_chart(style_graphique(fig, hauteur, legende), width="stretch", config=CONFIG_GRAPHIQUE)


TITRES_DATES = {"date_facture": "Émise le", "date_echeance": "Échéance", "date_paiement": "Payée le"}


def format_dates():
    return {c: st.column_config.DateColumn(TITRES_DATES[c], format="DD/MM/YYYY") for c in DATES}


# ---------- Calculs ----------
# Démo (données publiques) : cache partagé de Streamlit, pour aller vite.
# Fichier importé : JAMAIS dans ce cache (il est commun à toutes les sessions et sans durée de vie).
# Ses calculs vivent uniquement dans la session (interface/confidentialite.py) : rien sur le disque,
# rien dans les journaux, rien de conservé après la session.

def calc_traiter(contenu: bytes, nom_fichier: str, date_ref: str):
    brut = load_invoices(BytesIO(contenu), nom_fichier)
    propre, rapport = clean_invoices(brut, date_ref)
    return brut, add_columns(propre, date_ref), rapport


def calc_predire(df: pd.DataFrame) -> dict:
    ref = date_arrete(df)
    return {
        "ref": ref,
        "risques": risques_a_venir(construire_dataset(df, ref)),
        "tresorerie": prevoir(df, ref, "V2"),
        "selon_echeances": prevoir(df, ref, "V0")["montant_ttc"].sum(),
        "encours": factures_ouvertes(df, ref)["montant_ttc"].sum(),
        "backtest": backtest(df),
    }


def calc_kpis(df: pd.DataFrame) -> dict:
    """Indicateurs sur TOUT le fichier (sans filtre) : pour l'histoire du lundi matin."""
    return compute_kpis(df) | {"nb_relances": len(emails_relance(df))}


def calc_contexte(df: pd.DataFrame, rapport: dict):
    return preparer_contexte(df, rapport), charger_base()


@st.cache_data(show_spinner="Nettoyage en cours…")
def demo_traiter(date_ref: str):
    return calc_traiter(FICHIER_DEMO.read_bytes(), FICHIER_DEMO.name, date_ref)


@st.cache_data(show_spinner="Calcul des prévisions…")
def demo_predire(date_ref: str) -> dict:
    return calc_predire(demo_traiter(date_ref)[1])


@st.cache_data(show_spinner=False)
def demo_kpis(date_ref: str) -> dict:
    return calc_kpis(demo_traiter(date_ref)[1])


@st.cache_data(show_spinner="Simulation…")
def demo_simulation(date_ref: str, clients: tuple, semaines: int, litiges: float):
    return simuler(demo_traiter(date_ref)[1], None, clients, semaines, litiges)


@st.cache_resource(show_spinner="Préparation de l'assistant…")
def demo_contexte(date_ref: str):
    _, df_demo, rapport_demo = demo_traiter(date_ref)
    return calc_contexte(df_demo, rapport_demo)


@st.cache_data(ttl=60, show_spinner=False)
def ia_disponible() -> bool:
    """Le modèle local tourne-t-il ? En ligne : non -> version légère."""
    return ollama_disponible()


# ---------- Chargement du fichier ----------

if st.query_params.get("demo") == "1":           # lien direct : http://localhost:8501/?demo=1
    st.session_state["demo"] = True
afficher_guide_si_besoin()                        # guide d'utilisation : s'ouvre seul à la 1re visite

charge = st.session_state.get("demo") or st.session_state.get("fichier_present")
zone_entete = st.empty()                          # l'en-tête est rempli plus bas, une fois les données lues
if not charge:
    zone_entete.markdown(ui.entete("Suivi des factures · PME du BTP", "Déposez votre fichier pour commencer"),
                         unsafe_allow_html=True)
    html('<div class="phrase">Votre fichier de factures, <em>nettoyé, compris et anticipé</em>.</div>')

if charge:
    col_import, zone_bouton_guide = st.columns([5, 1])
    zone_import = col_import.expander("Importer votre propre fichier")
else:
    zone_import = st.container()
with zone_import:
    col_depot, col_demo = st.columns([3, 1], vertical_alignment="center")
    with col_depot:
        fichier = st.file_uploader("Fichier de factures (CSV ou Excel)", type=["csv", "xlsx", "xls"])
        st.caption("Votre fichier est traité le temps de la session et n'est pas conservé.")
        st.caption("Pour tester, utilisez des données fictives ou anonymisées.")
    with col_demo:
        if st.button("Charger la démo BTP", type="primary", width="stretch"):
            st.session_state["demo"] = True
            st.rerun()
        if not charge:
            zone_bouton_guide = st.container()
zone_bouton_guide.button("Guide", icon=":material/help:", key="ouvrir_guide", width="stretch",
                         help="Comment utiliser l'appli, en 4 étapes", on_click=ouvrir_guide)

est_demo = fichier is None
if fichier is not None:
    st.session_state["demo"], st.session_state["fichier_present"] = False, True
    nom = fichier.name
    empreinte_fichier = empreinte(fichier.getvalue())
else:
    oublier(st.session_state)                     # fichier retiré : on efface tout ce qui le concerne
    nom = FICHIER_DEMO.name
# L'historique de l'assistant contient des chiffres du fichier : on le vide si la source change
source = empreinte_fichier if fichier is not None else "demo"
if st.session_state.get("_source_discussion") != source:
    st.session_state["discussion"] = []
    st.session_state["_source_discussion"] = source
if fichier is None and not st.session_state.get("demo"):
    st.info("Déposez un fichier ou cliquez sur « Charger la démo BTP ». Colonnes attendues : numero_facture, "
            "client, date_facture, date_echeance, date_paiement, montant_ht, tva, statut.")
    st.stop()

# Démo : date de référence FIXE (31/10/2026, date de l'export) -> mêmes chiffres que Power BI, tous les jours.
# Fichier importé : les retards sont calculés à la date du jour.
date_ref = DATE_REFERENCE_DEMO if est_demo else pd.Timestamp.today().normalize().date().isoformat()


def selon_source(cle: str, fonction_demo, fonction, *args):
    """Démo : cache partagé. Fichier importé : mémoire de la session uniquement."""
    if est_demo:
        return fonction_demo(date_ref)
    return memo_session(st.session_state, empreinte_fichier, f"{cle}-{date_ref}", fonction, *args)


try:
    if est_demo:
        brut, df, rapport = demo_traiter(date_ref)
    else:
        brut, df, rapport = memo_session(st.session_state, empreinte_fichier, f"traiter-{date_ref}",
                                         calc_traiter, fichier.getvalue(), nom, date_ref)
except ValueError as erreur:
    st.error(f"Impossible de traiter ce fichier : {erreur}")
    st.stop()
if df.empty:
    st.warning("Aucune facture exploitable dans ce fichier après nettoyage.")
    st.stop()

pred = selon_source("predire", demo_predire, calc_predire, df)
tout = selon_source("kpis", demo_kpis, calc_kpis, df)
# En-tête mis à jour dès que les données sont lues (aussi au tout premier dépôt de fichier)
source = "Démo BTP · données fictives" if est_demo else f"Fichier : {nom} · non conservé"
dates = (f"Situation et retards au {pd.Timestamp(date_ref):%d/%m/%Y}" if est_demo
         else f"Situation au {pred['ref']:%d/%m/%Y} · retards au {pd.Timestamp(date_ref):%d/%m/%Y}")
zone_entete.markdown(ui.entete(source, dates), unsafe_allow_html=True)

# ---------- Filtres (barre latérale) ----------

with st.sidebar:
    st.header("Filtres")
    st.caption("S'appliquent aux onglets Situation, Retards, Clients et Données.")
    premier, dernier = df["date_facture"].min().date(), df["date_facture"].max().date()
    periode = st.date_input("Période de facturation", value=(premier, dernier),
                            min_value=premier, max_value=dernier, format="DD/MM/YYYY")
    clients = st.multiselect("Clients", sorted(df["client"].unique()), placeholder="Tous les clients")
    statuts = st.multiselect("Statuts", STATUTS_ORDRE, placeholder="Tous les statuts")

debut, fin = (periode[0], periode[1]) if len(periode) == 2 else (periode[0], dernier)
vue = filtrer(df, debut, fin, clients, statuts)
filtre_actif = len(vue) != len(df)
with st.sidebar:
    st.markdown(f"**{nombre(len(vue))}** factures sélectionnées sur {nombre(len(df))}")
kpis = compute_kpis(vue)

onglets = st.tabs(["00 Lundi 8 h", "01 Nettoyage", "02 Situation", "03 Retards", "04 Clients",
                   "05 Prévisions", "06 Et si… ?", "07 Assistant", "08 Gain", "09 Données"])

# =====================================================================
# 00 · Mode histoire : le lundi matin du dirigeant
# =====================================================================
with onglets[0]:
    treso = pred["tresorerie"]
    attendu_4 = treso["montant_ttc"].head(4).sum()
    top3 = tout["clients_a_relancer"].head(3)
    gain = calculer_gain(20, 35, montant_en_retard=tout["en_retard"]["montant_ttc"])
    ETAPES = 5
    etape = st.session_state.setdefault("etape", 0)

    html(ui.etapes(ETAPES, etape))
    if etape == 0:
        html('<div class="heure">LUNDI · 8 H 02</div>'
             '<div class="phrase">Le fichier de factures arrive. <em>Il est plein d\'erreurs.</em></div>')
        html(f'<div class="grand">{ui.compteur(nombre(rapport["lignes_avant"]))} lignes</div>')
        html(ui.tuiles([
            {"label": "Doublons supprimés", "valeur": nombre(rapport["doublons_supprimes"]), "ton": "accent"},
            {"label": "Dates corrigées", "valeur": nombre(rapport["dates_corrigees"]), "ton": "accent"},
            {"label": "Montants corrigés", "valeur": nombre(rapport["montants_corriges"]), "ton": "accent"},
            {"label": "Lignes propres", "valeur": nombre(rapport["lignes_apres"]), "ton": "ok",
             "note": f"{rapport['clients_variantes']} écritures → {rapport['clients_uniques']} clients"},
        ]))
    elif etape == 1:
        part = tout["en_retard"]["montant_ttc"] / max(tout["encours_ttc"], 1)
        html('<div class="heure">LUNDI · 8 H 05</div>'
             '<div class="phrase">Première question : <em>combien nous doit-on ?</em></div>')
        html(f'<div class="grand">{ui.compteur(euros(tout["encours_ttc"]))}</div>')
        html(ui.jauge(part, f"{pourcent(part)} déjà en retard ({euros(tout['en_retard']['montant_ttc'])})",
                      f"{nombre(tout['en_retard']['nombre'])} factures"))
        st.caption(f"Et seulement {pourcent(tout['taux_a_l_heure'])} des factures sont payées à l'heure.")
    elif etape == 2:
        html('<div class="heure">LUNDI · 8 H 10</div>'
             '<div class="phrase">Qui appeler <em>en premier</em> ?</div>')
        for i, r in enumerate(top3.itertuples()):
            html(ui.fiche(f"{i + 1}. {r.client}", f"{r.nb_factures} factures · jusqu'à {r.retard_max_jours} jours de retard",
                          euros(r.montant_du_ttc), delai_ms=i * 150))
    elif etape == 3:
        html('<div class="heure">LUNDI · 8 H 15</div>'
             '<div class="phrase">Combien va <em>vraiment</em> rentrer ce mois-ci ?</div>')
        html(f'<div class="grand">{ui.compteur(euros(attendu_4))}</div>')
        st.caption(f"Sous 4 semaines, d'après la façon dont chaque client a payé par le passé. "
                   f"Les échéances promettent {euros(pred['selon_echeances'] - treso['montant_ttc'].sum())} "
                   "de plus sur 12 semaines : c'est surtout l'argent des litiges.")
        fig = px.bar(treso.assign(libelle=treso["debut"].dt.strftime("%d/%m")), x="libelle", y="montant_ttc")
        fig.update_traces(marker_color=[ui.OCRE] * 4 + ["#bdb8ad"] * 8,
                          hovertemplate="Semaine du %{x} : %{y:,.0f} €<extra></extra>")
        fig.update_yaxes(ticksuffix=" €")
        with st.container(key="dessin"):
            afficher_graphique(fig, 240)
    else:
        html('<div class="heure">LUNDI · 8 H 20</div>'
             '<div class="phrase">Les relances sont prêtes. <em>Le café est encore chaud.</em></div>')
        html(ui.tuiles([
            {"label": "Brouillons de relance", "valeur": str(tout["nb_relances"]), "ton": "accent",
             "note": "un par client en retard, à relire"},
            {"label": "Temps gagné", "valeur": f"{nombre(gain['heures_mois'], 1)} h", "ton": "ok",
             "note": "par mois (pour 20 h de travail)"},
            {"label": "Valeur par an", "valeur": euros(gain["total_an"]), "ton": "ok",
             "note": "temps + trésorerie (onglet 08)"},
        ]))
        st.caption("Ensuite : testez vos décisions dans l'onglet 06 « Et si… ? », ou posez une question à l'assistant (07).")

    b1, b2, _ = st.columns([1, 1, 3])
    if b1.button("← Précédent", disabled=etape == 0, width="stretch"):
        st.session_state["etape"] = etape - 1
        st.rerun()
    if b2.button("Suivant →" if etape < ETAPES - 1 else "Recommencer", type="primary", width="stretch"):
        st.session_state["etape"] = (etape + 1) % ETAPES
        st.rerun()

# =====================================================================
# 01 · Nettoyage
# =====================================================================
with onglets[1]:
    html(ui.section("01", "Nettoyage du fichier", "Chaque correction est comptée : aucune ligne ne disparaît en silence."))
    html(ui.tuiles([
        {"label": "Lignes propres", "valeur": nombre(rapport["lignes_apres"]), "ton": "ok",
         "note": f"sur {nombre(rapport['lignes_avant'])} lignes brutes"},
        {"label": "Doublons supprimés", "valeur": nombre(rapport["doublons_supprimes"])},
        {"label": "Dates corrigées", "valeur": nombre(rapport["dates_corrigees"])},
        {"label": "Montants corrigés", "valeur": nombre(rapport["montants_corriges"])},
        {"label": "Clients unifiés", "valeur": f"{rapport['clients_variantes']} → {rapport['clients_uniques']}",
         "ton": "accent"},
    ]))
    with st.expander("Détail : valeurs manquantes, statuts et noms de clients"):
        gauche, droite = st.columns(2)
        with gauche:
            st.markdown("**Valeurs manquantes traitées**")
            for colonne, message in rapport["valeurs_manquantes_traitees"].items():
                st.markdown(f"- `{colonne}` : {message}")
            st.markdown(f"- `statut` : {nombre(rapport['statuts_harmonises'])} écritures harmonisées, "
                        f"dont {rapport['statuts_corriges']} incohérentes avec les dates")
        with droite:
            st.markdown("**Noms de clients regroupés**")
            st.dataframe(pd.DataFrame(list(rapport["correspondance_clients"].items()),
                                      columns=["Écrit dans le fichier", "Devenu"]),
                         hide_index=True, height=240, width="stretch")
    exemple = brut.head(6)
    numeros = exemple["numero_facture"].map(normaliser_numero)
    apres = df.set_index("numero_facture").reindex(numeros.dropna().unique()).dropna(how="all")
    st.markdown("**Avant** · fichier brut, 6 premières lignes")
    st.dataframe(exemple, hide_index=True, width="stretch")
    st.markdown("**Après** · les mêmes factures, nettoyées")
    st.dataframe(apres.reset_index()[brut.columns.intersection(df.columns)], hide_index=True,
                 width="stretch", column_config=format_dates())

# =====================================================================
# 02 · Situation
# =====================================================================
with onglets[2]:
    html(ui.section("02", "Situation", f"Filtre actif : {nombre(len(vue))} factures sur {nombre(len(df))}."
                    if filtre_actif else "Toutes les factures du fichier."))
    delai = kpis["delai_moyen_paiement"]
    html(ui.tuiles([
        {"label": "Chiffre d'affaires HT", "valeur": euros_court(kpis["ca_total"]),
         "note": f"{nombre(kpis['nb_factures'])} factures · {kpis['nb_clients']} clients"},
        {"label": "À encaisser TTC", "valeur": euros_court(kpis["encours_ttc"]), "ton": "accent",
         "note": "en attente + en retard"},
        {"label": "Factures en retard", "valeur": nombre(kpis["en_retard"]["nombre"]), "ton": "alerte",
         "note": f"{euros_court(kpis['en_retard']['montant_ttc'])} TTC"},
        {"label": "Délai de paiement", "valeur": f"{nombre(delai, 1)} j" if delai is not None else "—",
         "note": "en moyenne"},
        {"label": "Payées à l'heure", "valeur": pourcent(kpis["taux_a_l_heure"]), "note": "des factures payées"},
    ]))
    if vue.empty:
        st.info("Aucune facture ne correspond aux filtres.")
    else:
        g1, g2 = st.columns([3, 2])
        with g1:
            st.markdown("**Chiffre d'affaires HT par mois**")
            ca_mois = kpis["ca_par_mois"].copy()
            ca_mois["libelle"] = [f"{MOIS_COURTS[d.month - 1]} {d:%y}" for d in ca_mois["mois"]]
            fig = px.bar(ca_mois, x="libelle", y="ca_ht")
            fig.update_traces(marker_color=ui.BETON_FONCE, hovertemplate="%{x}<br>%{y:,.0f} € HT<extra></extra>")
            fig.update_yaxes(ticksuffix=" €")
            afficher_graphique(fig)
        with g2:
            st.markdown("**Factures par statut**")
            fig = px.bar(kpis["repartition_statut"], x="nb_factures", y="statut", orientation="h",
                         color="statut", color_discrete_map=COULEURS_STATUT, text="nb_factures",
                         custom_data=["montant_ht"])
            fig.update_traces(hovertemplate="%{y} : %{x} factures<br>%{customdata[0]:,.0f} € HT<extra></extra>",
                              textposition="outside", cliponaxis=False)
            fig.update_yaxes(categoryorder="total ascending")
            fig.update_xaxes(range=[0, kpis["repartition_statut"]["nb_factures"].max() * 1.2])
            afficher_graphique(fig)

# =====================================================================
# 03 · Retards
# =====================================================================
with onglets[3]:
    balance = kpis["balance_agee"].set_index("tranche")
    html(ui.section("03", "Retards", "Plus une facture vieillit, plus le risque de ne jamais être payé grandit."))
    html(ui.tuiles([
        {"label": "En retard TTC", "valeur": euros(kpis["en_retard"]["montant_ttc"]), "ton": "alerte",
         "note": f"{nombre(kpis['en_retard']['nombre'])} factures"},
        {"label": "Dont plus de 90 jours", "valeur": euros(balance.loc["> 90 j", "montant_ttc"]), "ton": "alerte",
         "note": "risque d'impayé élevé"},
        {"label": "Pas encore échu TTC", "valeur": euros(balance.loc["Non échue", "montant_ttc"]),
         "note": "à surveiller"},
    ]))
    g1, g2 = st.columns([2, 3])
    with g1:
        st.markdown("**Balance âgée** · montant TTC non payé, par ancienneté")
        fig = px.bar(kpis["balance_agee"], x="tranche", y="montant_ttc", color="tranche",
                     color_discrete_map=COULEURS_TRANCHE, custom_data=["nb_factures"])
        fig.update_traces(hovertemplate="%{x}<br>%{y:,.0f} € TTC · %{customdata[0]} factures<extra></extra>")
        fig.update_yaxes(ticksuffix=" €")
        afficher_graphique(fig, 360)
    with g2:
        st.markdown("**Qui relancer en premier**")
        for i, r in enumerate(kpis["clients_a_relancer"].head(5).itertuples()):
            html(ui.fiche(r.client, f"{r.nb_factures} factures · jusqu'à {r.retard_max_jours} j de retard",
                          euros(r.montant_du_ttc), delai_ms=i * 80))
    st.markdown("**Factures en retard**")
    en_retard = (vue[vue["statut"] == "en retard"].sort_values("jours_retard", ascending=False)
                 [["numero_facture", "client", "date_facture", "date_echeance", "montant_ttc", "jours_retard"]])
    st.dataframe(en_retard, hide_index=True, width="stretch", height=300,
                 column_config=format_dates() | {
                     "numero_facture": "Facture", "client": "Client",
                     "montant_ttc": colonne_euros("Montant TTC"),
                     "jours_retard": st.column_config.NumberColumn("Retard", format="%d j")})

# =====================================================================
# 04 · Clients (+ carte)
# =====================================================================
with onglets[4]:
    html(ui.section("04", "Clients", "Où sont vos clients, combien ils doivent, et comment ils paient."))
    carte = clients_sur_carte(kpis["synthese_clients"])
    if carte.empty:
        st.info("Carte disponible pour les clients de la démo (positions fictives).")
    else:
        fig = px.scatter_map(
            carte, lat="lat", lon="lon", size="encours_ttc", color="taux_retard", size_max=40,
            color_continuous_scale=ROUGES, range_color=[0, 1], hover_name="client",
            custom_data=["ville", "encours_ttc", "montant_en_retard_ttc", "taux_retard"],
            zoom=8.4, center={"lat": 45.55, "lon": 5.2}, map_style="carto-positron")
        fig.update_traces(hovertemplate="<b>%{hovertext}</b> · %{customdata[0]}<br>"
                                        "À encaisser : %{customdata[1]:,.0f} €<br>"
                                        "Dont en retard : %{customdata[2]:,.0f} €<br>"
                                        "Payées en retard : %{customdata[3]:.0%}<extra></extra>")
        fig.update_layout(height=460, margin=dict(l=0, r=0, t=0, b=0), separators=", ",
                          coloraxis_colorbar=dict(title="Payées<br>en retard", tickformat=".0%",
                                                  thickness=12, len=0.6, x=0.99))
        st.markdown("**Carte des clients** · taille = montant à encaisser · couleur = part des factures payées en retard")
        st.plotly_chart(fig, width="stretch", config=CONFIG_GRAPHIQUE)
        st.caption("Positions fictives, comme les clients. Fond de carte : © OpenStreetMap, © CARTO (nécessite Internet).")
    st.markdown("**Top 10 des clients** · chiffre d'affaires HT")
    top = kpis["top_clients"].sort_values("ca_ht")
    fig = px.bar(top, x="ca_ht", y="client", orientation="h", custom_data=["nb_factures", "part_ca"])
    fig.update_traces(marker_color=ui.BETON_FONCE,
                      hovertemplate="%{y}<br>%{x:,.0f} € HT · %{customdata[0]} factures"
                                    "<br>%{customdata[1]:.1%} du CA<extra></extra>")
    fig.update_xaxes(ticksuffix=" €")
    afficher_graphique(fig, 380)
    st.markdown("**Fiche de chaque client** · cliquez sur un en-tête pour trier")
    st.dataframe(
        kpis["synthese_clients"].round({"ca_ht": 0, "encours_ttc": 0, "montant_en_retard_ttc": 0}),
        hide_index=True, width="stretch", height=420,
        column_config={
            "client": "Client", "ca_ht": colonne_euros("CA HT"), "nb_factures": "Factures",
            "encours_ttc": colonne_euros("À encaisser"), "montant_en_retard_ttc": colonne_euros("Dont en retard"),
            "delai_moyen_jours": st.column_config.NumberColumn("Délai moyen", format="%.0f j"),
            "taux_a_l_heure": st.column_config.ProgressColumn("Payées à l'heure", format="percent",
                                                              min_value=0, max_value=1),
        })

# =====================================================================
# 05 · Prévisions
# =====================================================================
with onglets[5]:
    treso = pred["tresorerie"]
    attendu_4, attendu_12 = treso["montant_ttc"].head(4).sum(), treso["montant_ttc"].sum()
    html(ui.section("05", "Prévisions", f"Situation au {pred['ref']:%d/%m/%Y} (dernière date du fichier). "
                    "Calculé sur toutes les factures."))
    html(ui.tuiles([
        {"label": "Sous 4 semaines", "valeur": euros(attendu_4), "ton": "accent", "note": "encaissements attendus TTC"},
        {"label": "Sous 12 semaines", "valeur": euros(attendu_12), "note": f"sur {euros(pred['encours'])} à encaisser"},
        {"label": "Promis en trop", "valeur": euros(pred["selon_echeances"] - attendu_12), "ton": "alerte",
         "note": "si l'on croyait les échéances"},
    ]))
    treso = treso.assign(libelle=treso["debut"].dt.strftime("%d/%m"),
                         periode=treso["debut"].dt.strftime("%d/%m") + " au " + treso["fin"].dt.strftime("%d/%m"))
    fig = px.bar(treso, x="libelle", y="montant_ttc", custom_data=["periode", "semaine"])
    fig.update_traces(marker_color=ui.OCRE,
                      hovertemplate="Semaine %{customdata[1]} · du %{customdata[0]}"
                                    "<br>%{y:,.0f} € TTC attendus<extra></extra>")
    fig.update_yaxes(ticksuffix=" €")
    st.markdown("**Encaissements attendus, semaine par semaine** · chaque barre = 7 jours à partir de la date")
    with st.container(key="dessin_prev"):
        afficher_graphique(fig, 320)

    bt = pred["backtest"]
    with st.expander("Est-ce fiable ? Test sur le passé"):
        if bt.empty:
            st.info("Pas assez d'historique dans ce fichier pour tester la prévision (il faut ~9 mois).")
        else:
            st.markdown(f"On s'est replacé à **{bt['date_reference'].nunique()} dates passées**, on a prévu les "
                        "12 semaines suivantes avec ce qu'on savait ce jour-là, puis comparé au réel.")
            st.dataframe(resume_backtest(bt).reset_index(), hide_index=True, width="stretch", column_config={
                "methode": "Méthode",
                "erreur_4s": st.column_config.NumberColumn("Erreur à 4 semaines", format="percent"),
                "erreur_12s": st.column_config.NumberColumn("Erreur à 12 semaines", format="percent"),
                "erreur_hebdo": colonne_euros("Erreur moyenne par semaine"),
            })

    html(ui.section("05b", "Risque de retard", "Factures pas encore échues : à relancer avant l'échéance."))
    risques = pred["risques"]
    if clients:
        risques = risques[risques["client"].isin(clients)]
    eleve = risques[risques["niveau"].str.contains("Élevé")]
    html(ui.tuiles([
        {"label": "Factures à venir", "valeur": nombre(len(risques)), "note": f"{euros_court(risques['montant_ttc'].sum())} TTC"},
        {"label": "Risque élevé", "valeur": nombre(len(eleve)), "ton": "alerte",
         "note": f"{euros_court(eleve['montant_ttc'].sum())} TTC · probabilité ≥ 70 %"},
    ]))
    st.dataframe(risques, hide_index=True, width="stretch", height=360, column_config={
        "numero_facture": "Facture", "client": "Client",
        "date_echeance": st.column_config.DateColumn("Échéance", format="DD/MM/YYYY"),
        "montant_ttc": colonne_euros("Montant TTC"),
        "risque": st.column_config.ProgressColumn("Risque", format="percent", min_value=0, max_value=1),
        "niveau": "Niveau", "pourquoi": "Pourquoi",
    })
    st.caption("Risque = part des factures passées du client payées en retard (règle V1). "
               "Le modèle V2 a été testé et ne fait pas mieux : on garde la règle la plus simple.")

# =====================================================================
# 06 · Simulateur « Et si… ? »
# =====================================================================
with onglets[6]:
    html(ui.section("06", "Et si… ?", "Testez une décision avant de la prendre : la trésorerie se recalcule en direct."))
    ouvertes = factures_ouvertes(df, pred["ref"])
    dus = ouvertes.groupby("client")["montant_ttc"].sum().sort_values(ascending=False)
    l1, l2, l3 = st.columns(3)
    payeurs = l1.multiselect("Ces clients paient tout cette semaine", list(dus.index),
                             format_func=lambda c: f"{c} ({euros_court(dus[c])})", placeholder="Choisir des clients")
    semaines = l2.slider("Relancer plus tôt", 0, 4, 0, format="%d semaine(s)",
                         help="Chaque paiement prévu arrive autant de semaines plus tôt.")
    litiges = l3.slider("Litiges récupérés", 0, 100, 0, 5, format="%d %%",
                        help="Part récupérée des factures échues depuis plus de 90 jours, à partir de la semaine 5.")
    s = (demo_simulation(date_ref, tuple(payeurs), semaines, litiges / 100) if est_demo
         else simuler(df, None, tuple(payeurs), semaines, litiges / 100))     # fichier importé : rien de gardé

    def ecart(a, b):
        d = a - b
        return f"{'+' if d >= 0 else '−'}{euros(abs(d))} par rapport à la prévision"

    html(ui.tuiles([
        {"label": "Sous 4 semaines", "valeur": euros(s["scenario_4"]), "ton": "accent",
         "note": ecart(s["scenario_4"], s["base_4"])},
        {"label": "Sous 12 semaines", "valeur": euros(s["scenario_12"]), "ton": "accent",
         "note": ecart(s["scenario_12"], s["base_12"])},
        {"label": "Reste à encaisser", "valeur": euros(s["encours"] - s["scenario_12"]),
         "note": "au-delà de 12 semaines, ou jamais"},
    ]))
    d = s["detail"].assign(libelle=lambda x: x["debut"].dt.strftime("%d/%m"))
    fig = go.Figure()
    fig.add_bar(x=d["libelle"], y=d["scenario"], name="Avec vos décisions", marker_color=ui.OCRE,
                hovertemplate="Semaine du %{x}<br>Avec vos décisions : %{y:,.0f} €<extra></extra>")
    fig.add_scatter(x=d["libelle"], y=d["base"], name="Prévision actuelle", mode="lines+markers",
                    line=dict(color=ui.BLEU_PLAN, width=2, shape="hv"), marker=dict(size=8, color=ui.BLEU_PLAN,
                    line=dict(color="#ffffff", width=2)),
                    hovertemplate="Semaine du %{x}<br>Prévision actuelle : %{y:,.0f} €<extra></extra>")
    fig.update_yaxes(ticksuffix=" €")
    afficher_graphique(fig, 360, legende=True)
    st.caption("Les montants ne dépassent jamais ce qui est réellement dû. Hypothèses détaillées dans src/simulation.py.")

# =====================================================================
# 07 · Assistant
# =====================================================================
SUGGESTIONS = ["Combien me doit Dupont BTP ?", "Qui dois-je relancer en priorité ?",
               "Combien va rentrer sous 4 semaines ?", "C'est quoi la balance âgée ?"]


def afficher_reponse(r) -> None:
    st.markdown(r.texte)
    st.caption(f"{r.mode} · {r.verification}" if r.verification else r.mode)
    if r.tableau is not None and len(r.tableau):
        st.dataframe(r.tableau, hide_index=True, width="stretch", height=220)
    if r.faits or r.passages:
        with st.expander("Faits utilisés et sources"):
            st.markdown("\n".join(f"- {f}" for f in r.faits) or "—")
            if r.passages:
                st.caption("Sources : " + " · ".join(p.reference for p in r.passages))


with onglets[7]:
    html(ui.section("07", "Assistant", "Je ne calcule jamais moi-même : je choisis le bon calcul, puis je l'explique."))
    ctx_ia, base_doc = selon_source("assistant", demo_contexte, calc_contexte, df, rapport)
    avec_ia = ia_disponible()
    if avec_ia:
        avec_ia = st.toggle(f"Reformuler avec l'IA locale ({MODELE})", value=True,
                            help="Plus naturel, mais 7 à 25 s par réponse sans carte graphique. "
                                 "Un garde-fou rejette tout chiffre inventé.")
    else:
        st.info("Version légère : réponses sans IA. Les chiffres viennent directement du tableau de bord "
                "(le modèle local Ollama n'est pas disponible ici).")
    historique = st.session_state.setdefault("discussion", [])
    cols = st.columns(len(SUGGESTIONS))
    question = None
    for col, suggestion in zip(cols, SUGGESTIONS):
        if col.button(suggestion, width="stretch"):
            question = suggestion
    question = st.chat_input("Posez votre question sur vos factures…") or question
    if question:
        with st.spinner("Je cherche…" if not avec_ia else "Je cherche, puis je reformule (quelques secondes)…"):
            r = repondre_avec_ia(question, ctx_ia, base_doc) if avec_ia else repondre(question, ctx_ia, base_doc)
        historique.append((question, r))
    for q, r in reversed(historique[-10:]):
        with st.chat_message("user"):
            st.markdown(q)
        with st.chat_message("assistant"):
            afficher_reponse(r)
    if historique and st.button("Effacer la discussion"):
        st.session_state["discussion"] = []
        st.rerun()

# =====================================================================
# 08 · Calculateur de gain
# =====================================================================
with onglets[8]:
    html(ui.section("08", "Gain", "Estimation, pas une promesse : toutes les hypothèses sont modifiables."))
    e1, e2 = st.columns(2)
    heures = e1.number_input("Heures par mois passées sur les factures", min_value=0.0, max_value=500.0,
                             value=20.0, step=1.0, help="Saisie, nettoyage, relances, tableaux, prévisions")
    cout = e2.number_input("Coût horaire chargé (€/h)", min_value=0.0, max_value=300.0, value=35.0, step=1.0,
                           help="Salaire + charges, ramené à l'heure (≈ 35 € pour un assistant comptable)")
    hyp = Hypotheses()
    with st.expander("Hypothèses (modifiables)"):
        st.markdown("**Répartition de votre temps** (ramenée automatiquement à 100 %)")
        cols_rep = st.columns(2)
        for i, (cle, libelle) in enumerate(TACHES.items()):
            hyp.repartition[cle] = cols_rep[i % 2].slider(
                libelle, 0, 100, int(hyp.repartition[cle] * 100), 5, format="%d %%", key=f"rep_{cle}") / 100
        st.markdown("**Part de chaque tâche faite par l'outil**")
        cols_auto = st.columns(2)
        for i, (cle, libelle) in enumerate(TACHES.items()):
            hyp.automatisation[cle] = cols_auto[i % 2].slider(
                libelle, 0, 100, int(hyp.automatisation[cle] * 100), 5, format="%d %%", key=f"auto_{cle}") / 100
        st.markdown("**Gain de trésorerie** (relancer plus tôt = moins d'argent à financer)")
        t1, t2 = st.columns(2)
        hyp.baisse_retards = t1.slider("Baisse des retards grâce aux relances", 0, 50,
                                       int(hyp.baisse_retards * 100), 1, format="%d %%") / 100
        hyp.taux_financement = t2.slider("Coût annuel de l'argent qui manque", 0.0, 15.0,
                                         hyp.taux_financement * 100, 0.5, format="%.1f %%",
                                         help="Découvert bancaire, affacturage…") / 100
    if sum(hyp.repartition.values()) == 0:
        st.warning("La répartition du temps est à 0 % partout : impossible de calculer.")
    else:
        g = calculer_gain(heures, cout, hyp, montant_en_retard=kpis["en_retard"]["montant_ttc"])
        html(f'<div class="phrase">≈ <em>{euros(g["total_an"])} par an</em>, et {nombre(g["heures_mois"], 1)} h '
             f'libérées chaque mois.</div>')
        html(ui.tuiles([
            {"label": "Temps gagné", "valeur": f"{nombre(g['heures_mois'], 1)} h/mois", "ton": "ok",
             "note": f"{nombre(g['jours_an'], 1)} jours par an"},
            {"label": "Économie sur le temps", "valeur": euros(g["euros_an"]), "ton": "ok",
             "note": f"par an ({nombre(g['heures_an'], 1)} h × {nombre(cout)} €/h)"},
            {"label": "Gain de trésorerie", "valeur": euros(g["gain_tresorerie_an"]),
             "note": "par an, estimation prudente"},
        ]))
        st.dataframe(g["detail"], hide_index=True, width="stretch", column_config={
            "tache": "Tâche",
            "heures_avant": st.column_config.NumberColumn("Heures / mois", format="%.1f h"),
            "part_automatisee": st.column_config.ProgressColumn("Faite par l'outil", format="percent",
                                                                min_value=0, max_value=1),
            "heures_economisees": st.column_config.NumberColumn("Heures gagnées", format="%.1f h"),
        })

# =====================================================================
# 09 · Données & export
# =====================================================================
with onglets[9]:
    html(ui.section("09", "Données", "CSV au format Power BI français : séparateur « ; », virgule décimale, UTF-8."))
    b1, b2 = st.columns(2)
    b1.download_button("Télécharger tout le fichier nettoyé", data=to_powerbi_csv(df),
                       file_name="factures_propres.csv", mime="text/csv", type="primary", width="stretch")
    b2.download_button(f"Télécharger la sélection ({nombre(len(vue))} factures)",
                       data=to_powerbi_csv(vue), file_name="factures_selection.csv",
                       mime="text/csv", width="stretch", disabled=not filtre_actif)
    st.dataframe(vue, hide_index=True, width="stretch", height=420, column_config=format_dates())

# ---------- Pied de page ----------
st.divider()
st.caption("Projet de démonstration · entreprise et données fictives · aucune donnée réelle · "
           "code sur GitHub : touremamahakim76-commits/pme-copilot")
