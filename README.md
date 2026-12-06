# MediTrack: Healthcare Application CI/CD on AKS

A hands-on Azure DevOps project. A small healthcare appointments API is built, tested, scanned and
deployed to Azure Kubernetes Service through Azure Pipelines, with infrastructure created by
Terraform and monitoring through Azure Monitor and Application Insights.

## What each module topic maps to

| Topic | Where in this repo |
| --- | --- |
| Azure Repos | the repo itself + branch policy on `main` (build validation = `app-pipeline.yml`) |
| Azure Pipelines | `pipelines/app-pipeline.yml` (multi-stage CI/CD), `pipelines/infra-pipeline.yml` |
| Approvals and gates | environments `meditrack-infra`, `meditrack-dev`, `meditrack-prod` |
| Variable groups / Library | `meditrack-infra`, `meditrack-app` |
| Azure Artifacts | `packages/meditrack-common` + `pipelines/package-pipeline.yml` |
| AKS | `infra/terraform/modules/aks`, `k8s/` (probes, HPA, ingress, rolling update) |
| Azure Monitor / App Insights | `infra/terraform/monitoring.tf`, `monitoring/kql-queries.kql`, app telemetry |
| Azure RBAC | AcrPull + Network Contributor in Terraform, `rbac/` custom role and script |
| Terraform with Azure | `infra/terraform` (modules, remote backend, plan/apply pipeline) |
| Azure Storage | `infra/terraform/storage.tf` (account, private container, soft delete, lifecycle), `app/storage.py` |

## Repository layout

```
app/                     Flask API, blob storage layer, unit tests, Dockerfile
k8s/                     Deployment, Service, ConfigMap, HPA, Ingress
infra/terraform/         RG, VNet, ACR, Storage, Log Analytics, App Insights, AKS, alerts
  modules/network        VNet + AKS subnet
  modules/aks            AKS cluster, identities, optional user node pool
pipelines/               app, infra and package pipelines + templates
packages/meditrack-common  shared Python package for Azure Artifacts
monitoring/              KQL queries
rbac/                    custom role definition + role assignment script
scripts/                 Terraform state bootstrap, cleanup
```

## Demo with Docker Compose (no Azure account needed)

```
browser / curl -> nginx :8080 -> app (2 replicas) -> azurite :10000 (Azure Blob Storage emulator)
```

```bash
docker compose up -d --build     # first build takes 1-2 minutes
docker compose ps                # all services "healthy"
./scripts/demo.sh                # guided walkthrough, press Enter between steps
```

| Service | Role | Same idea on Azure |
| --- | --- | --- |
| `nginx` | spreads requests over the replicas | Service + Ingress on AKS |
| `app` x2 | the MediTrack API | Deployment with 2 pods |
| `azurite` | local Azure Blob Storage | Storage Account `patient-documents` container |

Open **http://localhost:8080** in a browser for the MediTrack Clinic screen (patients, appointments, documents, a load-balancing panel and a live request log). `curl localhost:8080` still returns JSON.

Things to show:

- `served_by` in `curl localhost:8080/` changes between the two replicas.
- Patients are kept in memory, so each replica has different data. Documents are in Blob Storage, so every replica sees them.
- `docker compose restart app`: the patients are gone, the documents remain. This is why pods must stay stateless.
- `docker compose logs -f app`: the gunicorn access log of both replicas.
- See the blobs from the laptop (Azure CLI):
  `az storage blob list -c patient-documents -o table --connection-string "DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;"`
- Scale: `docker compose up -d --scale app=3`, then watch `served_by` again (nginx picks the new replica up within about 10 seconds).

Stop with `docker compose down` (files kept) or `docker compose down -v` (files deleted).

## Run the app locally without Docker

```bash
cd app
pip install -r requirements-dev.txt
python -m pytest
python app.py            # http://localhost:8080
```

## API

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/` | browser: the clinic UI · curl: app info JSON |
| GET | `/ui`, `/api/info` | the UI / the app info JSON, always |
| GET | `/health`, `/ready` | liveness and readiness probes |
| GET/POST | `/api/patients` | `{"name": "Asha", "age": 34}` |
| GET/POST | `/api/appointments` | `{"patient_id": 1, "doctor": "Dr. Rao", "date": "2026-12-10"}` |
| POST | `/api/patients/<id>/documents` | multipart field `file` (PDF, PNG, JPEG, TXT, max 5 MB) |
| GET | `/api/patients/<id>/documents` | list a patient's documents |
| GET | `/api/documents/<name>` | download a document |
| GET | `/api/demo/slow?ms=3000` | demo only: slow request |
| GET | `/api/demo/error` | demo only: raises an exception |

Follow the lab guide for the full Azure setup. Run `scripts/cleanup.sh` when you finish.
