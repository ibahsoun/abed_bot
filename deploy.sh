#!/bin/bash

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

# Check if sshpass is installed (for password authentication)
if ! command -v sshpass &> /dev/null; then
    print_warning "sshpass is not installed."
    if [[ "$OSTYPE" == "darwin"* ]]; then
        BREW_PATH=""
        if [[ -f "/opt/homebrew/bin/brew" ]]; then
            BREW_PATH="/opt/homebrew/bin/brew"
        elif [[ -f "/usr/local/bin/brew" ]]; then
            BREW_PATH="/usr/local/bin/brew"
        elif command -v brew &> /dev/null; then
            BREW_PATH=$(which brew)
        fi

        if [[ -n "$BREW_PATH" ]]; then
            print_info "Attempting to install sshpass using brew..."
            if [[ $(uname -m) == "arm64" ]]; then
                INSTALL_OUTPUT=$(arch -arm64 /bin/bash -c "\"$BREW_PATH\" install hudochenkov/sshpass/sshpass" 2>&1)
                INSTALL_STATUS=$?
                if [[ $INSTALL_STATUS -eq 0 ]]; then
                    print_info "sshpass installed successfully"
                else
                    print_error "Install failed. Try manually: arch -arm64 brew install hudochenkov/sshpass/sshpass"
                    exit 1
                fi
            else
                "$BREW_PATH" install hudochenkov/sshpass/sshpass || { print_error "Failed to install sshpass"; exit 1; }
            fi
        else
            print_error "Homebrew not found. Install from https://brew.sh"
            exit 1
        fi
    elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
        print_info "Installing sshpass..."
        sudo apt-get update && sudo apt-get install -y sshpass || { print_error "Failed to install sshpass"; exit 1; }
    else
        print_error "Please install sshpass manually for your OS"
        exit 1
    fi
fi

# =============================================================================
# DEPLOY TARGET: prod or stg (or set DEPLOY_ENV=stg/prod for non-interactive)
# =============================================================================
if [[ -z "${DEPLOY_ENV}" ]]; then
    read -p "Deploy to (prod/stg)? " DEPLOY_ENV
fi
DEPLOY_ENV=$(echo "${DEPLOY_ENV}" | tr '[:upper:]' '[:lower:]' | tr -d ' ')

if [[ "$DEPLOY_ENV" != "prod" && "$DEPLOY_ENV" != "stg" ]]; then
    print_error "Invalid choice. Must be 'prod' or 'stg'."
    exit 1
fi

if [[ "$DEPLOY_ENV" == "stg" ]]; then
    PROJECT_NAME="inforoot-bots-stg"
    REMOTE_DIR="/var/www/inforoot-bots-stg"
    PM2_CONFIG="ecosystem.stg.config.cjs"
    APP_PORT=8001
    print_info "Deploying to STAGING (${REMOTE_DIR}, port ${APP_PORT})"
else
    PROJECT_NAME="inforoot-bots"
    REMOTE_DIR="/var/www/inforoot-bots"
    PM2_CONFIG="ecosystem.config.cjs"
    APP_PORT=8000
    print_info "Deploying to PRODUCTION (${REMOTE_DIR}, port ${APP_PORT})"
fi

if [[ "$DEPLOY_ENV" == "prod" ]]; then
    if [[ "${DEPLOY_CONFIRM_PROD}" != "PROD" ]]; then
        echo ""
        print_warning "You are about to deploy to PRODUCTION."
        read -p "Type PROD to continue: " CONFIRM_PROD
        if [[ "$CONFIRM_PROD" != "PROD" ]]; then
            print_error "Production deployment cancelled."
            exit 1
        fi
    fi
    print_info "Production deployment confirmed."
fi

# Get server details (or set SERVER_IP, SERVER_PASSWORD for non-interactive)
if [[ -z "${SERVER_IP}" ]]; then
    read -p "Enter server IP address: " SERVER_IP
fi
if [[ -z "${SERVER_PASSWORD}" ]]; then
    read -sp "Enter server password: " SERVER_PASSWORD
    echo ""
