"""Tests du machine learning : cible, absence de fuite de données, modèles, cas de référence."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.cleaning import clean_invoices, load_invoices
from src.export import FICHIER_DEMO
from src.features import (
    CIBLE, VARIABLES, cible, construire_dataset, date_arrete, date_coupure_auto, decoupage_temporel,
    historique_client,
)
from src.model import comparer_versions, evaluer, evaluer_cas_reference, proba_v0

CAS = Path(__file__).resolve().parent.parent / "data" / "cas_reference.csv"


def factures(*lignes):
    """Petites factures écrites à la main : (numero, client, facture, echeance, paiement)."""
    df = pd.DataFrame(lignes, columns=["numero_facture", "client", "date_facture", "date_echeance", "date_paiement"])
    for c in ["date_facture", "date_echeance", "date_paiement"]:
        df[c] = pd.to_datetime(df[c])
    df["montant_ht"], df["tva"] = 1000.0, 20.0
    df["statut"] = np.where(df["date_paiement"].notna(), "payée", "en attente")
    return df


@pytest.fixture(scope="module")
def demo():
    df, _ = clean_invoices(load_invoices(FICHIER_DEMO))
    return df, construire_dataset(df)


# ---------- La cible ----------

def test_cible_quatre_cas():
    df = factures(
        ("A", "X", "2026-01-01", "2026-01-31", "2026-01-20"),   # payée à l'heure -> 0
        ("B", "X", "2026-01-01", "2026-01-31", "2026-02-10"),   # payée en retard -> 1
        ("C", "X", "2026-01-01", "2026-01-31", None),           # impayée, échue -> 1
        ("D", "X", "2026-03-01", "2026-03-31", None),           # impayée, pas échue -> inconnu
    )
    y = cible(df, "2026-03-15")
    assert y.iloc[:3].tolist() == [0, 1, 1]
    assert pd.isna(y.iloc[3])


# ---------- L'historique client, sans fuite ----------

def test_historique_ne_regarde_que_le_passe_connu():
    df = factures(
        ("A", "X", "2026-01-01", "2026-01-31", "2026-01-20"),   # à l'heure
        ("B", "X", "2026-01-05", "2026-02-04", "2026-02-20"),   # en retard
        ("C", "X", "2026-02-10", "2026-03-12", None),           # échéance APRÈS le 15/02 : pas encore connue
        ("D", "X", "2026-02-15", "2026-03-17", None),           # la facture qu'on regarde
    )
    h = historique_client(df).loc[3]
    assert h["hist_nb_factures"] == 2                            # A et B seulement
    assert h["hist_taux_retard"] == 0.5
    # B sera payée le 20/02, mais le 15/02 on ne le sait pas encore :
    # son retard connu ce jour-là = 04/02 -> 15/02 = 11 jours (et pas 16)
    assert h["hist_retard_moyen"] == 5.5                         # (0 + 11) / 2
    assert h["hist_impayes_en_cours"] == 1                       # B pas encore payée le 15/02


def test_retard_mesure_seulement_jusqu_a_la_date_d_emission():
    df = factures(
        ("A", "X", "2026-01-01", "2026-01-31", "2026-06-01"),   # payée très tard, APRÈS le 10/02
        ("B", "X", "2026-02-10", "2026-03-12", None),
    )
    h = historique_client(df).loc[1]
    assert h["hist_retard_moyen"] == 10                          # 31/01 -> 10/02, pas jusqu'au 01/06
    assert h["hist_impayes_en_cours"] == 1                       # A n'était pas encore payée le 10/02


def test_pas_de_fuite_changer_le_futur_ne_change_pas_le_passe(demo):
    """Si on modifie tout ce qui se passe après une date t0, les variables
    des factures émises avant t0 ne doivent pas bouger d'un iota."""
    df, ds = demo
    t0 = pd.Timestamp("2026-01-01")
    futur = df.copy()
    tard = futur["date_paiement"] > t0
    futur.loc[tard, "date_paiement"] += pd.Timedelta(days=120)           # paiements futurs décalés
    futur.loc[futur["date_facture"] > t0, "montant_ht"] *= 3             # factures futures changées
    ds_futur = construire_dataset(futur, date_arrete(df))
    avant = ds["date_facture"] <= t0
    pd.testing.assert_frame_equal(ds.loc[avant, VARIABLES], ds_futur.loc[avant, VARIABLES])


def test_client_sans_historique_probabilite_neutre():
    df = factures(("A", "Nouveau", "2026-01-01", "2026-01-31", None))
    h = historique_client(df).loc[0]
    assert h["hist_nb_factures"] == 0 and h["hist_taux_retard"] == 0.5


# ---------- Découpage et modèles ----------

def test_decoupage_temporel_sans_chevauchement(demo):
    _, ds = demo
    train, test = decoupage_temporel(ds, date_coupure_auto(ds))
    assert train["date_facture"].max() < test["date_facture"].min()
    assert train[CIBLE].notna().all() and test[CIBLE].notna().all()     # issues connues seulement
    assert 0.55 <= len(train) / (len(train) + len(test)) <= 0.65


def test_metriques_sur_exemple_simple():
    m = evaluer([1, 1, 0, 0], [0.9, 0.4, 0.2, 0.6])
    assert m["exactitude"] == 0.5 and m["precision"] == 0.5 and m["rappel"] == 0.5
    assert m["auc"] == 0.75


def test_modeles_battent_la_reference_naive(demo):
    _, ds = demo
    tableau, v2 = comparer_versions(*decoupage_temporel(ds, date_coupure_auto(ds)))
    v0, v1, v2_ligne = tableau.iloc[0], tableau.iloc[1], tableau.iloc[2]
    assert v1["exactitude"] > v0["exactitude"] + 0.1
    assert v2_ligne["exactitude"] > v0["exactitude"] + 0.1
    assert v2_ligne["auc"] >= 0.75
    assert 0.3 <= v2.seuil <= 0.75


def test_v0_predit_toujours_retard(demo):
    _, ds = demo
    assert set(proba_v0(ds)) == {1.0}


# ---------- Les 30 cas de référence ----------

def test_cas_de_reference(demo):
    _, ds = demo
    cas = pd.read_csv(CAS, sep=";", encoding="utf-8-sig")
    assert len(cas) == 30 and cas["numero_facture"].is_unique
    _, v2 = comparer_versions(*decoupage_temporel(ds, date_coupure_auto(ds)))
    res = evaluer_cas_reference(ds, cas, v2)
    evidents = res[res["categorie"].str.startswith("évident")]
    assert evidents["juste_v2"].all(), "La V2 doit réussir les 20 cas évidents"
    assert evidents["juste_v1"].all()
    assert res["juste_v2"].sum() >= 26                                  # garde-fou : pas de régression


# ---------- Factures à venir (onglet Prédictions) ----------

def test_risques_a_venir_seulement_les_factures_pas_echues(demo):
    from src.model import risques_a_venir
    df, ds = demo
    r = risques_a_venir(ds)
    ech = df.set_index("numero_facture").loc[r["numero_facture"], "date_echeance"]
    assert (ech >= date_arrete(df)).all()                       # aucune facture déjà échue
    assert r["risque"].between(0, 1).all() and r["risque"].is_monotonic_decreasing
    assert r["pourquoi"].str.len().gt(0).all()
