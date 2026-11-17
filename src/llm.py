"""Modèle de langage local (brique 4) : reformuler, jamais calculer.

On utilise Ollama (gratuit, local, sans clé API) avec le modèle qwen2.5:3b.
Installation : https://ollama.com puis  ollama pull qwen2.5:3b

Le modèle reçoit la RÉPONSE DE BASE (déjà juste, calculée par src/) et un extrait
de documentation. Il n'a le droit que de la reformuler en français naturel.
Il ne voit pas d'autres chiffres : il n'a rien à additionner ni à mal combiner.

GARDE-FOU : chaque nombre de sa réponse doit exister dans la réponse de base,
l'extrait ou la question. Un seul nombre inventé (ou mal recopié, ou recalculé),
ou un nombre écrit en lettres -> la réponse est rejetée et on affiche la réponse
toute faite, sans IA.

Limite honnête : le garde-fou vérifie les NOMBRES, pas le sens de la phrase.
C'est pour ça que l'interface montre toujours les faits utilisés.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

URL_OLLAMA = os.environ.get("OLLAMA_URL", "http://localhost:11434")     # réglable pour Docker
MODELE = "qwen2.5:3b"

CONSIGNES = """Tu es l'assistant de PME Copilot, un outil de suivi des factures pour une PME du BTP.
On te donne une RÉPONSE DE BASE, déjà juste, calculée par le logiciel.
Ta mission : la reformuler en français naturel, au vouvoiement, en 2 ou 3 phrases courtes.

Règles STRICTES :
1. Garde le sens exact de la réponse de base. N'ajoute aucun chiffre.
2. Recopie chaque nombre EXACTEMENT comme il est écrit, en chiffres (jamais en lettres).
3. Ne fais AUCUN calcul : pas d'addition, pas de soustraction, pas de pourcentage.
4. Si la question demande « pourquoi », « comment » ou « c'est quoi », explique simplement avec l'EXTRAIT.
5. Commence directement par la réponse : pas de « Madame », « Monsieur », « Bonjour », pas de titre.
6. N'invente rien. Si tu as un doute, recopie la réponse de base."""


# ---------- Garde-fou : aucun nombre inventé ----------

MOTIF_NOMBRE = re.compile(r"\d{1,3}(?:[   ]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?")


def nombres(texte: str) -> set[str]:
    """Tous les nombres d'un texte, sous une forme comparable :
    '1 277 851 €' -> '1277851' ; '77,1 %' -> '77.1' ; '2026-10-31' -> '2026', '10', '31'."""
    trouves = set()
    for brut in MOTIF_NOMBRE.findall(texte):
        n = re.sub(r"[   ]", "", brut).replace(",", ".")
        if "." in n:
            n = n.rstrip("0").rstrip(".")
        trouves.add(n.lstrip("0") or "0")
    return trouves


def nombres_inventes(reponse: str, sources: list[str]) -> set[str]:
    """Les nombres de la réponse qu'on ne retrouve dans aucune source."""
    autorises = set().union(*(nombres(s) for s in sources)) if sources else set()
    return nombres(reponse) - autorises


# ---------- Appel à Ollama (bibliothèque standard, pas de dépendance) ----------

def _requete(chemin: str, donnees: dict | None = None, timeout: float = 120, url: str = URL_OLLAMA) -> dict:
    corps = json.dumps(donnees).encode("utf-8") if donnees is not None else None
    req = urllib.request.Request(url + chemin, data=corps, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as rep:
        return json.loads(rep.read().decode("utf-8"))


def ollama_disponible(modele: str = MODELE, url: str = URL_OLLAMA) -> bool:
    """Vrai si Ollama tourne ET que le modèle est téléchargé."""
    try:
        modeles = _requete("/api/tags", timeout=2, url=url).get("models", [])
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return False
    return any(m.get("name", "").split(":latest")[0] == modele for m in modeles)


def construire_message(question: str, base: str, extraits: list[tuple[str, str]]) -> str:
    """Le modèle ne voit QUE la réponse de base (déjà juste) et la documentation :
    il n'a pas d'autres chiffres sous la main, donc rien à mal combiner."""
    lignes = [f"QUESTION : {question}", "", f"RÉPONSE DE BASE (à reformuler) : {base}"]
    if extraits:
        lignes += ["", "EXTRAIT DE LA DOCUMENTATION :"]
        lignes += [f"[{titre}] {texte[:700]}" for titre, texte in extraits]
    lignes += ["", "Reformule la réponse de base en respectant les règles."]
    return "\n".join(lignes)


def generer(message: str, modele: str = MODELE, url: str = URL_OLLAMA, timeout: float = 120) -> str:
    donnees = {
        "model": modele,
        "messages": [{"role": "system", "content": CONSIGNES}, {"role": "user", "content": message}],
        "stream": False,
        "options": {"temperature": 0.1, "num_predict": 200},
        "keep_alive": "30m",                     # garde le modèle en mémoire entre deux questions
    }
    reponse = _requete("/api/chat", donnees, timeout=timeout, url=url)
    if reponse.get("done_reason") == "length":
        raise ValueError("réponse coupée (trop longue)")
    return reponse["message"]["content"].strip()


# Nombres écrits en lettres devant une unité (« deux pour cent ») : le garde-fou ne pourrait pas les vérifier
MOTIF_LETTRES = re.compile(
    r"\b(un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize"
    r"|vingt|trente|quarante|cinquante|soixante|cent|mille|million)s?\s+(pour ?cent|%|€|euros?|jours?)",
    flags=re.IGNORECASE)


def nettoyer(texte: str) -> str:
    """Retire les formules de politesse que les petits modèles ajoutent (« Madame, », « Bonjour, »)."""
    texte = re.sub(r"^\s*((madame|monsieur|bonjour|cher client)[ ,!:]*)+", "", texte, flags=re.IGNORECASE).strip()
    return texte[:1].upper() + texte[1:]


def reformuler(question: str, base: str, extraits: list[tuple[str, str]],
               modele: str = MODELE, url: str = URL_OLLAMA, generateur=None) -> tuple[str | None, str]:
    """Renvoie (texte, statut). texte = None si la réponse ne doit pas être utilisée.

    base : la réponse toute faite (sans IA), déjà juste, que le modèle doit reformuler.
    statut : "ok" | "rejetée : …" | "indisponible (…)" | "erreur : …"
    generateur : pour les tests, une fonction message -> texte qui remplace Ollama.
    """
    message = construire_message(question, base, extraits)
    try:
        texte = generateur(message) if generateur else generer(message, modele, url)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return None, f"indisponible ({e.__class__.__name__})"
    except (KeyError, ValueError) as e:
        return None, f"erreur : {e}"
    texte = nettoyer(texte)
    if not texte:
        return None, "rejetée : réponse vide"
    if MOTIF_LETTRES.search(texte):
        return None, "rejetée : nombre écrit en lettres (invérifiable)"
    sources = [question, base, *(f"{t} {x[:700]}" for t, x in extraits)]      # tout ce que le modèle a vu
    inventes = nombres_inventes(texte, sources)
    if inventes:
        return None, "rejetée : nombres absents des faits " + ", ".join(sorted(inventes))
    return texte, "ok"
