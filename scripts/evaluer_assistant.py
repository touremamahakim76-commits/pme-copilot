"""Évalue l'assistant sur les 30 questions de référence (data/questions_reference.csv).

Usage :
    python scripts/evaluer_assistant.py            sans IA (instantané)
    python scripts/evaluer_assistant.py --ia       avec le modèle local (≈ 5 à 10 min sur un PC sans carte graphique)

Pour chaque question, on vérifie :
- la bonne intention (donc la bonne fonction de calcul) et le bon client ;
- le chiffre attendu présent dans la réponse ;
- avec l'IA : combien de reformulations le garde-fou accepte, et le temps moyen.
"""

import sys
import time
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from src.assistant import preparer_contexte, repondre, repondre_avec_ia  # noqa: E402
from src.cleaning import clean_invoices, load_invoices  # noqa: E402
from src.export import FICHIER_DEMO  # noqa: E402
from src.kpis import add_columns  # noqa: E402
from src.llm import ollama_disponible  # noqa: E402
from src.rag import charger_base  # noqa: E402

QUESTIONS = RACINE / "data" / "questions_reference.csv"


def evaluer(avec_ia: bool = False) -> pd.DataFrame:
    df, rapport = clean_invoices(load_invoices(FICHIER_DEMO))
    ctx, base = preparer_contexte(add_columns(df), rapport), charger_base()
    cas = pd.read_csv(QUESTIONS, sep=";", keep_default_na=False)
    lignes = []
    for c in cas.itertuples():
        debut = time.time()
        r = repondre_avec_ia(c.question, ctx, base) if avec_ia else repondre(c.question, ctx, base)
        texte = r.texte.replace(" ", " ").replace(" ", " ")
        lignes.append({
            "question": c.question,
            "intention_ok": r.intention == c.intention,
            "client_ok": (r.client or "") == c.client,
            "chiffre_ok": c.doit_contenir.lower() in texte.lower(),     # « Balance âgée » = « la balance âgée »
            "mode": r.mode,
            "rejet": r.verification.startswith("Réponse IA non utilisée"),
            "secondes": round(time.time() - debut, 1),
        })
    res = pd.DataFrame(lignes)
    res["juste"] = res["intention_ok"] & res["client_ok"] & res["chiffre_ok"]
    return res


def main() -> None:
    avec_ia = "--ia" in sys.argv
    if avec_ia and not ollama_disponible():
        print("Ollama indisponible : évaluation sans IA.")
        avec_ia = False
    res = evaluer(avec_ia)
    print(f"Réponses justes : {res['juste'].sum()} / {len(res)}  "
          f"(intention {res['intention_ok'].sum()}, client {res['client_ok'].sum()}, chiffre {res['chiffre_ok'].sum()})")
    if avec_ia:
        ia = res[res["mode"].str.startswith("IA")]
        print(f"Reformulées par l'IA et vérifiées : {len(ia)} · rejetées par le garde-fou : {res['rejet'].sum()} "
              f"· temps moyen : {res['secondes'].mean():.1f} s")
    faux = res[~res["juste"]]
    if len(faux):
        print("\nÀ corriger :\n", faux.to_string(index=False), sep="")


if __name__ == "__main__":
    main()
