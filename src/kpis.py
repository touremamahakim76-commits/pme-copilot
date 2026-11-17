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


def compute_kpis(df: pd.DataFrame) -> dict:
    """Tous les indicateurs d'un coup (pratique pour l'interface et, plus tard, l'API)."""
    return {
        "ca_total": ca_total(df),
        "nb_factures": int(len(df)),
        "nb_clients": int(df["client"].nunique()),
        "en_retard": factures_en_retard(df),
        "delai_moyen_paiement": delai_moyen_paiement(df),
        "ca_par_mois": ca_par_mois(df),
        "top_clients": top_clients(df),
        "repartition_statut": repartition_statut(df),
    }
