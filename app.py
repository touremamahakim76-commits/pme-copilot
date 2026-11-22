"""Interface Streamlit de PME Copilot.

Ce fichier ne fait QUE de l'affichage : tous les calculs viennent de src/.
Lancement : streamlit run app.py
"""

from io import BytesIO

import pandas as pd
import plotly.express as px
import streamlit as st

from src.cleaning import clean_invoices, load_invoices, normaliser_numero, resume_rapport
from src.export import FICHIER_DEMO, FICHIER_PROPRE, to_powerbi_csv
from src.features import construire_dataset, date_arrete
from src.gain import TACHES, Hypotheses, calculer_gain
from src.forecast import backtest, factures_ouvertes, prevoir, resume_backtest
from src.kpis import STATUTS_ORDRE, add_columns, compute_kpis, filtrer
from src.assistant import preparer_contexte, repondre, repondre_avec_ia
from src.llm import MODELE, ollama_disponible
from src.model import risques_a_venir
from src.rag import charger_base

MARINE = "#1f3a5f"
MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin",
               "juil.", "août", "sept.", "oct.", "nov.", "déc."]
COULEURS_STATUT = {"payée": "#0ca30c", "en attente": "#fab219", "en retard": "#d03b3b"}
# Balance âgée : gris pour "pas encore échue", puis du rouge clair au rouge foncé
# (rampe vérifiée : clarté décroissante, écarts visibles, contraste >= 2:1 sur fond blanc)
COULEURS_TRANCHE = {"Non échue": "#9aa7b8", "1-30 j": "#e48a85", "31-60 j": "#d35650",
                    "61-90 j": "#ad2e2e", "> 90 j": "#701818"}
DATES = ["date_facture", "date_echeance", "date_paiement"]

st.set_page_config(page_title="PME Copilot", page_icon="📊", layout="wide")

st.markdown(f"""
<style>
  h1, h2, h3 {{ color: {MARINE}; }}
  [data-testid="stMetric"] {{
      background: #ffffff; border: 1px solid #dde3ec; border-radius: 10px;
      padding: 14px 18px; border-left: 5px solid {MARINE}; min-height: 132px;
  }}
  [data-testid="stMetricValue"] {{ color: {MARINE}; }}
  .chiffre-cle {{
      background: {MARINE}; color: #ffffff; border-radius: 10px;
      padding: 18px 22px; font-size: 1.15rem; line-height: 1.5; margin: 6px 0 16px;
  }}
  button[data-baseweb="tab"] p {{ font-size: 1.05rem; }}

  /* ---- Téléphone (écran étroit, ex. 390 px) ---- */
  @media (max-width: 640px) {{
      .block-container {{ padding: 2.5rem 0.8rem 2rem; }}
      h1 {{ font-size: 1.7rem !important; }}
      h2, h3 {{ font-size: 1.15rem !important; }}
      /* Cartes de chiffres : 2 par ligne, plus compactes */
      [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) {{ flex-wrap: wrap; gap: 0.5rem; }}
      [data-testid="stColumn"]:has([data-testid="stMetric"]) {{
          flex: 1 1 calc(50% - 0.5rem) !important; min-width: calc(50% - 0.5rem) !important; }}
      [data-testid="stMetric"] {{ min-height: 0; padding: 8px 10px; border-left-width: 4px; }}
      [data-testid="stMetricValue"] {{ font-size: 1.35rem; }}
      [data-testid="stMetricLabel"] p {{ font-size: 0.8rem; }}
      .chiffre-cle {{ font-size: 1rem; padding: 12px 14px; }}
      button[data-baseweb="tab"] p {{ font-size: 0.9rem; }}
      /* Boutons larges et faciles à toucher */
      .stButton button, .stDownloadButton button {{ width: 100%; min-height: 44px; }}
      /* Textes secondaires plus courts : on masque les aides longues */
      .masque-mobile {{ display: none; }}
  }}
</style>
""", unsafe_allow_html=True)


# ---------- Petites aides d'affichage (format français) ----------

def nombre(x, decimales=0) -> str:
    """8357364.03 -> '8 357 364' (espace insécable)."""
    return f"{x:,.{decimales}f}".replace(",", " ").replace(".", ",")


