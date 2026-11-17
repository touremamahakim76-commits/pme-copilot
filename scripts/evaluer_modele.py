"""Évalue les modèles de retard V0 / V1 / V2 sur les données de démo.

Usage : python scripts/evaluer_modele.py

1. Période de test (factures jamais vues à l'entraînement)
2. Poids des variables du modèle V2
3. Les 30 cas de référence (data/cas_reference.csv)
"""

import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from src.cleaning import clean_invoices, load_invoices  # noqa: E402
from src.export import FICHIER_DEMO  # noqa: E402
from src.features import construire_dataset, date_arrete, date_coupure_auto, decoupage_temporel  # noqa: E402
from src.model import comparer_versions, evaluer_cas_reference, importance_variables  # noqa: E402

CAS = RACINE / "data" / "cas_reference.csv"
pd.set_option("display.width", 140)
pd.set_option("display.max_columns", None)


def main() -> None:
    df, _ = clean_invoices(load_invoices(FICHIER_DEMO))
    ds = construire_dataset(df)
    coupure = date_coupure_auto(ds)
    train, test = decoupage_temporel(ds, coupure)

    print(f"Date d'arrêté : {date_arrete(df).date()} · coupure : {coupure.date()}")
    print(f"Entraînement : {len(train)} factures · test : {len(test)} factures "
          f"({test['en_retard'].mean():.0%} en retard)\n")

    tableau, v2 = comparer_versions(train, test)
    print("1) Période de test\n", tableau, "\n", sep="")
    print("2) Poids des variables (V2)\n", importance_variables(v2), "\n", sep="")

    if CAS.exists():
        cas = pd.read_csv(CAS, sep=";", encoding="utf-8-sig")
        res = evaluer_cas_reference(ds, cas, v2)
        par_cat = res.groupby("categorie")[["juste_v1", "juste_v2"]].sum().astype(int)
        par_cat.loc["TOTAL /30"] = par_cat.sum()
        print("3) Cas de référence (nombre de bonnes réponses)\n", par_cat, sep="")
        erreurs = res[~res["juste_v2"]]
        if len(erreurs):
            print("\nErreurs de la V2 :\n", erreurs.drop(columns=["juste_v1", "juste_v2"]).to_string(index=False), sep="")
    else:
        print("3) Pas de cas de référence : lancez  python scripts/creer_cas_reference.py")


if __name__ == "__main__":
    main()
