variable "prefix" {
  description = "Short lowercase name used in every resource name (letters and digits only)"
  type        = string
  default     = "meditrack"

  validation {
    condition     = can(regex("^[a-z0-9]{3,12}$", var.prefix))
    error_message = "prefix must be 3-12 lowercase letters or digits."
  }
}

variable "environment" {
  description = "Environment name, e.g. dev"
  type        = string
  default     = "dev"
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "centralindia"
}

variable "vnet_address_space" {
  type    = string
  default = "10.10.0.0/16"
}

variable "aks_subnet_prefix" {
  type    = string
  default = "10.10.1.0/24"
}

variable "kubernetes_version" {
  description = "AKS version; null = the region's current default"
  type        = string
  default     = null
}

variable "system_vm_size" {
  description = "VM size for the default (system) node pool"
  type        = string
  default     = "Standard_B2s"
}

variable "system_min_count" {
  type    = number
  default = 1
}

variable "system_max_count" {
  type    = number
  default = 2
}

variable "enable_user_pool" {
  description = "Add a separate user node pool for apps (needs more vCPU quota)"
  type        = bool
  default     = false
}

variable "user_vm_size" {
  type    = string
  default = "Standard_B2s"
}

variable "alert_email" {
  description = "Email address that receives Azure Monitor alerts"
  type        = string
}

variable "tags" {
  type = map(string)
  default = {
    project    = "meditrack"
    managed_by = "terraform"
  }
}
