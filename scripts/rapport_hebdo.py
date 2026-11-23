"""Rapport hebdomadaire des KPIs (texte), avec alerte Telegram optionnelle.

Usage :
    python scripts/rapport_hebdo.py                 semaine qui se termine le 31/10/2026 (date fixe de la démo)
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
from src.export import DATE_REFERENCE_DEMO, charger_demo  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Rapport hebdomadaire PME Copilot")
    parser.add_argument("--fin", help="dernier jour de la semaine (AAAA-MM-JJ)")
    parser.add_argument("--telegram", action="store_true", help="envoyer sur Telegram si configuré")
    args = parser.parse_args()

    fin = args.fin or DATE_REFERENCE_DEMO
    df, _ = charger_demo(enrichi=True, date_reference=fin)     # retards calculés à la date du rapport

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
