"""Nettoyage automatique d'un fichier de factures.

Ce module ne connaît PAS l'interface : il prend un DataFrame et renvoie
un DataFrame propre + un rapport (dict). Il pourra donc être réutilisé
tel quel par Streamlit, par une API FastAPI ou par un script.

Fonction principale : clean_invoices(df) -> (df_propre, rapport)
"""

from __future__ import annotations

import difflib
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

import pandas as pd

COLONNES = ["numero_facture", "client", "date_facture", "date_echeance",
            "date_paiement", "montant_ht", "tva", "statut"]

COLONNES_DATE = ["date_facture", "date_echeance", "date_paiement"]

STATUTS = ("payée", "en attente", "en retard")

TVA_PAR_DEFAUT = 20.0           # taux normal en France
DELAI_PAR_DEFAUT = 30           # jours, délai de paiement le plus courant
CLIENT_INCONNU = "Client inconnu"
SEUIL_FAUTE = 0.88              # similarité minimale pour fusionner deux noms (0 à 1)

MOIS = {
    "janvier": 1, "janv": 1, "fevrier": 2, "fevr": 2, "fev": 2, "mars": 3,
    "avril": 4, "avr": 4, "mai": 5, "juin": 6, "juillet": 7, "juil": 7,
    "aout": 8, "septembre": 9, "sept": 9, "octobre": 10, "oct": 10,
    "novembre": 11, "nov": 11, "decembre": 12, "dec": 12,
}

# Toutes les écritures connues d'un statut -> statut officiel
SYNONYMES_STATUT = {
    "payee": "payée", "paye": "payée", "paid": "payée", "reglee": "payée",
    "regle": "payée", "solde": "payée", "soldee": "payée",
    "en attente": "en attente", "attente": "en attente", "pending": "en attente",
    "a payer": "en attente", "non payee": "en attente", "impayee": "en attente",
    "en retard": "en retard", "retard": "en retard", "late": "en retard",
    "overdue": "en retard",
}

RE_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")             # 2025-03-04
RE_FR = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$")       # 04/03/2025
RE_TEXTE = re.compile(r"^(\d{1,2})(?:er)?\s+([a-z]+)\.?\s+(\d{4})$")  # 4 mars 2025
RE_NOMBRE = re.compile(r"^-?\d+(\.\d+)?$")


# ---------------------------------------------------------------------------
# Petites fonctions utilitaires (une règle = une fonction, facile à tester)
# ---------------------------------------------------------------------------

def est_vide(valeur) -> bool:
    """Vrai pour None, NaN, NaT ou une chaîne vide / faite d'espaces."""
    if valeur is None:
        return True
    if isinstance(valeur, str):
        return valeur.strip() == ""
    try:
        return bool(pd.isna(valeur))
    except (TypeError, ValueError):
        return False


def sans_accents(texte: str) -> str:
    """'Réglée' -> 'Reglee'. Sert à comparer des textes sans se soucier des accents."""
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c))


def parse_date(valeur) -> pd.Timestamp:
    """Lit une date écrite de plusieurs façons. Renvoie NaT si illisible.

    Formats acceptés : 2025-03-04 / 04/03/2025 (jour en premier, convention
    française) / 4 mars 2025 / 1er mars 2025, ainsi que les vraies dates Excel.
    """
    if est_vide(valeur):
        return pd.NaT
    if isinstance(valeur, (datetime, date, pd.Timestamp)):
        return pd.Timestamp(valeur).normalize()

    texte = sans_accents(str(valeur)).strip().lower()
    texte = re.sub(r"\s+", " ", texte)
    texte = texte.split(" ")[0] if re.match(r"^\d{4}-\d{2}-\d{2} \d", texte) else texte  # "2025-03-04 00:00:00"

    try:
        if m := RE_ISO.match(texte):
            annee, mois, jour = map(int, m.groups())
        elif m := RE_FR.match(texte):
            jour, mois, annee = map(int, m.groups())
        elif m := RE_TEXTE.match(texte):
            jour, nom_mois, annee = int(m[1]), m[2], int(m[3])
            mois = MOIS.get(nom_mois)
            if mois is None:
                return pd.NaT
        else:
            return pd.NaT
        return pd.Timestamp(year=annee, month=mois, day=jour)
    except ValueError:              # ex : 31/02/2025 n'existe pas
        return pd.NaT