def euros(x) -> str:
    return f"{nombre(x)} €"


def euros_court(x) -> str:
    """Version courte pour les cartes KPI : 8 357 364 -> '8,36 M€', 826 205 -> '826 k€'."""
    if abs(x) >= 1_000_000:
        return f"{nombre(x / 1_000_000, 2)} M€"
    if abs(x) >= 10_000:
        return f"{nombre(x / 1_000)} k€"
    return euros(x)


def colonne_euros(titre: str):
    """Colonne de tableau en euros, avec séparateur de milliers selon la langue du navigateur."""
    return st.column_config.NumberColumn(f"{titre} (€)", format="localized")


def pourcent(x) -> str:
    return "—" if x is None else f"{nombre(x * 100)} %"


def style_graphique(fig, hauteur=360):
    fig.update_layout(height=hauteur, margin=dict(l=10, r=10, t=10, b=10),
                      plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
                      font=dict(color="#1b2432"), separators=", ",
                      hoverlabel=dict(bgcolor="#ffffff"), showlegend=False)
    fig.update_xaxes(showgrid=False, linecolor="#c9d1dc", title=None)
    fig.update_yaxes(gridcolor="#eef1f5", zeroline=False, title=None)
    return fig


CONFIG_GRAPHIQUE = {"displayModeBar": False, "scrollZoom": False, "responsive": True}


def afficher_graphique(fig, hauteur=360) -> None:
    """Hauteur fixe, sans légende ni barre d'outils : lisible aussi sur téléphone."""
    st.plotly_chart(style_graphique(fig, hauteur), width="stretch", config=CONFIG_GRAPHIQUE)


def format_dates():
    return {c: st.column_config.DateColumn(format="DD/MM/YYYY") for c in DATES}


# ---------- Traitement (mis en cache : recalculé seulement si le fichier change) ----------

@st.cache_data(show_spinner="Nettoyage en cours…")
def traiter(contenu: bytes, nom_fichier: str, date_ref: str):
    brut = load_invoices(BytesIO(contenu), nom_fichier)
    propre, rapport = clean_invoices(brut, date_ref)
    enrichi = add_columns(propre, date_ref)
    return brut, enrichi, rapport


@st.cache_data(show_spinner="Calcul des prédictions…")
def predire(contenu: bytes, nom_fichier: str, date_ref: str) -> dict:
    """Risque de retard des factures à venir + prévision de trésorerie + fiabilité (backtest)."""
    _, df, _ = traiter(contenu, nom_fichier, date_ref)
    ref = date_arrete(df)
    return {
        "ref": ref,
        "risques": risques_a_venir(construire_dataset(df, ref)),
        "tresorerie": prevoir(df, ref, "V2"),
        "selon_echeances": prevoir(df, ref, "V0")["montant_ttc"].sum(),
        "encours": factures_ouvertes(df, ref)["montant_ttc"].sum(),
        "backtest": backtest(df),
    }


@st.cache_resource(show_spinner="Préparation de l'assistant…")
def contexte_assistant(contenu: bytes, nom_fichier: str, date_ref: str):
    _, df, rapport = traiter(contenu, nom_fichier, date_ref)
    return preparer_contexte(df, rapport), charger_base()


@st.cache_data(ttl=60, show_spinner=False)
def ia_disponible() -> bool:
    """Le modèle local tourne-t-il ? (revérifié chaque minute). En ligne : non -> version légère."""
    return ollama_disponible()


# ---------- En-tête et chargement ----------

st.title("📊 PME Copilot")
st.caption("Déposez votre export de factures : il est nettoyé automatiquement, "
           "puis transformé en tableau de bord. Démo : PME du BTP, données 100 % fictives.")

col_depot, col_demo = st.columns([3, 1], vertical_alignment="center")
with col_depot:
    fichier = st.file_uploader("Fichier de factures (CSV ou Excel)", type=["csv", "xlsx", "xls"])
with col_demo:
    if st.button("Charger les données de démo", type="primary", width="stretch"):
        st.session_state["demo"] = True
if st.query_params.get("demo") == "1":           # lien direct : http://localhost:8501/?demo=1
    st.session_state["demo"] = True

if fichier is not None:
    st.session_state["demo"] = False
    contenu, nom = fichier.getvalue(), fichier.name
