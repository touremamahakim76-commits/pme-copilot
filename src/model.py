"""Modèles de prédiction des retards de paiement (brique 3).

Trois niveaux, du plus simple au plus élaboré. On compare toujours à plus simple que soi :
- V0 « toujours en retard » : référence naïve (prédit la classe la plus fréquente)
- V1 « règle métier »      : probabilité de retard = taux de retard passé du client
- V2 « régression logistique » : combine toutes les variables

Pourquoi une régression logistique et pas un modèle plus complexe ?
Elle est rapide, robuste avec peu de données, et EXPLICABLE : chaque variable
a un poids lisible. L'assistant IA de la brique 4 pourra l'expliquer.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, brier_score_loss, f1_score, precision_score, recall_score, roc_auc_score,
)
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from src.features import CIBLE, VARIABLES

SEUIL_V1 = 0.5                      # règle métier : en retard si >= 50 % de retards passés
SEUILS_TESTES = np.round(np.arange(0.30, 0.80, 0.05), 2)

NOMS_VARIABLES = {
    "hist_taux_retard": "Taux de retard passé du client",
    "hist_retard_moyen": "Retard moyen passé du client",
    "part_impayes_en_cours": "Part d'impayés en cours du client",
    "log_montant_ht": "Montant de la facture",
    "delai_accorde": "Délai de paiement accordé",
    "tva": "Taux de TVA",
}


@dataclass
class ModeleV2:
    """La V2 = le pipeline scikit-learn + le seuil de décision choisi en validation."""
    pipeline: Pipeline
    seuil: float

    def proba(self, ds: pd.DataFrame) -> np.ndarray:
        return self.pipeline.predict_proba(ds[VARIABLES])[:, 1]


# ---------- Les trois versions ----------

def proba_v0(ds: pd.DataFrame) -> np.ndarray:
    """V0 : prédit toujours « en retard » (la classe la plus fréquente)."""
    return np.ones(len(ds))


def proba_v1(ds: pd.DataFrame) -> np.ndarray:
    """V1 : le passé du client = sa probabilité de retard."""
    return ds["hist_taux_retard"].to_numpy(dtype=float)


def _pipeline() -> Pipeline:
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))


def choisir_seuil(train: pd.DataFrame, part_validation: float = 0.25) -> float:
    """Choisit le seuil sur les 25 % les plus RÉCENTS de l'entraînement (validation).

    Jamais sur le test : sinon on « triche » en réglant le modèle sur l'examen.
    """
    train = train.sort_values("date_facture")
    n_fit = int(len(train) * (1 - part_validation))
    fit, val = train.iloc[:n_fit], train.iloc[n_fit:]
    if fit[CIBLE].nunique() < 2 or val.empty:
        return 0.5
    proba = _pipeline().fit(fit[VARIABLES], fit[CIBLE].astype(int)).predict_proba(val[VARIABLES])[:, 1]
    y = val[CIBLE].astype(int)
    return float(max(SEUILS_TESTES, key=lambda s: (accuracy_score(y, proba >= s), -abs(s - 0.5))))


def entrainer_v2(train: pd.DataFrame) -> ModeleV2:
    """V2 : seuil choisi en validation, puis modèle ré-entraîné sur tout l'entraînement."""
    seuil = choisir_seuil(train)
    pipeline = _pipeline().fit(train[VARIABLES], train[CIBLE].astype(int))
    return ModeleV2(pipeline, seuil)


# ---------- Évaluation ----------

def evaluer(y_vrai, proba, seuil: float = 0.5) -> dict:
    """Les métriques classiques, expliquées :
    - exactitude : % de bonnes réponses
    - précision  : quand le modèle dit « retard », % de fois où c'est vrai
    - rappel     : % des vrais retards que le modèle a repérés
    - f1         : moyenne équilibrée précision / rappel
    - auc        : capacité à classer un retard au-dessus d'un non-retard (0,5 = hasard, 1 = parfait)
    - brier      : erreur sur les probabilités (0 = parfait ; plus c'est bas, mieux c'est)
    """
    y_vrai = np.asarray(y_vrai, dtype=int)
    proba = np.asarray(proba, dtype=float)
    y_pred = (proba >= seuil).astype(int)
    auc = roc_auc_score(y_vrai, proba) if len(set(y_vrai)) == 2 and len(set(proba)) > 1 else 0.5
    return {
        "exactitude": round(accuracy_score(y_vrai, y_pred), 3),
        "precision": round(precision_score(y_vrai, y_pred, zero_division=0), 3),
        "rappel": round(recall_score(y_vrai, y_pred, zero_division=0), 3),
        "f1": round(f1_score(y_vrai, y_pred, zero_division=0), 3),
        "auc": round(float(auc), 3),
        "brier": round(brier_score_loss(y_vrai, proba), 3),
    }