def est_date_iso(valeur) -> bool:
    """Vrai si la date est déjà au bon format (AAAA-MM-JJ ou vraie date Excel)."""
    if isinstance(valeur, (datetime, date, pd.Timestamp)):
        return True
    return bool(re.match(r"^\d{4}-\d{2}-\d{2}( 00:00:00)?$", str(valeur).strip()))


def parse_montant(valeur) -> float:
    """Convertit '1 250,50 €', '1250.5', '1.250,50' ou '1250.50 EUR' en 1250.5.

    Renvoie NaN si la valeur n'est pas un nombre ('à vérifier', 'N/A'...).
    """
    if est_vide(valeur):
        return float("nan")
    if isinstance(valeur, (int, float)) and not isinstance(valeur, bool):
        return float(valeur)

    texte = str(valeur).strip().lower()
    texte = texte.replace("€", "").replace("eur", "").replace("%", "")
    # Espaces normaux, insécables (\xa0) et fines insécables ( ) = séparateurs de milliers
    texte = re.sub(r"[\s  ]", "", texte)

    if "," in texte and "." in texte:
        # Le dernier séparateur est la décimale : '1.250,50' ou '1,250.50'
        if texte.rfind(",") > texte.rfind("."):
            texte = texte.replace(".", "").replace(",", ".")
        else:
            texte = texte.replace(",", "")
    elif "," in texte:
        texte = texte.replace(",", ".")          # virgule décimale française
    elif texte.count(".") > 1:
        texte = texte.replace(".", "")           # '1.250.000' = milliers

    return float(texte) if RE_NOMBRE.match(texte) else float("nan")


def est_montant_propre(valeur) -> bool:
    """Vrai si le montant est déjà un nombre simple ('1250.5' ou 1250.5)."""
    if isinstance(valeur, (int, float)) and not isinstance(valeur, bool):
        return True
    return bool(RE_NOMBRE.match(str(valeur).strip()))


def parse_tva(valeur) -> float:
    """Renvoie le taux de TVA en pourcentage : '20 %', '20', '0.2' -> 20.0."""
    taux = parse_montant(valeur)
    if pd.isna(taux):
        return taux
    if 0 < taux < 1:                 # écrit en décimal (0.2 = 20 %)
        taux = taux * 100
    taux = round(taux, 2)
    return taux if 0 <= taux <= 30 else float("nan")   # au-delà de 30 % : erreur de saisie


def normaliser_statut(valeur) -> str | None:
    """'PAID', 'Payé', 'Réglée' -> 'payée'. Renvoie None si le statut est inconnu."""
    if est_vide(valeur):
        return None
    cle = re.sub(r"\s+", " ", sans_accents(str(valeur)).strip().lower())
    return SYNONYMES_STATUT.get(cle)


def normaliser_numero(valeur) -> str | None:
    """' f2025-00012 ' -> 'F2025-00012' (sert à repérer les doublons)."""
    if est_vide(valeur):
        return None
    return re.sub(r"\s+", "", str(valeur)).upper()


def cle_client(nom: str) -> str:
    """Clé de comparaison : minuscules, sans accents, sans espaces en trop.

    'DUPONT btp', 'Dupont  BTP ' et 'dupont btp' ont la même clé 'dupont btp'.
    """
    return re.sub(r"\s+", " ", sans_accents(nom).lower()).strip()