elif st.session_state.get("demo"):
    contenu, nom = FICHIER_DEMO.read_bytes(), FICHIER_DEMO.name
else:
    st.info("👆 Déposez un fichier ou cliquez sur **Charger les données de démo**.\n\n"
            "Colonnes attendues : numero_facture, client, date_facture, date_echeance, "
            "date_paiement, montant_ht, tva, statut.")
    st.stop()

date_ref = pd.Timestamp.today().normalize().date().isoformat()
try:
    brut, df, rapport = traiter(contenu, nom, date_ref)
except ValueError as erreur:
    st.error(f"Impossible de traiter ce fichier : {erreur}")
    st.stop()

if df.empty:
    st.warning("Aucune facture exploitable dans ce fichier après nettoyage.")
    st.stop()

if st.session_state.get("demo") and fichier is None:
    FICHIER_PROPRE.write_bytes(to_powerbi_csv(df))   # fichier prêt pour Power BI

# ---------- Filtres (barre latérale) ----------

with st.sidebar:
    st.header("🔎 Filtres")
    st.caption("S'appliquent aux onglets du tableau de bord (pas au rapport de nettoyage).")
    premier, dernier = df["date_facture"].min().date(), df["date_facture"].max().date()
    periode = st.date_input("Période de facturation", value=(premier, dernier),
                            min_value=premier, max_value=dernier, format="DD/MM/YYYY")
    clients = st.multiselect("Clients", sorted(df["client"].unique()), placeholder="Tous les clients")
    statuts = st.multiselect("Statuts", STATUTS_ORDRE, placeholder="Tous les statuts")

# Pendant la saisie d'une plage, date_input ne renvoie qu'une date : on attend la 2e
debut, fin = (periode[0], periode[1]) if len(periode) == 2 else (periode[0], dernier)
vue = filtrer(df, debut, fin, clients, statuts)
filtre_actif = len(vue) != len(df)

with st.sidebar:
    st.markdown(f"**{nombre(len(vue))}** factures sélectionnées sur {nombre(len(df))}")

kpis = compute_kpis(vue)

# ---------- Onglets ----------

onglets = st.tabs(["🧹 Nettoyage", "📈 Vue d'ensemble", "⏰ Retards", "👥 Clients", "🔮 Prédictions",
                   "💬 Assistant", "💶 Gain", "📄 Données & export"])

# ----- 1. Rapport de nettoyage -----
with onglets[0]:
    st.markdown(f'<div class="chiffre-cle">✅ {resume_rapport(rapport)}</div>', unsafe_allow_html=True)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Lignes propres", nombre(rapport["lignes_apres"]),
              f"-{nombre(rapport['lignes_avant'] - rapport['lignes_apres'])} sur {nombre(rapport['lignes_avant'])}",
              delta_color="off")
    c2.metric("Doublons supprimés", nombre(rapport["doublons_supprimes"]))
    c3.metric("Dates corrigées", nombre(rapport["dates_corrigees"]))
    c4.metric("Montants corrigés", nombre(rapport["montants_corriges"]))
    c5.metric("Clients unifiés", f"{rapport['clients_variantes']} → {rapport['clients_uniques']}")

    with st.expander("Détail : valeurs manquantes, statuts et noms de clients"):
        gauche, droite = st.columns(2)
        with gauche:
            st.markdown("**Valeurs manquantes traitées**")
            for colonne, message in rapport["valeurs_manquantes_traitees"].items():
                st.markdown(f"- `{colonne}` : {message}")
            st.markdown(f"- `statut` : {nombre(rapport['statuts_harmonises'])} écritures harmonisées, "
                        f"dont {rapport['statuts_corriges']} incohérentes avec les dates corrigées")
        with droite:
            st.markdown("**Noms de clients regroupés**")
            correspondance = pd.DataFrame(list(rapport["correspondance_clients"].items()),
                                          columns=["Écrit dans le fichier", "Devenu"])
            st.dataframe(correspondance, hide_index=True, height=240, width="stretch")

    # Avant / après sur les MÊMES factures, pour voir l'effet du nettoyage
    exemple = brut.head(6)
    numeros = exemple["numero_facture"].map(normaliser_numero)
    apres = df.set_index("numero_facture").reindex(numeros.dropna().unique()).dropna(how="all")
    st.markdown("**Avant** (fichier brut, 6 premières lignes)")
    st.dataframe(exemple, hide_index=True, width="stretch")
    st.markdown("**Après** (les mêmes factures, nettoyées)")
    st.dataframe(apres.reset_index()[brut.columns.intersection(df.columns)], hide_index=True,
                 width="stretch", column_config=format_dates())

