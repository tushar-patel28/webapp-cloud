# shellcheck shell=bash
#!/bin/bash

################################################################################
# Application Setup Script for CSYE6225 Web Application
# This script automates the setup of the FastAPI application on Ubuntu 24.04 LTS
# Must be run with sudo privileges
################################################################################

set -e  # Exit immediately if a command exits with a non-zero status

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo -e "${RED}[ERROR]${NC} .env file not found! Cannot proceed."
    exit 1
fi

# Extract configuration from .env file
DATABASE_URL=$(grep "DATABASE_URL" .env | cut -d'=' -f2)
APP_USER=$(echo "$DATABASE_URL" | sed 's/.*:\/\/\([^:]*\):.*/\1/')
DB_PASSWORD=$(echo "$DATABASE_URL" | sed 's/.*:\/\/[^:]*:\([^@]*\)@.*/\1/')
DB_NAME=$(echo "$DATABASE_URL" | sed 's/.*\/\([^?]*\).*/\1/')
DB_USER="$APP_USER"
APP_GROUP="$APP_USER"
APP_DIR="/opt/$APP_USER"

# Logging function
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if script is run as root
if [[ $EUID -ne 0 ]]; then
   log_error "This script must be run as root (use sudo)"
   exit 1
fi

log_info "Starting application setup..."

################################################################################
# Step 1: Update Package Lists
################################################################################
log_info "Step 1: Updating package lists..."
apt update -y
log_info "Package lists updated successfully"

################################################################################
# Step 2: Upgrade System Packages
################################################################################
log_info "Step 2: Upgrading system packages..."
DEBIAN_FRONTEND=noninteractive apt upgrade -y
log_info "System packages upgraded successfully"

################################################################################
# Step 3: Install PostgreSQL
################################################################################
log_info "Step 3: Installing PostgreSQL..."
apt install -y postgresql postgresql-contrib

# Start and enable PostgreSQL service
systemctl start postgresql
systemctl enable postgresql

# Verify PostgreSQL is running
if systemctl is-active --quiet postgresql; then
    log_info "PostgreSQL installed and running successfully"
else
    log_error "PostgreSQL failed to start"
    exit 1
fi

################################################################################
# Step 4: Create Application Database
################################################################################
log_info "Step 4: Creating application database and user..."

# Create database user
sudo -u postgres psql -c "CREATE USER $DB_USER WITH PASSWORD '$DB_PASSWORD';" 2>/dev/null || log_warning "User $DB_USER may already exist"

# Create database
sudo -u postgres psql -c "CREATE DATABASE $DB_NAME OWNER $DB_USER;" 2>/dev/null || log_warning "Database $DB_NAME may already exist"

# Grant privileges
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE $DB_NAME TO $DB_USER;"

# For PostgreSQL 15+, grant schema privileges
sudo -u postgres psql -d "$DB_NAME" -c "GRANT ALL ON SCHEMA public TO $DB_USER;"
sudo -u postgres psql -d "$DB_NAME" -c "GRANT CREATE ON SCHEMA public TO $DB_USER;"

log_info "Database $DB_NAME created successfully"

################################################################################
# Step 5: Create Application Linux Group
################################################################################
log_info "Step 5: Creating application group..."

if getent group "$APP_GROUP" > /dev/null 2>&1; then
    log_warning "Group $APP_GROUP already exists"
else
    groupadd "$APP_GROUP"
    log_info "Group $APP_GROUP created successfully"
fi

################################################################################
# Step 6: Create Application User Account
################################################################################
log_info "Step 6: Creating application user account..."

if id "$APP_USER" &>/dev/null; then
    log_warning "User $APP_USER already exists"
else
    # Create system user (no login shell, no home directory)
    useradd -r -g "$APP_GROUP" -s /usr/sbin/nologin "$APP_USER"
    log_info "User $APP_USER created successfully"
fi

################################################################################
# Step 7: Install Python and Dependencies
################################################################################
log_info "Step 7: Installing Python and dependencies..."

# Install Python and required packages
apt install -y python3 python3-pip python3-venv

# Install build dependencies
apt install -y build-essential libpq-dev

log_info "Python and dependencies installed successfully"

################################################################################
# Step 8: Deploy Application Files
################################################################################
log_info "Step 8: Deploying application files to $APP_DIR..."

# Create application directory if it doesn't exist
if [ ! -d "$APP_DIR" ]; then
    mkdir -p "$APP_DIR"
    log_info "Created directory $APP_DIR"
