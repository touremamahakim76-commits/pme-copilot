"""Tests de l'automatisation (brique 5) : relances, rapport hebdomadaire, Telegram."""

import pandas as pd
import pytest

from src import automatisation as auto
from src.cleaning import clean_invoices, load_invoices
from src.export import DATE_REFERENCE_DEMO, FICHIER_DEMO
from src.kpis import add_columns, encours

REF = DATE_REFERENCE_DEMO


@pytest.fixture(scope="module")
def demo():
    df, _ = clean_invoices(load_invoices(FICHIER_DEMO), REF)
    return add_columns(df, REF)


def petites_factures():
    df = pd.DataFrame({
        "numero_facture": ["A1", "A2", "B1", "C1"],
        "client": ["Alpha", "Alpha", "Bêta & Fils", "Gamma"],
        "date_facture": pd.to_datetime(["2026-01-01", "2026-09-01", "2026-09-15", "2026-10-01"]),
        "date_echeance": pd.to_datetime(["2026-01-31", "2026-10-01", "2026-10-15", "2026-10-31"]),
        "date_paiement": pd.to_datetime([None, None, None, "2026-10-20"]),
        "montant_ht": [1000.0, 500.0, 2000.0, 300.0],
        "tva": [20.0, 20.0, 10.0, 20.0],
        "statut": ["en retard", "en retard", "en retard", "payée"],
    })
    return add_columns(df, REF)


# ---------- Relances ----------

@pytest.mark.parametrize("jours, niveau", [(10, "Rappel amical"), (45, "Relance"),
                                          (120, "Dernière relance avant mise en demeure")])
def test_ton_de_la_relance(jours, niveau):
    assert auto.niveau_relance(jours)[0] == niveau


def test_un_brouillon_par_client_en_retard():
    brouillons = auto.emails_relance(petites_factures())
    assert [b["client"] for b in brouillons] == ["Bêta & Fils", "Alpha"]        # le plus gros montant d'abord
    alpha = brouillons[1]
    assert alpha["nb_factures"] == 2 and alpha["montant_ttc"] == pytest.approx(1800)
    assert "A1" in alpha["corps"] and "A2" in alpha["corps"]
    assert alpha["niveau"] == "Dernière relance avant mise en demeure"          # A1 : 273 j de retard
    assert "BROUILLON" in alpha["corps"] and "1 800,00 €" in alpha["corps"]


def test_brouillons_ecrits_en_fichiers(tmp_path):
    chemins = auto.ecrire_brouillons(auto.emails_relance(petites_factures()), tmp_path)
    assert sorted(c.name for c in chemins) == ["alpha.txt", "beta_fils.txt"]
    assert "Objet :" in chemins[0].read_text(encoding="utf-8")


def test_relances_couvrent_tout_le_retard_de_la_demo(demo):
    brouillons = auto.emails_relance(demo)
    total = sum(b["montant_ttc"] for b in brouillons)
    assert total == pytest.approx(demo.loc[demo["statut"] == "en retard", "montant_ttc"].sum(), abs=0.05)


# ---------- Rapport hebdomadaire ----------

def test_kpis_de_la_semaine(demo):
    k = auto.kpis_semaine(demo, REF)
    fin, debut = pd.Timestamp(REF), pd.Timestamp(REF) - pd.Timedelta(days=6)
    assert k["factures_emises"] == demo["date_facture"].between(debut, fin).sum()
    assert k["encours_ttc"] == encours(demo)                                    # repris de kpis.py
    assert len(k["a_relancer"]) == 3


def test_rapport_contient_les_chiffres_cles(demo):
    texte = auto.rapport_hebdo(demo, REF)
    assert "25/10/2026 au 31/10/2026" in texte
    assert auto.euros(encours(demo)) in texte
    assert "À RELANCER EN PRIORITÉ" in texte and "Bâtir Lyon Est" in texte


# ---------- Telegram : désactivé par défaut ----------

def test_telegram_desactive_sans_variables(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert not auto.telegram_configure()
    assert "désactivé" in auto.envoyer_telegram("test", envoyeur=lambda u, d: pytest.fail("pas d'envoi"))


def test_telegram_envoie_si_configure(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "FAUX-JETON")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    envois = []
    statut = auto.envoyer_telegram("Bonjour", envoyeur=lambda url, donnees: envois.append((url, donnees)))
    assert statut == "Rapport envoyé sur Telegram."
    assert envois[0][0].endswith("botFAUX-JETON/sendMessage") and envois[0][1]["chat_id"] == "42"


def test_echec_reseau_ne_plante_pas(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    def panne(url, donnees):
        raise OSError("pas de réseau")
    assert "Échec" in auto.envoyer_telegram("t", envoyeur=panne)


def test_charger_env_sans_ecraser(tmp_path, monkeypatch):
    fichier = tmp_path / ".env"
    fichier.write_text("# commentaire\nPME_A=1\nPME_B='deux'\n", encoding="utf-8")
    monkeypatch.setenv("PME_A", "deja")
    monkeypatch.delenv("PME_B", raising=False)
    auto.charger_env(fichier)
    import os
    assert os.environ["PME_A"] == "deja" and os.environ["PME_B"] == "deux"
