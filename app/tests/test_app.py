import pytest

from app import create_app


@pytest.fixture()
def client():
    return create_app().test_client()


def test_health_and_ready(client):
    assert client.get("/health").get_json() == {"status": "ok"}
    assert client.get("/ready").status_code == 200


def test_info_shows_app_name(client):
    assert client.get("/").get_json()["app"] == "meditrack"


def test_create_patient_and_appointment(client):
    p = client.post("/api/patients", json={"name": "Asha", "age": 34})
    assert p.status_code == 201
    pid = p.get_json()["id"]

    a = client.post(
        "/api/appointments",
        json={"patient_id": pid, "doctor": "Dr. Rao", "date": "2026-12-10"},
    )
    assert a.status_code == 201
    assert len(client.get("/api/appointments").get_json()) == 1


def test_patient_validation(client):
    assert client.post("/api/patients", json={"age": 30}).status_code == 400
    assert client.post("/api/patients", json={"name": "Ravi", "age": 200}).status_code == 400


def test_appointment_for_unknown_patient(client):
    r = client.post(
        "/api/appointments",
        json={"patient_id": 99, "doctor": "Dr. Rao", "date": "2026-12-10"},
    )
    assert r.status_code == 404


def test_appointment_bad_date(client):
    pid = client.post("/api/patients", json={"name": "Asha", "age": 34}).get_json()["id"]
    r = client.post(
        "/api/appointments",
        json={"patient_id": pid, "doctor": "Dr. Rao", "date": "10-12-2026"},
    )
    assert r.status_code == 400


# ---------- Patient documents (local backend in tests) ----------
import io


@pytest.fixture()
def doc_client(tmp_path, monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path))
    return create_app().test_client()


def test_upload_list_download_document(doc_client):
    r = doc_client.post(
        "/api/patients/1/documents",
        data={"file": (io.BytesIO(b"blood test: normal"), "lab report.txt", "text/plain")},
        content_type="multipart/form-data",
    )
    assert r.status_code == 201
    key = r.get_json()["name"]
    assert key.startswith("patients/1/") and key.endswith("lab_report.txt")

    docs = doc_client.get("/api/patients/1/documents").get_json()
    assert [d["name"] for d in docs] == [key]

    assert doc_client.get(f"/api/documents/{key}").data == b"blood test: normal"


def test_upload_rejects_wrong_type_and_missing_file(doc_client):
    r = doc_client.post(
        "/api/patients/1/documents",
        data={"file": (io.BytesIO(b"MZ"), "virus.exe", "application/octet-stream")},
        content_type="multipart/form-data",
    )
    assert r.status_code == 415
    assert doc_client.post("/api/patients/1/documents").status_code == 400


def test_download_rejects_path_tricks(doc_client):
    assert doc_client.get("/api/documents/patients/1/../../etc/passwd").status_code in (400, 404)
    assert doc_client.get("/api/documents/patients/1/missing.txt").status_code == 404


def test_browser_gets_ui_and_curl_gets_json(client):
    html = client.get("/", headers={"Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
    assert b"MediTrack Clinic" in html.data
    assert client.get("/", headers={"Accept": "*/*"}).get_json()["app"] == "meditrack"
    assert client.get("/api/info").get_json()["app"] == "meditrack"
    assert "X-Served-By" in client.get("/health").headers
