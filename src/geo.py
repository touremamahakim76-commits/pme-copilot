"""Carte des clients : où sont les clients, combien ils doivent, et s'ils paient en retard.

Les positions sont FICTIVES (comme les clients) : chaque client de démo est placé
dans une commune de la région lyonnaise (data/clients_geo.csv). Un fichier importé
sans ces clients n'aura simplement pas de carte.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

FICHIER_GEO = Path(__file__).resolve().parent.parent / "data" / "clients_geo.csv"


def charger_geo(chemin: Path = FICHIER_GEO) -> pd.DataFrame:
    if not Path(chemin).exists():
        return pd.DataFrame(columns=["client", "ville", "lat", "lon"])
    return pd.read_csv(chemin, sep=";", encoding="utf-8")


def clients_sur_carte(synthese: pd.DataFrame, geo: pd.DataFrame | None = None) -> pd.DataFrame:
    """Une ligne par client localisé : encours, montant en retard, part payée en retard.
    synthese : sortie de kpis.synthese_clients."""
    geo = charger_geo() if geo is None else geo
    carte = synthese.merge(geo, on="client", how="inner")
    carte["taux_retard"] = 1 - carte["taux_a_l_heure"].astype(float).fillna(0.5)
    return carte.sort_values("encours_ttc", ascending=False).reset_index(drop=True)
