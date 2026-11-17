"""Génère un fichier de FAUSSES factures BTP, volontairement sale.

Usage : python scripts/generate_demo_data.py
Sortie : data/factures_btp_demo.csv (séparateur ";", comme un export Excel français)

Toutes les données sont inventées. Le script n'utilise que la bibliothèque
standard (random, csv, datetime) : il ne dépend pas de pandas.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42                       # même graine = même fichier à chaque fois
NB_FACTURES = 1900              # factures uniques
NB_DOUBLONS = 130               # lignes copiées en double
DEBUT = date(2025, 5, 1)        # 18 mois de données
FIN = date(2026, 10, 31)        # date "d'export" du fichier

SORTIE = Path(__file__).resolve().parent.parent / "data" / "factures_btp_demo.csv"

# Clients fictifs : (nom, poids = volume d'affaires, profil de paiement)
# Profils : "bon" paie à l'heure, "moyen" un peu en retard, "mauvais" souvent en retard
CLIENTS = [
    ("Dupont BTP", 30, "moyen"),
    ("Martin Construction", 25, "bon"),
    ("Bâtir Lyon Est", 22, "mauvais"),
    ("Rénov'Habitat", 20, "bon"),
    ("SARL Moreau & Fils", 18, "moyen"),
    ("Charpentes du Vercors", 15, "bon"),
    ("Mairie de Saint-Priest", 14, "mauvais"),
    ("Immobilière Rhône Sud", 13, "moyen"),
    ("Toitures Bernard", 12, "bon"),
    ("Groupe Habitat Alpin", 11, "mauvais"),
    ("Plâtrerie Fontaine", 9, "bon"),
    ("Electricité Garnier", 8, "moyen"),
    ("Résidence Les Tilleuls", 8, "mauvais"),
    ("Clinique du Parc", 7, "bon"),
    ("Collège Jean Moulin", 6, "moyen"),
    ("Promogim Villeurbanne", 6, "bon"),
    ("Carrelages Petit", 5, "moyen"),
    ("Syndic Foncia Confluence", 5, "mauvais"),
    ("Menuiserie Lambert", 4, "bon"),
    ("Hôtel Bellecour", 4, "moyen"),
    ("Peinture Rousseau", 4, "bon"),
    ("Camping Les Pins", 3, "mauvais"),
    ("Boulangerie Chevalier", 3, "bon"),
    ("Cabinet Dentaire Morel", 3, "moyen"),
    ("Paysages Girard", 3, "bon"),
    ("Garage Faure Auto", 2, "mauvais"),
    ("Pharmacie Mercier", 2, "bon"),
    ("Restaurant Le Gourmet", 2, "moyen"),
    ("Ecole Montessori Croix-Rousse", 2, "bon"),
    ("SCI Les Terrasses", 2, "mauvais"),
]

MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"]


# ---------- 1. Fabriquer des factures "vraies" (propres) ----------

def tirer_montant(rng: random.Random) -> float:
    """Montant HT réaliste : beaucoup de petites factures, quelques gros chantiers."""
    montant = rng.lognormvariate(8.0, 0.9)          # médiane ~3 000 €
    return round(min(max(montant, 250), 85_000), 2)


def tirer_paiement(rng, echeance: date, profil: str):
    """Renvoie la date de paiement, ou None si pas encore payé au moment de l'export."""
    if rng.random() < 0.03:                          # 3 % : litige, jamais payé
        return None
    if profil == "bon":
        ecart = rng.randint(-15, 5)
    elif profil == "moyen":
        ecart = rng.randint(-10, 30)
    else:
        ecart = rng.randint(0, 90)
    paiement = echeance + timedelta(days=ecart)
    return paiement if paiement <= FIN else None


def statut_reel(paiement, echeance: date) -> str:
    if paiement is not None:
        return "payée"
    return "en retard" if echeance < FIN else "en attente"


def generer_factures(rng: random.Random) -> list[dict]:
    noms = [c[0] for c in CLIENTS]
    poids = [c[1] for c in CLIENTS]
    profils = {c[0]: c[2] for c in CLIENTS}
    nb_jours = (FIN - DEBUT).days

    dates = sorted(DEBUT + timedelta(days=rng.randint(0, nb_jours)) for _ in range(NB_FACTURES))
    factures = []
    for i, d_facture in enumerate(dates, start=1):
        client = rng.choices(noms, weights=poids)[0]
        echeance = d_facture + timedelta(days=rng.choice([30, 30, 45, 60]))
        paiement = tirer_paiement(rng, echeance, profils[client])
        factures.append({
            "numero_facture": f"F{d_facture.year}-{i:05d}",
            "client": client,
            "date_facture": d_facture,
            "date_echeance": echeance,
            "date_paiement": paiement,
            "montant_ht": tirer_montant(rng),
            # TVA BTP : 20 % (neuf), 10 % (rénovation), 5,5 % (rénovation énergétique)
            "tva": rng.choices([20, 10, 5.5], weights=[60, 30, 10])[0],
            "statut": statut_reel(paiement, echeance),
        })
    return factures


# ---------- 2. Salir les données (comme dans la vraie vie) ----------

def salir_date(rng, d) -> str:
    """Même date, trois écritures possibles : 2025-03-04, 04/03/2025, 4 mars 2025."""
    if d is None:
        return ""
    forme = rng.choices(["iso", "fr", "texte"], weights=[45, 40, 15])[0]
    if forme == "iso":
        return d.isoformat()
    if forme == "fr":
        return d.strftime("%d/%m/%Y")
    return f"{d.day} {MOIS_FR[d.month - 1]} {d.year}"


