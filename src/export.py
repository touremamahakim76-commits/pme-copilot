"""Export du fichier nettoyé au format compatible Power BI (paramètres français).

- séparateur ";"         (la virgule sert déjà aux décimales en français)
- virgule décimale       (1250,5 et non 1250.5)
- dates AAAA-MM-JJ       (format reconnu sans ambiguïté par Power BI)
- encodage UTF-8 avec BOM (les accents s'affichent bien dans Power BI et Excel)

Usage en ligne de commande : python -m src.export
-> génère data/factures_propres.csv à partir des données de démo.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.cleaning import clean_invoices, load_invoices
from src.kpis import add_columns

DOSSIER_DATA = Path(__file__).resolve().parent.parent / "data"
FICHIER_DEMO = DOSSIER_DATA / "factures_btp_demo.csv"
FICHIER_PROPRE = DOSSIER_DATA / "factures_propres.csv"


def to_powerbi_csv(df: pd.DataFrame) -> bytes:
    """Transforme le DataFrame en CSV prêt pour Power BI (en octets)."""
    texte = df.to_csv(sep=";", decimal=",", index=False, date_format="%Y-%m-%d")
    return texte.encode("utf-8-sig")


def export_demo(chemin: Path = FICHIER_PROPRE, date_reference=None) -> Path:
    """Nettoie les données de démo, ajoute les colonnes Power BI et écrit le CSV."""
    df_propre, _ = clean_invoices(load_invoices(FICHIER_DEMO), date_reference)
    chemin.write_bytes(to_powerbi_csv(add_columns(df_propre, date_reference)))
    return chemin


if __name__ == "__main__":
    print(f"Fichier écrit : {export_demo()}")
