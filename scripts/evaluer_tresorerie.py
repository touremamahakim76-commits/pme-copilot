"""Backtest de la prévision de trésorerie V0 / V1 / V2.

Usage : python scripts/evaluer_tresorerie.py

On se replace à plusieurs dates passées (toutes les 4 semaines), on prévoit
les 12 semaines suivantes avec ce qu'on savait ce jour-là, puis on compare
à ce qui est vraiment rentré.
"""

import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from src.cleaning import clean_invoices, load_invoices  # noqa: E402
from src.export import FICHIER_DEMO  # noqa: E402
from src.features import date_arrete  # noqa: E402
from src.forecast import backtest, prevoir, resume_backtest  # noqa: E402

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", None)


def main() -> None:
    df, _ = clean_invoices(load_invoices(FICHIER_DEMO))
    bt = backtest(df)
    print(f"Backtest sur {bt['date_reference'].nunique()} dates "
          f"({bt['date_reference'].min()} -> {bt['date_reference'].max()})\n")
    print("1) Erreur moyenne (plus c'est bas, mieux c'est)\n", resume_backtest(bt), "\n", sep="")

    ref = date_arrete(df)
    prev = prevoir(df, ref, "V2")
    print(f"2) Prévision V2 au {ref.date()} : {prev['montant_ttc'].sum():,.0f} € attendus sur 12 semaines"
          .replace(",", " "))
    print(prev.assign(debut=prev["debut"].dt.date, fin=prev["fin"].dt.date).to_string(index=False))


if __name__ == "__main__":
    main()