# ----- 2. Vue d'ensemble -----
with onglets[1]:
    if filtre_actif:
        st.caption(f"🔎 Filtre actif : {nombre(len(vue))} factures sur {nombre(len(df))}.")
    k1, k2, k3, k4, k5 = st.columns(5)
    neutre = dict(delta_color="off", delta_arrow="off")       # sous-titre gris, sans flèche
    k1.metric("CA HT", euros_court(kpis["ca_total"]),
              f"{nombre(kpis['nb_factures'])} factures", **neutre,
              help=f"{euros(kpis['ca_total'])} HT, {kpis['nb_clients']} clients")
    k2.metric("Encours TTC", euros_court(kpis["encours_ttc"]), "reste à encaisser", **neutre,
              help=f"{euros(kpis['encours_ttc'])} TTC non encore payés (en attente + en retard)")
    k3.metric("En retard", nombre(kpis["en_retard"]["nombre"]),
              f"{euros_court(kpis['en_retard']['montant_ttc'])} TTC", delta_color="inverse",
              delta_arrow="off", help="Factures non payées dont l'échéance est passée")
    delai = kpis["delai_moyen_paiement"]
    k4.metric("Délai de paiement", f"{nombre(delai, 1)} j" if delai is not None else "—",
              "en moyenne", **neutre, help="Jours entre la date de facture et le paiement")
    k5.metric("Payées à l'heure", pourcent(kpis["taux_a_l_heure"]), "des factures payées", **neutre,
              help="Part des factures payées au plus tard à leur échéance")

    if vue.empty:
        st.info("Aucune facture ne correspond aux filtres.")
    else:
        g1, g2 = st.columns([3, 2])
        with g1:
            st.subheader("Chiffre d'affaires HT par mois")
            ca_mois = kpis["ca_par_mois"].copy()
            ca_mois["libelle"] = [f"{MOIS_COURTS[d.month - 1]} {d:%y}" for d in ca_mois["mois"]]
            fig = px.bar(ca_mois, x="libelle", y="ca_ht")
            fig.update_traces(marker_color=MARINE, hovertemplate="%{x}<br>%{y:,.0f} € HT<extra></extra>")
            fig.update_yaxes(ticksuffix=" €")
            afficher_graphique(fig)
        with g2:
            st.subheader("Répartition par statut")
            fig = px.bar(kpis["repartition_statut"], x="nb_factures", y="statut", orientation="h",
                         color="statut", color_discrete_map=COULEURS_STATUT, text="nb_factures",
                         custom_data=["montant_ht"])
            fig.update_traces(hovertemplate="%{y} : %{x} factures<br>%{customdata[0]:,.0f} € HT<extra></extra>",
                              textposition="outside", cliponaxis=False)
            fig.update_yaxes(categoryorder="total ascending")
            fig.update_xaxes(range=[0, kpis["repartition_statut"]["nb_factures"].max() * 1.2])
            afficher_graphique(fig)

