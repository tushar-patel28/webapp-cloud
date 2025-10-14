packer {
  required_plugins {
    amazon = {
      version = ">= 1.0.0"
      source  = "github.com/hashicorp/amazon"
    }
  }
}

variable "aws_region" {
  type        = string
  description = "AWS region for AMI build"
}

variable "source_ami" {
  type        = string
  description = "Source AMI ID for Ubuntu 24.04 LTS"
}

variable "ssh_username" {
  type        = string
  default     = "ubuntu"
  description = "SSH username for source AMI"
}

variable "subnet_id" {
  type        = string
  description = "Subnet ID for AMI build"
}

variable "ami_prefix" {
  type        = string
  description = "Prefix for AMI name"
}

variable "demo_account_id" {
  type    = string
  default = ""
}

variable "prod_db_name" {
  type      = string
  sensitive = false
}

variable "prod_db_user" {
  type      = string
  sensitive = false
}

variable "prod_db_password" {
  type      = string
  sensitive = true
}

variable "prod_db_port" {
  type      = string
  default   = "5432"
  sensitive = false
}

variable "prod_app_port" {
  type      = string
  default   = "8080"
  sensitive = false
}

source "amazon-ebs" "ubuntu" {
  ami_name      = "${var.ami_prefix}-${formatdate("YYYY-MM-DD-hhmm", timestamp())}"
  instance_type = "t2.micro"
  region        = var.aws_region
  source_ami    = var.source_ami
  ssh_username  = var.ssh_username
  subnet_id     = var.subnet_id

  ami_description = "Custom AMI for CSYE6225 Web Application"

  # Share with demo account
  ami_users = var.demo_account_id != "" ? [var.demo_account_id] : []

  # Tags for the AMI
  tags = {
    Name        = "${var.ami_prefix}-${formatdate("YYYY-MM-DD-hhmm", timestamp())}"
    Environment = "dev"
    Application = "csye6225-webapp"
  }

  # Launch block device mappings
  launch_block_device_mappings {
    device_name           = "/dev/sda1"
    volume_size           = 25
    volume_type           = "gp2"
    delete_on_termination = true
  }
}

build {
  sources = ["source.amazon-ebs.ubuntu"]

  # Upload application artifact
  provisioner "file" {
    source      = "./webapp.zip"
    destination = "/tmp/webapp.zip"
  }

  # Upload systemd service file
  provisioner "file" {
    source      = "./systemd/csye6225-webapp.service"
    destination = "/tmp/csye6225-webapp.service"
  }

  # Upload and execute setup script
  provisioner "shell" {
    script = "./packer/setup_app.sh"
    environment_vars = [
      "PROD_DB_NAME=${var.prod_db_name}",
      "PROD_DB_USER=${var.prod_db_user}",
      "PROD_DB_PASSWORD=${var.prod_db_password}",
      "PROD_DB_PORT=${var.prod_db_port}",
      "PROD_APP_PORT=${var.prod_app_port}"
    ]
  }

  # Verify installation
  provisioner "shell" {
    inline = [
      "echo 'Verifying installation...'",
      "which python3",
      "which psql",
      "sudo systemctl status postgresql --no-pager || true",
      "test -d /opt/csye6225 && echo 'Application directory exists'",
      "test -f /etc/systemd/system/csye6225-webapp.service && echo 'Systemd service exists'",
      "id csye6225 && echo 'User csye6225 exists'",
      "echo 'Verification complete'"
    ]
  }
}