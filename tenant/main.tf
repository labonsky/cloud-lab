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

# Reuse the same image, flavor and network as the Horizon exercise.
resource "openstack_compute_instance_v2" "lab" {
  name         = "debian13-test"
  image_name   = "debian-13"
  flavor_name  = "lab.small"
  config_drive = true
  user_data    = <<-CONFIG
    #cloud-config
    runcmd:
      - [sh, -c, '. /etc/os-release && test "$ID-$VERSION_ID" = debian-13 && printf "\nLAB_DEBIAN_READY\n" > /dev/console']
  CONFIG
  network {
    name = "first-net"
  }
}

output "server_id" {
  value = openstack_compute_instance_v2.lab.id
}
