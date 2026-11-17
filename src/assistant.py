"""Assistant PME Copilot (brique 4) : le moteur de faits.

Règle d'or : L'ASSISTANT NE CALCULE JAMAIS LUI-MÊME.
1. On comprend la question (intention + client ou facture cités) avec des règles simples.
2. On appelle la bonne fonction de src/ (kpis, model, forecast) : ce sont ELLES qui calculent.
3. On répond avec une phrase toute faite + la liste des « faits » utilisés.

Ce mode marche partout, sans IA. Plus tard, un modèle de langage pourra
reformuler ces faits en français naturel, sans avoir le droit d'en inventer.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

import pandas as pd

from src.cleaning import cle_client, normaliser_numero, resume_rapport
from src.features import construire_dataset, date_arrete
from src.forecast import factures_ouvertes, prevoir
from src.kpis import compute_kpis
from src.model import risques_a_venir
from src import llm
from src.rag import SEUIL as SEUIL_RAG
from src.rag import BaseDocumentaire, Passage, est_question_explication


# ---------- Format français ----------

def nombre(x: float, decimales: int = 0) -> str:
    """1277851.4 -> '1 277 851' (espace insécable entre les milliers)."""
    return f"{x:,.{decimales}f}".replace(",", " ").replace(".", ",")


def euros(x: float) -> str:
    return f"{nombre(x)} €"


def pourcent(x: float | None) -> str:
    return "inconnu" if x is None else f"{nombre(x * 100)} %"


def date_fr(d) -> str:
    return pd.Timestamp(d).strftime("%d/%m/%Y")


# ---------- Les données dont l'assistant a besoin (calculées une seule fois) ----------

@dataclass
class Contexte:
    df: pd.DataFrame                 # factures nettoyées + colonnes de add_columns
    kpis: dict
    risques: pd.DataFrame            # factures pas encore échues + risque de retard
    tresorerie: pd.DataFrame         # encaissements attendus par semaine (V2)
    encours_ouvert: float            # encours à la date de situation
    ref: pd.Timestamp                # date de situation (dernière date du fichier)
    rapport: dict | None = None      # rapport de nettoyage


def preparer_contexte(df: pd.DataFrame, rapport: dict | None = None) -> Contexte:
    ref = date_arrete(df)
    return Contexte(
        df=df,
        kpis=compute_kpis(df),
        risques=risques_a_venir(construire_dataset(df, ref)),
        tresorerie=prevoir(df, ref, "V2"),
        encours_ouvert=float(factures_ouvertes(df, ref)["montant_ttc"].sum()),
        ref=ref,
        rapport=rapport,
    )


@dataclass
class Reponse:
    intention: str
    texte: str                                   # réponse toute faite (mode sans IA)
    faits: list[str] = field(default_factory=list)   # chiffres calculés par src/ : la seule vérité
    tableau: pd.DataFrame | None = None
    client: str | None = None
    passages: list[Passage] = field(default_factory=list)   # extraits de la documentation (RAG)
    mode: str = "sans IA"                        # "IA (qwen2.5:3b)" si le modèle de langage a reformulé
    verification: str = ""                       # résultat du garde-fou


# ---------- 1. Comprendre la question ----------

def normaliser(texte: str) -> str:
    """Minuscules, sans accents, apostrophes simplifiées."""
    return cle_client(texte.replace("’", "'"))


# Mots trop courants dans les noms de clients pour les reconnaître à eux seuls
MOTS_VIDES_CLIENT = {"sarl", "sci", "btp", "les", "des", "fils", "groupe", "client", "inconnu",
                     # noms de lieux : « la météo à Lyon » ne désigne pas « Bâtir Lyon Est »
                     "lyon", "saint", "rhone", "villeurbanne", "confluence", "croix", "rousse", "parc"}

# Chaque intention = des expressions à chercher dans la question (sans accents, minuscules)
INTENTIONS = {
    "relancer": [r"relanc", r"rappeler", r"appeler", r"priorit", r"qui (me |nous )?doit",
                 r"doi(ven)?t le plus", r"pires? (payeur|client)", r"mauvais payeur",
                 r"quels? clients? .*doi(ven)?t", r"le plus .*en retard"],
    "tresorerie": [r"tresorerie", r"encaiss", r"rentrer", r"va (t.on |je )?toucher", r"\bcash\b",
                   r"semaines? prochaine", r"mois prochain", r"previsi", r"liquidit"],
    "risque": [r"risque", r"a venir", r"pas encore echu", r"va(-t-il| t il)? payer en retard",
               r"predi", r"probab"],
    "retards": [r"retard", r"impaye", r"echu", r"balance agee", r"90 j"],
    "encours": [r"encours", r"me doi(ven)?t", r"nous doi(ven)?t", r"doi(ven)?t", r"reste a (payer|encaisser)", r"\bdu\b",
                r"combien .*(attend|dois)"],
    "ca": [r"chiffre d.affaires?", r"\bca\b (ht|total|de|du|en|par|\d{4})", r"^(mon |le )?ca\b", r"ventes?", r"facture combien",
           r"combien .*factur"],
    "top_clients": [r"meilleurs? clients?", r"\btop\b", r"plus gros clients?", r"principaux clients",
                    r"plus important"],
    "delai": [r"delai", r"combien de (temps|jours)", r"paie(nt)? vite", r"a l.heure", r"ponctu"],
    "nettoyage": [r"nettoy", r"doublon", r"corrig", r"qualite", r"fichier (brut|sale)", r"erreurs? dans"],
    "aide": [r"aide", r"que (peux|sais)", r"quoi (tu|vous) (sais|savez|peux)", r"bonjour", r"salut"],
}
ORDRE_PRIORITE = list(INTENTIONS)       # en cas d'égalité, la première de la liste gagne


def trouver_facture(question: str, df: pd.DataFrame) -> str | None:
    m = re.search(r"\bf\s?\d{4}-\d{3,5}\b", question, flags=re.IGNORECASE)
    if not m:
        return None
    numero = normaliser_numero(m.group(0))
    return numero if numero in set(df["numero_facture"]) else None


def trouver_client(question: str, clients) -> str | None:
    """Le client cité dans la question, même mal écrit (« dupond », « moreau »).
    On compare mot à mot, en ignorant les mots trop courants (« SARL », « BTP »…)."""
    mots_question = re.findall(r"[a-z0-9]+", normaliser(question))
    meilleur, meilleur_score, egalite = None, 0, False
    for client in clients:
        mots_client = [m for m in re.findall(r"[a-z0-9]+", normaliser(client))
                       if len(m) >= 4 and m not in MOTS_VIDES_CLIENT]
        score = sum(
            1 for mc in mots_client
            if mc in mots_question
            or (len(mc) >= 5 and difflib.get_close_matches(mc, mots_question, n=1, cutoff=0.8))
        )
        if score > meilleur_score:
            meilleur, meilleur_score, egalite = client, score, False
        elif score == meilleur_score and score > 0:
            egalite = True
    return None if egalite or meilleur_score == 0 else meilleur


def detecter_intention(question: str) -> str:
    q = normaliser(question)
    scores = {nom: sum(bool(re.search(motif, q)) for motif in motifs) for nom, motifs in INTENTIONS.items()}
    meilleur = max(ORDRE_PRIORITE, key=lambda nom: (scores[nom], -ORDRE_PRIORITE.index(nom)))
    return meilleur if scores[meilleur] > 0 else "inconnue"


def trouver_annee(question: str) -> int | None:
    m = re.search(r"\b(20\d{2})\b", question)
    return int(m.group(1)) if m else None


# ---------- 2. Répondre avec les fonctions de src/ ----------

def _fiche_client(ctx: Contexte, client: str) -> Reponse:
    ligne = ctx.kpis["synthese_clients"].set_index("client").loc[client]
    risques = ctx.risques[ctx.risques["client"] == client]
    faits = [
        f"Client : {client}",
        f"CA HT total : {euros(ligne['ca_ht'])} sur {nombre(ligne['nb_factures'])} factures",
        f"Encours TTC (reste à encaisser) : {euros(ligne['encours_ttc'])}",
        f"Dont en retard : {euros(ligne['montant_en_retard_ttc'])}",
        f"Factures payées à l'heure : {pourcent(ligne['taux_a_l_heure'])}",
    ]
    if pd.notna(ligne["delai_moyen_jours"]):
        faits.append(f"Délai moyen de paiement : {nombre(ligne['delai_moyen_jours'])} jours")
    if len(risques):
        faits.append(f"Factures pas encore échues : {nombre(len(risques))} "
                     f"({euros(risques['montant_ttc'].sum())}), risque de retard "
                     f"{pourcent(risques['risque'].iloc[0])} ({risques['pourquoi'].iloc[0].lower()})")
    texte = (f"**{client}** : {euros(ligne['ca_ht'])} de CA HT, {euros(ligne['encours_ttc'])} "
             f"encore à encaisser dont {euros(ligne['montant_en_retard_ttc'])} en retard. "
             f"{pourcent(ligne['taux_a_l_heure'])} de ses factures sont payées à l'heure.")
    return Reponse("client", texte, faits, client=client)


def _encours(ctx: Contexte, client: str | None) -> Reponse:
    if client:
        r = _fiche_client(ctx, client)
        ligne = ctx.kpis["synthese_clients"].set_index("client").loc[client]
        r.intention = "encours"
        r.texte = (f"**{client}** vous doit **{euros(ligne['encours_ttc'])} TTC**, "
                   f"dont {euros(ligne['montant_en_retard_ttc'])} déjà en retard.")
        return r
    k = ctx.kpis
    faits = [f"Encours total TTC (factures non payées) : {euros(k['encours_ttc'])}",
             f"Dont en retard : {euros(k['en_retard']['montant_ttc'])} sur "
             f"{nombre(k['en_retard']['nombre'])} factures"]
    texte = (f"Vos clients vous doivent **{euros(k['encours_ttc'])} TTC**, dont "
             f"**{euros(k['en_retard']['montant_ttc'])}** déjà en retard.")
    return Reponse("encours", texte, faits)


def _retards(ctx: Contexte, client: str | None) -> Reponse:
    df = ctx.df if client is None else ctx.df[ctx.df["client"] == client]
    retard = df[df["statut"] == "en retard"]
    plus_90 = retard[retard["jours_retard"] > 90]
    qui = f"{client} a" if client else "Vous avez"
    faits = [f"Factures en retard{' de ' + client if client else ''} : {nombre(len(retard))}, "
             f"pour {euros(retard['montant_ttc'].sum())} TTC",
             f"Dont en retard de plus de 90 jours : {nombre(len(plus_90))} factures, "
             f"{euros(plus_90['montant_ttc'].sum())} TTC"]
    if len(retard):
        faits.append(f"Retard le plus ancien : {nombre(retard['jours_retard'].max())} jours")
    texte = (f"{qui} **{nombre(len(retard))} factures en retard** pour **{euros(retard['montant_ttc'].sum())} TTC**, "
             f"dont {euros(plus_90['montant_ttc'].sum())} depuis plus de 90 jours (risque d'impayé élevé).")
    tableau = (retard.sort_values("jours_retard", ascending=False)
                     [["numero_facture", "client", "date_echeance", "montant_ttc", "jours_retard"]].head(10))
    return Reponse("retards", texte, faits, tableau, client)


def _relancer(ctx: Contexte) -> Reponse:
    top = ctx.kpis["clients_a_relancer"].head(5)
    faits = [f"{i}. {r.client} : {euros(r.montant_du_ttc)} en retard sur {nombre(r.nb_factures)} factures, "
             f"retard maximum {nombre(r.retard_max_jours)} jours"
             for i, r in enumerate(top.itertuples(), start=1)]
    premier = top.iloc[0]
    texte = (f"À relancer en premier : **{premier['client']}**, qui doit **{euros(premier['montant_du_ttc'])}** "
             f"en retard. Les 5 clients prioritaires :\n\n" + "\n".join(f"- {f}" for f in faits))
    return Reponse("relancer", texte, faits, top)


def _tresorerie(ctx: Contexte) -> Reponse:
    t = ctx.tresorerie
    s1, a4, a12 = t["montant_ttc"].iloc[0], t["montant_ttc"].head(4).sum(), t["montant_ttc"].sum()
    faits = [f"Date de situation : {date_fr(ctx.ref)}",
             f"Encaissements attendus la semaine du {date_fr(t['debut'].iloc[0])} : {euros(s1)}",
             f"Encaissements attendus sous 4 semaines : {euros(a4)}",
             f"Encaissements attendus sous 12 semaines : {euros(a12)}",
             f"Encours total à cette date : {euros(ctx.encours_ouvert)}",
             "Méthode : prévision probabiliste V2, erreur de 2,4 % sur 12 semaines lors des tests sur le passé"]
    texte = (f"Au {date_fr(ctx.ref)}, vous pouvez compter sur **{euros(a4)} sous 4 semaines** et "
             f"**{euros(a12)} sous 12 semaines**, sur {euros(ctx.encours_ouvert)} d'encours. "
             "Le reste arrivera plus tard, ou jamais (litiges).")
    return Reponse("tresorerie", texte, faits, t[["semaine", "debut", "fin", "montant_ttc"]])


def _risque(ctx: Contexte, client: str | None) -> Reponse:
    r = ctx.risques if client is None else ctx.risques[ctx.risques["client"] == client]
    if r.empty:
        return Reponse("risque", f"Aucune facture pas encore échue{' pour ' + client if client else ''}.",
                       [], client=client)
    eleve = r[r["risque"] >= 0.7]
    faits = [f"Factures pas encore échues{' de ' + client if client else ''} : {nombre(len(r))}, "
             f"pour {euros(r['montant_ttc'].sum())} TTC",
             f"Dont à risque élevé de retard (70 % ou plus) : {nombre(len(eleve))}, "
             f"pour {euros(eleve['montant_ttc'].sum())} TTC"]
    if client:
        faits.append(f"Pourquoi : {r['pourquoi'].iloc[0]}")
    texte = (f"**{nombre(len(eleve))} factures** pas encore échues ont un risque élevé de retard, pour "
             f"**{euros(eleve['montant_ttc'].sum())} TTC**. Vous pouvez les relancer avant l'échéance.")
    if client:
        texte = (f"Pour **{client}**, le risque de retard est de **{pourcent(r['risque'].iloc[0])}** : "
                 f"{r['pourquoi'].iloc[0].lower()}.")
    return Reponse("risque", texte, faits, r.head(10), client)


def _facture(ctx: Contexte, numero: str) -> Reponse:
    f = ctx.df.set_index("numero_facture").loc[numero]
    faits = [f"Facture {numero} : client {f['client']}, {euros(f['montant_ttc'])} TTC",
             f"Émise le {date_fr(f['date_facture'])}, échéance le {date_fr(f['date_echeance'])}",
             f"Statut : {f['statut']}"]
    if pd.notna(f["date_paiement"]):
        faits.append(f"Payée le {date_fr(f['date_paiement'])}")
    elif f["statut"] == "en retard":
        faits.append(f"En retard de {nombre(f['jours_retard'])} jours")
    risque = ctx.risques[ctx.risques["numero_facture"] == numero]
    if len(risque) and f["statut"] == "en attente":             # le risque n'a de sens qu'avant l'échéance
        faits.append(f"Risque de retard : {pourcent(risque['risque'].iloc[0])} ({risque['pourquoi'].iloc[0]})")
    texte = " · ".join(faits)
    return Reponse("facture", texte, faits, client=f["client"])


def _ca(ctx: Contexte, client: str | None, annee: int | None) -> Reponse:
    df = ctx.df
    if client:
        df = df[df["client"] == client]
    if annee:
        df = df[df["date_facture"].dt.year == annee]
    portee = " ".join(x for x in [f"de {client}" if client else "", f"en {annee}" if annee else ""] if x)
    ca = float(df["montant_ht"].sum())
    faits = [f"Chiffre d'affaires HT {portee or 'total'} : {euros(ca)} sur {nombre(len(df))} factures",
             f"Période des données : du {date_fr(ctx.df['date_facture'].min())} au {date_fr(ctx.df['date_facture'].max())}"]
    texte = f"Chiffre d'affaires HT {portee or 'total'} : **{euros(ca)}** ({nombre(len(df))} factures)."
    return Reponse("ca", texte, faits, client=client)


def _top_clients(ctx: Contexte) -> Reponse:
    top = ctx.kpis["top_clients"].head(5)
    faits = [f"{i}. {r.client} : {euros(r.ca_ht)} HT ({nombre(r.part_ca * 100)} % du CA)"
             for i, r in enumerate(top.itertuples(), start=1)]
    texte = "Vos 5 plus gros clients (CA HT) :\n\n" + "\n".join(f"- {f}" for f in faits)
    return Reponse("top_clients", texte, faits, top)


def _delai(ctx: Contexte, client: str | None) -> Reponse:
    if client:
        r = _fiche_client(ctx, client)
        r.intention = "delai"
        ligne = ctx.kpis["synthese_clients"].set_index("client").loc[client]
        r.texte = (f"**{client}** paie en moyenne en **{nombre(ligne['delai_moyen_jours'])} jours**, "
                   f"et {pourcent(ligne['taux_a_l_heure'])} de ses factures sont payées à l'heure.")
        return r
    k = ctx.kpis
    faits = [f"Délai moyen de paiement (facture -> paiement) : {nombre(k['delai_moyen_paiement'])} jours",
             f"Factures payées à l'heure : {pourcent(k['taux_a_l_heure'])}"]
    texte = (f"Vos clients paient en moyenne en **{nombre(k['delai_moyen_paiement'])} jours**, et seulement "
             f"**{pourcent(k['taux_a_l_heure'])}** des factures sont payées à l'heure.")
    return Reponse("delai", texte, faits)


def _nettoyage(ctx: Contexte) -> Reponse:
    if not ctx.rapport:
        return Reponse("nettoyage", "Le rapport de nettoyage n'est pas disponible.", [])
    phrase = resume_rapport(ctx.rapport)
    return Reponse("nettoyage", f"Nettoyage du fichier : {phrase}", [f"Nettoyage : {phrase}"])


AIDE = ("Je peux répondre à des questions sur vos factures, par exemple :\n\n"
        "- « Combien me doit Dupont BTP ? »\n"
        "- « Qui dois-je relancer en priorité ? »\n"
        "- « Combien va rentrer dans les 4 prochaines semaines ? »\n"
        "- « Quelles factures risquent d'être payées en retard ? »\n"
        "- « Quel est mon chiffre d'affaires 2025 ? »\n"
        "- « Où en est la facture F2026-01825 ? »\n\n"
        "Tous les chiffres viennent des calculs du tableau de bord : je ne les invente jamais.")


def repondre_faits(question: str, ctx: Contexte) -> Reponse:
    """Le cœur de l'assistant : question -> fonction de src/ -> réponse + faits."""
    numero = trouver_facture(question, ctx.df)
    if numero:
        return _facture(ctx, numero)
    client = trouver_client(question, ctx.df["client"].unique())
    intention = detecter_intention(question)

    if intention == "relancer":
        return _relancer(ctx)
    if intention == "tresorerie":
        return _tresorerie(ctx)
    if intention == "risque":
        return _risque(ctx, client)
    if intention == "retards":
        return _retards(ctx, client)
    if intention == "encours":
        return _encours(ctx, client)
    if intention == "ca":
        return _ca(ctx, client, trouver_annee(question))
    if intention == "top_clients":
        return _top_clients(ctx)
    if intention == "delai":
        return _delai(ctx, client)
    if intention == "nettoyage":
        return _nettoyage(ctx)
    if client:                                   # juste un nom de client : sa fiche
        return _fiche_client(ctx, client)
    if intention == "aide":
        return Reponse("aide", AIDE)
    return Reponse("inconnue", "Je n'ai pas compris la question. " + AIDE)