def comparer_versions(train: pd.DataFrame, test: pd.DataFrame) -> tuple[pd.DataFrame, ModeleV2]:
    """Entraîne V2 sur train, évalue V0 / V1 / V2 sur test. Renvoie (tableau, modèle V2)."""
    v2 = entrainer_v2(train)
    y = test[CIBLE]
    lignes = {
        "V0 · toujours en retard": evaluer(y, proba_v0(test)),
        "V1 · règle métier": evaluer(y, proba_v1(test), SEUIL_V1),
        f"V2 · régression logistique (seuil {v2.seuil:g})": evaluer(y, v2.proba(test), v2.seuil),
    }
    return pd.DataFrame(lignes).T, v2


def importance_variables(v2: ModeleV2) -> pd.DataFrame:
    """Poids de chaque variable (variables mises à la même échelle, donc comparables).
    Poids > 0 : augmente le risque de retard. Poids < 0 : le diminue."""
    poids = v2.pipeline[-1].coef_[0]
    return (pd.DataFrame({"variable": [NOMS_VARIABLES[v] for v in VARIABLES], "poids": poids.round(3)})
              .assign(abs=lambda d: d["poids"].abs())
              .sort_values("abs", ascending=False).drop(columns="abs").reset_index(drop=True))


def niveau_risque(p: float) -> str:
    if p >= 0.7:
        return "🔴 Élevé"
    if p >= 0.4:
        return "🟠 Moyen"
    return "🟢 Faible"


def risques_a_venir(ds: pd.DataFrame) -> pd.DataFrame:
    """Factures pas encore échues : risque de retard selon la règle retenue (V1),
    avec une explication en une phrase. Triées du plus risqué au moins risqué."""
    a_venir = ds[ds[CIBLE].isna() & (ds["statut"] != "payée")].copy()
    a_venir["risque"] = proba_v1(a_venir)
    a_venir["niveau"] = a_venir["risque"].map(niveau_risque)
    a_venir["montant_ttc"] = (a_venir["montant_ht"] * (1 + a_venir["tva"] / 100)).round(2)
    nb = a_venir["hist_nb_factures"].astype(int)
    a_venir["pourquoi"] = np.where(
        nb == 0, "Nouveau client : pas d'historique, risque neutre",
        "En retard sur " + (a_venir["risque"] * 100).round().astype(int).astype(str)
        + " % de ses " + nb.astype(str) + " factures passées")
    colonnes = ["numero_facture", "client", "date_echeance", "montant_ttc", "risque", "niveau", "pourquoi"]
    return a_venir.sort_values(["risque", "montant_ttc"], ascending=False)[colonnes].reset_index(drop=True)


def evaluer_cas_reference(ds: pd.DataFrame, cas: pd.DataFrame, v2: ModeleV2) -> pd.DataFrame:
    """Applique V1 et V2 aux cas de référence. Une ligne par cas, avec juste / faux."""
    lignes = ds.set_index("numero_facture").loc[cas["numero_facture"]].reset_index()
    resultat = cas[["numero_facture", "client", "categorie", "attendu"]].copy()
    resultat["proba_v1"] = proba_v1(lignes).round(2)
    resultat["proba_v2"] = v2.proba(lignes).round(2)
    resultat["juste_v1"] = (resultat["proba_v1"] >= SEUIL_V1).astype(int) == resultat["attendu"]
    resultat["juste_v2"] = (resultat["proba_v2"] >= v2.seuil).astype(int) == resultat["attendu"]
    return resultat
