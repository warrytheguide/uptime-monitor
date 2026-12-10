# Platform bootstrap: the two things Argo CD cannot install by itself.
# Everything else (monitoring, logging, the application) is reconciled from Git by Argo CD.
terraform {
  required_version = ">= 1.6"
  required_providers {
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.17"
    }
  }
}

variable "kube_context" {
  type    = string
  default = "k3d-uptime"
}

provider "helm" {
  kubernetes {
    config_path    = "~/.kube/config"
    config_context = var.kube_context
  }
}

resource "helm_release" "sealed_secrets" {
  name             = "sealed-secrets"
  namespace        = "sealed-secrets"
  create_namespace = true
  repository       = "https://bitnami.github.io/sealed-secrets"
  chart            = "sealed-secrets"
  version          = "2.18.6"
  set {
    name  = "fullnameOverride"
    value = "sealed-secrets"
  }
}

resource "helm_release" "argocd" {
  name             = "argocd"
  namespace        = "argocd"
  create_namespace = true
  repository       = "https://argoproj.github.io/argo-helm"
  chart            = "argo-cd"
  version          = "7.6.12"
  values = [yamlencode({
    dex           = { enabled = false }
    notifications = { enabled = false }
  })]
}
