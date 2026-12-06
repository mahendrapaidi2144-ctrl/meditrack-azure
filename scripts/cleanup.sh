#!/usr/bin/env bash
# Delete everything the lab created so the subscription stops charging.
set -euo pipefail
az group delete -n rg-meditrack-dev --yes --no-wait
az group delete -n rg-meditrack-tfstate --yes --no-wait
echo "Deletion started. AKS also removes its node resource group (MC_...) automatically."
