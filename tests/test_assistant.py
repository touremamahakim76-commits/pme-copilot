"""Tests de l'assistant (brique 4) : compréhension des questions et chiffres repris de src/."""

import pandas as pd
import pytest

from src.assistant import (
    detecter_intention, euros, preparer_contexte, repondre_faits, trouver_client, trouver_facture,
)
from src.cleaning import clean_invoices, load_invoices
from src.export import FICHIER_DEMO
from src.kpis import add_columns

CLIENTS = ["Dupont BTP", "Martin Construction", "Mairie de Saint-Priest", "SARL Moreau & Fils",
           "Rénov'Habitat", "Groupe Habitat Alpin", "Bâtir Lyon Est", "Camping Les Pins"]


@pytest.fixture(scope="module")
def ctx():
    df, rapport = clean_invoices(load_invoices(FICHIER_DEMO))
    return preparer_contexte(add_columns(df), rapport)


# ---------- Comprendre la question ----------

@pytest.mark.parametrize("question, attendue", [
    ("Combien me doit Dupont BTP ?", "encours"),
    ("Qui dois-je relancer en priorité ?", "relancer"),
    ("Combien va rentrer dans les 4 prochaines semaines ?", "tresorerie"),
    ("Quelle trésorerie le mois prochain ?", "tresorerie"),
    ("Quelles factures risquent d'être payées en retard ?", "risque"),
    ("Combien de factures sont en retard ?", "retards"),
    ("Quel est mon chiffre d'affaires 2025 ?", "ca"),
    ("Quels sont mes meilleurs clients ?", "top_clients"),
    ("Mes clients paient en combien de temps ?", "delai"),
    ("Combien de doublons as-tu supprimés ?", "nettoyage"),
    ("Bonjour !", "aide"),
    ("Quelle est la météo demain ?", "inconnue"),
])
def test_intention(question, attendue):
    assert detecter_intention(question) == attendue


@pytest.mark.parametrize("question, client", [
    ("combien me doit dupont btp", "Dupont BTP"),
    ("combien me doit Dupond ?", "Dupont BTP"),                 # faute de frappe
    ("et la MAIRIE ?", "Mairie de Saint-Priest"),               # majuscules, nom partiel
    ("Moreau paie à l'heure ?", "SARL Moreau & Fils"),
    ("parle-moi de batir lyon", "Bâtir Lyon Est"),             # sans accent
    ("Combien de factures en retard ?", None),                  # pas de client
    ("Qui dois-je relancer en priorité ?", None),
    ("Combien va rentrer le mois prochain ?", None),
    ("habitat", None),                                          # ambigu : 2 clients -> on ne devine pas
])
def test_trouver_client(question, client):
    assert trouver_client(question, CLIENTS) == client


def test_trouver_facture(ctx):
    assert trouver_facture("où en est la f2026-01825 ?", ctx.df) == "F2026-01825"
    assert trouver_facture("facture F2099-99999", ctx.df) is None        # n'existe pas


# ---------- Les chiffres viennent de src/, jamais de l'assistant ----------

def test_encours_client_identique_au_tableau_de_bord(ctx):
    r = repondre_faits("Combien me doit Dupont BTP ?", ctx)
    attendu = ctx.kpis["synthese_clients"].set_index("client").loc["Dupont BTP", "encours_ttc"]
    assert r.client == "Dupont BTP" and euros(attendu) in r.texte


def test_retards_identiques_au_tableau_de_bord(ctx):
    r = repondre_faits("Combien de factures en retard ?", ctx)
    assert euros(ctx.kpis["en_retard"]["montant_ttc"]) in r.texte
    assert str(ctx.kpis["en_retard"]["nombre"]) in r.texte


def test_relance_premier_client(ctx):
    r = repondre_faits("Qui dois-je relancer ?", ctx)
    assert ctx.kpis["clients_a_relancer"].iloc[0]["client"] in r.texte
    assert len(r.faits) == 5 and r.tableau is not None


def test_tresorerie_identique_a_la_prevision(ctx):
    r = repondre_faits("Combien va rentrer sous 4 semaines ?", ctx)
    assert euros(ctx.tresorerie["montant_ttc"].head(4).sum()) in r.texte


def test_ca_par_annee(ctx):
    r = repondre_faits("CA 2025 ?", ctx)
    attendu = ctx.df.loc[ctx.df["date_facture"].dt.year == 2025, "montant_ht"].sum()
    assert euros(attendu) in r.texte


def test_facture_en_retard_sans_risque_affiche(ctx):
    numero = ctx.df.loc[ctx.df["statut"] == "en retard", "numero_facture"].iloc[0]
    r = repondre_faits(f"Où en est la facture {numero} ?", ctx)
    assert r.intention == "facture" and "en retard" in r.texte
    assert not any("Risque de retard" in f for f in r.faits)


def test_chaque_reponse_a_ses_faits(ctx):
    for q in ["Combien me doit Dupont BTP ?", "Qui relancer ?", "Trésorerie ?", "Factures à risque ?",
              "CA total ?", "Meilleurs clients ?", "Délai de paiement ?", "Parle-moi de Martin"]:
        r = repondre_faits(q, ctx)
        assert r.faits, f"Pas de faits pour : {q}"
        assert isinstance(r.texte, str) and r.texte


# ---------- Les 30 questions de référence (data/questions_reference.csv) ----------

def test_trente_questions_de_reference_sans_ia():
    from scripts.evaluer_assistant import evaluer
    res = evaluer(avec_ia=False)
    assert len(res) == 30
    assert res["juste"].all(), res[~res["juste"]].to_string()


def test_nom_de_ville_ne_designe_pas_un_client():
    assert trouver_client("Quelle est la météo à Lyon ?", CLIENTS) is None
