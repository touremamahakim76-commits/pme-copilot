"""Simulateur « Et si… ? » (trésorerie) : que se passe-t-il si on agit ?

On part de la prévision V2 (src/forecast.py) : pour chaque facture ouverte, la part
du montant attendue chaque semaine. On applique ensuite 3 leviers, dans cet ordre :

1. Relancer plus tôt : chaque encaissement prévu arrive k semaines plus tôt
   (au plus tôt en semaine 1).
2. Récupérer une partie des litiges : pour les factures échues depuis plus de 90 jours,
   la part qu'on ne s'attendait plus à encaisser est en partie récupérée,
   répartie à partir de la semaine 5 (un recouvrement prend du temps).
3. Des clients paient tout cette semaine : toutes leurs factures ouvertes
   arrivent en semaine 1 (cela remplace la prévision pour ces clients).

Aucun levier ne peut faire encaisser plus que le montant réellement dû.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.features import date_arrete
from src.forecast import HORIZON, JOURS_ABANDON, factures_ouvertes, repartition

SEMAINE_DEBUT_RECOUVREMENT = 5


def simuler(df: pd.DataFrame, date_reference=None, clients_qui_paient=(), semaines_plus_tot: int = 0,
            part_litiges_recuperee: float = 0.0, horizon: int = HORIZON) -> dict:
    ref = pd.Timestamp(date_reference) if date_reference is not None else date_arrete(df)
    if semaines_plus_tot < 0 or not 0 <= part_litiges_recuperee <= 1:
        raise ValueError("Leviers hors limites : semaines >= 0 et part récupérée entre 0 et 100 %.")

    base = repartition(df, ref, "V2", horizon)                         # factures x semaines (€)
    ouvertes = factures_ouvertes(df, ref).set_index("numero_facture").loc[base.index]
    sim = base.to_numpy(copy=True)

    # 1. Relancer plus tôt : on décale les colonnes vers la gauche
    if semaines_plus_tot:
        decale = np.zeros_like(sim)
        for s in range(horizon):
            decale[:, max(0, s - semaines_plus_tot)] += sim[:, s]
        sim = decale

    # 2. Litiges récupérés (factures échues depuis plus de 90 jours)
    if part_litiges_recuperee:
        litige = (ref - ouvertes["date_echeance"]).dt.days.to_numpy() > JOURS_ABANDON
        jamais = np.clip(ouvertes["montant_ttc"].to_numpy() - base.sum(axis=1).to_numpy(), 0, None)
        semaines = range(SEMAINE_DEBUT_RECOUVREMENT - 1, horizon)
        if len(semaines):
            recupere = jamais * litige * part_litiges_recuperee / len(semaines)
            for s in semaines:
                sim[:, s] += recupere

    # 3. Clients qui paient tout cette semaine
    paie = ouvertes["client"].isin(list(clients_qui_paient)).to_numpy()
    sim[paie, :] = 0
    sim[paie, 0] = ouvertes.loc[paie, "montant_ttc"].to_numpy()

    semaines = pd.Index(range(1, horizon + 1), name="semaine")
    serie_base = pd.Series(base.sum().to_numpy(), index=semaines)
    serie_sim = pd.Series(sim.sum(axis=0), index=semaines)
    detail = pd.DataFrame({
        "debut": [ref + pd.Timedelta(days=7 * (s - 1) + 1) for s in semaines],
        "base": serie_base.round(2).to_numpy(),
        "scenario": serie_sim.round(2).to_numpy(),
    }, index=semaines).reset_index()
    return {
        "detail": detail,
        "base_4": round(float(serie_base.head(4).sum()), 2),
        "scenario_4": round(float(serie_sim.head(4).sum()), 2),
        "base_12": round(float(serie_base.sum()), 2),
        "scenario_12": round(float(serie_sim.sum()), 2),
        "encours": round(float(ouvertes["montant_ttc"].sum()), 2),
        "ref": ref,
    }
