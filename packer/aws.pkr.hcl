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

  # Upload CloudWatch configuration
  provisioner "file" {
    source      = "./packer/cloudwatch-config.json"
    destination = "/tmp/cloudwatch-config.json"
  }

  # Upload and execute setup script
  provisioner "shell" {
    script = "./packer/setup_app.sh"
  }

  # Verify installation
  provisioner "shell" {
    inline = [
      "echo 'Verifying installation...'",
      "which python3",
      "test -d /opt/csye6225 && echo 'Application directory exists'",
      "test -f /etc/systemd/system/csye6225-webapp.service && echo 'Systemd service exists'",
      "id csye6225 && echo 'User csye6225 exists'",
      "test -f /opt/aws/amazon-cloudwatch-agent/etc/cloudwatch-config.json && echo 'CloudWatch config exists'",
      "echo 'Verification complete'"
    ]
  }
}