else
    log_warning "Directory $APP_DIR already exists"
fi

# If there's a zip file in the current directory, extract it
if [ -f "webapp.zip" ]; then
    log_info "Extracting webapp.zip to $APP_DIR..."
    unzip -o webapp.zip -d "$APP_DIR"
else
    # If no zip, copy current directory contents (excluding setup.sh, .env, etc.)
    log_info "Copying application files to $APP_DIR..."
    cp -r ./*.py "$APP_DIR/" 2>/dev/null || true
    cp requirements.txt "$APP_DIR/" 2>/dev/null || true
    cp pytest.ini "$APP_DIR/" 2>/dev/null || true
    [ -d "routers" ] && cp -r routers "$APP_DIR/"
    [ -d "models" ] && cp -r models "$APP_DIR/"
    [ -d "schemas" ] && cp -r schemas "$APP_DIR/"
    [ -d "auth" ] && cp -r auth "$APP_DIR/"
    [ -d "core" ] && cp -r core "$APP_DIR/"
    [ -d "tests" ] && cp -r tests "$APP_DIR/"
fi

# Create virtual environment
log_info "Creating Python virtual environment..."
python3 -m venv "$APP_DIR/venv"

# Install Python dependencies
if [ -f "$APP_DIR/requirements.txt" ]; then
    log_info "Installing Python dependencies..."
    "$APP_DIR/venv/bin/pip" install --upgrade pip
    "$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt"
    log_info "Python dependencies installed successfully"
else
    log_warning "requirements.txt not found in $APP_DIR"
fi

################################################################################
# Step 9: Set File Permissions
################################################################################
log_info "Step 9: Setting file permissions..."

# Change ownership of application directory
chown -R "$APP_USER:$APP_GROUP" "$APP_DIR"

# Set directory permissions (755 - rwxr-xr-x)
find "$APP_DIR" -type d -exec chmod 755 {} \;

# Set file permissions (644 - rw-r--r--)
find "$APP_DIR" -type f -exec chmod 644 {} \;

# Make Python scripts executable
if [ -f "$APP_DIR/main.py" ]; then
    chmod 755 "$APP_DIR/main.py"
fi

# Make virtual environment binaries executable
if [ -d "$APP_DIR/venv/bin" ]; then
    chmod 755 "$APP_DIR"/venv/bin/*
fi

log_info "File permissions set successfully"

################################################################################
# Step 10: Create Environment Configuration
################################################################################
log_info "Step 10: Creating environment configuration..."

# Check if .env file exists in current directory (where script is run)
if [ -f ".env" ]; then
    log_info "Found .env file, copying to application directory..."
    cp .env "$APP_DIR/.env"
    chown "$APP_USER:$APP_GROUP" "$APP_DIR/.env"
    chmod 600 "$APP_DIR/.env"
    log_info "Using provided .env configuration"
else
    log_warning "No .env file found!"
    log_warning "Please create $APP_DIR/.env with DATABASE_URL before starting the application"
fi

################################################################################
# Step 11: Create Systemd Service
################################################################################
log_info "Step 11: Creating systemd service..."

cat > /etc/systemd/system/csye6225-webapp.service << EOF
[Unit]
Description=CSYE6225 Web Application
After=network.target postgresql.service

[Service]
Type=simple
User=$APP_USER
Group=$APP_GROUP
WorkingDirectory=$APP_DIR
Environment="PATH=$APP_DIR/venv/bin"
EnvironmentFile=$APP_DIR/.env
ExecStart=$APP_DIR/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8080
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Reload systemd and enable service
systemctl daemon-reload
systemctl enable csye6225-webapp.service

log_info "Systemd service created and enabled"

################################################################################
# Completion
################################################################################
echo ""
log_info "=============================================="
log_info "Application setup completed successfully!"
log_info "=============================================="
echo ""
log_info "Application directory: $APP_DIR"
log_info "Application user: $APP_USER"
log_info "Application group: $APP_GROUP"
log_info "Database name: $DB_NAME"
log_info "Database user: $DB_USER"
echo ""
log_info "To start the application:"
log_info "  sudo systemctl start csye6225-webapp.service"
echo ""
log_info "To check application status:"
log_info "  sudo systemctl status csye6225-webapp.service"
echo ""
log_info "To view application logs:"
log_info "  sudo journalctl -u csye6225-webapp.service -f"
echo ""
log_warning "IMPORTANT: Ensure DB_PASSWORD in this script matches the password in .env file!"
echo ""