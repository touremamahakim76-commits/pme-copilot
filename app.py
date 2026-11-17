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
from src.kpis import add_columns, compute_kpis

MARINE = "#1f3a5f"
GRIS = "#5b6675"
MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin",
               "juil.", "août", "sept.", "oct.", "nov.", "déc."]
COULEURS_STATUT ={"payée": "#0ca30c", "en attente": "#fab219", "en retard": "#d03b3b"}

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
</style>
""", unsafe_allow_html=True)


# ---------- Petites aides d'affichage (format français) ----------

def nombre(x, decimales=0) -> str:
    """8357364.03 -> '8 357 364' (espace insécable)."""
    return f"{x:,.{decimales}f}".replace(",", " ").replace(".", ",")


def euros(x) -> str:
    return f"{nombre(x)} €"


def style_graphique(fig, hauteur=360):
    fig.update_layout(height=hauteur, margin=dict(l=10, r=10, t=10, b=10),
                      plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
                      font=dict(color="#1b2432"), separators=", ",
                      hoverlabel=dict(bgcolor="#ffffff"))
    fig.update_xaxes(showgrid=False, linecolor="#c9d1dc", title=None)
    fig.update_yaxes(gridcolor="#eef1f5", zeroline=False, title=None)
    return fig


# ---------- Traitement (mis en cache : recalculé seulement si le fichier change) ----------

@st.cache_data(show_spinner="Nettoyage en cours…")
def traiter(contenu: bytes, nom_fichier: str, date_ref: str):
    brut = load_invoices(BytesIO(contenu), nom_fichier)
    propre, rapport = clean_invoices(brut, date_ref)
    enrichi = add_columns(propre, date_ref)
    return brut, enrichi, rapport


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

if st.session_state.get("demo") and fichier is None:
    FICHIER_PROPRE.write_bytes(to_powerbi_csv(df))   # fichier prêt pour Power BI (brique 2)

# ---------- 1. Rapport de nettoyage ----------

st.header("1. Rapport de nettoyage")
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
        st.markdown("**Noms de clients regroupés** (exemples)")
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
             width="stretch",
             column_config={c: st.column_config.DateColumn(format="DD/MM/YYYY")
                            for c in ["date_facture", "date_echeance", "date_paiement"]})

# ---------- 2. Tableau de bord ----------

st.header("2. Tableau de bord")
kpis = compute_kpis(df)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Chiffre d'affaires HT", euros(kpis["ca_total"]))
k2.metric("Factures en retard", nombre(kpis["en_retard"]["nombre"]),
          f"{euros(kpis['en_retard']['montant_ttc'])} TTC à relancer", delta_color="inverse")
delai = kpis["delai_moyen_paiement"]
k3.metric("Délai moyen de paiement", f"{nombre(delai, 1)} jours" if delai is not None else "—")
k4.metric("Factures / clients", f"{nombre(kpis['nb_factures'])} / {kpis['nb_clients']}")

g1, g2 = st.columns([3, 2])
with g1:
    st.subheader("Chiffre d'affaires HT par mois")
    ca_mois = kpis["ca_par_mois"].copy()
    ca_mois["libelle"] = [f"{MOIS_COURTS[d.month - 1]} {d:%y}" for d in ca_mois["mois"]]
    fig = px.bar(ca_mois, x="libelle", y="ca_ht")
    fig.update_traces(marker_color=MARINE, hovertemplate="%{x}<br>%{y:,.0f} € HT<extra></extra>")
    fig.update_yaxes(ticksuffix=" €")
    st.plotly_chart(style_graphique(fig), width="stretch")
with g2:
    st.subheader("Répartition par statut")
    statuts = kpis["repartition_statut"]
    fig = px.bar(statuts, x="nb_factures", y="statut", orientation="h", color="statut",
                 color_discrete_map=COULEURS_STATUT, text="nb_factures",
                 custom_data=["montant_ht"])
    fig.update_traces(hovertemplate="%{y} : %{x} factures<br>%{customdata[0]:,.0f} € HT<extra></extra>",
                      textposition="outside", cliponaxis=False)
    fig.update_layout(showlegend=False)
    fig.update_yaxes(categoryorder="total ascending")
    st.plotly_chart(style_graphique(fig), width="stretch")

st.subheader("Top 10 clients (CA HT)")
top = kpis["top_clients"].sort_values("ca_ht")
fig = px.bar(top, x="ca_ht", y="client", orientation="h", custom_data=["nb_factures", "part_ca"])
fig.update_traces(marker_color=MARINE,
                  hovertemplate="%{y}<br>%{x:,.0f} € HT · %{customdata[0]} factures"
                                "<br>%{customdata[1]:.1%} du CA<extra></extra>")
fig.update_xaxes(ticksuffix=" €")
st.plotly_chart(style_graphique(fig, 380), width="stretch")

# ---------- 3. Export ----------

st.header("3. Télécharger le fichier nettoyé")
st.markdown("CSV au format **Power BI français** : séparateur `;`, virgule décimale, UTF-8. "
            "Colonnes ajoutées : `annee`, `mois`, `montant_ttc`, `jours_retard`, `est_en_retard`.")
st.download_button("⬇️ Télécharger factures_propres.csv", data=to_powerbi_csv(df),
                   file_name="factures_propres.csv", mime="text/csv", type="primary")
with st.expander("Aperçu du fichier nettoyé"):
    st.dataframe(df, hide_index=True, width="stretch", height=320)
