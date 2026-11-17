"""Tests des indicateurs et de l'export Power BI."""

import pandas as pd

from src.cleaning import clean_invoices
from src.export import to_powerbi_csv
from src.kpis import add_columns, compute_kpis

DATE_REF = "2026-01-15"
COLONNES = ["numero_facture", "client", "date_facture", "date_echeance",
            "date_paiement", "montant_ht", "tva", "statut"]


def petit_jeu():
    lignes = [
        # payée à l'heure (20 jours après la facture)
        ["F1", "A", "2025-11-01", "2025-12-01", "2025-11-21", "1000", "20", "payée"],
        # payée 10 jours après l'échéance (40 jours après la facture)
        ["F2", "B", "2025-11-01", "2025-12-01", "2025-12-11", "500,5", "10", "payée"],
        # non payée, échéance dépassée de 45 jours -> en retard
        ["F3", "B", "2025-12-01", "2025-12-01", "", "2000", "20", ""],
    ]
    df, _ = clean_invoices(pd.DataFrame(lignes, columns=COLONNES), date_reference=DATE_REF)
    return add_columns(df, DATE_REF)


def test_indicateurs_principaux():
    k = compute_kpis(petit_jeu())
    assert k["ca_total"] == 3500.5
    assert k["en_retard"] == {"nombre": 1, "montant_ttc": 2400.0}
    assert k["delai_moyen_paiement"] == 30.0          # (20 + 40) / 2
    assert k["top_clients"].iloc[0]["client"] == "B"


def test_colonnes_power_bi():
    df = petit_jeu().set_index("numero_facture")
    assert df.loc["F2", "montant_ttc"] == 550.55
    assert df["jours_retard"].tolist() == [0, 10, 45]
    assert df["est_en_retard"].tolist() == [0, 0, 1]
    assert df.loc["F1", "annee"] == 2025 and df.loc["F1", "mois"] == 11


def test_export_csv_format_francais():
    texte = to_powerbi_csv(petit_jeu()).decode("utf-8-sig")
    entete, premiere = texte.splitlines()[:2]
    assert entete.startswith("numero_facture;client;date_facture")
    assert "2025-11-01" in premiere          # dates ISO
    assert ";1000,0;" in premiere            # virgule décimale
