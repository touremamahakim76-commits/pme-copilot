"""Confidentialité des fichiers importés.

Règle : un fichier déposé par l'utilisateur n'est jamais écrit sur le disque, jamais
journalisé, et ses calculs ne vivent que dans la SESSION de l'utilisateur.

Pourquoi pas le cache de Streamlit (@st.cache_data) ? Parce qu'il est PARTAGÉ entre toutes
les sessions et sans durée de vie : les factures resteraient dans la mémoire du serveur
après le départ de l'utilisateur. On le garde uniquement pour la démo (données publiques).

Ici, les résultats sont rangés dans l'état de la session (st.session_state), que Streamlit
supprime quand la session se termine. Ils sont aussi effacés dès que le fichier change
ou est retiré.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, MutableMapping

CLE_MEMO = "_calculs_fichier_importe"
CLE_EMPREINTE = "_empreinte_fichier_importe"


def empreinte(contenu: bytes) -> str:
    """Identifiant du fichier (SHA-256) : sert seulement à savoir si le fichier a changé."""
    return hashlib.sha256(contenu).hexdigest()


def memo_session(etat: MutableMapping, empreinte_fichier: str, cle: str, fonction: Callable, *args):
    """Calcule une seule fois par session et par fichier. Un nouveau fichier efface tout l'ancien."""
    if etat.get(CLE_EMPREINTE) != empreinte_fichier:
        oublier(etat)
        etat[CLE_EMPREINTE] = empreinte_fichier
        etat[CLE_MEMO] = {}
    memo = etat[CLE_MEMO]
    if cle not in memo:
        memo[cle] = fonction(*args)
    return memo[cle]


def oublier(etat: MutableMapping) -> None:
    """Efface tous les calculs du fichier importé (fichier retiré, ou démo rechargée)."""
    etat.pop(CLE_MEMO, None)
    etat.pop(CLE_EMPREINTE, None)
