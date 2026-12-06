#!/usr/bin/env bash
# One-time setup: storage for the Terraform remote state.
# Usage: ./bootstrap-tfstate.sh [location]
set -euo pipefail

LOCATION="${1:-centralindia}"
RG="rg-meditrack-tfstate"
SA="sttfstate$(tr -dc 'a-z0-9' </dev/urandom | head -c 6)"   # must be globally unique
CONTAINER="tfstate"

az group create -n "$RG" -l "$LOCATION" -o none
az storage account create -n "$SA" -g "$RG" -l "$LOCATION" \
  --sku Standard_LRS --min-tls-version TLS1_2 --allow-blob-public-access false -o none
az storage container create -n "$CONTAINER" --account-name "$SA" --auth-mode login -o none \
  || az storage container create -n "$CONTAINER" --account-name "$SA" -o none

echo "Add these to the 'meditrack-infra' variable group:"
echo "  TF_STATE_RG=$RG"
echo "  TF_STATE_SA=$SA"
echo "  TF_STATE_CONTAINER=$CONTAINER"