def unifier_clients(noms: pd.Series) -> tuple[pd.Series, dict]:
    """Regroupe les variantes d'un même client sous un seul nom.

    Règle 1 : même clé (casse / espaces / accents) -> même client.
    Règle 2 : clés presque identiques (faute de frappe, similarité >= 88 %)
              -> rattachées au client le plus fréquent.
    Le nom affiché est l'écriture la plus fréquente du groupe.
    Renvoie (noms unifiés, {variante: nom officiel}).
    """
    noms_propres = noms.where(noms.isna(), noms.astype(str).str.strip().str.replace(r"\s+", " ", regex=True))
    presents = noms_propres.dropna()
    presents = presents[presents != ""]
    if presents.empty:
        return noms_propres, {}

    cles = presents.map(cle_client)
    freq_cles = cles.value_counts()          # trié du plus fréquent au moins fréquent

    # Règle 2 : on parcourt du plus fréquent au moins fréquent ;
    # une clé rare très proche d'une clé déjà retenue y est rattachée.
    cle_officielle: dict[str, str] = {}
    retenues: list[str] = []
    for cle in freq_cles.index:
        proche = difflib.get_close_matches(cle, retenues, n=1, cutoff=SEUIL_FAUTE)
        if proche and freq_cles[cle] < freq_cles[proche[0]]:
            cle_officielle[cle] = proche[0]
        else:
            cle_officielle[cle] = cle
            retenues.append(cle)

    # Nom affiché = écriture la plus fréquente parmi toutes les variantes du groupe
    groupes = cles.map(cle_officielle)
    nom_affiche = presents.groupby(groupes).agg(lambda s: s.value_counts().index[0])

    correspondance = {}
    for variante in noms.dropna().unique():
        v = re.sub(r"\s+", " ", str(variante).strip())
        if v:
            correspondance[variante] = nom_affiche[cle_officielle[cle_client(v)]]

    return noms.map(correspondance), correspondance


# ---------------------------------------------------------------------------
# Lecture du fichier (CSV ou Excel)
# ---------------------------------------------------------------------------

def load_invoices(source, nom_fichier: str | None = None) -> pd.DataFrame:
    """Lit un CSV (séparateur détecté tout seul) ou un Excel, tout en texte.

    On lit tout en texte pour que ce soit clean_invoices qui décide comment
    interpréter chaque valeur (sinon pandas devine, et se trompe parfois).
    """
    nom = (nom_fichier or str(source)).lower()
    if nom.endswith((".xlsx", ".xls")):
        return pd.read_excel(source, dtype=object)

    for encodage in ("utf-8-sig", "latin-1"):
        try:
            if hasattr(source, "seek"):
                source.seek(0)
            return pd.read_csv(source, sep=None, engine="python", dtype=str,
                               keep_default_na=False, encoding=encodage)
        except UnicodeDecodeError:
            continue
    raise ValueError("Impossible de lire le fichier : encodage inconnu.")


def preparer_colonnes(df: pd.DataFrame) -> pd.DataFrame:
    """Harmonise les noms de colonnes ('Date Facture ' -> 'date_facture')
    et vérifie que toutes les colonnes attendues sont là."""
    df = df.copy()
    df.columns = [re.sub(r"\s+", "_", sans_accents(str(c)).strip().lower()) for c in df.columns]
    manquantes = [c for c in COLONNES if c not in df.columns]
    if manquantes:
        raise ValueError("Colonnes manquantes dans le fichier : " + ", ".join(manquantes))
    return df[COLONNES]


# ---------------------------------------------------------------------------
# Fonction principale
# ---------------------------------------------------------------------------

