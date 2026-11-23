"""Tests de l'API FastAPI (brique 6). Démo : retards au 31/10/2026, date fixe (mêmes chiffres que Power BI)."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from api.main import app


@pytest.fixture(scope="module")
def client():
    with patch.dict("os.environ", {"PME_DATE_REFERENCE": ""}), \
         patch("api.main.ollama_disponible", return_value=False):
        yield TestClient(app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() | {"ia_locale": False} == {"statut": "ok", "factures": 1861, "ia_locale": False,
                                                "date_reference": "2026-10-31"}


def test_kpis_chiffres_de_reference(client):
    k = client.get("/kpis").json()
    assert k["nb_factures"] == 1861 and k["nb_clients"] == 31
    assert k["ca_total_ht"] == 8357364.03
    assert k["encours_ttc"] == 1277851.18
    assert k["factures_en_retard"] == 115 and k["montant_en_retard_ttc"] == 679814.71


def test_retards(client):
    r = client.get("/retards", params={"limite": 5}).json()
    assert r["nombre"] == 115 and len(r["factures"]) == 5
    assert r["factures"][0]["jours_retard"] >= r["factures"][-1]["jours_retard"]     # du plus ancien au plus récent
    assert len(r["balance_agee"]) == 5 and r["clients_a_relancer"][0]["client"] == "Bâtir Lyon Est"


def test_retards_d_un_client(client):
    r = client.get("/retards", params={"client": "Dupont BTP"}).json()
    assert {f["client"] for f in r["factures"]} == {"Dupont BTP"}


def test_assistant_sans_ia(client):
    r = client.post("/assistant", json={"question": "Combien me doit Dupont BTP ?"}).json()
    assert r["intention"] == "encours" and "104 426 €" in r["reponse"]
    assert r["mode"] == "sans IA (version légère)" and r["faits"]


def test_assistant_question_vide_refusee(client):
    assert client.post("/assistant", json={"question": ""}).status_code == 422
