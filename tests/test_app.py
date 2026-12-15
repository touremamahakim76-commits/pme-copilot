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


def textes(at) -> str:
    """Tout le HTML affiché, espaces fines remplacées par des espaces normales."""
    return " ".join(m.value for m in at.markdown).replace(" ", " ").replace(" ", " ")


def test_onglet_gain(app_sans_ia):
    # Les chiffres sont dans des tuiles HTML animées : le vrai texte est dans aria-label
    assert 'aria-label="14,9 h/mois"' in textes(app_sans_ia)       # 20 h/mois par défaut (voir test_gain.py)
    assert 'aria-label="6 258 €"' in textes(app_sans_ia)
    app_sans_ia.number_input[0].set_value(40.0).run()               # on double les heures
    assert 'aria-label="29,8 h/mois"' in textes(app_sans_ia) and not app_sans_ia.exception


def test_mode_histoire_avance_et_recommence(app_sans_ia):
    app_sans_ia.session_state["etape"] = 0
    suivant = next(b for b in app_sans_ia.button if b.label.startswith("Suivant"))
    suivant.click().run()
    assert app_sans_ia.session_state["etape"] == 1 and "combien nous doit-on" in textes(app_sans_ia)
    app_sans_ia.session_state["etape"] = 4
    app_sans_ia.run()
    next(b for b in app_sans_ia.button if b.label == "Recommencer").click().run()
    assert app_sans_ia.session_state["etape"] == 0 and not app_sans_ia.exception


def test_simulateur_recalcule(app_sans_ia):
    avant = textes(app_sans_ia)
    assert 'aria-label="440 435 €"' in avant                        # sans levier = la prévision
    choix = next(m for m in app_sans_ia.multiselect if m.label.startswith("Ces clients paient"))
    choix.set_value(["Bâtir Lyon Est"]).run()
    assert 'aria-label="624 289 €"' in textes(app_sans_ia) and not app_sans_ia.exception


def test_messages_de_confidentialite(app_sans_ia):
    legendes = " ".join(c.value for c in app_sans_ia.caption)
    assert "Votre fichier est traité le temps de la session et n'est pas conservé." in legendes
    assert "Pour tester, utilisez des données fictives ou anonymisées." in legendes


def test_demo_a_date_fixe_memes_chiffres_que_power_bi(app_sans_ia):
    """La démo est calculée au 31/10/2026, quel que soit le jour : 115 factures en retard, 679 815 €."""
    t = textes(app_sans_ia)
    assert "Situation et retards au 31/10/2026" in t
    assert 'aria-label="115"' in t and 'aria-label="679 815 €"' in t


# ---------- Guide d'utilisation (fenêtre de la première visite) ----------

def textes_markdown(at) -> str:
    return " ".join(m.value for m in at.markdown)


def test_guide_s_ouvre_a_la_premiere_visite_puis_plus():
    with patch("src.llm.ollama_disponible", return_value=False):
        at = AppTest.from_file(str(APP), default_timeout=120).run()        # accueil, sans démo
        assert not at.exception
        assert "Bienvenue sur PME Copilot" in textes_markdown(at) and at.session_state["guide_vu"]
        next(b for b in at.button if b.key == "guide_passer").click().run()   # « Passer le guide »
        assert "Bienvenue sur PME Copilot" not in textes_markdown(at)       # ne se rouvre pas tout seul


def test_guide_etape_par_etape_jusqu_a_la_demo():
    with patch("src.llm.ollama_disponible", return_value=False):
        at = AppTest.from_file(str(APP), default_timeout=120).run()
        for titre in ["Choisir ses données", "Les onglets, dans l'ordre", "Trois choses à essayer"]:
            next(b for b in at.button if b.key == "guide_suivant").click().run()
            assert titre in textes_markdown(at) and not at.exception
        next(b for b in at.button if b.key == "guide_fin").click().run()     # « Ouvrir la démo »
        assert at.session_state["demo"] and len(at.tabs) == 10 and not at.exception


def test_bouton_guide_le_rouvre(app_sans_ia):
    with patch("src.llm.ollama_disponible", return_value=False):
        next(b for b in app_sans_ia.button if b.key == "ouvrir_guide").click().run()
    assert "Bienvenue sur PME Copilot" in textes_markdown(app_sans_ia)
    assert app_sans_ia.session_state["guide_etape"] == 0 and not app_sans_ia.exception