fi

SSH_USER="${SSH_USER:-root}"
SSH_PORT="${SSH_PORT:-22}"

print_info "Starting deployment to ${SERVER_IP}..."

execute_remote() {
    sshpass -p "${SERVER_PASSWORD}" ssh -o StrictHostKeyChecking=no -p ${SSH_PORT} ${SSH_USER}@${SERVER_IP} "$1"
}

# Test SSH connection
print_info "Testing SSH connection..."
if ! execute_remote "echo 'Connection successful'"; then
    print_error "Failed to connect to server. Check credentials."
    exit 1
fi

# Check Python 3.11+
print_info "Checking Python installation..."
if ! execute_remote "command -v python3 &> /dev/null"; then
    print_info "Installing Python3..."
    execute_remote "apt-get update && apt-get install -y python3 python3-venv python3-pip"
else
    PY_VERSION=$(execute_remote "python3 --version")
    print_info "Python is already installed: ${PY_VERSION}"
fi

# Install PM2 (for process management)
print_info "Checking PM2 installation..."
if ! execute_remote "command -v pm2 &> /dev/null"; then
    print_info "Installing Node.js and PM2..."
    execute_remote "curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && apt-get install -y nodejs && npm install -g pm2"
    execute_remote "pm2 startup systemd -u ${SSH_USER} --hp /home/${SSH_USER} 2>/dev/null || true"
else
    print_info "PM2 is already installed: $(execute_remote 'pm2 --version')"
fi

# Install rsync on server
print_info "Checking rsync on server..."
if ! execute_remote "command -v rsync &> /dev/null"; then
    execute_remote "apt-get update && apt-get install -y rsync"
fi

# Create project directory
print_info "Creating project directory..."
execute_remote "mkdir -p ${REMOTE_DIR}"

# Sync files (protect config and DB on server)
cd "$(dirname "$0")"
if command -v rsync &> /dev/null; then
    print_info "Using rsync for file transfer..."
    sshpass -p "${SERVER_PASSWORD}" rsync -avz \
        --exclude='.venv' \
        --exclude='.git' \
        --exclude='*.log' \
        --exclude='.DS_Store' \
        --exclude='__pycache__' \
        --exclude='*.pyc' \
        --exclude='config.yaml' \
        --filter 'P bot_data.db' \
        --filter 'P bot.log' \
        -e "ssh -o StrictHostKeyChecking=no -p ${SSH_PORT}" \
        ./ ${SSH_USER}@${SERVER_IP}:${REMOTE_DIR}/
    print_info "File sync completed."
else
    print_warning "rsync not found, using scp + tar..."
    TEMP_ARCHIVE="/tmp/${PROJECT_NAME}.tar.gz"
    tar --exclude='.venv' --exclude='.git' --exclude='*.log' --exclude='.DS_Store' --exclude='__pycache__' -czf "${TEMP_ARCHIVE}" .
    sshpass -p "${SERVER_PASSWORD}" scp -o StrictHostKeyChecking=no -P ${SSH_PORT} "${TEMP_ARCHIVE}" ${SSH_USER}@${SERVER_IP}:/tmp/
    execute_remote "tar -xzf /tmp/${PROJECT_NAME}.tar.gz -C ${REMOTE_DIR} && rm /tmp/${PROJECT_NAME}.tar.gz"
    rm -f "${TEMP_ARCHIVE}"
fi

# Python venv and dependencies on server
print_info "Setting up Python virtual environment and dependencies..."
execute_remote "cd ${REMOTE_DIR} && python3 -m venv .venv && .venv/bin/pip install --upgrade pip && .venv/bin/pip install -r requirements.txt"

# Ensure config exists on server
print_info "Checking config.yaml on server..."
if ! execute_remote "test -f ${REMOTE_DIR}/config.yaml"; then
    print_warning "config.yaml not found on server."
    print_warning "Copy your config.yaml to the server (with Telegram token, API keys, etc.):"
    print_warning "  scp -P ${SSH_PORT} config.yaml ${SSH_USER}@${SERVER_IP}:${REMOTE_DIR}/"
    read -p "Continue anyway? (y/n): " CONTINUE
    if [[ "$CONTINUE" != "y" && "$CONTINUE" != "Y" ]]; then
        exit 1
    fi
