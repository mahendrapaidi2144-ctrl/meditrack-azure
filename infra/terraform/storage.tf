# ---------- Azure Storage for patient documents ----------
# Name must be globally unique, 3-24 lowercase letters/digits.
resource "azurerm_storage_account" "docs" {
  name                            = "st${var.prefix}${random_string.suffix.result}"
  resource_group_name             = azurerm_resource_group.main.name
  location                        = azurerm_resource_group.main.location
  account_kind                    = "StorageV2"
  account_tier                    = "Standard"
  account_replication_type        = "LRS" # use ZRS/GRS in production
  min_tls_version                 = "TLS1_2"
  https_traffic_only_enabled      = true
  allow_nested_items_to_be_public = false # no anonymous access to patient data

  blob_properties {
    versioning_enabled = true # every overwrite keeps the old version

    delete_retention_policy {
      days = 7 # soft delete: deleted blobs can be restored for 7 days
    }

    container_delete_retention_policy {
      days = 7
    }
  }

  tags = local.tags
}

resource "azurerm_storage_container" "patient_documents" {
  name                  = "patient-documents"
  storage_account_id    = azurerm_storage_account.docs.id
  container_access_type = "private"
}

# Lifecycle management: cheaper tiers for old documents
resource "azurerm_storage_management_policy" "docs" {
  storage_account_id = azurerm_storage_account.docs.id

  rule {
    name    = "age-out-patient-documents"
    enabled = true

    filters {
      blob_types   = ["blockBlob"]
      prefix_match = ["patient-documents/patients/"]
    }

    actions {
      base_blob {
        tier_to_cool_with_days_since_modification_greater_than    = 30
        tier_to_archive_with_days_since_modification_greater_than = 180
      }
      version {
        delete_after_days_since_creation = 90
      }
    }
  }
}
