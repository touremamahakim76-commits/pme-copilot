"""Export du fichier nettoyé au format compatible Power BI (paramètres français).

- séparateur ";"         (la virgule sert déjà aux décimales en français)
- virgule décimale       (1250,5 et non 1250.5)
- dates AAAA-MM-JJ       (format reconnu sans ambiguïté par Power BI)
- encodage UTF-8 avec BOM (les accents s'affichent bien dans Power BI et Excel)

Usage en ligne de commande : python -m src.export
-> génère data/factures_propres.csv à partir des données de démo, retards au 31/10/2026.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.cleaning import clean_invoices, load_invoices
from src.kpis import add_columns

DOSSIER_DATA = Path(__file__).resolve().parent.parent / "data"
FICHIER_DEMO = DOSSIER_DATA / "factures_btp_demo.csv"
FICHIER_PROPRE = DOSSIER_DATA / "factures_propres.csv"

# Date de référence FIXE de la démo : la date de l'export du fichier (dernière date connue).
# Les retards de la démo sont calculés à cette date PARTOUT (appli, Power BI, assistant, API,
# scripts, tests) : les chiffres ne changent plus selon le jour où on ouvre l'appli.
# Seul un fichier importé par l'utilisateur est calculé à la date du jour.
DATE_REFERENCE_DEMO = "2026-10-31"


def to_powerbi_csv(df: pd.DataFrame) -> bytes:
    """Transforme le DataFrame en CSV prêt pour Power BI (en octets)."""
    texte = df.to_csv(sep=";", decimal=",", index=False, date_format="%Y-%m-%d")
    return texte.encode("utf-8-sig")


def charger_demo(enrichi: bool = False, date_reference: str = DATE_REFERENCE_DEMO):
    """Données de démo nettoyées à la date de référence fixe : (df, rapport).
    enrichi=True ajoute les colonnes de kpis.add_columns (montant TTC, jours de retard…)."""
    df, rapport = clean_invoices(load_invoices(FICHIER_DEMO), date_reference)
    return (add_columns(df, date_reference) if enrichi else df), rapport


def export_demo(chemin: Path = FICHIER_PROPRE, date_reference: str = DATE_REFERENCE_DEMO) -> Path:
    """Nettoie les données de démo, ajoute les colonnes Power BI et écrit le CSV."""
    df, _ = charger_demo(enrichi=True, date_reference=date_reference)
    chemin.write_bytes(to_powerbi_csv(df))
    return chemin


if __name__ == "__main__":
    print(f"Fichier écrit : {export_demo()}")
