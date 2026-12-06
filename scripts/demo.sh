#!/usr/bin/env bash
# Guided MediTrack demo. Works against docker compose (default) or AKS:
#   ./scripts/demo.sh                                   # http://localhost:8080
#   ./scripts/demo.sh http://meditrack-dev.<ip>.nip.io  # the AKS deployment
# Press Enter between steps so you can explain each one.
set -euo pipefail

URL="${1:-http://localhost:8080}"
JSON='Content-Type: application/json'
pretty() { python3 -m json.tool 2>/dev/null || cat; }
step() { echo; echo "=== $1 ==="; read -r -p "(Enter to run) " _; }

step "1. App info: version, environment, which replica answered, storage backend"
curl -s "$URL/" | pretty

step "2. Load balancing: 6 requests, watch 'served_by' change between replicas"
for i in 1 2 3 4 5 6; do curl -s "$URL/" | python3 -c "import sys,json; print(json.load(sys.stdin)['served_by'])"; done

step "3. Health probes used by Docker and Kubernetes"
curl -s "$URL/health"; echo
curl -s "$URL/ready"; echo

step "4. Create a patient"
curl -s -X POST "$URL/api/patients" -H "$JSON" -d '{"name":"Asha","age":34}' | pretty

step "5. Validation: missing name and impossible age are rejected (400)"
curl -s -X POST "$URL/api/patients" -H "$JSON" -d '{"age":34}'; echo
curl -s -X POST "$URL/api/patients" -H "$JSON" -d '{"name":"Ravi","age":200}'; echo

step "6. In-memory data: list patients 4 times. Each replica has its own memory, so the patient shows up on only one"
for i in 1 2 3 4; do curl -s "$URL/api/patients"; echo; done

step "7. Book an appointment (may return 'patient not found' if it hits the other replica: same lesson)"
curl -s -X POST "$URL/api/appointments" -H "$JSON" \
  -d '{"patient_id":1,"doctor":"Dr. Rao","date":"2026-12-10"}' | pretty

step "8. Upload a lab report to Blob Storage"
TMP="$(mktemp -d)"
echo "Blood test for patient 1: all values normal" > "$TMP/lab-report.txt"
UPLOAD="$(curl -s -F "file=@$TMP/lab-report.txt;type=text/plain" "$URL/api/patients/1/documents")"
echo "$UPLOAD" | pretty
NAME="$(echo "$UPLOAD" | python3 -c "import sys,json; print(json.load(sys.stdin)['name'])")"

step "9. Shared storage: list documents 4 times. Every replica sees the file"
for i in 1 2 3 4; do curl -s "$URL/api/patients/1/documents"; echo; done

step "10. Download the document"
curl -s "$URL/api/documents/$NAME"; echo

step "11. Guard rails: wrong file type (415) and file too large (413)"
printf 'MZ' > "$TMP/tool.exe"
curl -s -F "file=@$TMP/tool.exe;type=application/octet-stream" "$URL/api/patients/1/documents"; echo
head -c 6000000 /dev/zero > "$TMP/big.pdf"
curl -s -o /dev/null -w "HTTP %{http_code}\n" -F "file=@$TMP/big.pdf;type=application/pdf" "$URL/api/patients/1/documents"

step "12. Slow request and a failure (what Application Insights would show)"
curl -s "$URL/api/demo/slow?ms=1500"; echo
curl -s -o /dev/null -w "HTTP %{http_code}\n" "$URL/api/demo/error"

rm -rf "$TMP"
echo
echo "Demo complete."
echo "Next: restart the app (docker compose restart app). The patient is gone, the document is still there."
