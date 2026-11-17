"""Génère les brouillons d'e-mails de relance (un fichier .txt par client en retard).

Usage : python scripts/relances.py [--date AAAA-MM-JJ]
Sortie : sorties/relances/<date>/<client>.txt

AUCUN e-mail n'est envoyé : ce sont des brouillons à relire, puis à copier dans votre messagerie.
--date : date de référence pour calculer les retards (par défaut : aujourd'hui).
"""

import argparse
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

import pandas as pd  # noqa: E402

from src.automatisation import ecrire_brouillons, emails_relance, euros  # noqa: E402
from src.cleaning import clean_invoices, load_invoices  # noqa: E402
from src.export import FICHIER_DEMO  # noqa: E402
from src.kpis import add_columns  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Brouillons d'e-mails de relance")
    parser.add_argument("--date", default=pd.Timestamp.today().date().isoformat())
    args = parser.parse_args()

    df, _ = clean_invoices(load_invoices(FICHIER_DEMO), args.date)
    brouillons = emails_relance(add_columns(df, args.date))
    dossier = RACINE / "sorties" / "relances" / args.date
    ecrire_brouillons(brouillons, dossier)

    print(f"{len(brouillons)} brouillons écrits dans {dossier.relative_to(RACINE)} (aucun envoi)")
    for b in brouillons:
        print(f"  - {b['client']:<32} {b['niveau']:<40} {euros(b['montant_ttc'])}")


if __name__ == "__main__":
    main()
