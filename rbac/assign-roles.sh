#!/usr/bin/env bash
# Azure RBAC lab: least-privilege access for the MediTrack team.
# Usage: ./assign-roles.sh <entra-group-object-id-for-students> <entra-group-object-id-for-ops>
set -euo pipefail

STUDENTS_GROUP="${1:?students group object id}"
OPS_GROUP="${2:?ops group object id}"
RG="rg-meditrack-dev"
SUB_ID="$(az account show --query id -o tsv)"
RG_SCOPE="/subscriptions/${SUB_ID}/resourceGroups/${RG}"

# 1. Students can look but not change (built-in role at resource-group scope)
az role assignment create --assignee-object-id "$STUDENTS_GROUP" \
  --assignee-principal-type Group --role "Reader" --scope "$RG_SCOPE"

# 2. Ops get the custom deployer role (create it once from the JSON file)
sed "s|<SUBSCRIPTION_ID>|${SUB_ID}|" "$(dirname "$0")/custom-role-aks-deployer.json" > /tmp/aks-deployer.json
az role definition create --role-definition /tmp/aks-deployer.json 2>/dev/null \
  || az role definition update --role-definition /tmp/aks-deployer.json
az role assignment create --assignee-object-id "$OPS_GROUP" \
  --assignee-principal-type Group --role "MediTrack AKS Deployer" --scope "$RG_SCOPE"

# 3. Check what was assigned
az role assignment list --scope "$RG_SCOPE" -o table
