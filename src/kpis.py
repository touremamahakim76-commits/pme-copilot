"""Indicateurs (KPI) calculés sur des factures déjà nettoyées.

Toutes les fonctions prennent le DataFrame sorti de clean_invoices
et renvoient des nombres ou des petits tableaux : aucun affichage ici.
"""

from __future__ import annotations

from datetime import date

import pandas as pd


def add_columns(df: pd.DataFrame, date_reference=None) -> pd.DataFrame:
    """Ajoute les colonnes utiles pour le tableau de bord et Power BI.

    - annee, mois        : pour grouper par période
    - montant_ttc        : montant HT + TVA
    - jours_retard       : jours après l'échéance (payée en retard OU encore due) ; 0 si à l'heure
    - est_en_retard      : 1 si la facture n'est pas payée et que l'échéance est passée, sinon 0
    """
    ref = pd.Timestamp(date_reference or date.today()).normalize()
    df = df.copy()
    df["annee"] = df["date_facture"].dt.year
    df["mois"] = df["date_facture"].dt.month
    df["montant_ttc"] = (df["montant_ht"] * (1 + df["tva"] / 100)).round(2)

    # Payée : on compare la date de paiement à l'échéance.
    # Pas encore payée : on compare la date du jour à l'échéance.
    # Payée sans date connue : on ne peut pas savoir -> vide.
    fin = df["date_paiement"].where(df["statut"] == "payée", ref)
    retard = (fin - df["date_echeance"]).dt.days
    df["jours_retard"] = retard.clip(lower=0).astype("Int64")

    df["est_en_retard"] = (df["statut"] == "en retard").astype(int)

    # Tranche de la balance âgée, calculée ici pour que Power BI utilise
    # exactement les mêmes règles que Streamlit (une seule source de vérité).
    df["tranche_retard"] = df["jours_retard"].map(tranche_retard).where(df["statut"] != "payée", "Payée")
    ordre = {"Payée": 0} | {t: i + 1 for i, t in enumerate(TRANCHES_RETARD)}
    df["ordre_tranche"] = df["tranche_retard"].map(ordre).astype(int)   # pour trier dans Power BI
    return df


def ca_total(df: pd.DataFrame) -> float:
    """Chiffre d'affaires total HT (toutes factures émises)."""
    return round(float(df["montant_ht"].sum()), 2)


def ca_par_mois(df: pd.DataFrame) -> pd.DataFrame:
    """CA HT par mois de facturation. Colonnes : mois (1er jour du mois), ca_ht."""
    mois = df["date_facture"].dt.to_period("M").dt.to_timestamp()
    return (df.groupby(mois)["montant_ht"].sum().round(2)
              .rename_axis("mois").reset_index(name="ca_ht"))


