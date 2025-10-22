#!/bin/bash
set -e

echo "=== Starting application setup ==="

# Update system packages
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get upgrade -y

# Install unzip
sudo apt-get install -y unzip

# Install PostgreSQL (FOR ASSIGNMENT 5)
echo "Installing PostgreSQL..."
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y postgresql postgresql-contrib

# Verify PostgreSQL installation
if ! dpkg -l | grep -q postgresql; then
    echo "ERROR: PostgreSQL failed to install"
    exit 1
fi

echo "PostgreSQL installed successfully"

# Start and enable PostgreSQL
sudo systemctl start postgresql
sudo systemctl enable postgresql

# Wait for PostgreSQL to be ready
sleep 5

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

# Configure PostgreSQL database (TEMPORARY FOR ASSIGNMENT 5)
echo "Configuring PostgreSQL database..."
sudo -u postgres psql -c "CREATE DATABASE csye6225;" || true
sudo -u postgres psql -c "CREATE USER csye6225 WITH PASSWORD 'changeme';" || true
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE csye6225 TO csye6225;" || true
sudo -u postgres psql -d csye6225 -c "GRANT ALL ON SCHEMA public TO csye6225;" || true

# Create .env file with localhost database (TEMPORARY FOR ASSIGNMENT 5)
echo "Creating .env file..."
sudo tee /opt/csye6225/.env > /dev/null <<EOF
DB_HOST=localhost
DB_PORT=5432
DB_NAME=csye6225
DB_USER=csye6225
DB_PASSWORD=changeme
HOST=0.0.0.0
PORT=8080
EOF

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