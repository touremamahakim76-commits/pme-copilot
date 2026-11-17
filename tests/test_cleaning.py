"""Tests du nettoyage : chaque test vérifie UNE règle, sur un petit exemple écrit à la main."""

import pandas as pd
import pytest

from src.cleaning import (
    clean_invoices, load_invoices, normaliser_statut, parse_date, parse_montant, parse_tva,
    unifier_clients,
)
from src.export import FICHIER_DEMO

DATE_REF = "2026-01-15"   # date du jour figée : les tests donnent toujours le même résultat


def facture(**modifs) -> dict:
    """Une facture correcte par défaut ; on ne change que ce qui nous intéresse."""
    base = {"numero_facture": "F2025-00001", "client": "Dupont BTP",
            "date_facture": "2025-11-01", "date_echeance": "2025-12-01",
            "date_paiement": "2025-11-20", "montant_ht": "1000", "tva": "20",
            "statut": "payée"}
    return base | modifs


def nettoyer(*lignes):
    return clean_invoices(pd.DataFrame(list(lignes)), date_reference=DATE_REF)


# ---------- Dates ----------

@pytest.mark.parametrize("texte", ["2025-03-04", "04/03/2025", "4 mars 2025", "4 Mars 2025", " 04/03/2025 "])
def test_dates_trois_formats_donnent_la_meme_date(texte):
    assert parse_date(texte) == pd.Timestamp("2025-03-04")


def test_date_impossible_ou_texte_devient_vide():
    assert pd.isna(parse_date("31/02/2025"))   # le 31 février n'existe pas
    assert pd.isna(parse_date("bientôt"))
    assert pd.isna(parse_date(""))


def test_rapport_compte_les_dates_corrigees():
    _, rapport = nettoyer(facture(date_facture="01/11/2025", date_echeance="1 décembre 2025"))
    assert rapport["dates_corrigees"] == 2      # date_paiement était déjà au bon format


# ---------- Montants ----------

@pytest.mark.parametrize("texte, attendu", [
    ("1 250,50 €", 1250.5),
    ("1250.5", 1250.5),
    ("1250,50", 1250.5),
    ("1.250,50", 1250.5),
    ("1 250,50 €", 1250.5),          # espaces insécables d'Excel
    ("1250.50 EUR", 1250.5),
    (980, 980.0),
])
def test_montants_mal_ecrits_sont_convertis(texte, attendu):
    assert parse_montant(texte) == attendu


def test_montant_en_texte_supprime_la_ligne():
    df, rapport = nettoyer(facture(), facture(numero_facture="F2025-00002", montant_ht="à vérifier"))
    assert len(df) == 1
    assert rapport["montants_illisibles"] == 1
    assert rapport["lignes_inexploitables_supprimees"] == 1


def test_tva_lue_dans_tous_les_formats_et_20_par_defaut():
    assert [parse_tva(v) for v in ["20 %", "5,5", "0.1"]] == [20.0, 5.5, 10.0]
    df, _ = nettoyer(facture(tva=""))
    assert df.loc[0, "tva"] == 20.0


# ---------- Doublons ----------

def test_doublons_meme_numero_ecrit_differemment():
    df, rapport = nettoyer(
        facture(),
        facture(numero_facture=" f2025-00001 ", montant_ht="1 000,00 €"),   # même facture saisie 2 fois
        facture(numero_facture="F2025-00002"),
    )
    assert len(df) == 2
    assert rapport["doublons_supprimes"] == 1


def test_doublon_garde_la_version_la_plus_complete():
    df, _ = nettoyer(facture(client=""), facture())     # la 1re copie n'a pas de client
    assert len(df) == 1
    assert df.loc[0, "client"] == "Dupont BTP"


# ---------- Noms de clients ----------

def test_variantes_de_casse_et_espaces_unifiees():
    noms = pd.Series(["Dupont BTP", "Dupont BTP", "DUPONT btp", "Dupont  BTP ", "dupont btp"])
    unifies, _ = unifier_clients(noms)
    assert set(unifies) == {"Dupont BTP"}


def test_faute_de_frappe_rattachee_au_client_le_plus_frequent():
    noms = pd.Series(["Martin Construction"] * 5 + ["Matrin Construction"])
    unifies, _ = unifier_clients(noms)
    assert set(unifies) == {"Martin Construction"}


def test_clients_differents_ne_sont_pas_fusionnes():
    noms = pd.Series(["Toitures Bernard", "Toitures Bernard", "Peinture Rousseau"])
    unifies, _ = unifier_clients(noms)
    assert set(unifies) == {"Toitures Bernard", "Peinture Rousseau"}


def test_client_vide_devient_client_inconnu():
    df, _ = nettoyer(facture(client="   "))
    assert df.loc[0, "client"] == "Client inconnu"


# ---------- Statuts ----------

@pytest.mark.parametrize("texte, attendu", [
    ("payée", "payée"), ("Payé", "payée"), ("PAID", "payée"), ("Réglée", "payée"),
    ("en retard", "en retard"), ("LATE", "en retard"),
    ("En attente", "en attente"), ("pending", "en attente"),
    ("n'importe quoi", None),
])
def test_statuts_harmonises(texte, attendu):
    assert normaliser_statut(texte) == attendu


def test_statut_corrige_selon_les_dates():
    df, rapport = nettoyer(
        # Le fichier dit "en retard" mais il y a une date de paiement -> payée
        facture(numero_facture="F1", statut="en retard"),
        # Le fichier dit "en attente" mais l'échéance (01/12/2025) est passée au 15/01/2026 -> en retard
        facture(numero_facture="F2", date_paiement="", statut="en attente"),
        # Échéance future, pas de paiement, statut vide -> en attente
        facture(numero_facture="F3", date_echeance="2026-02-01", date_paiement="", statut=""),
    )
    assert df.set_index("numero_facture")["statut"].to_dict() == {
        "F1": "payée", "F2": "en retard", "F3": "en attente"}
    assert rapport["statuts_corriges"] == 2


# ---------- Valeurs manquantes, colonnes, données de démo ----------

def test_echeance_manquante_calculee_a_30_jours():
    df, _ = nettoyer(facture(date_echeance=""))
    assert df.loc[0, "date_echeance"] == pd.Timestamp("2025-12-01")


def test_colonnes_manquantes_message_clair():
    with pytest.raises(ValueError, match="Colonnes manquantes"):
        clean_invoices(pd.DataFrame({"client": ["Dupont"]}))


def test_noms_de_colonnes_tolerants():
    ligne = {k.upper().replace("_", " "): v for k, v in facture().items()}   # "DATE FACTURE"
    df, _ = clean_invoices(pd.DataFrame([ligne]), date_reference=DATE_REF)
    assert len(df) == 1


def test_donnees_de_demo_rapport_coherent():
    df, r = clean_invoices(load_invoices(FICHIER_DEMO), date_reference=DATE_REF)
    # Aucune ligne ne disparaît sans être comptée dans le rapport
    assert r["lignes_avant"] == (r["lignes_apres"] + r["doublons_supprimes"]
                                 + r["lignes_inexploitables_supprimees"])
    assert r["doublons_supprimes"] == 130          # exactement les doublons créés par le générateur
    assert r["clients_uniques"] == 30              # les 30 clients fictifs
    assert df["numero_facture"].is_unique