def clean_invoices(df: pd.DataFrame, date_reference=None) -> tuple[pd.DataFrame, dict]:
    """Nettoie un tableau de factures. Renvoie (df_propre, rapport).

    date_reference : date du jour utilisée pour savoir si une facture non payée
    est en retard (par défaut : aujourd'hui). Utile pour des tests reproductibles.
    """
    ref = pd.Timestamp(date_reference or date.today()).normalize()
    brut = preparer_colonnes(df).reset_index(drop=True)
    propre = pd.DataFrame(index=brut.index)
    manquants: dict[str, str] = {}

    # --- Règle 1 : numéros de facture en majuscules, sans espaces ---
    propre["numero_facture"] = brut["numero_facture"].map(normaliser_numero)

    # --- Règle 2 : dates -> un seul format (vraie date) ---
    # On compte comme "corrigée" toute date lisible qui n'était pas déjà en AAAA-MM-JJ.
    dates_corrigees = 0
    dates_illisibles = 0
    for col in COLONNES_DATE:
        propre[col] = pd.to_datetime(brut[col].map(parse_date))
        remplies = ~brut[col].map(est_vide)
        lisibles = propre[col].notna()
        dates_corrigees += int((remplies & lisibles & ~brut[col].map(est_date_iso)).sum())
        dates_illisibles += int((remplies & ~lisibles).sum())

    # --- Règle 3 : montants -> nombres (virgule, €, espaces retirés) ---
    propre["montant_ht"] = brut["montant_ht"].map(parse_montant)
    remplis = ~brut["montant_ht"].map(est_vide)
    montants_corriges = int((remplis & propre["montant_ht"].notna()
                             & ~brut["montant_ht"].map(est_montant_propre)).sum())
    montants_illisibles = int((remplis & propre["montant_ht"].isna()).sum())

    # --- Règle 4 : TVA -> taux en %, 20 % si absente ---
    propre["tva"] = brut["tva"].map(parse_tva)
    nb = int(propre["tva"].isna().sum())
    propre["tva"] = propre["tva"].fillna(TVA_PAR_DEFAUT)
    if nb:
        manquants["tva"] = f"{nb} taux absents remplacés par {TVA_PAR_DEFAUT:g} %"

    # --- Règle 5 : noms de clients unifiés, "Client inconnu" si vide ---
    # Un nom vide ou fait uniquement d'espaces compte comme manquant
    clients = brut["client"].astype(object).where(~brut["client"].map(est_vide), None)
    propre["client"], correspondance = unifier_clients(clients)
    nb_variantes = len({re.sub(r"\s+", " ", str(v).strip()) for v in correspondance})
    nb_clients = len(set(correspondance.values()))
    nb = int(propre["client"].isna().sum())
    propre["client"] = propre["client"].fillna(CLIENT_INCONNU)
    if nb:
        manquants["client"] = f"{nb} clients vides remplacés par « {CLIENT_INCONNU} »"

    # --- Règle 6 : échéance absente -> date de facture + 30 jours ---
    sans_echeance = propre["date_echeance"].isna() & propre["date_facture"].notna()
    propre.loc[sans_echeance, "date_echeance"] = (
        propre.loc[sans_echeance, "date_facture"] + pd.Timedelta(days=DELAI_PAR_DEFAUT))
    if sans_echeance.sum():
        manquants["date_echeance"] = (f"{int(sans_echeance.sum())} échéances absentes "
                                      f"calculées (date facture + {DELAI_PAR_DEFAUT} jours)")

    # --- Règle 7 : statut cohérent avec les dates ---
    # a) on traduit toutes les écritures ('PAID', 'Réglée'...) en 3 statuts officiels
    # b) une date de paiement prouve que la facture est payée
    # c) sans date de paiement : "en retard" si l'échéance est passée, sinon "en attente"
    #    (exception : si le fichier dit "payée" sans date, on le croit, la date manque juste)
    statut_lu = brut["statut"].map(normaliser_statut)
    nb_statuts_vides = int(statut_lu.isna().sum())
    paye = propre["date_paiement"].notna() | (statut_lu == "payée")
    echu = propre["date_echeance"] < ref
    propre["statut"] = "en attente"
    propre.loc[echu, "statut"] = "en retard"
    propre.loc[paye, "statut"] = "payée"
    statuts_corriges = int((statut_lu.notna() & (statut_lu != propre["statut"])).sum())
    statuts_harmonises = int((brut["statut"].astype(str).str.strip() != propre["statut"]).sum())
    if nb_statuts_vides:
        manquants["statut"] = f"{nb_statuts_vides} statuts vides ou inconnus déduits des dates"

    # --- Règle 8 : doublons = même numéro de facture ---
    # On garde la version la plus complète (le moins de valeurs manquantes).
    lignes_avant = len(brut)
    completude = brut.map(lambda v: not est_vide(v)).sum(axis=1)
    ordre = completude.sort_values(ascending=False, kind="stable").index
    propre = propre.loc[ordre]
    doublon = propre["numero_facture"].notna() & propre.duplicated("numero_facture", keep="first")
    propre = propre[~doublon]
    # Lignes sans numéro : doublon seulement si TOUTES les colonnes sont identiques
    doublon_exact = propre["numero_facture"].isna() & propre.duplicated(keep="first")
    propre = propre[~doublon_exact]
    doublons = int(doublon.sum() + doublon_exact.sum())

    # --- Règle 9 : lignes inexploitables supprimées ---
    # Sans date de facture ou sans montant, une facture ne peut entrer dans aucun calcul.
    inexploitable = propre["date_facture"].isna() | propre["montant_ht"].isna()
    if (n := int(propre["date_facture"].isna().sum())):
        manquants["date_facture"] = f"{n} lignes sans date de facture lisible supprimées"
    if (n := int(propre["montant_ht"].isna().sum())):
        manquants["montant_ht"] = f"{n} lignes sans montant lisible supprimées"
    propre = propre[~inexploitable]

    propre = (propre.sort_values(["date_facture", "numero_facture"])
                    .reset_index(drop=True)[COLONNES])

    rapport = {
        "lignes_avant": lignes_avant,
        "lignes_apres": len(propre),
        "doublons_supprimes": doublons,
        "lignes_inexploitables_supprimees": int(inexploitable.sum()),
        "dates_corrigees": dates_corrigees,
        "dates_illisibles": dates_illisibles,
        "montants_corriges": montants_corriges,
        "montants_illisibles": montants_illisibles,
        "valeurs_manquantes_traitees": manquants,
        "nb_valeurs_manquantes_traitees": _compter(manquants),
        "clients_variantes": nb_variantes,
        "clients_uniques": nb_clients,
        "clients_unifies": nb_variantes - nb_clients,
        "correspondance_clients": {k: v for k, v in correspondance.items()
                                   if re.sub(r"\s+", " ", str(k).strip()) != v},
        "statuts_harmonises": statuts_harmonises,
        "statuts_corriges": statuts_corriges,
        "date_reference": ref.date().isoformat(),
    }
    return propre, rapport


