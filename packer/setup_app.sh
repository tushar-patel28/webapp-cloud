#!/bin/bash
set -e

echo "=== Starting application setup ==="

# Update system packages
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get upgrade -y

# Install unzip and jq
sudo apt-get install -y unzip jq

echo "Installing AWS CLI v2..."
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install
rm -rf awscliv2.zip aws/
echo "AWS CLI installed successfully"
aws --version

echo "Installing Python..."
sudo apt-get install -y python3 python3-pip python3-venv

echo "Installing CloudWatch Agent..."
wget https://amazoncloudwatch-agent.s3.amazonaws.com/ubuntu/amd64/latest/amazon-cloudwatch-agent.deb
sudo dpkg -i amazon-cloudwatch-agent.deb
rm amazon-cloudwatch-agent.deb

echo "Creating CloudWatch Agent configuration directory..."
sudo mkdir -p /opt/aws/amazon-cloudwatch-agent/etc/

echo "Copying CloudWatch Agent configuration..."
sudo cp /tmp/cloudwatch-config.json /opt/aws/amazon-cloudwatch-agent/etc/cloudwatch-config.json

echo "Creating csye6225 user and group..."
sudo groupadd -f csye6225
sudo useradd -r -g csye6225 -s /usr/sbin/nologin csye6225 || true

echo "Creating application directory..."
sudo mkdir -p /opt/csye6225
sudo chown csye6225:csye6225 /opt/csye6225
sudo chmod 755 /opt/csye6225

echo "Creating log directory..."
sudo mkdir -p /var/log/csye6225
sudo chown csye6225:csye6225 /var/log/csye6225
sudo chmod 755 /var/log/csye6225

echo "Setting up application files..."
cd /tmp
sudo unzip -o webapp.zip -d /opt/csye6225/
sudo chown -R csye6225:csye6225 /opt/csye6225

echo "Creating Python virtual environment..."
cd /opt/csye6225
sudo -u csye6225 python3 -m venv venv
sudo -u csye6225 /opt/csye6225/venv/bin/pip install --upgrade pip
sudo -u csye6225 /opt/csye6225/venv/bin/pip install -r /opt/csye6225/requirements.txt

# Create empty .env file (will be populated by user data)
echo "Creating empty .env file..."
sudo touch /opt/csye6225/.env
sudo chown csye6225:csye6225 /opt/csye6225/.env
sudo chmod 600 /opt/csye6225/.env

echo "Setting up systemd service..."
sudo cp /tmp/csye6225-webapp.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable csye6225-webapp.service

echo "Enabling CloudWatch Agent service..."
sudo systemctl enable amazon-cloudwatch-agent.service

echo "Removing git..."
sudo apt-get remove -y git

echo "Verifying setup..."
echo "AWS CLI: $(aws --version)"
echo "User: $(id csye6225)"
echo "App dir: $(ls -ld /opt/csye6225)"
echo "Log dir: $(ls -ld /var/log/csye6225)"
echo "SystemD: $(systemctl is-enabled csye6225-webapp.service)"
echo "CloudWatch: $(systemctl is-enabled amazon-cloudwatch-agent.service)"

echo "Cleaning up..."
sudo apt-get clean
sudo rm -rf /tmp/webapp.zip /tmp/csye6225-webapp.service /tmp/cloudwatch-config.json

echo "=== Application setup complete ==="