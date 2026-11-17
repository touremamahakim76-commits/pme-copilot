"""Affiche les valeurs que les mesures DAX doivent donner dans Power BI.

Usage : python scripts/controle_powerbi.py

Le script relit data/factures_propres.csv EXACTEMENT comme Power BI
(séparateur ";", virgule décimale) et recalcule chaque mesure avec les
fonctions Python de src/kpis.py. Si Power BI affiche la même chose,
le modèle Power BI est juste : c'est une "réconciliation".
"""

import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from src.kpis import (  # noqa: E402  (import après la ligne sys.path)
    ca_total, delai_moyen_paiement, encours, factures_en_retard, taux_paiement_a_l_heure,
)

FICHIER = RACINE / "data" / "factures_propres.csv"


def lire_comme_power_bi(chemin: Path) -> pd.DataFrame:
    df = pd.read_csv(chemin, sep=";", decimal=",", encoding="utf-8-sig",
                     parse_dates=["date_facture", "date_echeance", "date_paiement"])
    df["jours_retard"] = df["jours_retard"].astype("Int64")
    return df


def valeurs_attendues(df: pd.DataFrame) -> dict:
    retard = factures_en_retard(df)
    enc = encours(df)
    return {
        "CA HT": ca_total(df),
        "CA TTC": round(float(df["montant_ttc"].sum()), 2),
        "Nb factures": len(df),
        "Nb clients": df["client"].nunique(),
        "Encours TTC": enc,
        "Montant en retard TTC": retard["montant_ttc"],
        "Nb factures en retard": retard["nombre"],
        "Part encours en retard": round(retard["montant_ttc"] / enc, 4) if enc else None,
        "Retard plus de 90 j TTC": round(float(df.loc[df["tranche_retard"] == "> 90 j", "montant_ttc"].sum()), 2),
        "Délai moyen paiement (j)": delai_moyen_paiement(df),
        "Taux payées à l'heure": taux_paiement_a_l_heure(df),
    }


def format_fr(valeur, mesure: str = "") -> str:
    if valeur is None:
        return "(vide)"
    if mesure.startswith(("Part", "Taux")):           # ratios -> pourcentage, comme dans Power BI
        return f"{valeur * 100:.1f} %".replace(".", ",")
    if isinstance(valeur, float):
        return f"{valeur:,.2f}".replace(",", " ").replace(".", ",")
    return f"{valeur:,}".replace(",", " ")


if __name__ == "__main__":
    if not FICHIER.exists():
        sys.exit("Fichier absent : lancez d'abord  python -m src.export")
    print(f"Valeurs attendues dans Power BI pour {FICHIER.name} :\n")
    for mesure, valeur in valeurs_attendues(lire_comme_power_bi(FICHIER)).items():
        print(f"  {mesure:<28} {format_fr(valeur, mesure):>16}")
