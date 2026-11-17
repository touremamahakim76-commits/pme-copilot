"""Crée les 30 cas de référence du modèle de retard (à lancer UNE fois).

Usage : python scripts/creer_cas_reference.py
Sortie : data/cas_reference.csv (versionné dans Git, ne plus le modifier)

Les cas sont pris dans la période de TEST (jamais vue à l'entraînement) :
- 10 « évident · retard »    : client en retard >= 90 % du temps, et la facture a bien été en retard
- 10 « évident · à l'heure » : client en retard <= 25 % du temps, et la facture a bien été payée à l'heure
- 10 « ambigu »              : client entre 40 % et 75 % de retards, issue réelle quelconque

Les cas évidents servent de garde-fou : un modèle correct DOIT les réussir.
Les cas ambigus montrent où le modèle hésite.
"""

import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from src.cleaning import clean_invoices, load_invoices  # noqa: E402
from src.export import FICHIER_DEMO  # noqa: E402
from src.features import CIBLE, construire_dataset, date_coupure_auto  # noqa: E402

SORTIE = RACINE / "data" / "cas_reference.csv"
GRAINE = 42


def choisir(candidats: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """n cas, en variant les clients autant que possible."""
    melange = candidats.sample(frac=1, random_state=GRAINE)
    un_par_client = melange.drop_duplicates("client")
    reste = melange.drop(un_par_client.index)
    return pd.concat([un_par_client, reste]).head(n)


def main() -> None:
    df, _ = clean_invoices(load_invoices(FICHIER_DEMO))
    ds = construire_dataset(df)
    test = ds[ds[CIBLE].notna() & (ds["date_facture"] >= date_coupure_auto(ds))]
    test = test[test["client"] != "Client inconnu"]             # historique non fiable
    assez = test["hist_nb_factures"] >= 10

    groupes = {
        "évident · retard": test[assez & (test["hist_taux_retard"] >= 0.9) & (test[CIBLE] == 1)],
        "évident · à l'heure": test[assez & (test["hist_taux_retard"] <= 0.25) & (test[CIBLE] == 0)],
        "ambigu": test[assez & test["hist_taux_retard"].between(0.4, 0.75)],
    }
    cas = pd.concat([choisir(g).assign(categorie=nom) for nom, g in groupes.items()])
    cas["attendu"] = cas[CIBLE].astype(int)
    cas["pourquoi"] = (
        "Client en retard sur " + (cas["hist_taux_retard"] * 100).round().astype(int).astype(str)
        + " % de ses " + cas["hist_nb_factures"].astype(int).astype(str) + " factures passées"
    )
    colonnes = ["numero_facture", "client", "date_facture", "montant_ht", "categorie", "attendu", "pourquoi"]
    cas[colonnes].to_csv(SORTIE, index=False, sep=";", encoding="utf-8-sig", date_format="%Y-%m-%d")
    print(f"{len(cas)} cas écrits dans {SORTIE}")
    print(cas.groupby("categorie")["attendu"].agg(["count", "mean"]))


if __name__ == "__main__":
    main()
