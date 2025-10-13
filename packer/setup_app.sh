#!/bin/bash
set -e

echo "=== Starting application setup ==="

# Update system packages
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get upgrade -y

# Install unzip
sudo apt-get install -y unzip

# Install PostgreSQL
echo "Installing PostgreSQL..."
sudo apt-get install -y postgresql postgresql-contrib

# Install Python and pip
echo "Installing Python..."
sudo apt-get install -y python3 python3-pip python3-venv

# Create csye6225 user and group
echo "Creating csye6225 user and group..."
sudo groupadd -f csye6225
sudo useradd -r -g csye6225 -s /usr/sbin/nologin csye6225 || true

# Create application directory
echo "Creating application directory..."
sudo mkdir -p /opt/csye6225
sudo chown csye6225:csye6225 /opt/csye6225

# Copy application files (artifact will be copied by Packer)
echo "Setting up application files..."
cd /tmp
sudo unzip -o webapp.zip -d /opt/csye6225/
sudo chown -R csye6225:csye6225 /opt/csye6225

# Create Python virtual environment
echo "Creating Python virtual environment..."
cd /opt/csye6225
sudo -u csye6225 python3 -m venv venv
sudo -u csye6225 /opt/csye6225/venv/bin/pip install --upgrade pip
sudo -u csye6225 /opt/csye6225/venv/bin/pip install -r /opt/csye6225/requirements.txt

# Configure PostgreSQL
echo "Configuring PostgreSQL..."
sudo systemctl start postgresql
sudo systemctl enable postgresql

# Create database and user
sudo -u postgres psql -c "CREATE DATABASE healthcheck_db;" || true
sudo -u postgres psql -c "CREATE USER csye6225 WITH PASSWORD 'csye6225';" || true
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE healthcheck_db TO csye6225;" || true
sudo -u postgres psql -d healthcheck_db -c "GRANT ALL ON SCHEMA public TO csye6225;" || true

# Create .env file
echo "Creating .env file..."
sudo tee /opt/csye6225/.env > /dev/null <<EOF
DB_HOST=localhost
DB_PORT=5432
DB_NAME=healthcheck_db
DB_USER=csye6225
DB_PASSWORD=csye6225
HOST=0.0.0.0
PORT=8080
EOF

sudo chown csye6225:csye6225 /opt/csye6225/.env
sudo chmod 600 /opt/csye6225/.env

# Copy and enable systemd service
echo "Setting up systemd service..."
sudo cp /tmp/csye6225-webapp.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable csye6225-webapp.service

# Remove git (assignment requirement)
echo "Removing git..."
sudo apt-get remove -y git

# Clean up
echo "Cleaning up..."
sudo apt-get clean
sudo rm -rf /tmp/webapp.zip /tmp/csye6225-webapp.service

echo "=== Application setup complete ==="