def top_clients(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Les n clients qui pèsent le plus dans le CA HT."""
    total = df["montant_ht"].sum()
    top = (df.groupby("client")
             .agg(ca_ht=("montant_ht", "sum"), nb_factures=("numero_facture", "count"))
             .sort_values("ca_ht", ascending=False).head(n).reset_index())
    top["part_ca"] = (top["ca_ht"] / total).round(4) if total else 0.0
    top["ca_ht"] = top["ca_ht"].round(2)
    return top


def factures_en_retard(df: pd.DataFrame) -> dict:
    """Nombre et montant TTC des factures non payées dont l'échéance est passée."""
    retard = df[df["statut"] == "en retard"]
    montant = (retard["montant_ht"] * (1 + retard["tva"] / 100)).sum()
    return {"nombre": int(len(retard)), "montant_ttc": round(float(montant), 2)}


def delai_moyen_paiement(df: pd.DataFrame) -> float | None:
    """Nombre moyen de jours entre la facture et le paiement (factures payées avec date)."""
    payees = df.dropna(subset=["date_paiement"])
    if payees.empty:
        return None
    return round(float((payees["date_paiement"] - payees["date_facture"]).dt.days.mean()), 1)


def repartition_statut(df: pd.DataFrame) -> pd.DataFrame:
    """Nombre de factures et montant HT par statut."""
    return (df.groupby("statut")
              .agg(nb_factures=("numero_facture", "count"), montant_ht=("montant_ht", "sum"))
              .round(2).sort_values("nb_factures", ascending=False).reset_index())


# ---------------------------------------------------------------------------
# Brique 2 : filtres, encours, balance âgée, clients à relancer
# (ces fonctions demandent les colonnes ajoutées par add_columns)
# ---------------------------------------------------------------------------

TRANCHES_RETARD = ["Non échue", "1-30 j", "31-60 j", "61-90 j", "> 90 j"]
STATUTS_ORDRE = ["payée", "en attente", "en retard"]


def filtrer(df: pd.DataFrame, debut=None, fin=None, clients=None, statuts=None) -> pd.DataFrame:
    """Garde les factures émises entre debut et fin (inclus), pour les clients
    et statuts choisis. Un filtre vide (None ou liste vide) = pas de filtre."""
    garde = pd.Series(True, index=df.index)
    if debut is not None:
        garde &= df["date_facture"] >= pd.Timestamp(debut)
    if fin is not None:
        garde &= df["date_facture"] <= pd.Timestamp(fin)
    if clients:
        garde &= df["client"].isin(clients)
    if statuts:
        garde &= df["statut"].isin(statuts)
    return df[garde]


def encours(df: pd.DataFrame) -> float:
    """Encours clients : total TTC des factures pas encore payées (en attente + en retard)."""
    return round(float(df.loc[df["statut"] != "payée", "montant_ttc"].sum()), 2)


def taux_paiement_a_l_heure(df: pd.DataFrame) -> float | None:
    """Part des factures payées (avec date) réglées au plus tard à l'échéance. Entre 0 et 1."""
    payees = df.dropna(subset=["date_paiement"])
    if payees.empty:
        return None
    return round(float((payees["jours_retard"] == 0).mean()), 4)


def tranche_retard(jours) -> str:
    """Range un nombre de jours de retard dans sa tranche (balance âgée)."""
    if pd.isna(jours) or jours <= 0:
        return "Non échue"
    if jours <= 30:
        return "1-30 j"
    if jours <= 60:
        return "31-60 j"
    if jours <= 90:
        return "61-90 j"
    return "> 90 j"


def balance_agee(df: pd.DataFrame) -> pd.DataFrame:
    """Factures NON payées réparties par ancienneté du retard.

    C'est le tableau que regarde un DAF : plus la tranche est ancienne,
    plus le risque de ne jamais être payé est fort.
    Toutes les tranches sont présentes, même vides (graphique stable).
    """
    dues = df[df["statut"] != "payée"]
    tranches = pd.Categorical(dues["jours_retard"].map(tranche_retard),
                              categories=TRANCHES_RETARD, ordered=True)
    resultat = (dues.groupby(tranches, observed=False)
                    .agg(nb_factures=("numero_facture", "count"),
                         montant_ttc=("montant_ttc", "sum"))
                    .rename_axis("tranche").reset_index())
    resultat["tranche"] = resultat["tranche"].astype(str)
    resultat["montant_ttc"] = resultat["montant_ttc"].round(2)
    return resultat


def clients_a_relancer(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Les n clients qui doivent le plus d'argent en retard (TTC)."""
    retard = df[df["statut"] == "en retard"]
    return (retard.groupby("client")
                  .agg(montant_du_ttc=("montant_ttc", "sum"),
                       nb_factures=("numero_facture", "count"),
                       retard_max_jours=("jours_retard", "max"),
                       retard_moyen_jours=("jours_retard", "mean"))
                  .sort_values("montant_du_ttc", ascending=False).head(n)
                  .round({"montant_du_ttc": 2, "retard_moyen_jours": 0})
                  .astype({"retard_max_jours": int, "retard_moyen_jours": int})
                  .reset_index())


def synthese_clients(df: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par client : CA, nombre de factures, encours, délai moyen,
    part des factures payées à l'heure. Trié par CA décroissant."""
    def resume(g: pd.DataFrame) -> pd.Series:
        return pd.Series({
            "ca_ht": round(g["montant_ht"].sum(), 2),
            "nb_factures": len(g),
            "encours_ttc": encours(g),
            "montant_en_retard_ttc": round(g.loc[g["statut"] == "en retard", "montant_ttc"].sum(), 2),
            "delai_moyen_jours": delai_moyen_paiement(g),
            "taux_a_l_heure": taux_paiement_a_l_heure(g),
        })
    if df.empty:
        return pd.DataFrame(columns=["client", "ca_ht", "nb_factures", "encours_ttc",
                                     "montant_en_retard_ttc", "delai_moyen_jours", "taux_a_l_heure"])
    return (df.groupby("client")[df.columns.drop("client")].apply(resume)
              .astype({"nb_factures": int})
              .sort_values("ca_ht", ascending=False).reset_index())


def compute_kpis(df: pd.DataFrame) -> dict:
    """Tous les indicateurs d'un coup (pratique pour l'interface et, plus tard, l'API).

    Si le DataFrame contient les colonnes de add_columns, on ajoute aussi
    les indicateurs de la brique 2 (encours, balance âgée...).
    """
    kpis = {
        "ca_total": ca_total(df),
        "nb_factures": int(len(df)),
        "nb_clients": int(df["client"].nunique()),
        "en_retard": factures_en_retard(df),
        "delai_moyen_paiement": delai_moyen_paiement(df),
        "ca_par_mois": ca_par_mois(df),
        "top_clients": top_clients(df),
        "repartition_statut": repartition_statut(df),
    }
    if "jours_retard" in df.columns:
        kpis |= {
            "encours_ttc": encours(df),
            "taux_a_l_heure": taux_paiement_a_l_heure(df),
            "balance_agee": balance_agee(df),
            "clients_a_relancer": clients_a_relancer(df),
            "synthese_clients": synthese_clients(df),
        }
    return kpis
