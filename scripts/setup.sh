# shellcheck shell=bash
#!/bin/bash

# CSYE6225 Application Setup Script for Ubuntu 24.04 LTS

# Fix line endings if needed (auto-converts CRLF to LF)
sed -i 's/\r$//' "$0" 2>/dev/null || true

set -e  # Exit on any error

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Check if setup.env file exists
if [ ! -f "setup.env" ]; then
    echo -e "${RED}[ERROR]${NC} setup.env file not found! Cannot proceed."
    exit 1
fi

# Extract configuration from setup.env file
DATABASE_URL=$(grep "DATABASE_URL" setup.env | cut -d'=' -f2)
APP_USER=$(echo "$DATABASE_URL" | sed 's/.*:\/\/\([^:]*\):.*/\1/')
DB_PASSWORD=$(echo "$DATABASE_URL" | sed 's/.*:\/\/[^:]*:\([^@]*\)@.*/\1/')
DB_NAME=$(echo "$DATABASE_URL" | sed 's/.*\/\([^?]*\).*/\1/')
DB_USER="$APP_USER"
APP_GROUP="$APP_USER"
APP_DIR="/opt/$APP_USER"

# Logging functions
log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warning() { echo -e "${YELLOW}[WARNING]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# Check if script is run as root
if [[ $EUID -ne 0 ]]; then
   log_error "This script must be run as root (use sudo)"
   exit 1
fi

log_info "Starting application setup..."

# Step 1: Update Package Lists
log_info "Step 1: Updating package lists..."
apt update -y
log_info "Package lists updated successfully"

# Step 2: Upgrade System Packages
log_info "Step 2: Upgrading system packages..."
DEBIAN_FRONTEND=noninteractive apt upgrade -y
log_info "System packages upgraded successfully"

# Step 3: Install PostgreSQL
log_info "Step 3: Installing PostgreSQL..."
apt install -y postgresql postgresql-contrib unzip

systemctl start postgresql
systemctl enable postgresql

if systemctl is-active --quiet postgresql; then
    log_info "PostgreSQL installed and running successfully"
else
    log_error "PostgreSQL failed to start"
    exit 1
fi

# Step 4: Create Application Database
log_info "Step 4: Creating application database and user..."

sudo -u postgres psql -c "CREATE USER $DB_USER WITH PASSWORD '$DB_PASSWORD';" 2>/dev/null || log_warning "User $DB_USER may already exist"
sudo -u postgres psql -c "CREATE DATABASE $DB_NAME OWNER $DB_USER;" 2>/dev/null || log_warning "Database $DB_NAME may already exist"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE $DB_NAME TO $DB_USER;"

# For PostgreSQL 15+, grant schema privileges
sudo -u postgres psql -d "$DB_NAME" -c "GRANT ALL ON SCHEMA public TO $DB_USER;"
sudo -u postgres psql -d "$DB_NAME" -c "GRANT CREATE ON SCHEMA public TO $DB_USER;"

log_info "Database $DB_NAME created successfully"

# Step 5: Create Application Linux Group
log_info "Step 5: Creating application group..."

if getent group "$APP_GROUP" > /dev/null 2>&1; then
    log_warning "Group $APP_GROUP already exists"
else
    groupadd "$APP_GROUP"
    log_info "Group $APP_GROUP created successfully"
fi

# Step 6: Create Application User Account
log_info "Step 6: Creating application user account..."

if id "$APP_USER" &>/dev/null; then
    log_warning "User $APP_USER already exists"
else
    useradd -r -g "$APP_GROUP" -s /usr/sbin/nologin "$APP_USER"
    log_info "User $APP_USER created successfully"
fi

# Step 7: Deploy Application Files
log_info "Step 7: Deploying application files to $APP_DIR..."

mkdir -p "$APP_DIR"

if [ -f "webapp.zip" ]; then
    log_info "Found webapp.zip, extracting to $APP_DIR..."
    unzip -o webapp.zip -d "$APP_DIR"
    
    # Handle webapp subdirectory if it exists
    if [ -d "$APP_DIR/webapp" ]; then
        log_info "Moving files from webapp subdirectory..."
        mv "$APP_DIR/webapp"/* "$APP_DIR/" 2>/dev/null || true
        mv "$APP_DIR/webapp"/.[^.]* "$APP_DIR/" 2>/dev/null || true
        rmdir "$APP_DIR/webapp"
    fi
    
    log_info "Application files extracted successfully"
else
    log_error "webapp.zip not found in current directory!"
    exit 1
fi

# Copy setup.env to application directory as .env
log_info "Copying setup.env file to application directory as .env..."
cp setup.env "$APP_DIR/.env"
chown "$APP_USER:$APP_GROUP" "$APP_DIR/.env"
chmod 600 "$APP_DIR/.env"
log_info "setup.env file copied successfully"

# Step 8: Install Python and Dependencies
log_info "Step 8: Installing Python and dependencies..."

apt install -y python3 python3-pip python3-venv build-essential libpq-dev

log_info "Creating Python virtual environment..."
python3 -m venv "$APP_DIR/venv"

if [ -f "$APP_DIR/requirements.txt" ]; then
    log_info "Installing Python dependencies..."
    "$APP_DIR/venv/bin/pip" install --upgrade pip
    "$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt"
    log_info "Python dependencies installed successfully"
else
    log_error "requirements.txt not found in $APP_DIR"
    exit 1
fi

# Step 9: Set File Permissions
log_info "Step 9: Setting file permissions..."

chown -R "$APP_USER:$APP_GROUP" "$APP_DIR"
find "$APP_DIR" -type d -exec chmod 755 {} \;
find "$APP_DIR" -type f -exec chmod 644 {} \;

[ -f "$APP_DIR/main.py" ] && chmod 755 "$APP_DIR/main.py"
[ -d "$APP_DIR/venv/bin" ] && chmod 755 "$APP_DIR"/venv/bin/*

log_info "File permissions set successfully"

# Completion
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

# Start the Application
log_info "Starting the application..."

cd "$APP_DIR"
mkdir -p "$APP_DIR/logs"
chown "$APP_USER:$APP_GROUP" "$APP_DIR/logs"

echo ""
log_info "=============================================="
log_info "Starting application in foreground mode..."
log_info "Press Ctrl+C to stop the application"
log_info "=============================================="
echo ""

sudo -u "$APP_USER" bash -c "cd $APP_DIR && source venv/bin/activate && python -m uvicorn main:app --host 0.0.0.0 --port 8080"