fi

# Stop existing PM2 process for this app
if [[ "$DEPLOY_ENV" == "stg" ]]; then
    print_info "Stopping inforoot-bots-stg..."
    execute_remote "pm2 stop inforoot-bots-stg 2>/dev/null || true"
    execute_remote "pm2 delete inforoot-bots-stg 2>/dev/null || true"
else
    print_info "Stopping inforoot-bots..."
    execute_remote "pm2 stop inforoot-bots 2>/dev/null || true"
    execute_remote "pm2 delete inforoot-bots 2>/dev/null || true"
fi

# Start with PM2 (pass DATABASE_URL from local env if set, for first run)
print_info "Starting application with PM2 (${PM2_CONFIG})..."
if [[ -n "${DATABASE_URL}" ]]; then
    print_info "Passing DATABASE_URL to PM2 (use on server for persistence)."
    execute_remote "cd ${REMOTE_DIR} && DATABASE_URL='${DATABASE_URL}' pm2 start ${PM2_CONFIG}"
else
    execute_remote "cd ${REMOTE_DIR} && pm2 start ${PM2_CONFIG}"
fi

execute_remote "pm2 save"
print_info "PM2 Status:"
execute_remote "pm2 status"

# Optional Nginx (set SKIP_NGINX=1 to skip prompt)
CONFIGURE_NGINX="${CONFIGURE_NGINX:-n}"
if [[ -z "${SKIP_NGINX}" ]]; then
    read -p "Configure Nginx reverse proxy? (y/n): " CONFIGURE_NGINX
fi
if [[ "$CONFIGURE_NGINX" == "y" || "$CONFIGURE_NGINX" == "Y" ]]; then
    read -p "Enter domain (e.g. bots.yourdomain.com): " APP_DOMAIN
    if [[ -n "$APP_DOMAIN" ]]; then
        print_info "Configuring Nginx for ${APP_DOMAIN} (port ${APP_PORT})..."
        NGINX_CONFIG="/etc/nginx/sites-available/${APP_DOMAIN}"
        execute_remote "apt-get update && apt-get install -y nginx 2>/dev/null || true"
        execute_remote "cat > ${NGINX_CONFIG} << 'NGINXEOF'
server {
    listen 80;
    listen [::]:80;
    server_name ${APP_DOMAIN};
    location / {
        proxy_pass http://127.0.0.1:${APP_PORT};
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection \"upgrade\";
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_cache_bypass \$http_upgrade;
    }
}
NGINXEOF"
        execute_remote "ln -sf ${NGINX_CONFIG} /etc/nginx/sites-enabled/${APP_DOMAIN}"
        execute_remote "rm -f /etc/nginx/sites-enabled/default"
        execute_remote "nginx -t && systemctl reload nginx"
        print_info "Nginx configured. Install SSL with: certbot --nginx -d ${APP_DOMAIN}"
    fi
fi

print_info "Deployment completed successfully!"
print_info "App URL: http://${SERVER_IP}:${APP_PORT}"
print_info ""
print_info "Useful commands:"
if [[ "$DEPLOY_ENV" == "stg" ]]; then
    print_info "  Logs:   ssh ${SSH_USER}@${SERVER_IP} 'pm2 logs inforoot-bots-stg'"
    print_info "  Restart: ssh ${SSH_USER}@${SERVER_IP} 'pm2 restart inforoot-bots-stg'"
else
    print_info "  Logs:   ssh ${SSH_USER}@${SERVER_IP} 'pm2 logs inforoot-bots'"
    print_info "  Restart: ssh ${SSH_USER}@${SERVER_IP} 'pm2 restart inforoot-bots'"
fi
print_info "  Status: ssh ${SSH_USER}@${SERVER_IP} 'pm2 status'"
