"""Prévision de trésorerie (brique 3, étape 3).

Question : « Combien d'argent va rentrer chaque semaine, sur les 12 prochaines semaines,
grâce aux factures DÉJÀ émises et pas encore payées ? »

(Les factures pas encore émises ne sont pas prévues : on ne les connaît pas.)

Trois méthodes, de la plus simple à la plus fine :
- V0 « échéance »      : chaque facture est payée à son échéance (ce que dit la facture)
- V1 « retard moyen »  : échéance + retard moyen habituel du client
- V2 « probabiliste »  : on regarde comment le client a payé ses factures passées
                         qui avaient DÉJÀ autant de retard, et on répartit le montant
                         sur les semaines selon ces cas. Exemple : facture échue depuis
                         20 jours, parmi les factures passées du client encore impayées
                         à J+20, 50 % ont été payées entre J+21 et J+27 -> 50 % du montant
                         en semaine 1, etc. Une partie peut ne jamais rentrer (litiges).

Règle d'or (comme pour le modèle de retard) : à la date de référence, on n'utilise
QUE ce qu'on savait ce jour-là. C'est ce qui permet un backtest honnête.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.features import date_arrete

HORIZON = 12                 # semaines prévues
MIN_HISTORIQUE = 5           # en dessous, on utilise l'historique de toute l'entreprise
JOURS_ABANDON = 90           # échue depuis plus de 90 jours et impayée = considérée perdue
METHODES = {
    "V0": "V0 · à l'échéance",
    "V1": "V1 · retard moyen du client",
    "V2": "V2 · probabiliste",
}


# ---------- Ce qu'on savait à la date de référence ----------

def factures_ouvertes(df: pd.DataFrame, date_reference) -> pd.DataFrame:
    """Factures émises au plus tard à la date de référence et pas encore payées ce jour-là."""
    ref = pd.Timestamp(date_reference)
    pai = df["date_paiement"]
    issue_inconnue = pai.isna() & (df["statut"] == "payée")        # payée, mais quand ? on écarte
    ouvertes = (df["date_facture"] <= ref) & (pai.isna() | (pai > ref)) & ~issue_inconnue
    sortie = df.loc[ouvertes, ["numero_facture", "client", "date_facture",
                               "date_echeance", "date_paiement"]].copy()
    sortie["montant_ttc"] = (df.loc[ouvertes, "montant_ht"] * (1 + df.loc[ouvertes, "tva"] / 100)).round(2)
    return sortie.reset_index(drop=True)


def historique_delais(df: pd.DataFrame, date_reference) -> pd.DataFrame:
    """Délais de paiement connus à la date de référence (jours après l'échéance).

    - facture payée avant ref       -> délai = paiement - échéance (négatif si payée en avance)
    - échue depuis > 90 j, impayée  -> délai = infini (on considère qu'elle ne rentrera pas)
    Les autres (impayées mais récentes) : issue pas encore connue, on ne les compte pas.
    """
    ref = pd.Timestamp(date_reference)
    pai, ech = df["date_paiement"], df["date_echeance"]
    payee = pai.notna() & (pai <= ref)
    abandon = (pai.isna() | (pai > ref)) & (ech < ref - pd.Timedelta(days=JOURS_ABANDON)) \
        & ~(pai.isna() & (df["statut"] == "payée"))
    delais = pd.concat([
        pd.DataFrame({"client": df.loc[payee, "client"], "delai": (pai - ech)[payee].dt.days.astype(float)}),
        pd.DataFrame({"client": df.loc[abandon, "client"], "delai": np.inf}),
    ])
    return delais.reset_index(drop=True)


# ---------- Les trois méthodes : répartition de chaque facture par semaine ----------

def _semaine(jours_apres_ref: np.ndarray) -> np.ndarray:
    """Jour 1 à 7 après la référence -> semaine 1, jour 8 à 14 -> semaine 2, etc."""
    return np.ceil(np.asarray(jours_apres_ref, dtype=float) / 7)


def repartition(df: pd.DataFrame, date_reference=None, methode: str = "V2",
                horizon: int = HORIZON) -> pd.DataFrame:
    """Une ligne par facture ouverte, une colonne par semaine (1..horizon) :
    part du montant TTC attendue cette semaine-là (en €).
    La somme d'une ligne peut être < montant : le reste est attendu plus tard, ou jamais."""
    ref = pd.Timestamp(date_reference) if date_reference is not None else date_arrete(df)
    ouvertes = factures_ouvertes(df, ref)
    hist = historique_delais(df, ref)
    tous = hist["delai"].to_numpy()
    par_client = {c: g["delai"].to_numpy() for c, g in hist.groupby("client")}
    parts = np.zeros((len(ouvertes), horizon))

    for i, f in enumerate(ouvertes.itertuples()):
        deja_ecoule = (ref - f.date_echeance).days                 # > 0 : déjà en retard de x jours
        delais = par_client.get(f.client, np.array([]))
        if len(delais) < MIN_HISTORIQUE:
            delais = tous

        if methode == "V0":
            jours = [max(-deja_ecoule, 1)]                         # échue -> on l'attend tout de suite
            poids = [1.0]
        elif methode == "V1":
            finis = delais[np.isfinite(delais)]
            retard_moyen = finis.mean() if len(finis) else 0.0
            jours = [max(round(retard_moyen) - deja_ecoule, 1)]
            poids = [1.0]
        elif methode == "V2":
            # On sait qu'elle n'est pas payée à ref : seuls les cas « encore impayés à ce stade » comptent
            possibles = delais[delais > deja_ecoule]
            if len(possibles) == 0:
                continue                                           # aucun précédent : on ne prévoit rien
            jours = possibles - deja_ecoule                        # infini -> jamais
            poids = np.full(len(possibles), 1 / len(possibles))
        else:
            raise ValueError(f"Méthode inconnue : {methode}")

        semaines = _semaine(jours)
        for s, p in zip(semaines, poids):
            if 1 <= s <= horizon:
                parts[i, int(s) - 1] += p * f.montant_ttc

    colonnes = list(range(1, horizon + 1))
    return pd.DataFrame(parts, columns=colonnes, index=ouvertes["numero_facture"]).round(2)


def prevoir(df: pd.DataFrame, date_reference=None, methode: str = "V2",
            horizon: int = HORIZON) -> pd.DataFrame:
    """Encaissements attendus par semaine : semaine, debut, fin, montant_ttc."""
    ref = pd.Timestamp(date_reference) if date_reference is not None else date_arrete(df)
    montants = repartition(df, ref, methode, horizon).sum()
    return pd.DataFrame({
        "semaine": montants.index,
        "debut": [ref + pd.Timedelta(days=7 * (s - 1) + 1) for s in montants.index],
        "fin": [ref + pd.Timedelta(days=7 * s) for s in montants.index],
        "montant_ttc": montants.to_numpy().round(2),
    })


# ---------- Backtest : on se replace dans le passé et on compare au réel ----------

def encaissements_reels(df: pd.DataFrame, date_reference, horizon: int = HORIZON) -> np.ndarray:
    """Ce qui est VRAIMENT rentré chaque semaine, pour les factures ouvertes à la référence."""
    ref = pd.Timestamp(date_reference)
    ouvertes = factures_ouvertes(df, ref).dropna(subset=["date_paiement"])
    semaines = _semaine((ouvertes["date_paiement"] - ref).dt.days)
    reel = np.zeros(horizon)
    for s, m in zip(semaines, ouvertes["montant_ttc"]):
        if 1 <= s <= horizon:
            reel[int(s) - 1] += m
    return reel


def dates_backtest(df: pd.DataFrame, horizon: int = HORIZON, pas_jours: int = 28) -> list[pd.Timestamp]:
    """Une date toutes les 4 semaines : au moins 6 mois d'historique avant,
    et les 12 semaines suivantes entièrement connues."""
    debut = df["date_facture"].min().normalize() + pd.Timedelta(days=180)
    fin = date_arrete(df) - pd.Timedelta(weeks=horizon)
    return list(pd.date_range(debut, fin, freq=f"{pas_jours}D"))


def backtest(df: pd.DataFrame, dates=None, horizon: int = HORIZON) -> pd.DataFrame:
    """Pour chaque date passée et chaque méthode : erreurs de prévision.

    - erreur_4s / erreur_12s : écart sur le TOTAL encaissé à 4 / 12 semaines (en % du réel)
    - erreur_hebdo           : écart moyen semaine par semaine (en € )
    """
    dates = dates_backtest(df, horizon) if dates is None else [pd.Timestamp(d) for d in dates]
    lignes = []
    for ref in dates:
        reel = encaissements_reels(df, ref, horizon)
        for code, nom in METHODES.items():
            prevu = prevoir(df, ref, code, horizon)["montant_ttc"].to_numpy()
            lignes.append({
                "date_reference": ref.date(),
                "methode": nom,
                "reel_12s": round(reel.sum(), 2),
                "prevu_12s": round(prevu.sum(), 2),
                "erreur_4s": abs(prevu[:4].sum() - reel[:4].sum()) / max(reel[:4].sum(), 1),
                "erreur_12s": abs(prevu.sum() - reel.sum()) / max(reel.sum(), 1),
                "erreur_hebdo": float(np.abs(prevu - reel).mean()),
            })
    colonnes = ["date_reference", "methode", "reel_12s", "prevu_12s", "erreur_4s", "erreur_12s", "erreur_hebdo"]
    return pd.DataFrame(lignes, columns=colonnes)          # vide si l'historique est trop court


def resume_backtest(bt: pd.DataFrame) -> pd.DataFrame:
    """Moyenne des erreurs par méthode (plus c'est bas, mieux c'est)."""
    resume = bt.groupby("methode", sort=False)[["erreur_4s", "erreur_12s", "erreur_hebdo"]].mean()
    resume[["erreur_4s", "erreur_12s"]] = resume[["erreur_4s", "erreur_12s"]].round(3)
    resume["erreur_hebdo"] = resume["erreur_hebdo"].round(0)
    return resume
