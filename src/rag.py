"""Recherche documentaire de l'assistant (brique 4) : le « R » de RAG.

RAG = Retrieval-Augmented Generation : avant de répondre à une question
« pourquoi / comment / c'est quoi », on va CHERCHER les bons passages dans
notre documentation, puis on répond à partir d'eux (et on cite la source).

Méthode : TF-IDF (scikit-learn). Chaque passage devient un vecteur de mots
pondérés : un mot rare et présent dans la question compte beaucoup, un mot
courant (« la », « est ») ne compte pas. Gratuit, instantané, sans modèle à télécharger.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.cleaning import cle_client

DOCS = Path(__file__).resolve().parent.parent / "docs"
SOURCES = ["GLOSSAIRE.md", "ML.md"]
SEUIL = 0.12                     # en dessous : passage pas assez proche de la question

MOTS_VIDES = set("""
a au aux avec ce ces c cest dans de des du elle en est et etre il ils je j la le les leur l
ma mais me mes moi mon ne nous on ou par pas pour qu que quel quelle quels quelles qui sa se ses
son sur ta te tes toi ton tu un une vos votre vous y d n s t quoi comment pourquoi explique
expliquer veut dire signifie cela ca est-ce qu-est-ce
""".split())


@dataclass
class Passage:
    source: str          # fichier, ex. "GLOSSAIRE.md"
    titre: str           # titre de la section, ex. "Balance âgée"
    texte: str

    @property
    def reference(self) -> str:
        return f"{self.source} › {self.titre}"


def decouper_markdown(texte: str, source: str) -> list[Passage]:
    """Un passage par section « ## » ou « ### »."""
    passages, titre, lignes = [], None, []
    for ligne in texte.splitlines():
        m = re.match(r"^#{2,3}\s+(.*)", ligne)
        if m:
            if titre and "".join(lignes).strip():
                passages.append(Passage(source, titre, "\n".join(lignes).strip()))
            titre, lignes = m.group(1).strip(), []
        elif titre:
            lignes.append(ligne)
    if titre and "".join(lignes).strip():
        passages.append(Passage(source, titre, "\n".join(lignes).strip()))
    return passages


def mots(texte: str) -> list[str]:
    """Minuscules, sans accents, sans mots vides, et « racine » grossière :
    on garde les 6 premières lettres (calculée / calcul -> calcul, prévision / prévoir -> previs / prevoi)."""
    return [m[:6] for m in re.findall(r"[a-z0-9]+", cle_client(texte.replace("’", "'")))
            if m not in MOTS_VIDES and len(m) > 1]


class BaseDocumentaire:
    def __init__(self, passages: list[Passage]):
        self.passages = passages
        self.vectoriseur = TfidfVectorizer(analyzer=mots, sublinear_tf=True)
        # Le titre compte double : il résume la section
        self.matrice = self.vectoriseur.fit_transform([f"{p.titre} {p.titre} {p.texte}" for p in passages])

    def chercher(self, question: str, k: int = 3, seuil: float = SEUIL) -> list[tuple[Passage, float]]:
        scores = cosine_similarity(self.vectoriseur.transform([question]), self.matrice)[0]
        meilleurs = np.argsort(scores)[::-1][:k]
        return [(self.passages[i], round(float(scores[i]), 3)) for i in meilleurs if scores[i] >= seuil]


def charger_base(dossier: Path = DOCS, sources=SOURCES) -> BaseDocumentaire:
    passages = []
    for nom in sources:
        chemin = Path(dossier) / nom
        if chemin.exists():
            passages += decouper_markdown(chemin.read_text(encoding="utf-8"), nom)
    return BaseDocumentaire(passages)


def est_question_explication(question: str) -> bool:
    """« pourquoi… », « comment… », « c'est quoi… », « que veut dire… », « fiable ? »"""
    q = cle_client(question.replace("’", "'"))
    return bool(re.search(r"pourquoi|comment|c.est quoi|qu.est.ce|explique|veut dire|signifi|definition"
                          r"|fiable|calcul|methode|a quoi sert", q))
