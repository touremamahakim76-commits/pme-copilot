"""Automatisation (brique 5) : relances, rapport hebdomadaire, alerte Telegram.

Principes :
- Les e-mails de relance sont des BROUILLONS (.txt). Rien n'est envoyé : un humain relit.
- Telegram est DÉSACTIVÉ par défaut. Il s'active seulement si les deux variables
  d'environnement TELEGRAM_BOT_TOKEN et TELEGRAM_CHAT_ID existent (fichier .env, jamais sur GitHub).
- Tous les chiffres viennent de src/kpis.py et src/forecast.py : rien n'est recalculé ici.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

from src.cleaning import sans_accents
from src.features import date_arrete
from src.forecast import prevoir
from src.kpis import clients_a_relancer, encours, factures_en_retard, taux_paiement_a_l_heure

ENTREPRISE = "BTP Démo (entreprise fictive)"


# ---------- Format français ----------

def euros(x: float) -> str:
    """1800 -> '1 800,00 €' (espace insécable entre les milliers)."""
    return f"{x:,.2f}".replace(",", " ").replace(".", ",") + " €"


def date_fr(d) -> str:
    return pd.Timestamp(d).strftime("%d/%m/%Y")


# ---------- 1. E-mails de relance (brouillons) ----------

def niveau_relance(retard_max_jours: int) -> tuple[str, str]:
    """Le ton dépend du retard le plus ancien : (niveau, phrase d'introduction)."""
    if retard_max_jours <= 30:
        return ("Rappel amical",
                "Sauf erreur de notre part, les factures ci-dessous restent à régler. "
                "Il s'agit peut-être d'un simple oubli.")
    if retard_max_jours <= 90:
        return ("Relance",
                "Malgré nos précédents rappels, les factures ci-dessous restent impayées. "
                "Merci de procéder au règlement sous 8 jours.")
    return ("Dernière relance avant mise en demeure",
            "Certaines factures ci-dessous sont impayées depuis plus de 90 jours. Sans règlement "
            "sous 8 jours, nous serons contraints d'engager une procédure de recouvrement.")


def emails_relance(df: pd.DataFrame) -> list[dict]:
    """Un brouillon d'e-mail par client ayant des factures en retard (le plus gros montant d'abord)."""
    resume = clients_a_relancer(df, n=len(df))
    brouillons = []
    for ligne in resume.itertuples():
        factures = (df[(df["client"] == ligne.client) & (df["statut"] == "en retard")]
                    .sort_values("jours_retard", ascending=False))
        niveau, intro = niveau_relance(int(ligne.retard_max_jours))
        lignes_factures = "\n".join(
            f"  - {f.numero_facture} du {date_fr(f.date_facture)}, échue le {date_fr(f.date_echeance)} "
            f"({int(f.jours_retard)} j de retard) : {euros(f.montant_ttc)} TTC"
            for f in factures.itertuples())
        corps = (
            f"À : (adresse de {ligne.client} à compléter)\n"
            f"Objet : {niveau} - {ligne.nb_factures} facture(s) en attente de règlement\n\n"
            f"Bonjour,\n\n{intro}\n\n{lignes_factures}\n\n"
            f"Total dû : {euros(ligne.montant_du_ttc)} TTC.\n\n"
            "Si le règlement a déjà été effectué, merci de ne pas tenir compte de ce message "
            "et de nous transmettre la date du virement.\n\n"
            f"Cordialement,\nLe service comptabilité\n{ENTREPRISE}\n\n"
            "--- BROUILLON généré par PME Copilot : à relire avant envoi ---\n"
        )
        brouillons.append({"client": ligne.client, "niveau": niveau, "nb_factures": int(ligne.nb_factures),
                           "montant_ttc": float(ligne.montant_du_ttc), "corps": corps})
    return brouillons


def nom_fichier(client: str) -> str:
    """« Rénov'Habitat » -> « renov_habitat.txt » (nom de fichier sans risque)."""
    return re.sub(r"[^a-z0-9]+", "_", sans_accents(client).lower()).strip("_") + ".txt"


def ecrire_brouillons(brouillons: list[dict], dossier: Path) -> list[Path]:
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    chemins = []
    for b in brouillons:
        chemin = dossier / nom_fichier(b["client"])
        chemin.write_text(b["corps"], encoding="utf-8")
        chemins.append(chemin)
    return chemins


# ---------- 2. Rapport hebdomadaire ----------

def kpis_semaine(df: pd.DataFrame, fin=None) -> dict:
    """Les chiffres de la semaine qui se termine le jour « fin » (par défaut : dernière date du fichier)."""
    fin = pd.Timestamp(fin).normalize() if fin is not None else date_arrete(df)
    debut = fin - pd.Timedelta(days=6)
    semaine = lambda col: df[col].between(debut, fin)                         # noqa: E731
    emises, payees = df[semaine("date_facture")], df[semaine("date_paiement")]
    nouvelles_retard = df[(df["statut"] == "en retard") & semaine("date_echeance")]
    treso = prevoir(df, fin, "V2")
    relance = clients_a_relancer(df, n=3)
    return {
        "debut": debut, "fin": fin,
        "factures_emises": len(emises), "ca_emis_ht": float(emises["montant_ht"].sum()),
        "factures_payees": len(payees), "encaisse_ttc": float(payees["montant_ttc"].sum()),
        "nouvelles_en_retard": len(nouvelles_retard),
        "encours_ttc": encours(df),
        "en_retard": factures_en_retard(df),
        "taux_a_l_heure": taux_paiement_a_l_heure(df),
        "attendu_4_semaines": float(treso["montant_ttc"].head(4).sum()),
        "a_relancer": relance,
    }


def rapport_hebdo(df: pd.DataFrame, fin=None) -> str:
    k = kpis_semaine(df, fin)
    top = "\n".join(f"  {i}. {r.client} : {euros(r.montant_du_ttc)} ({r.nb_factures} factures, "
                    f"jusqu'à {r.retard_max_jours} j de retard)"
                    for i, r in enumerate(k["a_relancer"].itertuples(), start=1)) or "  (aucun)"
    taux = "inconnu" if k["taux_a_l_heure"] is None else f"{k['taux_a_l_heure'] * 100:.0f} %"
    return (
        f"📊 PME Copilot - Rapport de la semaine du {date_fr(k['debut'])} au {date_fr(k['fin'])}\n"
        f"{ENTREPRISE} · données fictives\n\n"
        f"CETTE SEMAINE\n"
        f"- Factures émises : {k['factures_emises']} ({euros(k['ca_emis_ht'])} HT)\n"
        f"- Paiements reçus : {k['factures_payees']} ({euros(k['encaisse_ttc'])} TTC)\n"
        f"- Factures passées en retard : {k['nouvelles_en_retard']}\n\n"
        f"SITUATION\n"
        f"- Encours total : {euros(k['encours_ttc'])} TTC\n"
        f"- En retard : {k['en_retard']['nombre']} factures, {euros(k['en_retard']['montant_ttc'])} TTC\n"
        f"- Factures payées à l'heure : {taux}\n"
        f"- Encaissements attendus sous 4 semaines : {euros(k['attendu_4_semaines'])} TTC\n\n"
        f"À RELANCER EN PRIORITÉ\n{top}\n"
    )


# ---------- 3. Alerte Telegram (optionnelle) ----------

def charger_env(chemin: Path | str = ".env") -> None:
    """Lit un fichier .env simple (CLE=valeur) sans écraser les variables déjà définies.
    Le fichier .env est ignoré par Git : les clés ne partent jamais sur GitHub."""
    chemin = Path(chemin)
    if not chemin.exists():
        return
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if ligne and not ligne.startswith("#") and "=" in ligne:
            cle, valeur = ligne.split("=", 1)
            os.environ.setdefault(cle.strip(), valeur.strip().strip('"').strip("'"))


def telegram_configure() -> bool:
    return bool(os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"))


def envoyer_telegram(texte: str, envoyeur=None) -> str:
    """Envoie le texte sur Telegram SI c'est configuré. Renvoie un message de statut, ne plante jamais.
    envoyeur : pour les tests, une fonction (url, donnees) -> None qui remplace l'appel réseau."""
    if not telegram_configure():
        return "Telegram désactivé (TELEGRAM_BOT_TOKEN et TELEGRAM_CHAT_ID absents)."
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage"
    donnees = {"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": texte[:4000]}
    try:
        if envoyeur:
            envoyeur(url, donnees)
        else:
            req = urllib.request.Request(url, data=json.dumps(donnees).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=15).close()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return f"Échec de l'envoi Telegram ({e.__class__.__name__}) : le rapport reste disponible en fichier."
    return "Rapport envoyé sur Telegram."
