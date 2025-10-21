#!/bin/bash
set -e

echo "=== Starting application setup ==="

# Update system packages
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get upgrade -y

# Install unzip
sudo apt-get install -y unzip

echo "Installing Python..."
sudo apt-get install -y python3 python3-pip python3-venv

echo "Creating csye6225 user and group..."
sudo groupadd -f csye6225
sudo useradd -r -g csye6225 -s /usr/sbin/nologin csye6225 || true

echo "Creating application directory..."
sudo mkdir -p /opt/csye6225
sudo chown csye6225:csye6225 /opt/csye6225

echo "Setting up application files..."
cd /tmp
sudo unzip -o webapp.zip -d /opt/csye6225/
sudo chown -R csye6225:csye6225 /opt/csye6225

echo "Creating Python virtual environment..."
cd /opt/csye6225
sudo -u csye6225 python3 -m venv venv
sudo -u csye6225 /opt/csye6225/venv/bin/pip install --upgrade pip
sudo -u csye6225 /opt/csye6225/venv/bin/pip install -r /opt/csye6225/requirements.txt

# Database connection will be configured via user data to use RDS

# Create placeholder .env file (will be updated by user data)
echo "Creating placeholder .env file..."
sudo cp /opt/csye6225/setup_app.env /opt/csye6225/.env

# Set Permission
sudo chown csye6225:csye6225 /opt/csye6225/.env
sudo chmod 600 /opt/csye6225/.env

echo "Setting up systemd service..."
sudo cp /tmp/csye6225-webapp.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable csye6225-webapp.service

echo "Removing git..."
sudo apt-get remove -y git

echo "Cleaning up..."
sudo apt-get clean
sudo rm -rf /tmp/webapp.zip /tmp/csye6225-webapp.service

echo "=== Application setup complete ==="
echo "NOTE: Application will start after user data configures RDS connection"