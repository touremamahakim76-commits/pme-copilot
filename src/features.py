"""Préparation des données pour le machine learning (brique 3).

Question posée au modèle : « Le jour où j'émets cette facture,
va-t-elle être payée en retard ? »

Règle d'or : AUCUNE FUITE DE DONNÉES.
Une variable n'est autorisée que si on la connaissait le jour de l'émission
de la facture. Exemple interdit : la date de paiement de la facture elle-même,
ou le comportement futur du client.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Variables données au modèle (toutes connues le jour de l'émission).
# On n'utilise QUE des variables stables dans le temps. Écartées après test :
# - hist_nb_factures : ne fait qu'augmenter -> le modèle confond « ancien client » et « période récente »
# - mois_facture : entraînement (mai-févr.) et test (mars-oct.) ne couvrent pas les mêmes mois
# Elles faisaient perdre 4 points d'exactitude à la V2 (voir docs/ML.md).
VARIABLES = [
    "hist_taux_retard",         # part des factures passées du client payées en retard
    "hist_retard_moyen",        # retard moyen (jours) sur ces factures
    "part_impayes_en_cours",    # part des factures passées du client encore impayées ce jour-là
    "log_montant_ht",           # log du montant : écrase les très grosses factures
    "delai_accorde",            # jours entre facture et échéance
    "tva",                      # 20 % neuf, 10 % / 5,5 % rénovation
]
CIBLE = "en_retard"
TAUX_PAR_DEFAUT = 0.5           # client sans historique : on ne sait pas -> 50 %


def date_arrete(df: pd.DataFrame) -> pd.Timestamp:
    """Dernière date connue dans le fichier (date de l'export).

    Pour la démo, c'est plus juste que « aujourd'hui » : le fichier a été
    exporté le 31/10/2026, on ne sait rien de ce qui s'est passé après.
    """
    return max(df["date_facture"].max(), df["date_paiement"].max()).normalize()


def cible(df: pd.DataFrame, date_reference) -> pd.Series:
    """1 = payée (ou sera payée) en retard, 0 = payée à l'heure, NaN = on ne sait pas encore.

    - payée avant ou à l'échéance       -> 0
    - payée après l'échéance            -> 1
    - pas payée et échéance dépassée    -> 1 (déjà en retard, quoi qu'il arrive)
    - pas payée et échéance à venir     -> NaN (c'est justement ce qu'on veut prédire)
    """
    ref = pd.Timestamp(date_reference)
    paye = df["date_paiement"].notna()
    y = pd.Series(np.nan, index=df.index)
    y[paye] = (df.loc[paye, "date_paiement"] > df.loc[paye, "date_echeance"]).astype(float)
    y[~paye & (df["date_echeance"] < ref)] = 1.0
    # Une facture "payée" sans date connue : issue inconnue, on l'écarte
    y[~paye & (df["statut"] == "payée")] = np.nan
    return y


def historique_client(df: pd.DataFrame) -> pd.DataFrame:
    """Pour chaque facture, résume le passé du client TEL QU'IL ÉTAIT CONNU
    le jour de l'émission (date_facture = t).

    On ne regarde que les factures du même client dont l'échéance est passée
    à la date t : à ce moment-là, on sait déjà si elles ont été payées à l'heure.
    - payée avant son échéance           -> à l'heure
    - sinon (payée après, ou pas encore)  -> en retard, vu depuis t
    Le retard est mesuré jusqu'à t au maximum (on ne regarde pas l'avenir).
    """
    sortie = pd.DataFrame(index=df.index, columns=["hist_nb_factures", "hist_taux_retard",
                                                   "hist_retard_moyen", "hist_impayes_en_cours"],
                          dtype=float)
    for _, g in df.groupby("client"):
        echeances = g["date_echeance"].to_numpy()
        paiements = g["date_paiement"].to_numpy()          # NaT si pas payée
        for idx, t in zip(g.index, g["date_facture"].to_numpy()):
            connues = echeances < t                         # issue connue à la date t
            n = int(connues.sum())
            if n == 0:
                sortie.loc[idx] = [0, TAUX_PAR_DEFAUT, 0, 0]
                continue
            ech, pai = echeances[connues], paiements[connues]
            paye_a_temps = ~np.isnat(pai) & (pai <= ech)
            # Date de fin du retard vue depuis t : paiement s'il a eu lieu avant t, sinon t
            fin = np.where(~np.isnat(pai) & (pai < t), pai, t)
            retard_jours = np.clip((fin - ech) / np.timedelta64(1, "D"), 0, None)
            impayes = np.isnat(pai) | (pai >= t)            # pas encore payée à la date t
            sortie.loc[idx] = [n, 1 - paye_a_temps.mean(), retard_jours.mean(), impayes.sum()]
    return sortie


def construire_dataset(df: pd.DataFrame, date_reference=None) -> pd.DataFrame:
    """Tableau prêt pour le ML : identifiants + VARIABLES + CIBLE.

    df : factures nettoyées (sortie de clean_invoices).
    """
    ref = pd.Timestamp(date_reference) if date_reference is not None else date_arrete(df)
    ds = df[["numero_facture", "client", "date_facture", "date_echeance",
             "montant_ht", "statut"]].copy()
    ds["log_montant_ht"] = np.log1p(df["montant_ht"].clip(lower=0))
    ds["tva"] = df["tva"]
    ds["delai_accorde"] = (df["date_echeance"] - df["date_facture"]).dt.days
    ds = ds.join(historique_client(df))
    ds["part_impayes_en_cours"] = ds["hist_impayes_en_cours"] / ds["hist_nb_factures"].clip(lower=1)
    ds[CIBLE] = cible(df, ref)
    return ds


def date_coupure_auto(ds: pd.DataFrame, part_entrainement: float = 0.6) -> pd.Timestamp:
    """Date qui laisse ~60 % des factures connues (les plus anciennes) pour l'entraînement."""
    dates = ds.loc[ds[CIBLE].notna(), "date_facture"].sort_values()
    return dates.iloc[int(len(dates) * part_entrainement)].normalize()


def decoupage_temporel(ds: pd.DataFrame, date_coupure) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Entraînement = factures émises AVANT la coupure, test = APRÈS.

    On ne mélange jamais au hasard : en vrai, on entraîne sur le passé
    pour prédire l'avenir. Seules les factures à l'issue connue sont gardées.
    """
    connues = ds[ds[CIBLE].notna()]
    coupure = pd.Timestamp(date_coupure)
    return connues[connues["date_facture"] < coupure], connues[connues["date_facture"] >= coupure]
