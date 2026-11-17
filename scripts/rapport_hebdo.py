"""Rapport hebdomadaire des KPIs (texte), avec alerte Telegram optionnelle.

Usage :
    python scripts/rapport_hebdo.py                 semaine qui se termine à la dernière date du fichier
    python scripts/rapport_hebdo.py --fin 2026-10-24
    python scripts/rapport_hebdo.py --telegram      envoie aussi sur Telegram SI configuré (.env)

Sortie : sorties/rapport_<date>.txt
Telegram est désactivé par défaut : il faut TELEGRAM_BOT_TOKEN et TELEGRAM_CHAT_ID (voir .env.example).
"""

import argparse
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from src.automatisation import charger_env, envoyer_telegram, kpis_semaine, rapport_hebdo  # noqa: E402
from src.cleaning import clean_invoices, load_invoices  # noqa: E402
from src.export import FICHIER_DEMO  # noqa: E402
from src.features import date_arrete  # noqa: E402
from src.kpis import add_columns  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Rapport hebdomadaire PME Copilot")
    parser.add_argument("--fin", help="dernier jour de la semaine (AAAA-MM-JJ)")
    parser.add_argument("--telegram", action="store_true", help="envoyer sur Telegram si configuré")
    args = parser.parse_args()

    brut = load_invoices(FICHIER_DEMO)
    df, _ = clean_invoices(brut)
    fin = args.fin or date_arrete(df).date().isoformat()
    df, _ = clean_invoices(brut, fin)                  # retards calculés à la date du rapport
    df = add_columns(df, fin)

    texte = rapport_hebdo(df, fin)
    print(texte)
    sortie = RACINE / "sorties" / f"rapport_{kpis_semaine(df, fin)['fin'].date()}.txt"
    sortie.parent.mkdir(exist_ok=True)
    sortie.write_text(texte, encoding="utf-8")
    print(f"Rapport écrit dans {sortie.relative_to(RACINE)}")

    if args.telegram:
        charger_env(RACINE / ".env")
        print(envoyer_telegram(texte))


if __name__ == "__main__":
    main()