# ---------- 3. Ajouter l'explication tirée de la documentation (RAG) ----------

def extrait(texte: str, max_car: int = 400) -> str:
    """Les premières phrases d'un passage, sans la mise en forme Markdown."""
    propre = re.sub(r"[*`>#|]", "", texte)
    propre = re.sub(r"\s+", " ", propre).strip()
    phrases = re.split(r"(?<=[.!?])\s+", propre)
    sortie = ""
    for p in phrases:
        if len(sortie) + len(p) > max_car and sortie:
            break
        sortie += p + " "
    return sortie.strip()


def repondre(question: str, ctx: Contexte, base: BaseDocumentaire | None = None) -> Reponse:
    """Réponse complète sans IA : les faits (src/) + l'explication (documentation) si on la demande."""
    r = repondre_faits(question, ctx)
    if base is None or not (est_question_explication(question) or r.intention == "inconnue"):
        return r
    requete = question
    if r.client:                               # le nom du client brouille la recherche (« BTP »…)
        for mot in re.findall(r"\w+", r.client):
            requete = re.sub(rf"\b{re.escape(mot)}\b", " ", requete, flags=re.IGNORECASE)
    # Question sur un client : les chiffres répondent déjà, on n'ajoute un passage que s'il est très pertinent
    trouves = base.chercher(requete, seuil=0.25 if r.client else SEUIL_RAG)
    if not trouves:
        return r
    r.passages = [p for p, _ in trouves]
    premier = r.passages[0]
    explication = f"📖 **{premier.titre}** : {extrait(premier.texte)}"
    if r.intention in ("inconnue", "aide"):
        r.intention, r.texte = "explication", explication
    elif r.client is None:                     # question générale : d'abord l'explication, puis les chiffres
        r.texte = f"{explication}\n\n**Chez vous :** {r.texte}"
    else:
        r.texte += "\n\n" + explication
    return r


