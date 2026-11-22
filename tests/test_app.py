"""Tests de l'appli Streamlit complète (sans navigateur) : elle démarre, et sans modèle local
elle passe en « version légère » sans erreur (cas de l'hébergement gratuit)."""

from pathlib import Path
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parent.parent / "app.py"


def lancer_demo() -> AppTest:
    at = AppTest.from_file(str(APP), default_timeout=120)
    at.query_params["demo"] = "1"
    return at.run()


@pytest.fixture(scope="module")
def app_sans_ia():
    with patch("src.llm.ollama_disponible", return_value=False):
        yield lancer_demo()


def test_l_appli_demarre_sans_erreur(app_sans_ia):
    assert not app_sans_ia.exception
    assert len(app_sans_ia.tabs) >= 7


def test_version_legere_sans_modele_local(app_sans_ia):
    assert any("Version légère : réponses sans IA" in i.value for i in app_sans_ia.info)
    assert len(app_sans_ia.toggle) == 0                     # pas d'interrupteur IA proposé


def test_l_assistant_repond_sans_ia(app_sans_ia):
    with patch("src.llm.ollama_disponible", return_value=False):
        app_sans_ia.chat_input[0].set_value("Combien me doit Dupont BTP ?").run()
    assert not app_sans_ia.exception
    assert any("104 426 €" in m.value for m in app_sans_ia.markdown)


def test_onglet_gain(app_sans_ia):
    labels = {m.label: m.value.replace(" ", " ") for m in app_sans_ia.metric}   # espaces fines -> espaces
    assert labels["Temps gagné"] == "14,9 h/mois"                  # 20 h/mois par défaut (voir test_gain.py)
    assert labels["Économie sur le temps"] == "6 258 €"
    app_sans_ia.number_input[0].set_value(40.0).run()               # on double les heures
    labels = {m.label: m.value.replace(" ", " ") for m in app_sans_ia.metric}   # espaces fines -> espaces
    assert labels["Temps gagné"] == "29,8 h/mois" and not app_sans_ia.exception
