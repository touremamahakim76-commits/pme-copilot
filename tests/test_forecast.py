"""Tests de la prévision de trésorerie : factures ouvertes, 3 méthodes, absence de fuite, backtest."""

import numpy as np
import pandas as pd
import pytest

from src.cleaning import clean_invoices, load_invoices
from src.export import FICHIER_DEMO
from src.forecast import (
    backtest, factures_ouvertes, historique_delais, prevoir, repartition, resume_backtest,
)

REF = pd.Timestamp("2026-06-30")


def factures(*lignes):
    """(numero, client, facture, echeance, paiement), montant 1 000 € HT, TVA 20 % -> 1 200 € TTC."""
    df = pd.DataFrame(lignes, columns=["numero_facture", "client", "date_facture", "date_echeance", "date_paiement"])
    for c in ["date_facture", "date_echeance", "date_paiement"]:
        df[c] = pd.to_datetime(df[c])
    df["montant_ht"], df["tva"] = 1000.0, 20.0
    df["statut"] = np.where(df["date_paiement"].notna(), "payée", "en attente")
    return df


def client_avec_historique(*cibles):
    """Client X : 5 factures payées à échéance -5, 0, +10, +20, +30 jours, et 1 litige jamais payé."""
    ech = pd.Timestamp("2026-01-31")
    passe = [(f"H{i}", "X", "2026-01-01", ech, ech + pd.Timedelta(days=d))
             for i, d in enumerate([-5, 0, 10, 20, 30])]
    passe.append(("LITIGE", "X", "2026-01-01", ech, None))
    return factures(*passe, *cibles)


@pytest.fixture(scope="module")
def demo():
    df, _ = clean_invoices(load_invoices(FICHIER_DEMO))
    return df


def test_factures_ouvertes_a_la_date_de_reference():
    df = factures(
        ("A", "X", "2026-05-01", "2026-05-31", "2026-06-10"),   # payée avant -> fermée
        ("B", "X", "2026-05-01", "2026-05-31", "2026-07-10"),   # payée APRÈS ref -> ouverte ce jour-là
        ("C", "X", "2026-06-01", "2026-07-01", None),           # impayée -> ouverte
        ("D", "X", "2026-07-05", "2026-08-04", None),           # émise après ref -> inconnue
    )
    assert factures_ouvertes(df, REF)["numero_facture"].tolist() == ["B", "C"]
    assert factures_ouvertes(df, REF)["montant_ttc"].iloc[0] == 1200


def test_historique_compte_les_litiges_comme_jamais_payes():
    delais = historique_delais(client_avec_historique(), REF)["delai"]
    assert sorted(delais[np.isfinite(delais)]) == [-5, 0, 10, 20, 30]
    assert np.isinf(delais).sum() == 1


def test_v0_et_v1_sur_une_facture_pas_encore_echue():
    # échéance dans 10 jours ; retard moyen du client = (-5+0+10+20+30)/5 = 11 jours
    df = client_avec_historique(("F", "X", "2026-06-10", "2026-07-10", None))
    assert repartition(df, REF, "V0").loc["F", 2] == 1200      # J+10 -> semaine 2
    assert repartition(df, REF, "V1").loc["F", 3] == 1200      # J+21 -> semaine 3


def test_v2_ne_garde_que_les_cas_comparables():
    # Facture déjà en retard de 15 jours : parmi les précédents, seuls +20, +30 et le litige
    # étaient encore impayés à J+15 -> 1/3 en semaine 1 (J+5), 1/3 en semaine 3 (J+15), 1/3 jamais
    df = client_avec_historique(("F", "X", "2026-05-16", "2026-06-15", None))
    ligne = repartition(df, REF, "V2").loc["F"]
    assert ligne[1] == pytest.approx(400) and ligne[3] == pytest.approx(400)
    assert ligne.sum() == pytest.approx(800)                    # le dernier tiers ne rentre jamais


def test_une_facture_ne_rapporte_jamais_plus_que_son_montant(demo):
    ouvertes = factures_ouvertes(demo, REF).set_index("numero_facture")["montant_ttc"]
    for methode in ["V0", "V1", "V2"]:
        r = repartition(demo, REF, methode)
        assert (r >= 0).all().all()
        assert (r.sum(axis=1) <= ouvertes + 0.05).all()


def test_pas_de_fuite_le_futur_ne_change_pas_la_prevision(demo):
    futur = demo.copy()
    apres = futur["date_paiement"] > REF
    futur.loc[apres, "date_paiement"] += pd.Timedelta(days=60)            # on change l'avenir
    for methode in ["V0", "V1", "V2"]:
        pd.testing.assert_frame_equal(prevoir(demo, REF, methode), prevoir(futur, REF, methode))


def test_prevision_douze_semaines_consecutives(demo):
    p = prevoir(demo)
    assert p["semaine"].tolist() == list(range(1, 13))
    assert (p["debut"].diff().dropna() == pd.Timedelta(days=7)).all()


def test_backtest_v2_bat_les_methodes_simples(demo):
    resume = resume_backtest(backtest(demo))
    v0, v1, v2 = resume.iloc[0], resume.iloc[1], resume.iloc[2]
    assert v2["erreur_12s"] < v1["erreur_12s"] and v2["erreur_12s"] < v0["erreur_12s"]
    assert v2["erreur_hebdo"] < v1["erreur_hebdo"]
    assert v2["erreur_12s"] < 0.10                                        # garde-fou : < 10 % d'erreur
