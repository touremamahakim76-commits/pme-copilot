"""Poser une question à l'assistant depuis le terminal.

Usage :
    python scripts/demander.py "Combien me doit Dupont BTP ?"
    python scripts/demander.py "C'est quoi la balance âgée ?" --sans-ia
    python scripts/demander.py            (mode conversation : tapez vos questions, « q » pour quitter)
"""

import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from src.assistant import preparer_contexte, repondre, repondre_avec_ia  # noqa: E402
from src.cleaning import clean_invoices, load_invoices  # noqa: E402
from src.export import FICHIER_DEMO  # noqa: E402
from src.kpis import add_columns  # noqa: E402
from src.llm import MODELE, ollama_disponible  # noqa: E402
from src.rag import charger_base  # noqa: E402


def afficher(question: str, ctx, base, avec_ia: bool) -> None:
    debut = time.time()
    r = repondre_avec_ia(question, ctx, base) if avec_ia else repondre(question, ctx, base)
    print(f"\n{r.texte.replace('**', '')}\n")
    print(f"  [{r.mode} · intention : {r.intention} · {time.time() - debut:.1f} s]")
    if r.verification:
        print(f"  {r.verification}")
    if r.faits:
        print("  Faits utilisés :", *(f"    - {f}" for f in r.faits), sep="\n")
    if r.passages:
        print("  Sources :", ", ".join(p.reference for p in r.passages))


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--sans-ia"]
    avec_ia = "--sans-ia" not in sys.argv and ollama_disponible()
    print(f"Mode : {'IA locale (' + MODELE + ')' if avec_ia else 'sans IA'}")
    df, rapport = clean_invoices(load_invoices(FICHIER_DEMO))
    ctx, base = preparer_contexte(add_columns(df), rapport), charger_base()
    if args:
        afficher(" ".join(args), ctx, base, avec_ia)
        return
    while (question := input("\nVotre question (q pour quitter) : ").strip()).lower() not in {"q", ""}:
        afficher(question, ctx, base, avec_ia)


if __name__ == "__main__":
    main()
