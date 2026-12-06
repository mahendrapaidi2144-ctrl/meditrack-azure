variable "name" { type = string }
variable "location" { type = string }
variable "resource_group_name" { type = string }
variable "subnet_id" { type = string }
variable "kubernetes_version" { type = string }
variable "system_vm_size" { type = string }
variable "system_min_count" { type = number }
variable "system_max_count" { type = number }
variable "enable_user_pool" { type = bool }
variable "user_vm_size" { type = string }
variable "log_analytics_workspace_id" { type = string }
variable "tags" { type = map(string) }

# Control-plane identity is created first so it can be given rights on the subnet
# before the cluster exists (an RBAC teaching point).
resource "azurerm_user_assigned_identity" "aks" {
  name                = "id-aks-${var.name}"
  location            = var.location
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

resource "azurerm_role_assignment" "aks_subnet" {
  scope                = var.subnet_id
  role_definition_name = "Network Contributor"
  principal_id         = azurerm_user_assigned_identity.aks.principal_id
}

resource "azurerm_kubernetes_cluster" "this" {
  name                = "aks-${var.name}"
  location            = var.location
  resource_group_name = var.resource_group_name
  dns_prefix          = "aks-${var.name}"
  kubernetes_version  = var.kubernetes_version
  sku_tier            = "Free"

  default_node_pool {
    name                        = "system"
    vm_size                     = var.system_vm_size
    vnet_subnet_id              = var.subnet_id
    auto_scaling_enabled        = true # cluster autoscaler
    min_count                   = var.system_min_count
    max_count                   = var.system_max_count
    node_count                  = var.system_min_count
    os_disk_size_gb             = 64
    temporary_name_for_rotation = "systemtmp"
  }

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.aks.id]
  }

  network_profile {
    network_plugin      = "azure"
    network_plugin_mode = "overlay"
    load_balancer_sku   = "standard"
  }

  # Container insights -> Log Analytics
  oms_agent {
    log_analytics_workspace_id      = var.log_analytics_workspace_id
    msi_auth_for_monitoring_enabled = true
  }

  # Application routing add-on = managed NGINX ingress controller
  web_app_routing {
    dns_zone_ids = []
  }

  automatic_upgrade_channel = "patch"
  node_os_upgrade_channel   = "NodeImage"

  tags = var.tags

  depends_on = [azurerm_role_assignment.aks_subnet]
}

# Optional user pool for application workloads
resource "azurerm_kubernetes_cluster_node_pool" "user" {
  count                 = var.enable_user_pool ? 1 : 0
  name                  = "user"
  kubernetes_cluster_id = azurerm_kubernetes_cluster.this.id
  vm_size               = var.user_vm_size
  vnet_subnet_id        = var.subnet_id
  mode                  = "User"
  auto_scaling_enabled  = true
  min_count             = 1
  max_count             = 2
  node_count            = 1
  tags                  = var.tags
}

output "cluster_id" {
  value = azurerm_kubernetes_cluster.this.id
}

output "cluster_name" {
  value = azurerm_kubernetes_cluster.this.name
}

output "kubelet_object_id" {
  value = azurerm_kubernetes_cluster.this.kubelet_identity[0].object_id
}