def salir_montant(rng, m: float) -> str:
    """Montant écrit de façons différentes : '1 250,50 €', '1250.5', '1250,50'..."""
    entier, centimes = f"{m:.2f}".split(".")
    milliers = f"{int(entier):,}".replace(",", " ")
    forme = rng.choices(["point", "virgule", "euro", "euro_nbsp", "eur"],
                        weights=[40, 25, 20, 10, 5])[0]
    if forme == "point":
        return str(m)                                   # 1250.5
    if forme == "virgule":
        return f"{entier},{centimes}"                   # 1250,50
    if forme == "euro":
        return f"{milliers},{centimes} €"               # 1 250,50 €
    if forme == "euro_nbsp":
        return f"{milliers.replace(' ', chr(0x202F))},{centimes} €"  # espaces insécables (Excel)
    return f"{entier}.{centimes} EUR"                   # 1250.50 EUR


def salir_tva(rng, t: float) -> str:
    forme = rng.choice(["nombre", "pourcent", "decimal"])
    if forme == "nombre":
        return str(t).replace(".", ",")                 # 20 ou 5,5
    if forme == "pourcent":
        return f"{t:g} %".replace(".", ",")             # 20 %
    return str(round(t / 100, 3))                       # 0.2


def faute_de_frappe(rng, nom: str) -> str:
    """Inverse deux lettres voisines au milieu du nom (ex : Dupont -> Duopnt)."""
    i = rng.randint(1, len(nom) - 3)
    if nom[i] == " " or nom[i + 1] == " ":
        return nom[:i] + nom[i + 1:]                    # sinon on supprime une lettre
    return nom[:i] + nom[i + 1] + nom[i] + nom[i + 2:]


def salir_client(rng, nom: str, fautes: dict) -> str:
    forme = rng.choices(["ok", "majuscules", "minuscules", "espaces", "mixte", "faute"],
                        weights=[70, 8, 6, 7, 5, 4])[0]
    if forme == "majuscules":
        return nom.upper()
    if forme == "minuscules":
        return nom.lower()
    if forme == "espaces":
        return " " + nom.replace(" ", "  ", 1) + " "    # "Dupont  BTP "
    if forme == "mixte":
        mots = nom.split(" ")
        return " ".join(mots[:-1] + [mots[-1].swapcase()])  # "Dupont btp"
    if forme == "faute":
        return fautes[nom]                              # toujours la même faute par client
    return nom


STATUTS_SALES = {
    "payée": ["payée", "Payée", "Payé", "PAID", "payee", "Réglée", "PAYE"],
    "en retard": ["en retard", "En retard", "EN RETARD", "late", "Retard"],
    "en attente": ["en attente", "En attente", "pending", "à payer", "A PAYER"],
}


def salir_ligne(rng, f: dict, fautes: dict) -> dict:
    ligne = {
        "numero_facture": f["numero_facture"],
        "client": salir_client(rng, f["client"], fautes),
        "date_facture": salir_date(rng, f["date_facture"]),
        "date_echeance": salir_date(rng, f["date_echeance"]),
        "date_paiement": salir_date(rng, f["date_paiement"]),
        "montant_ht": salir_montant(rng, f["montant_ht"]),
        "tva": salir_tva(rng, f["tva"]),
        "statut": rng.choice(STATUTS_SALES[f["statut"]]),
    }
    # Statut incohérent : la facture est payée mais le fichier dit "en retard"
    if f["statut"] == "payée" and rng.random() < 0.03:
        ligne["statut"] = rng.choice(STATUTS_SALES["en retard"])

    # Valeurs manquantes ou illisibles (taux volontairement réalistes)
    if rng.random() < 0.010:
        ligne["client"] = ""
    if rng.random() < 0.005:
        ligne["date_facture"] = ""
    if rng.random() < 0.020:
        ligne["date_echeance"] = ""
    if rng.random() < 0.015:
        ligne["tva"] = ""
    if rng.random() < 0.020:
        ligne["statut"] = ""
    r = rng.random()
    if r < 0.008:
        ligne["montant_ht"] = ""
    elif r < 0.015:
        ligne["montant_ht"] = rng.choice(["à vérifier", "N/A", "voir devis", "???"])
    return ligne


def ajouter_doublons(rng, lignes: list[dict], factures: list[dict], fautes: dict) -> list[dict]:
    """Copie des factures déjà présentes, parfois écrites autrement (double saisie)."""
    for f in rng.sample(factures, NB_DOUBLONS):
        copie = salir_ligne(rng, f, fautes)
        if rng.random() < 0.3:
            copie["numero_facture"] = f" {f['numero_facture'].lower()} "  # "f2025-00012 "
        lignes.append(copie)
    return lignes


def main() -> None:
    rng = random.Random(SEED)
    factures = generer_factures(rng)
    fautes = {nom: faute_de_frappe(rng, nom) for nom, _, _ in CLIENTS}

    lignes = [salir_ligne(rng, f, fautes) for f in factures]
    lignes = ajouter_doublons(rng, lignes, factures, fautes)
    rng.shuffle(lignes)                                 # un vrai export n'est pas trié

    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with open(SORTIE, "w", newline="", encoding="utf-8") as fichier:
        writer = csv.DictWriter(fichier, fieldnames=list(lignes[0].keys()), delimiter=";")
        writer.writeheader()
        writer.writerows(lignes)

    print(f"{len(lignes)} lignes écrites dans {SORTIE}")
    print(f"  dont {NB_FACTURES} factures uniques et {NB_DOUBLONS} doublons")


if __name__ == "__main__":
    main()
