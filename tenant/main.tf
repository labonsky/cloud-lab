terraform {
  required_version = ">= 1.6"
  required_providers {
    openstack = {
      source  = "terraform-provider-openstack/openstack"
      version = "~> 3.0"
    }
  }
}

provider "openstack" {}

variable "image_id" {
  type = string
}
variable "flavor_id" {
  type = string
}

resource "openstack_networking_network_v2" "lab" {
  name = "debian-lab"
}

resource "openstack_networking_subnet_v2" "lab" {
  name       = "debian-private"
  network_id = openstack_networking_network_v2.lab.id
  cidr       = "192.168.237.0/24"
  ip_version = 4
}

resource "openstack_networking_secgroup_v2" "lab" {
  name        = "debian-no-ingress"
  description = "No inbound access required for console verification"
}

resource "openstack_networking_port_v2" "lab" {
  name               = "debian-port"
  network_id         = openstack_networking_network_v2.lab.id
  security_group_ids = [openstack_networking_secgroup_v2.lab.id]
  fixed_ip {
    subnet_id = openstack_networking_subnet_v2.lab.id
  }
}

resource "openstack_compute_instance_v2" "lab" {
  name      = "debian13-test"
  image_id  = var.image_id
  flavor_id = var.flavor_id
  # Boot settings travel on a small disk, so the check does not depend on tenant networking.
  config_drive = true
  user_data    = <<-CONFIG
    #cloud-config
    runcmd:
      - [sh, -c, '. /etc/os-release && test "$ID-$VERSION_ID" = debian-13 && printf "\nLAB_DEBIAN_READY\n" > /dev/console']
  CONFIG
  network {
    port = openstack_networking_port_v2.lab.id
  }
}

output "server_id" {
  value = openstack_compute_instance_v2.lab.id
}
