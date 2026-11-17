"""Tests de la recherche documentaire (RAG) et de son branchement dans l'assistant."""

import pytest

from src.assistant import preparer_contexte, repondre
from src.cleaning import clean_invoices, load_invoices
from src.export import FICHIER_DEMO
from src.kpis import add_columns
from src.rag import charger_base, decouper_markdown, est_question_explication


@pytest.fixture(scope="module")
def base():
    return charger_base()


@pytest.fixture(scope="module")
def ctx():
    df, rapport = clean_invoices(load_invoices(FICHIER_DEMO))
    return preparer_contexte(add_columns(df), rapport)


def test_decoupage_par_section():
    texte = "# Titre\nintro ignorée\n## A\ntexte a\n## B\n\n### B1\ntexte b1\n"
    passages = decouper_markdown(texte, "x.md")
    assert [p.titre for p in passages] == ["A", "B1"]           # B est vide : pas de passage
    assert passages[0].reference == "x.md › A"


@pytest.mark.parametrize("question, titre_attendu", [
    ("C'est quoi la balance âgée ?", "Balance âgée"),
    ("Que veut dire encours ?", "Encours client"),
    ("Qu'est-ce qu'une fuite de données ?", "Fuite de données"),
    ("Pourquoi relancer avant l'échéance ?", "Pourquoi relancer avant l'échéance"),
    ("HT ou TTC ?", "Chiffre d'affaires HT et TTC"),
    ("Comment est calculée la prévision de trésorerie ?", "Prévision de trésorerie"),
    ("Pourquoi la V2 n'est pas utilisée pour les retards ?",
     "Pourquoi la règle simple V1 et pas le modèle V2 pour les retards"),
])
def test_le_bon_passage_arrive_en_premier(base, question, titre_attendu):
    assert base.chercher(question)[0][0].titre == titre_attendu


def test_question_hors_sujet_sans_passage(base):
    assert base.chercher("Quelle est la météo à Lyon ?") == []


def test_detection_des_questions_explication():
    assert est_question_explication("Pourquoi ce client est à risque ?")
    assert est_question_explication("c'est quoi l'encours")
    assert not est_question_explication("Combien me doit Dupont ?")


def test_definition_puis_chiffres(ctx, base):
    r = repondre("C'est quoi l'encours ?", ctx, base)
    assert r.texte.startswith("📖 **Encours client**")
    assert "Chez vous" in r.texte and r.faits                  # les chiffres suivent l'explication


def test_question_client_le_nom_ne_brouille_pas_la_recherche(ctx, base):
    r = repondre("Pourquoi Dupont BTP est à risque ?", ctx, base)
    assert r.client == "Dupont BTP"
    assert r.passages[0].titre == "Risque de retard d'une facture"     # et pas « Échéance » (mot BTP)


def test_question_chiffree_sans_passage(ctx, base):
    r = repondre("Combien me doit Dupont BTP ?", ctx, base)
    assert r.passages == []
