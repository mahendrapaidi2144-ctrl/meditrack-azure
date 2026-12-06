"""MediTrack - a small healthcare appointments API used for the Azure DevOps + AKS lab.

Data is kept in memory on purpose: the lab is about CI/CD, AKS and monitoring, not databases.
"""
import os
import socket
import threading
import time
from datetime import date

from flask import Flask, Response, jsonify, request

from storage import get_storage

APP_NAME = "meditrack"
APP_VERSION = os.getenv("APP_VERSION", "local")
APP_ENV = os.getenv("APP_ENV", "local")
DEMO_ENDPOINTS = os.getenv("DEMO_ENDPOINTS", "false").lower() == "true"
MAX_UPLOAD_MB = 5
ALLOWED_TYPES = {"application/pdf", "image/png", "image/jpeg", "text/plain"}


def _configure_monitoring():
    """Send telemetry to Application Insights when a connection string is present."""
    conn = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
    if not conn:
        return False
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor

        configure_azure_monitor(connection_string=conn)
        return True
    except Exception as exc:  # a bad connection string must not stop the app
        print(f"Application Insights not enabled: {exc}", flush=True)
        return False


def create_app():
    monitoring_enabled = _configure_monitoring()
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
    storage = get_storage()

    lock = threading.Lock()
    store = {"patients": {}, "appointments": {}, "next_patient": 1, "next_appt": 1}

    # Every response says which replica answered (the UI shows it).
    @app.after_request
    def add_served_by(resp):
        resp.headers["X-Served-By"] = socket.gethostname()
        return resp

    # Browsers get the clinic screen; curl, scripts and tests get JSON.
    @app.get("/")
    def home():
        best = request.accept_mimetypes.best_match(["application/json", "text/html"])
        if best == "text/html" and request.accept_mimetypes["text/html"] > request.accept_mimetypes["application/json"]:
            return app.send_static_file("index.html")
        return info()

    @app.get("/ui")
    def ui():
        return app.send_static_file("index.html")

    @app.get("/api/info")
    def info():
        return jsonify(
            app=APP_NAME,
            version=APP_VERSION,
            environment=APP_ENV,
            served_by=socket.gethostname(),  # container or pod name: shows load balancing
            monitoring=monitoring_enabled,
            storage=storage.kind,
        )

    # Liveness: the process is up.
    @app.get("/health")
    def health():
        return jsonify(status="ok")

    # Readiness: the app can take traffic.
    @app.get("/ready")
    def ready():
        return jsonify(status="ready")

    @app.get("/api/patients")
    def list_patients():
        with lock:
            return jsonify(list(store["patients"].values()))

    @app.post("/api/patients")
    def add_patient():
        body = request.get_json(silent=True) or {}
        name = str(body.get("name", "")).strip()
        age = body.get("age")
        if not name:
            return jsonify(error="name is required"), 400
        if not isinstance(age, int) or not 0 <= age <= 130:
            return jsonify(error="age must be a whole number between 0 and 130"), 400
        with lock:
            pid = store["next_patient"]
            store["next_patient"] += 1
            patient = {"id": pid, "name": name, "age": age}
            store["patients"][pid] = patient
        return jsonify(patient), 201

    @app.get("/api/appointments")
    def list_appointments():
        with lock:
            return jsonify(list(store["appointments"].values()))

    @app.post("/api/appointments")
    def add_appointment():
        body = request.get_json(silent=True) or {}
        patient_id = body.get("patient_id")
        doctor = str(body.get("doctor", "")).strip()
        when = str(body.get("date", "")).strip()
        if not doctor:
            return jsonify(error="doctor is required"), 400
        try:
            appt_date = date.fromisoformat(when)
        except ValueError:
            return jsonify(error="date must be YYYY-MM-DD"), 400
        with lock:
            if patient_id not in store["patients"]:
                return jsonify(error="patient not found"), 404
            aid = store["next_appt"]
            store["next_appt"] += 1
            appt = {
                "id": aid,
                "patient_id": patient_id,
                "doctor": doctor,
                "date": appt_date.isoformat(),
            }
            store["appointments"][aid] = appt
        return jsonify(appt), 201

    # ---------- Patient documents (Azure Blob Storage) ----------
    # Documents live outside the pod, so every replica sees the same files.
    @app.post("/api/patients/<int:patient_id>/documents")
    def upload_document(patient_id):
        file = request.files.get("file")
        if file is None or not file.filename:
            return jsonify(error="send the file as multipart form field 'file'"), 400
        content_type = (file.mimetype or "").lower()
        if content_type not in ALLOWED_TYPES:
            return jsonify(error=f"allowed types: {sorted(ALLOWED_TYPES)}"), 415
        data = file.read()
        if not data:
            return jsonify(error="file is empty"), 400
        key = storage.save(patient_id, file.filename, data, content_type)
        return jsonify(name=key, size=len(data), content_type=content_type), 201

    @app.get("/api/patients/<int:patient_id>/documents")
    def list_documents(patient_id):
        return jsonify(storage.list(patient_id))

    @app.get("/api/documents/<path:key>")
    def download_document(key):
        if not key.startswith("patients/") or ".." in key:
            return jsonify(error="invalid document name"), 400
        data, content_type = storage.read(key)
        if data is None:
            return jsonify(error="document not found"), 404
        return Response(data, mimetype=content_type or "application/octet-stream")

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error=f"file larger than {MAX_UPLOAD_MB} MB"), 413

    # Demo endpoints to generate slow requests and failures for Application Insights.
    if DEMO_ENDPOINTS:

        @app.get("/api/demo/slow")
        def slow():
            ms = min(int(request.args.get("ms", 2000)), 10000)
            time.sleep(ms / 1000)
            return jsonify(slept_ms=ms)

        @app.get("/api/demo/error")
        def error():
            raise RuntimeError("Demo failure for Application Insights")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
