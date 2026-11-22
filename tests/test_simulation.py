"""Tests du simulateur « Et si… ? »."""

import pandas as pd
import pytest

from src.cleaning import clean_invoices, load_invoices
from src.export import FICHIER_DEMO
from src.forecast import prevoir
from src.simulation import simuler


@pytest.fixture(scope="module")
def demo():
    df, _ = clean_invoices(load_invoices(FICHIER_DEMO))
    return df


def test_sans_levier_identique_a_la_prevision(demo):
    s = simuler(demo)
    prevu = prevoir(demo, None, "V2")["montant_ttc"].to_numpy()
    assert s["detail"]["base"].round(0).tolist() == s["detail"]["scenario"].round(0).tolist()
    assert s["base_12"] == pytest.approx(prevu.sum(), abs=1)


def test_un_client_paie_tout_cette_semaine(demo):
    s = simuler(demo, clients_qui_paient=["Bâtir Lyon Est"])
    ref = s["ref"]
    from src.forecast import factures_ouvertes
    du = factures_ouvertes(demo, ref).query("client == 'Bâtir Lyon Est'")["montant_ttc"].sum()
    assert s["detail"]["scenario"].iloc[0] >= du                       # tout arrive en semaine 1
    assert s["scenario_12"] > s["base_12"]                             # dont l'argent qu'on n'attendait plus


def test_relancer_plus_tot_avance_l_argent_sans_en_creer(demo):
    s = simuler(demo, semaines_plus_tot=2)
    assert s["scenario_4"] > s["base_4"]
    assert s["scenario_12"] >= s["base_12"] - 1                        # rien ne se perd dans l'horizon
    assert s["scenario_12"] <= s["encours"]


def test_litiges_recuperes_a_partir_de_la_semaine_5(demo):
    s = simuler(demo, part_litiges_recuperee=0.5)
    d = s["detail"]
    assert (d["scenario"].head(4) - d["base"].head(4)).abs().max() < 0.01   # rien avant la semaine 5
    assert s["scenario_12"] > s["base_12"]


def test_jamais_plus_que_l_encours(demo):
    s = simuler(demo, clients_qui_paient=demo["client"].unique(), semaines_plus_tot=12, part_litiges_recuperee=1)
    assert s["scenario_12"] <= s["encours"] + 0.05


@pytest.mark.parametrize("kwargs", [{"semaines_plus_tot": -1}, {"part_litiges_recuperee": 1.5}])
def test_leviers_hors_limites(demo, kwargs):
    with pytest.raises(ValueError):
        simuler(demo, **kwargs)


# ---------- Carte des clients ----------

def test_tous_les_clients_de_demo_sont_sur_la_carte(demo):
    from src.geo import clients_sur_carte
    from src.kpis import add_columns, synthese_clients
    carte = clients_sur_carte(synthese_clients(add_columns(demo)))
    assert len(carte) == 30                                             # 31 clients - « Client inconnu »
    assert carte["lat"].between(44.5, 46.5).all() and carte["taux_retard"].between(0, 1).all()


def test_fichier_sans_clients_connus_pas_de_carte():
    from src.geo import clients_sur_carte
    synthese = pd.DataFrame({"client": ["Inconnu SA"], "encours_ttc": [10.0], "taux_a_l_heure": [0.5]})
    assert clients_sur_carte(synthese).empty