# ----- 3. Retards -----
with onglets[2]:
    balance = kpis["balance_agee"]
    plus_90 = balance.set_index("tranche").loc["> 90 j", "montant_ttc"]
    r1, r2, r3 = st.columns(3)
    r1.metric("Montant en retard TTC", euros(kpis["en_retard"]["montant_ttc"]),
              f"{nombre(kpis['en_retard']['nombre'])} factures", delta_color="off", delta_arrow="off")
    r2.metric("Dont retard > 90 jours", euros(plus_90),
              "risque d'impayé élevé", delta_color="inverse", delta_arrow="off")
    r3.metric("Pas encore échu TTC", euros(balance.set_index("tranche").loc["Non échue", "montant_ttc"]),
              "à surveiller", delta_color="off", delta_arrow="off")

    g1, g2 = st.columns([2, 3])
    with g1:
        st.subheader("Balance âgée des impayés")
        st.caption("Montant TTC non payé, par ancienneté du retard.")
        fig = px.bar(balance, x="tranche", y="montant_ttc", color="tranche",
                     color_discrete_map=COULEURS_TRANCHE, custom_data=["nb_factures"])
        fig.update_traces(hovertemplate="%{x}<br>%{y:,.0f} € TTC · %{customdata[0]} factures<extra></extra>")
        fig.update_yaxes(ticksuffix=" €")
        afficher_graphique(fig, 380)
    with g2:
        st.subheader("Clients à relancer en priorité")
        st.caption("Les 10 clients qui doivent le plus d'argent en retard.")
        relance = kpis["clients_a_relancer"].round({"montant_du_ttc": 0})
        st.dataframe(
            relance, hide_index=True, width="stretch", height=380,
            column_config={
                "client": "Client",
                "montant_du_ttc": st.column_config.ProgressColumn(
                    "Dû en retard (€ TTC)", format="localized", min_value=0,
                    max_value=float(relance["montant_du_ttc"].max()) if len(relance) else 1.0),
                "nb_factures": "Factures",
                "retard_max_jours": st.column_config.NumberColumn("Retard max", format="%d j"),
                "retard_moyen_jours": st.column_config.NumberColumn("Retard moyen", format="%d j"),
            })

    st.subheader("Factures en retard")
    en_retard = (vue[vue["statut"] == "en retard"]
                 .sort_values("jours_retard", ascending=False)
                 [["numero_facture", "client", "date_facture", "date_echeance", "montant_ttc", "jours_retard"]])
    st.dataframe(en_retard, hide_index=True, width="stretch", height=300,
                 column_config=format_dates() | {
                     "montant_ttc": colonne_euros("Montant TTC"),
                     "jours_retard": st.column_config.NumberColumn("Jours de retard", format="%d j")})

# ----- 4. Clients -----
with onglets[3]:
    st.subheader("Top 10 clients (CA HT)")
    top = kpis["top_clients"].sort_values("ca_ht")
    fig = px.bar(top, x="ca_ht", y="client", orientation="h", custom_data=["nb_factures", "part_ca"])
    fig.update_traces(marker_color=MARINE,
                      hovertemplate="%{y}<br>%{x:,.0f} € HT · %{customdata[0]} factures"
                                    "<br>%{customdata[1]:.1%} du CA<extra></extra>")
    fig.update_xaxes(ticksuffix=" €")
    afficher_graphique(fig, 380)

    st.subheader("Fiche de chaque client")
    st.caption("Cliquez sur un en-tête de colonne pour trier (ex. : « Payées à l'heure » pour voir les mauvais payeurs).")
    st.dataframe(
        kpis["synthese_clients"].round({"ca_ht": 0, "encours_ttc": 0, "montant_en_retard_ttc": 0}),
        hide_index=True, width="stretch", height=420,
        column_config={
            "client": "Client",
            "ca_ht": colonne_euros("CA HT"),
            "nb_factures": "Factures",
            "encours_ttc": colonne_euros("Encours TTC"),
            "montant_en_retard_ttc": colonne_euros("Dont en retard"),
            "delai_moyen_jours": st.column_config.NumberColumn("Délai moyen", format="%.0f j"),
            "taux_a_l_heure": st.column_config.ProgressColumn(
                "Payées à l'heure", format="percent", min_value=0, max_value=1),
        })