def _compter(manquants: dict) -> int:
    """Additionne le premier nombre de chaque message du rapport."""
    return sum(int(re.match(r"\d+", msg)[0]) for msg in manquants.values())


def nombre_fr(n: int) -> str:
    """1842 -> '1 842' (espace fine insécable, à la française)."""
    return f"{n:,}".replace(",", " ")


def resume_rapport(rapport: dict) -> str:
    """La phrase clé à afficher (et à dire en vidéo)."""
    r = {k: nombre_fr(v) for k, v in rapport.items() if isinstance(v, int)}
    return (f"{r['lignes_apres']} lignes propres sur {r['lignes_avant']}, "
            f"{r['doublons_supprimes']} doublons supprimés, "
            f"{r['dates_corrigees']} dates et {r['montants_corriges']} montants corrigés, "
            f"{r['clients_variantes']} écritures de clients ramenées à "
            f"{r['clients_uniques']} clients.")


if __name__ == "__main__":
    # Petit test manuel : python -m src.cleaning
    import json

    chemin = Path(__file__).resolve().parent.parent / "data" / "factures_btp_demo.csv"
    df_propre, rapport = clean_invoices(load_invoices(chemin))
    print(resume_rapport(rapport))
    print(json.dumps({k: v for k, v in rapport.items() if k != "correspondance_clients"},
                     indent=2, ensure_ascii=False))
    print(df_propre.head())