# ---------- 4. Reformulation par le modèle de langage local (optionnelle) ----------

# Rien à reformuler (aide) ou listes déjà claires, qu'un petit modèle risque d'abîmer
SANS_IA = {"aide", "inconnue", "nettoyage", "relancer", "top_clients"}


def repondre_avec_ia(question: str, ctx: Contexte, base: BaseDocumentaire | None = None,
                     modele: str = llm.MODELE, generateur=None) -> Reponse:
    """Comme repondre(), puis le modèle de langage reformule les faits.
    Si le garde-fou détecte un nombre inventé, on garde la réponse sans IA."""
    r = repondre(question, ctx, base)
    if r.intention in SANS_IA or not (r.faits or r.passages):
        return r
    extraits = [(p.titre, extrait(p.texte, 700)) for p in r.passages[:2]]
    base_texte = re.sub(r"\*\*|📖", "", r.texte).strip()           # la réponse sans IA, sans mise en forme
    texte, statut = llm.reformuler(question, base_texte, extraits, modele=modele, generateur=generateur)
    if texte is None:
        r.verification = f"Réponse IA non utilisée ({statut}) : réponse sans IA affichée."
        return r
    r.texte, r.mode = texte, f"IA ({modele})"
    r.verification = "✅ Chiffres vérifiés : tous les nombres viennent des calculs du tableau de bord."
    return r
