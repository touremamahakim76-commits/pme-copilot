"""Tests du modèle de langage et de son garde-fou.

Ils tournent SANS Ollama : un « faux modèle » (generateur) renvoie un texte choisi.
Test réel avec Ollama (optionnel, ~10 s) :  set PME_TEST_OLLAMA=1  puis  pytest tests/test_llm.py
"""

import os

import pytest

from src import llm
from src.assistant import preparer_contexte, repondre_avec_ia
from src.cleaning import clean_invoices, load_invoices
from src.export import FICHIER_DEMO
from src.kpis import add_columns
from src.rag import charger_base

DATE = "2026-11-17"
BASE = "Dupont BTP vous doit 104 426 € TTC, dont 60 009 € déjà en retard."


@pytest.fixture(scope="module")
def ctx():
    df, rapport = clean_invoices(load_invoices(FICHIER_DEMO), DATE)        # date fixe : chiffres stables
    return preparer_contexte(add_columns(df, DATE), rapport)


def faux_modele(reponse):
    return lambda message: reponse


# ---------- Le garde-fou ----------

def test_nombres_formes_comparables():
    assert llm.nombres("1 277 851 € et 77,1 % le 31/10/2026") == {"1277851", "77.1", "31", "10", "2026"}
    assert llm.nombres("104426") == llm.nombres("104 426 €")          # même nombre, écrit autrement


def test_reformulation_fidele_acceptee():
    texte, statut = llm.reformuler("Combien ?", BASE, [],
                                   generateur=faux_modele("Le client Dupont BTP vous doit 104 426 € TTC, "
                                                          "dont 60 009 € sont déjà en retard."))
    assert statut == "ok" and "104 426" in texte


def test_nombre_calcule_par_le_modele_rejete():
    # 104 426 - 60 009 = 44 417 : le modèle a CALCULÉ -> interdit
    texte, statut = llm.reformuler("Combien ?", BASE, [],
                                   generateur=faux_modele("Dupont vous doit 104 426 €, dont 44 417 € pas encore en retard."))
    assert texte is None and "44417" in statut


def test_nombre_mal_recopie_rejete():
    texte, statut = llm.reformuler("Combien ?", BASE, [], generateur=faux_modele("Dupont vous doit 104 462 €."))
    assert texte is None


def test_nombre_en_lettres_rejete():
    texte, statut = llm.reformuler("Combien ?", "2 % payées à l'heure.", [],
                                   generateur=faux_modele("Deux pour cent des factures sont payées à l'heure."))
    assert texte is None and "lettres" in statut


def test_nombre_de_l_extrait_autorise():
    extrait = [("Balance âgée", "Au-delà de 90 jours, risque d'impayé élevé.")]
    texte, statut = llm.reformuler("C'est quoi ?", "La balance âgée.", extrait,
                                   generateur=faux_modele("Au-delà de 90 jours, le risque d'impayé est élevé."))
    assert statut == "ok"


def test_politesse_retiree():
    assert llm.nettoyer("Madame, la Mairie doit 3 €.") == "La Mairie doit 3 €."


def test_ollama_absent():
    texte, statut = llm.reformuler("q", BASE, [], url="http://localhost:9")   # port fermé
    assert texte is None and statut.startswith("indisponible")
    assert llm.ollama_disponible(url="http://localhost:9") is False


# ---------- Dans l'assistant ----------

def test_assistant_garde_la_reponse_sans_ia_si_rejet(ctx):
    r = repondre_avec_ia("Combien me doit Dupont BTP ?", ctx, generateur=faux_modele("Il vous doit 999 999 €."))
    assert r.mode == "sans IA" and "104" in r.texte and "999" not in r.texte
    assert "non utilisée" in r.verification


def test_assistant_utilise_la_reformulation_verifiee(ctx):
    r = repondre_avec_ia("Combien me doit Dupont BTP ?", ctx,
                         generateur=faux_modele("Dupont BTP vous doit 104 426 € TTC, dont 60 009 € en retard."))
    assert r.mode.startswith("IA") and r.verification.startswith("✅")


def test_listes_jamais_envoyees_au_modele(ctx):
    def interdit(message):
        raise AssertionError("le modèle ne doit pas être appelé")
    r = repondre_avec_ia("Qui dois-je relancer en priorité ?", ctx, generateur=interdit)
    assert r.mode == "sans IA"


@pytest.mark.skipif(os.environ.get("PME_TEST_OLLAMA") != "1", reason="test réel Ollama : PME_TEST_OLLAMA=1")
def test_reel_ollama(ctx):
    assert llm.ollama_disponible()
    r = repondre_avec_ia("Combien me doit Dupont BTP ?", ctx, charger_base())
    assert "104" in r.texte                  # IA vérifiée, ou repli sans IA : dans les deux cas, le bon chiffre