# ----- 5. Prédictions -----
with onglets[4]:
    pred = predire(contenu, nom, date_ref)
    st.caption(f"📅 Situation au **{pred['ref']:%d/%m/%Y}** (dernière date connue du fichier). "
               "Calculé sur toutes les factures : les filtres de gauche ne s'appliquent pas ici.")

    # --- Trésorerie ---
    st.subheader("💶 Encaissements attendus sur 12 semaines")
    treso = pred["tresorerie"]
    attendu_4, attendu_12 = treso["montant_ttc"].head(4).sum(), treso["montant_ttc"].sum()
    neutre = dict(delta_color="off", delta_arrow="off")
    t1, t2, t3 = st.columns(3)
    t1.metric("Attendu sous 4 semaines", euros_court(attendu_4), "TTC", **neutre, help=euros(attendu_4))
    t2.metric("Attendu sous 12 semaines", euros_court(attendu_12),
              f"sur {euros_court(pred['encours'])} d'encours", **neutre, help=euros(attendu_12))
    ecart = pred["selon_echeances"] - attendu_12
    t3.metric("Écart avec les échéances", euros_court(ecart), "que les échéances promettent en trop",
              delta_color="off", delta_arrow="off",
              help="Si on croyait les dates d'échéance, on attendrait ce montant en plus sur 12 semaines. "
                   "C'est surtout l'argent des litiges et des gros retards.")

    treso = treso.assign(libelle=treso["debut"].dt.strftime("%d/%m"),
                         periode=treso["debut"].dt.strftime("%d/%m") + " au " + treso["fin"].dt.strftime("%d/%m"))
    fig = px.bar(treso, x="libelle", y="montant_ttc", custom_data=["periode", "semaine"])
    fig.update_traces(marker_color=MARINE,
                      hovertemplate="Semaine %{customdata[1]} · du %{customdata[0]}"
                                    "<br>%{y:,.0f} € TTC attendus<extra></extra>")
    fig.update_yaxes(ticksuffix=" €")
    st.caption("Chaque barre = 7 jours, à partir de la date indiquée. Montants TTC.")
    afficher_graphique(fig, 320)

    bt = pred["backtest"]
    with st.expander("🧪 Est-ce fiable ? Test sur le passé"):
        if bt.empty:
            st.info("Pas assez d'historique dans ce fichier pour tester la prévision (il faut ~9 mois).")
        else:
            resume = resume_backtest(bt).reset_index()
            st.markdown(f"On s'est replacé à **{bt['date_reference'].nunique()} dates passées**, on a prévu les "
                        "12 semaines suivantes avec ce qu'on savait ce jour-là, puis comparé au réel. "
                        "La méthode affichée est la **V2 probabiliste** : elle regarde comment chaque client "
                        "a payé ses factures passées qui avaient déjà le même retard.")
            st.dataframe(resume, hide_index=True, width="stretch", column_config={
                "methode": "Méthode",
                "erreur_4s": st.column_config.NumberColumn("Erreur sur 4 semaines", format="percent"),
                "erreur_12s": st.column_config.NumberColumn("Erreur sur 12 semaines", format="percent"),
                "erreur_hebdo": colonne_euros("Erreur moyenne par semaine"),
            })

    # --- Risque de retard ---
    st.subheader("⚠️ Factures pas encore échues : risque de retard")
    risques = pred["risques"]
    if clients:
        risques = risques[risques["client"].isin(clients)]
    eleve = risques[risques["niveau"].str.contains("Élevé")]
    p1, p2, p3 = st.columns(3)
    p1.metric("Factures à venir", nombre(len(risques)), f"{euros_court(risques['montant_ttc'].sum())} TTC", **neutre)
    p2.metric("Risque élevé", nombre(len(eleve)), f"{euros_court(eleve['montant_ttc'].sum())} TTC",
              delta_color="inverse", delta_arrow="off", help="Probabilité de retard ≥ 70 %")
    p3.metric("Part à risque élevé", pourcent(eleve["montant_ttc"].sum() / max(risques["montant_ttc"].sum(), 1)),
              "du montant à venir", **neutre)
    st.caption("Risque = règle métier V1 (part des factures passées du client payées en retard). "
               "Le modèle V2 a été testé et ne fait pas mieux : on garde la règle la plus simple. "
               "Idée : relancer dès maintenant les factures à risque élevé, avant l'échéance.")
    st.dataframe(risques, hide_index=True, width="stretch", height=380, column_config={
        "numero_facture": "Facture",
        "client": "Client",
        "date_echeance": st.column_config.DateColumn("Échéance", format="DD/MM/YYYY"),
        "montant_ttc": colonne_euros("Montant TTC"),
        "risque": st.column_config.ProgressColumn("Risque de retard", format="percent", min_value=0, max_value=1),
        "niveau": "Niveau",
        "pourquoi": "Pourquoi",
    })

# ----- 6. Assistant -----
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


