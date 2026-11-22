"""Confidentialité : un fichier importé n'est ni écrit sur le disque, ni gardé après la session."""

import ast
from pathlib import Path

from interface.confidentialite import CLE_MEMO, empreinte, memo_session, oublier

APP = Path(__file__).resolve().parent.parent / "app.py"


def test_calcul_fait_une_seule_fois_par_session():
    etat, appels = {}, []
    calcul = lambda x: appels.append(x) or x * 2                      # noqa: E731
    assert memo_session(etat, "fichier-A", "k", calcul, 21) == 42
    assert memo_session(etat, "fichier-A", "k", calcul, 21) == 42
    assert appels == [21]


def test_nouveau_fichier_efface_l_ancien():
    etat = {}
    memo_session(etat, "fichier-A", "k", lambda: "données A")
    assert memo_session(etat, "fichier-B", "k", lambda: "données B") == "données B"
    assert list(etat[CLE_MEMO].values()) == ["données B"]                # plus aucune trace de A


def test_oublier_efface_tout():
    etat = {"autre": 1}
    memo_session(etat, "fichier-A", "k", lambda: "données A")
    oublier(etat)
    assert etat == {"autre": 1}


def test_empreinte_stable_et_differente():
    assert empreinte(b"abc") == empreinte(b"abc") != empreinte(b"abd")


def test_aucun_cache_partage_ne_recoit_un_fichier_importe():
    """Les fonctions @st.cache_data / @st.cache_resource sont communes à toutes les sessions :
    elles ne doivent recevoir que des paramètres simples (date, réglages), jamais un fichier ni ses données."""
    interdits = {"contenu", "df", "fichier", "brut", "rapport", "donnees"}
    arbre = ast.parse(APP.read_text(encoding="utf-8"))
    caches = [f for f in ast.walk(arbre) if isinstance(f, ast.FunctionDef)
              and any("cache_" in ast.unparse(d) for d in f.decorator_list)]
    assert caches, "aucune fonction en cache trouvée"
    for f in caches:
        params = {a.arg for a in f.args.args}
        assert not params & interdits, f"{f.name} reçoit {params & interdits} : fuite possible entre sessions"


def test_l_appli_n_ecrit_rien_sur_le_disque():
    code = APP.read_text(encoding="utf-8")
    for ecriture in ["write_bytes", "write_text", "to_csv(", "to_excel(", "open(", "logging", "print("]:
        assert ecriture not in code, f"app.py contient « {ecriture} »"
