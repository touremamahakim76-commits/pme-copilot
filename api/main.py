"""API de PME Copilot (brique 6), avec FastAPI.

Lancement :  uvicorn api.main:app --reload
Documentation interactive :  http://localhost:8000/docs

Mêmes fonctions que l'appli Streamlit (src/) : l'API ne recalcule rien elle-même.
Données : le fichier de démo (fictif). Date de référence des retards : aujourd'hui,
ou la variable d'environnement PME_DATE_REFERENCE (AAAA-MM-JJ) pour des résultats reproductibles.
"""

from __future__ import annotations

import os
from functools import lru_cache

import pandas as pd
from fastapi import FastAPI, Query
from pydantic import BaseModel, Field

from src.assistant import preparer_contexte, repondre, repondre_avec_ia
from src.cleaning import clean_invoices, load_invoices
from src.export import FICHIER_DEMO
from src.kpis import add_columns, balance_agee, compute_kpis
from src.llm import MODELE, ollama_disponible
from src.rag import charger_base

app = FastAPI(
    title="PME Copilot API",
    description="Factures d'une PME du BTP (données fictives) : indicateurs, retards et assistant. "
                "Les chiffres viennent toujours des mêmes fonctions que le tableau de bord.",
    version="1.0.0",
)


def date_reference() -> str:
    return os.environ.get("PME_DATE_REFERENCE") or pd.Timestamp.today().date().isoformat()


@lru_cache(maxsize=4)
def donnees(date_ref: str):
    """Nettoyage + indicateurs + contexte de l'assistant, calculés une fois par date."""
    df, rapport = clean_invoices(load_invoices(FICHIER_DEMO), date_ref)
    df = add_columns(df, date_ref)
    return df, compute_kpis(df), preparer_contexte(df, rapport), charger_base()


def arrondi(x):
    return None if x is None else round(float(x), 2)


# ---------- Routes ----------

@app.get("/health", summary="L'API fonctionne-t-elle ?")
def health():
    df, *_ = donnees(date_reference())
    return {"statut": "ok", "factures": len(df), "ia_locale": ollama_disponible(),
            "date_reference": date_reference()}


@app.get("/kpis", summary="Indicateurs clés")
def kpis():
    _, k, *_ = donnees(date_reference())
    return {
        "date_reference": date_reference(),
        "nb_factures": k["nb_factures"],
        "nb_clients": k["nb_clients"],
        "ca_total_ht": arrondi(k["ca_total"]),
        "encours_ttc": arrondi(k["encours_ttc"]),
        "factures_en_retard": k["en_retard"]["nombre"],
        "montant_en_retard_ttc": arrondi(k["en_retard"]["montant_ttc"]),
        "delai_moyen_paiement_jours": arrondi(k["delai_moyen_paiement"]),
        "taux_paye_a_l_heure": arrondi(k["taux_a_l_heure"]),
    }


@app.get("/retards", summary="Factures en retard, balance âgée et clients à relancer")
def retards(client: str | None = Query(None, description="Filtrer sur un client (nom exact)"),
            limite: int = Query(20, ge=1, le=500, description="Nombre maximum de factures renvoyées")):
    df, k, *_ = donnees(date_reference())
    if client:
        df = df[df["client"] == client]
    retard = df[df["statut"] == "en retard"].sort_values("jours_retard", ascending=False)
    colonnes = ["numero_facture", "client", "date_echeance", "montant_ttc", "jours_retard"]
    factures = retard[colonnes].head(limite).assign(
        date_echeance=lambda d: d["date_echeance"].dt.date.astype(str),
        jours_retard=lambda d: d["jours_retard"].astype(int))
    return {
        "nombre": len(retard),
        "montant_ttc": arrondi(retard["montant_ttc"].sum()),
        "balance_agee": balance_agee(df).to_dict(orient="records"),
        "clients_a_relancer": k["clients_a_relancer"].head(10).to_dict(orient="records") if not client else [],
        "factures": factures.to_dict(orient="records"),
    }


class Question(BaseModel):
    question: str = Field(..., min_length=2, max_length=500, examples=["Combien me doit Dupont BTP ?"])
    ia: bool = Field(True, description="Reformuler avec le modèle local si disponible")


@app.post("/assistant", summary="Poser une question à l'assistant")
def assistant(q: Question):
    """Réponse vérifiée par le garde-fou si le modèle local tourne ; sinon réponse sans IA (jamais d'erreur)."""
    *_, ctx, base = donnees(date_reference())
    avec_ia = q.ia and ollama_disponible()
    r = repondre_avec_ia(q.question, ctx, base) if avec_ia else repondre(q.question, ctx, base)
    return {
        "question": q.question,
        "reponse": r.texte,
        "intention": r.intention,
        "client": r.client,
        "mode": r.mode if avec_ia else "sans IA (version légère)",
        "verification": r.verification,
        "faits": r.faits,
        "sources": [p.reference for p in r.passages],
        "modele": MODELE if avec_ia else None,
    }