with onglets[5]:
    ctx_ia, base_doc = contexte_assistant(contenu, nom, date_ref)
    avec_ia = ia_disponible()
    if avec_ia:
        avec_ia = st.toggle(f"Reformuler avec l'IA locale ({MODELE})", value=True,
                            help="Plus naturel, mais 7 à 25 s par réponse sans carte graphique. "
                                 "Les chiffres restent ceux du tableau de bord : un garde-fou rejette tout chiffre inventé.")
    else:
        st.info("⚡ **Version légère : réponses sans IA.** Les chiffres viennent directement du tableau de bord. "
                "(Le modèle local Ollama n'est pas disponible ici.)")
    st.caption("Je ne calcule jamais moi-même : je choisis le bon calcul du tableau de bord, puis je l'explique.")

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

    for q, r in reversed(historique[-10:]):           # la plus récente en haut
        with st.chat_message("user"):
            st.markdown(q)
        with st.chat_message("assistant"):
            afficher_reponse(r)
    if historique and st.button("Effacer la discussion"):
        st.session_state["discussion"] = []
        st.rerun()

# ----- 7. Calculateur de gain -----
with onglets[6]:
    st.subheader("💶 Combien PME Copilot vous fait gagner ?")
    st.caption("Estimation, pas une promesse : toutes les hypothèses sont modifiables ci-dessous.")
    e1, e2 = st.columns(2)
    heures = e1.number_input("Heures par mois passées sur les factures", min_value=0.0, max_value=500.0,
                             value=20.0, step=1.0, help="Saisie, nettoyage du fichier, relances, tableaux, prévisions")
    cout = e2.number_input("Coût horaire chargé (€/h)", min_value=0.0, max_value=300.0, value=35.0, step=1.0,
                           help="Salaire + charges, ramené à l'heure (≈ 35 € pour un assistant comptable)")

    hyp = Hypotheses()
    with st.expander("⚙️ Hypothèses (modifiables)"):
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
        m1, m2, m3 = st.columns(3)
        m1.metric("Temps gagné", f"{nombre(g['heures_mois'], 1)} h/mois",
                  f"{nombre(g['jours_an'], 1)} jours par an", **neutre)
        m2.metric("Économie sur le temps", euros_court(g["euros_an"]), "par an", **neutre,
                  help=f"{nombre(g['heures_an'], 1)} h × {nombre(cout)} €/h")
        m3.metric("Gain de trésorerie", euros_court(g["gain_tresorerie_an"]), "par an (estimation prudente)",
                  **neutre, help=f"{euros(kpis['en_retard']['montant_ttc'])} en retard × "
                                 f"{pourcent(hyp.baisse_retards)} × {nombre(hyp.taux_financement * 100, 1)} %")
        st.markdown(f'<div class="chiffre-cle">≈ <b>{euros(g["total_an"])} par an</b> : '
                    f'{nombre(g["heures_mois"], 1)} h libérées chaque mois '
                    f'({pourcent(g["part_du_temps"])} du temps passé sur les factures).</div>',
                    unsafe_allow_html=True)
        st.dataframe(g["detail"], hide_index=True, width="stretch", column_config={
            "tache": "Tâche",
            "heures_avant": st.column_config.NumberColumn("Heures / mois", format="%.1f h"),
            "part_automatisee": st.column_config.ProgressColumn("Faite par l'outil", format="percent",
                                                                min_value=0, max_value=1),
            "heures_economisees": st.column_config.NumberColumn("Heures gagnées", format="%.1f h"),
        })

# ----- 8. Données & export -----
with onglets[7]:
    st.markdown("CSV au format **Power BI français** : séparateur `;`, virgule décimale, UTF-8. "
                "Colonnes ajoutées : `annee`, `mois`, `montant_ttc`, `jours_retard`, `est_en_retard`.")
    b1, b2 = st.columns(2)
    b1.download_button("⬇️ Télécharger tout le fichier nettoyé", data=to_powerbi_csv(df),
                       file_name="factures_propres.csv", mime="text/csv", type="primary", width="stretch")
    b2.download_button(f"⬇️ Télécharger la sélection ({nombre(len(vue))} factures)",
                       data=to_powerbi_csv(vue), file_name="factures_selection.csv",
                       mime="text/csv", width="stretch", disabled=not filtre_actif)
    st.dataframe(vue, hide_index=True, width="stretch", height=420, column_config=format_dates())
