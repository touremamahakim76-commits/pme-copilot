"""Tests des indicateurs et de l'export Power BI."""

import pandas as pd
import pytest

from src.cleaning import clean_invoices
from src.export import to_powerbi_csv
from src.kpis import (
    TRANCHES_RETARD, add_columns, balance_agee, clients_a_relancer, compute_kpis, encours,
    filtrer, synthese_clients, taux_paiement_a_l_heure, tranche_retard,
)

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
    assert df["tranche_retard"].tolist() == ["Payée", "Payée", "31-60 j"]
    assert df["ordre_tranche"].tolist() == [0, 0, 3]


def test_export_csv_format_francais():
    texte = to_powerbi_csv(petit_jeu()).decode("utf-8-sig")
    entete, premiere = texte.splitlines()[:2]
    assert entete.startswith("numero_facture;client;date_facture")
    assert "2025-11-01" in premiere          # dates ISO
    assert ";1000,0;" in premiere            # virgule décimale


# ---------- Brique 2 : filtres, encours, balance âgée ----------

def test_filtre_par_periode_client_et_statut():
    df = petit_jeu()
    assert len(filtrer(df, debut="2025-12-01")) == 1                    # seule F3
    assert len(filtrer(df, fin="2025-11-30")) == 2                      # F1 et F2
    assert set(filtrer(df, clients=["B"])["numero_facture"]) == {"F2", "F3"}
    assert len(filtrer(df, statuts=["en retard"])) == 1
    assert len(filtrer(df, clients=[])) == 3                            # liste vide = pas de filtre


def test_encours_et_taux_a_l_heure():
    df = petit_jeu()
    assert encours(df) == 2400.0                       # seule F3 n'est pas payée
    assert taux_paiement_a_l_heure(df) == 0.5          # F1 à l'heure, F2 en retard


@pytest.mark.parametrize("jours, attendu", [
    (0, "Non échue"), (1, "1-30 j"), (30, "1-30 j"), (31, "31-60 j"),
    (90, "61-90 j"), (91, "> 90 j"), (None, "Non échue"),
])
def test_tranches_de_retard(jours, attendu):
    assert tranche_retard(jours) == attendu


def test_balance_agee_toutes_les_tranches_et_seulement_les_impayes():
    balance = balance_agee(petit_jeu())
    assert balance["tranche"].tolist() == TRANCHES_RETARD
    assert balance["nb_factures"].sum() == 1           # les factures payées sont exclues
    assert balance.set_index("tranche").loc["31-60 j", "montant_ttc"] == 2400.0   # 45 jours


def test_clients_a_relancer():
    top = clients_a_relancer(petit_jeu())
    assert top.iloc[0].to_dict() == {"client": "B", "montant_du_ttc": 2400.0, "nb_factures": 1,
                                     "retard_max_jours": 45, "retard_moyen_jours": 45}


def test_kpis_sur_selection_vide_ne_plantent_pas():
    k = compute_kpis(filtrer(petit_jeu(), clients=["inconnu"]))
    assert k["ca_total"] == 0
    assert k["taux_a_l_heure"] is None
    assert k["balance_agee"]["nb_factures"].sum() == 0
    assert k["clients_a_relancer"].empty


def test_synthese_clients():
    synthese = synthese_clients(petit_jeu()).set_index("client")
    assert synthese.index.tolist() == ["B", "A"]                       # trié par CA
    assert synthese.loc["B", "nb_factures"] == 2
    assert synthese.loc["B", "encours_ttc"] == 2400.0
    assert synthese.loc["B", "taux_a_l_heure"] == 0.0                  # F2 payée en retard
    assert synthese.loc["A", "delai_moyen_jours"] == 20.0
    assert synthese_clients(petit_jeu().iloc[0:0]).empty


def test_csv_relu_comme_power_bi_donne_les_memes_chiffres(tmp_path):
    """Réconciliation : le CSV exporté, relu comme le fait Power BI, redonne les mêmes KPI."""
    from scripts.controle_powerbi import lire_comme_power_bi, valeurs_attendues

    df = petit_jeu()
    chemin = tmp_path / "factures_propres.csv"
    chemin.write_bytes(to_powerbi_csv(df))
    relu = valeurs_attendues(lire_comme_power_bi(chemin))
    assert relu["CA HT"] == compute_kpis(df)["ca_total"]
    assert relu["Encours TTC"] == encours(df)
    assert relu["Taux payées à l'heure"] == taux_paiement_a_l_heure(df)
    assert relu["Retard plus de 90 j TTC"] == 0


# ---------- Date fixe de la démo : appli et Power BI affichent les mêmes chiffres ----------

def test_csv_power_bi_a_la_date_fixe_de_la_demo():
    """data/factures_propres.csv (lu par Power BI) doit être celui du 31/10/2026 :
    mêmes retards que l'appli, quel que soit le jour où on lance les tests."""
    import pandas as pd
    from src.export import FICHIER_PROPRE, charger_demo
    csv = pd.read_csv(FICHIER_PROPRE, sep=";", decimal=",", encoding="utf-8-sig")
    demo, _ = charger_demo(enrichi=True)
    assert len(csv) == len(demo) == 1861
    assert int(csv["est_en_retard"].sum()) == int(demo["est_en_retard"].sum()) == 115
    # 679 814,71 € : quelques centimes d'écart possibles (le CSV arrondit chaque ligne)
    assert csv.loc[csv["est_en_retard"] == 1, "montant_ttc"].sum() == pytest.approx(679814.71, abs=0.10)
