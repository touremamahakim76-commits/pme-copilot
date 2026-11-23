"""Tests du calculateur de gain (brique 7), avec un exemple chiffré vérifiable à la main."""

import pytest

from src.gain import Hypotheses, calculer_gain


def test_exemple_chiffre():
    """20 h/mois à 35 €/h, hypothèses par défaut :
    nettoyage 8 h × 80 % = 6,4 h · relances 5 h × 60 % = 3 h · reporting 5 h × 90 % = 4,5 h
    · prévision 2 h × 50 % = 1 h  ->  14,9 h/mois, 178,8 h/an, 6 258 €/an.
    Trésorerie (démo au 31/10/2026) : 679 814,71 € en retard × 10 % × 5 % = 3 399,07 €/an."""
    g = calculer_gain(20, 35, montant_en_retard=679_814.71)
    assert g["detail"]["heures_economisees"].tolist() == [6.4, 3.0, 4.5, 1.0]
    assert g["heures_mois"] == 14.9 and g["heures_an"] == 178.8
    assert g["jours_an"] == 25.5                                   # 178,8 h / 7 h
    assert g["euros_mois"] == 521.5 and g["euros_an"] == 6258.0
    assert g["gain_tresorerie_an"] == 3399.07
    assert g["total_an"] == 9657.07
    assert g["part_du_temps"] == 0.745


def test_hypotheses_modifiables():
    hyp = Hypotheses()
    hyp.automatisation["relances"] = 1.0                           # tout automatisé
    hyp.taux_financement = 0
    g = calculer_gain(20, 35, hyp, montant_en_retard=100_000)
    assert g["heures_mois"] == 16.9 and g["gain_tresorerie_an"] == 0


def test_repartition_ramenee_a_100_pourcent():
    hyp = Hypotheses(repartition={"nettoyage": 2, "relances": 2, "reporting": 0, "prevision": 0})
    g = calculer_gain(10, 10, hyp)
    assert g["detail"]["heures_avant"].tolist() == [5.0, 5.0, 0.0, 0.0]


def test_zero_heure_zero_gain():
    g = calculer_gain(0, 35)
    assert g["heures_mois"] == 0 and g["euros_an"] == 0 and g["part_du_temps"] == 0


@pytest.mark.parametrize("args", [(-1, 35), (10, -5)])
def test_valeurs_negatives_refusees(args):
    with pytest.raises(ValueError):
        calculer_gain(*args)


def test_taux_hors_limites_refuse():
    hyp = Hypotheses()
    hyp.automatisation["reporting"] = 1.5
    with pytest.raises(ValueError):
        calculer_gain(10, 35, hyp)
