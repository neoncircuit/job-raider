#!/bin/bash
# Job Raider - Setup Script
# Auto-activates .venv and installs/updates dependencies

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Project root
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$PROJECT_ROOT/apps/backend-py"
VENV_DIR="$BACKEND_DIR/.venv"
REQUIREMENTS="$BACKEND_DIR/requirements.txt"
# Optional and recommended packages (llmfit); --no-llmfit skips them
OPTIONAL_REQUIREMENTS="$BACKEND_DIR/requirements-optional.txt"
INSTALL_LLMFIT=true
# "laptop" or "desktop" from --device; empty means ask one time
DEVICE=""
DEVICE_SCRIPT="$PROJECT_ROOT/automation/wake/device.sh"
# Node.js major version for the frontend; .nvmrc is the one source (CI reads it too)
REQUIRED_NODE_MAJOR="$(tr -dc '0-9' < "$PROJECT_ROOT/.nvmrc")"
# Python: the version in .python-version or newer (find_python, python_install_help)
# shellcheck source=scripts/find_python.sh
source "$PROJECT_ROOT/scripts/find_python.sh"

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}    Job Raider - Setup Script${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# Function to print status messages
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Track check results for summary
CHECK_RESULTS=()

# Record a check result for the summary
record_check() {
    local status="$1"
    local label="$2"
    CHECK_RESULTS+=("$status|$label")
}

# Check if git is installed
check_git() {
    print_status "Checking git..."
    if command -v git &> /dev/null; then
        GIT_VERSION=$(git --version | cut -d' ' -f3)
        print_status "git $GIT_VERSION found [OK]"
        record_check "PASS" "git"
    else
        print_warning "git not found. Install with: sudo apt-get install -y git"
        record_check "FAIL" "git"
    fi
}

# Check if make is installed
check_make() {
    print_status "Checking make..."
    if command -v make &> /dev/null; then
        print_status "make found [OK]"
        record_check "PASS" "make"
    else
        print_warning "make not found. Install with: sudo apt-get install -y build-essential"
        print_warning "Commands like 'make dev' will not work without make."
        record_check "FAIL" "make"
    fi
}

# Check if Docker is installed and running (hard requirement)
check_docker() {
    print_status "Checking Docker..."
    if ! command -v docker &> /dev/null; then
        print_error "Docker is not installed!"
        echo ""
        echo "Install Docker for your platform:"
        echo "  WSL2/Windows: https://docs.docker.com/desktop/setup/install/windows-install/"
        echo "  Linux:        curl -fsSL https://get.docker.com | sh"
        echo "  Then add your user: sudo usermod -aG docker \$USER"
        echo ""
        record_check "FAIL" "Docker"
        exit 1
    fi

    DOCKER_VERSION=$(docker --version 2>/dev/null | grep -oP '\d+\.\d+\.\d+' | head -1)
    print_status "Docker $DOCKER_VERSION found [OK]"

    # Check Docker daemon
    if ! docker info &> /dev/null; then
        print_error "Docker daemon is not running!"
        echo ""
        echo "  WSL2/Windows: Start Docker Desktop from the Start menu"
        echo "  Linux:        sudo systemctl start docker"
        echo ""
        record_check "FAIL" "Docker daemon"
        exit 1
    fi
    print_status "Docker daemon is running [OK]"

    # Check Docker Compose v2
    if ! docker compose version &> /dev/null; then
        print_warning "Docker Compose v2 not found. Install via Docker Desktop or:"
        print_warning "  sudo apt-get install -y docker-compose-plugin"
        record_check "FAIL" "Docker Compose"
    else
        COMPOSE_VERSION=$(docker compose version --short 2>/dev/null)
        print_status "Docker Compose $COMPOSE_VERSION found [OK]"
        record_check "PASS" "Docker Compose"
    fi

    record_check "PASS" "Docker"
}

# Check NVIDIA GPU and Container Toolkit
check_gpu() {
    print_status "Checking GPU support..."
    if ! command -v nvidia-smi &> /dev/null; then
        print_warning "nvidia-smi not found - no NVIDIA GPU drivers installed"
        print_warning "Ollama will fall back to CPU-only mode (slower inference)"
        record_check "WARN" "NVIDIA GPU (CPU fallback)"
        return
    fi

    # Check if nvidia-smi actually works (driver loaded)
    if ! nvidia-smi &> /dev/null; then
        print_warning "nvidia-smi found but failed to run - driver issue?"
        print_warning "Check with: nvidia-smi"
        record_check "WARN" "NVIDIA GPU (driver error)"
        return
    fi

    GPU_NAME=$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1)
    GPU_VRAM=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader 2>/dev/null | head -1 | tr -d ' ')
    print_status "NVIDIA GPU: $GPU_NAME ($GPU_VRAM) [OK]"

    # Check NVIDIA Container Toolkit
    if docker info 2>/dev/null | grep -q "nvidia"; then
        print_status "NVIDIA Container Toolkit configured [OK]"
        record_check "PASS" "NVIDIA GPU + Toolkit"
    else
        print_warning "NVIDIA Container Toolkit not configured"
        print_warning "GPU passthrough to Docker containers will not work."
        echo ""
        echo "  Install:  sudo apt-get install -y nvidia-container-toolkit"
        echo "  Configure: sudo nvidia-ctk runtime configure --runtime=docker"
        echo "  Restart:   Restart Docker Desktop (WSL2) or sudo systemctl restart docker (Linux)"
        echo "  Verify:    docker run --rm --gpus all nvidia/cuda:12.4.0-runtime-ubuntu22.04 nvidia-smi"
        echo ""
        record_check "WARN" "NVIDIA GPU (toolkit missing)"
    fi
}

# Check Node.js version (the major in .nvmrc or later, for the Next.js frontend)
check_node() {
    print_status "Checking Node.js..."
    if ! command -v node &> /dev/null; then
        print_warning "Node.js not found. The Next.js frontend requires Node.js ${REQUIRED_NODE_MAJOR}+."
        print_warning "Install via: https://nodejs.org/ or nvm (https://github.com/nvm-sh/nvm)"
        print_warning "Frontend setup will be skipped."
        record_check "FAIL" "Node.js"
        return
    fi

    NODE_VERSION=$(node --version | cut -c2- | cut -d'.' -f1)
    if [ "$NODE_VERSION" -lt "$REQUIRED_NODE_MAJOR" ] 2>/dev/null; then
        print_warning "Node.js $(node --version) found but v${REQUIRED_NODE_MAJOR}+ is required for Next.js."
        print_warning "Upgrade via: nvm install ${REQUIRED_NODE_MAJOR}"
        print_warning "Frontend setup will be skipped."
        record_check "FAIL" "Node.js (version too old)"
        return
    fi

    print_status "Node.js $(node --version) found [OK]"
    record_check "PASS" "Node.js"
}

# Check if shared-services Docker network exists
check_shared_network() {
    print_status "Checking shared Docker network..."
    if docker network inspect shared-services &> /dev/null; then
        print_status "shared-services network exists [OK]"
        record_check "PASS" "shared-services network"
    else
        print_warning "shared-services Docker network not found."
        print_status "Creating shared-services network..."
        if docker network create shared-services &> /dev/null; then
            print_status "shared-services network created [OK]"
            record_check "PASS" "shared-services network (created)"
        else
            print_warning "Failed to create network. Create manually: docker network create shared-services"
            record_check "FAIL" "shared-services network"
        fi
    fi
}

# Check if shared MLflow service is configured
check_shared_mlflow() {
    print_status "Checking shared MLflow service..."
    if [ -f "$HOME/docker-services/docker-compose.yml" ]; then
        print_status "Shared MLflow config found at ~/docker-services/ [OK]"
        record_check "PASS" "Shared MLflow"
    else
        print_warning "Shared MLflow service not configured."
        print_warning "See docs/mlflow-setup.md for one-time setup instructions."
        print_warning "MLflow experiment tracking will be unavailable until configured."
        record_check "WARN" "Shared MLflow (not configured)"
    fi
}

# Check if required ports are available
check_ports() {
    print_status "Checking port availability..."

    local PORTS=("8000:Backend API" "3000:Frontend (Next.js)" "11434:Ollama" "5000:MLflow")
    local ALL_FREE=true

    for ENTRY in "${PORTS[@]}"; do
        local PORT="${ENTRY%%:*}"
        local LABEL="${ENTRY#*:}"

        # Check if port is in use (Linux/WSL)
        if ss -tlnp 2>/dev/null | grep -q ":${PORT} "; then
            local PROCESS=$(ss -tlnp 2>/dev/null | grep ":${PORT} " | head -1 | grep -oP 'users:\("\K[^"]+' || echo "unknown")
            print_warning "Port $PORT ($LABEL) is in use by: $PROCESS"
            ALL_FREE=false
        elif lsof -i ":${PORT}" &> /dev/null 2>&1; then
            print_warning "Port $PORT ($LABEL) is already in use"
            ALL_FREE=false
        fi
    done

    if [ "$ALL_FREE" = true ]; then
        print_status "All required ports are available [OK]"
        record_check "PASS" "Ports"
    else
        print_warning "Some ports are occupied. Stop conflicting services or set custom ports via .env"
        record_check "WARN" "Ports (some occupied)"
    fi
}

# Check disk space for Docker and project requirements
check_disk_space() {
    print_status "Checking available disk space..."

    # Check C: drive (Windows + Docker location) - only if running in WSL
    if [ -d /mnt/c ]; then
        C_AVAILABLE=$(df /mnt/c 2>/dev/null | tail -1 | awk '{print $4}')
        if [ -n "$C_AVAILABLE" ]; then
            C_AVAILABLE_GB=$(echo "$C_AVAILABLE" | awk '{printf "%.0f", $1/1024/1024}')

            if [ "$C_AVAILABLE_GB" -lt 200 ]; then
                print_warning "Less than 200GB available on C: drive (currently ${C_AVAILABLE_GB}GB)"
                print_warning "Docker Desktop + WSL2 requires ~100GB+ for this project"
                print_warning "See docs/docker-storage.md for solutions"
            else
                print_status "C: drive has ${C_AVAILABLE_GB}GB available [OK]"
            fi
        fi
    else
        print_status "Not running in WSL - skipping C: drive check"
    fi

    # Check current drive (project location)
    CURRENT_AVAILABLE=$(df . | tail -1 | awk '{print $4}')
    CURRENT_AVAILABLE_GB=$(echo "$CURRENT_AVAILABLE" | awk '{printf "%.0f", $1/1024/1024}')

    if [ "$CURRENT_AVAILABLE_GB" -lt 50 ]; then
        print_warning "Less than 50GB available on current drive (currently ${CURRENT_AVAILABLE_GB}GB)"
        print_warning "Project data requires 20-50GB for development"
    else
        print_status "Current drive has ${CURRENT_AVAILABLE_GB}GB available [OK]"
    fi
}

# Find the newest Python that meets .python-version, or install one in .tools
# (scripts/find_python.sh: ensure_python).
# It sets PYTHON_BIN, which create_venv uses.
check_python() {
    print_status "Checking Python version..."

    if ! PYTHON_BIN="$(ensure_python "$PROJECT_ROOT")"; then
        print_error "No suitable Python found!"
        python_install_help "$PROJECT_ROOT"
        exit 1
    fi

    print_status "$("$PYTHON_BIN" --version) found at $PYTHON_BIN [OK]"
}

# Create virtual environment if it doesn't exist
create_venv() {
    if [ ! -d "$VENV_DIR" ]; then
        print_status "Creating virtual environment at $VENV_DIR..."
        "$PYTHON_BIN" -m venv "$VENV_DIR"
        print_status "Virtual environment created [OK]"
    else
        print_status "Virtual environment already exists [OK]"
    fi
}

# Activate virtual environment
activate_venv() {
    print_status "Activating virtual environment..."
    # Source the activate script
    source "$VENV_DIR/bin/activate"
    print_status "Virtual environment activated [OK]"
}

# Upgrade pip
upgrade_pip() {
    print_status "Upgrading pip..."
    pip install --upgrade pip setuptools wheel
    print_status "pip upgraded [OK]"
}

# Install dependencies
install_dependencies() {
    if [ -f "$REQUIREMENTS" ]; then
        print_status "Installing dependencies from requirements.txt..."
        pip install -r "$REQUIREMENTS"
        print_status "Dependencies installed [OK]"
    else
        print_warning "requirements.txt not found, skipping dependency installation."
    fi
}

# Print how to call this script
usage() {
    echo "Usage: ./setup.sh [--device=laptop|desktop] [--no-llmfit]"
    echo ""
    echo "  --device=...  Set the computer type without a question."
    echo "                Only the laptop sends the morning digest."
    echo "  --no-llmfit   Do not install llmfit (optional and recommended)."
    echo "                Without it, Settings shows no hardware fit."
    echo "  -h, --help    Show this help."
}

# Read the command-line options
parse_args() {
    for arg in "$@"; do
        case "$arg" in
            --no-llmfit) INSTALL_LLMFIT=false ;;
            --device=laptop|--device=desktop) DEVICE="${arg#--device=}" ;;
            -h|--help) usage; exit 0 ;;
            *)
                print_error "Unknown option: $arg"
                usage
                exit 2
                ;;
        esac
    done
}

# Return success when a person can answer a question
has_terminal() {
    [ -t 0 ]
}

# Ask which computer this is and save the answer. Only the laptop sends the
# morning digest, so two computers do not send two digests.
choose_device() {
    local saved answer
    saved="$(bash "$DEVICE_SCRIPT")"
    if [ -z "$DEVICE" ] && [ -n "$saved" ]; then
        print_status "This computer is set as the $saved. To change it: make device DEVICE=laptop (or desktop)"
        record_check "PASS" "This computer: $saved"
        return 0
    fi
    if [ -z "$DEVICE" ] && has_terminal; then
        echo "Which computer is this?"
        echo "  1) Laptop  - runs the app and can send the morning digest"
        echo "  2) Desktop - runs the app only, sends no digest"
        while [ -z "$DEVICE" ]; do
            read -r -p "Type 1 or 2: " answer || break
            case "$answer" in
                1) DEVICE="laptop" ;;
                2) DEVICE="desktop" ;;
                *) echo "Please type 1 or 2." ;;
            esac
        done
    fi
    if [ -z "$DEVICE" ]; then
        print_warning "Computer type not chosen. Run: make device DEVICE=laptop (or desktop)"
        record_check "WARN" "This computer: not chosen (make device DEVICE=laptop or desktop)"
        return 0
    fi
    print_status "$(bash "$DEVICE_SCRIPT" "$DEVICE")"
    record_check "PASS" "This computer: $DEVICE"
}

# Install llmfit (optional and recommended): it tells which local models fit
# the GPU (docs/hardware-fit.md). A failure does not stop setup.
install_llmfit() {
    if [ "$INSTALL_LLMFIT" != true ]; then
        print_status "Skipping llmfit (--no-llmfit). Settings shows no hardware fit."
        record_check "WARN" "llmfit (skipped; hardware fit is off)"
        return 0
    fi
    if [ ! -f "$OPTIONAL_REQUIREMENTS" ]; then
        print_warning "requirements-optional.txt not found, skipping llmfit."
        record_check "WARN" "llmfit (requirements-optional.txt missing)"
        return 0
    fi
    print_status "Installing llmfit (optional, recommended)..."
    if pip install -r "$OPTIONAL_REQUIREMENTS"; then
        print_status "llmfit $("$VENV_DIR/bin/llmfit" -V 2>/dev/null | awk '{print $2}') installed [OK]"
        record_check "PASS" "llmfit (hardware fit in Settings)"
    else
        print_warning "llmfit could not be installed. The app works without it;"
        print_warning "Settings shows how to install it (docs/hardware-fit.md)."
        record_check "WARN" "llmfit (install failed; hardware fit is off)"
    fi
    return 0
}

# Create necessary directories
create_directories() {
    print_status "Creating project directories..."

    # Backend data directory (self-contained under apps/backend-py/data, bind-mounted into Docker at /app/backend-py/data)
    mkdir -p "$BACKEND_DIR/data/listings"
    mkdir -p "$BACKEND_DIR/data/profiles"
    mkdir -p "$BACKEND_DIR/data/cache"
    mkdir -p "$BACKEND_DIR/data/results"
    mkdir -p "$BACKEND_DIR/data/results/resumes"
    mkdir -p "$BACKEND_DIR/data/results/applications"
    mkdir -p "$BACKEND_DIR/data/applications"
    mkdir -p "$BACKEND_DIR/data/applied_jobs"
    mkdir -p "$BACKEND_DIR/data/assessments"
    mkdir -p "$BACKEND_DIR/data/settings"
    mkdir -p "$BACKEND_DIR/data/metrics"
    mkdir -p "$BACKEND_DIR/data/experiments"
    mkdir -p "$BACKEND_DIR/data/logs"
    mkdir -p "$BACKEND_DIR/data/outputs"
    mkdir -p "$BACKEND_DIR/data/chroma"
    mkdir -p "$BACKEND_DIR/data/disc_results"
    mkdir -p "$BACKEND_DIR/data/screenshots"
    mkdir -p "$BACKEND_DIR/data/linkedin_session"
    mkdir -p "$BACKEND_DIR/data/alerts"
    mkdir -p "$BACKEND_DIR/data/reports"

    # Backend-specific directories (not Docker-mounted)
    mkdir -p "$BACKEND_DIR/notebooks"
    mkdir -p "$BACKEND_DIR/tests"

    print_status "Directories created [OK]"
}

# Set up pre-commit hook for auto-activation
setup_auto_activation() {
    print_status "Setting up auto-activation hook..."

    HOOK_FILE="$PROJECT_ROOT/.git/hooks/post-checkout"
    HOOK_SCRIPT="#!/bin/bash\n# Auto-activate venv when entering project\ncd \"$(pwd)\"\nif [ -f apps/backend-py/.venv/bin/activate ]; then\n    source apps/backend-py/.venv/bin/activate\nfi"

    # Only create hook if .git directory exists
    if [ -d "$PROJECT_ROOT/.git" ]; then
        echo -e "$HOOK_SCRIPT" > "$HOOK_FILE" 2>/dev/null || true
        chmod +x "$HOOK_FILE" 2>/dev/null || true
        print_status "Auto-activation hook set up [OK]"
    fi
}

# Write or replace API_KEY=... in an env file without printing the value.
_set_env_api_key() {
    local file="$1"
    local key="$2"
    if [ ! -f "$file" ]; then
        printf 'API_KEY=%s\n' "$key" > "$file"
        return
    fi
    if grep -q '^API_KEY=' "$file" 2>/dev/null; then
        # Portable in-place replace for GNU and BSD sed.
        if sed --version >/dev/null 2>&1; then
            sed -i "s|^API_KEY=.*|API_KEY=${key}|" "$file"
        else
            sed -i '' "s|^API_KEY=.*|API_KEY=${key}|" "$file"
        fi
    else
        printf '\nAPI_KEY=%s\n' "$key" >> "$file"
    fi
}

# Check for required environment variables
check_env() {
    print_status "Checking environment configuration..."

    ENV_FILE="$BACKEND_DIR/.env"
    ENV_EXAMPLE="$BACKEND_DIR/.env.example"
    FRONTEND_ENV_FILE="$PROJECT_ROOT/apps/frontend-ts/.env.local"
    FRONTEND_ENV_EXAMPLE="$PROJECT_ROOT/apps/frontend-ts/.env.example"

    if [ ! -f "$ENV_FILE" ]; then
        if [ -f "$ENV_EXAMPLE" ]; then
            print_warning "apps/backend-py/.env not found. Creating from .env.example..."
            cp "$ENV_EXAMPLE" "$ENV_FILE"
        else
            print_warning "apps/backend-py/.env.example not found. Creating empty .env..."
            touch "$ENV_FILE"
        fi
    else
        print_status ".env file exists [OK]"
    fi

    if [ ! -f "$FRONTEND_ENV_FILE" ]; then
        if [ -f "$FRONTEND_ENV_EXAMPLE" ]; then
            print_warning "apps/frontend-ts/.env.local not found. Creating from .env.example..."
            cp "$FRONTEND_ENV_EXAMPLE" "$FRONTEND_ENV_FILE"
        else
            print_warning "apps/frontend-ts/.env.example not found. Creating empty .env.local..."
            touch "$FRONTEND_ENV_FILE"
        fi
    else
        print_status "Frontend .env.local file exists [OK]"
    fi

    # Ensure both files share a real API_KEY (never the public placeholder).
    # Remove carriage returns: in a file with Windows line endings (CRLF), an
    # empty "API_KEY=" line holds "\r", which is not a key.
    CURRENT_KEY=""
    if [ -f "$ENV_FILE" ]; then
        CURRENT_KEY=$(grep -E '^API_KEY=' "$ENV_FILE" 2>/dev/null | head -n1 | cut -d= -f2- | tr -d '\r' || true)
    fi
    if [ -z "$CURRENT_KEY" ] || [ "$CURRENT_KEY" = "your_api_key_here" ]; then
        GENERATED_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))" 2>/dev/null \
            || openssl rand -hex 32 2>/dev/null \
            || head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')
        _set_env_api_key "$ENV_FILE" "$GENERATED_KEY"
        _set_env_api_key "$FRONTEND_ENV_FILE" "$GENERATED_KEY"
        print_status "Generated a shared API_KEY in backend .env and frontend .env.local [OK]"
        print_warning "Do not commit those files. Add ANTHROPIC_API_KEY / RAPIDAPI_KEY as needed."
    else
        # Keep frontend in sync when backend already has a real key.
        FE_KEY=""
        if [ -f "$FRONTEND_ENV_FILE" ]; then
            FE_KEY=$(grep -E '^API_KEY=' "$FRONTEND_ENV_FILE" 2>/dev/null | head -n1 | cut -d= -f2- | tr -d '\r' || true)
        fi
        if [ -z "$FE_KEY" ] || [ "$FE_KEY" = "your_api_key_here" ] || [ "$FE_KEY" != "$CURRENT_KEY" ]; then
            _set_env_api_key "$FRONTEND_ENV_FILE" "$CURRENT_KEY"
            print_status "Synced API_KEY into frontend .env.local [OK]"
        fi
    fi
}

# Set up Next.js frontend (called after check_node)
setup_frontend() {
    FRONTEND_DIR="$PROJECT_ROOT/apps/frontend-ts"

    # Skip if Node.js check failed
    if ! command -v node &> /dev/null; then
        return
    fi
    NODE_VERSION=$(node --version | cut -c2- | cut -d'.' -f1)
    if [ "$NODE_VERSION" -lt "$REQUIRED_NODE_MAJOR" ] 2>/dev/null; then
        return
    fi

    print_status "Setting up Next.js frontend..."

    if [ -d "$FRONTEND_DIR/node_modules" ]; then
        print_status "Frontend node_modules already exists [OK]"
    else
        print_status "Installing frontend Node dependencies (npm ci)..."
        cd "$FRONTEND_DIR" && npm ci --silent
        cd "$PROJECT_ROOT"
        print_status "Frontend dependencies installed [OK]"
    fi

    print_status "Frontend setup complete [OK]"
}

# Install Playwright browsers and Linux system packages for Chromium
install_playwright() {
    print_status "Checking Playwright for the backend..."

    local py="${BACKEND_DIR}/.venv/bin/python"
    if [ ! -x "$py" ]; then
        print_warning "Backend .venv not found; skip Playwright install."
        record_check "WARN" "Playwright (no backend .venv)"
        return
    fi

    if ! command -v sudo &> /dev/null; then
        print_warning "sudo is not available; skip Playwright system packages."
        print_warning "Run: cd apps/backend-py && sudo .venv/bin/python -m playwright install-deps chromium"
        record_check "WARN" "Playwright system packages (no sudo)"
        return
    fi

    if ! sudo -v 2>/dev/null; then
        print_warning "sudo was not granted; skip Playwright system packages."
        print_warning "Run: cd apps/backend-py && sudo .venv/bin/python -m playwright install-deps chromium"
        record_check "WARN" "Playwright system packages (sudo declined)"
        return
    fi

    print_status "Installing Playwright system packages for Chromium..."
    if sudo "$py" -m playwright install-deps chromium; then
        print_status "Playwright system packages installed [OK]"
    else
        print_warning "Playwright install-deps failed; LinkedIn may not start in WSL."
        record_check "WARN" "Playwright install-deps"
        return
    fi

    print_status "Installing Playwright Chromium browser..."
    if "$py" -m playwright install chromium; then
        print_status "Playwright Chromium installed [OK]"
        record_check "PASS" "Playwright Chromium"
    else
        print_warning "Playwright browser install failed."
        record_check "WARN" "Playwright Chromium"
    fi
}

# Ensure host Ollama has the default Job Raider models
ensure_ollama_models() {
    print_status "Checking host Ollama models..."

    if ! command -v ollama &> /dev/null; then
        print_warning "Ollama CLI not found on PATH."
        print_warning "Install from https://ollama.com then re-run setup, or pull manually:"
        print_warning "  ollama pull qwen2.5:3b && ollama pull qwen2.5:7b && ollama pull nomic-embed-text"
        record_check "WARN" "Ollama models (CLI missing)"
        return
    fi

    if ! ollama list &> /dev/null; then
        print_warning "Ollama CLI found but the server is not reachable."
        print_warning "Start Ollama on the host, then re-run setup or pull models manually."
        record_check "WARN" "Ollama models (server down)"
        return
    fi

    print_status "Ollama CLI and server available [OK]"

    local MODELS=("qwen2.5:3b" "qwen2.5:7b" "nomic-embed-text")
    local PULLED=0
    local SKIPPED=0

    for MODEL in "${MODELS[@]}"; do
        # Match tag with or without a digest suffix in `ollama list` output.
        if ollama list 2>/dev/null | awk 'NR>1 {print $1}' | grep -qx "$MODEL"; then
            print_status "Model already installed: $MODEL [OK]"
            SKIPPED=$((SKIPPED + 1))
        else
            print_status "Pulling missing model: $MODEL (this may take a while)..."
            if ollama pull "$MODEL"; then
                print_status "Model installed: $MODEL [OK]"
                PULLED=$((PULLED + 1))
            else
                print_warning "Failed to pull $MODEL"
                record_check "WARN" "Ollama model $MODEL (pull failed)"
                return
            fi
        fi
    done

    print_status "Ollama models ready (pulled=$PULLED, already present=$SKIPPED) [OK]"
    record_check "PASS" "Ollama models (qwen2.5:3b, qwen2.5:7b, nomic-embed-text)"
}

# Pull embedding model for RAG (kept as a thin wrapper for callers / docs)
pull_embedding_model() {
    ensure_ollama_models
}

# Print summary
print_summary() {
    echo ""
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}    Setup Complete!${NC}"
    echo -e "${GREEN}========================================${NC}"
    echo ""

    # Show check results
    echo -e "${BLUE}System Check Results:${NC}"
    HAS_FAILURES=false
    for ENTRY in "${CHECK_RESULTS[@]}"; do
        STATUS="${ENTRY%%|*}"
        LABEL="${ENTRY#*|}"
        if [ "$STATUS" = "PASS" ]; then
            echo -e "  ${GREEN}[PASS]${NC} $LABEL"
        elif [ "$STATUS" = "WARN" ]; then
            echo -e "  ${YELLOW}[WARN]${NC} $LABEL"
        else
            echo -e "  ${RED}[FAIL]${NC} $LABEL"
            HAS_FAILURES=true
        fi
    done
    echo ""

    if [ "$HAS_FAILURES" = true ]; then
        echo -e "${YELLOW}Some checks failed. See warnings above for fix instructions.${NC}"
        echo ""
    fi

    echo -e "To activate the virtual environment, run:"
    echo -e "${BLUE}source apps/backend-py/.venv/bin/activate${NC}"
    echo ""
    echo -e "Next steps:"
    echo "  1. Edit apps/backend-py/.env with your API keys (ANTHROPIC_API_KEY, RAPIDAPI_KEY)"
    echo "     Optional: TAVILY_API_KEY for web search (empty uses DuckDuckGo)"
    echo "  2. Configure settings via web UI (Settings page) or apps/backend-py/config/*.yaml"
    echo "  3. Run: make dev-api          (backend on :8000)"
    echo "  4. Run: make dev-frontend     (Next.js on :3000)"
    echo "  5. Or:  make dev              (both together)"
    echo "  6. Docker: docker compose up -d"
    echo "  7. Hardware fit: Settings > Local models (llmfit; docs/hardware-fit.md)"
    if [ "$(bash "$DEVICE_SCRIPT")" = "laptop" ]; then
        echo "  8. Morning digest: see \"Morning digest with n8n\" in docs/usage.md"
    fi
    echo ""
    echo -e "Disk space warning:"
    echo "  - Docker Desktop stores ALL data on C: drive (see docs/docker-storage.md)"
    echo "  - Requirements: 200GB+ on C:, 100GB+ on project drive"
    echo ""
    echo -e "Docker development tips:"
    echo "  - Use './docker-rebuild.sh' after code changes (NOT 'docker compose restart')"
    echo "  - This prevents WSL2 DrvFs caching issues that cause stale code in containers"
    echo ""
}

# Main execution
main() {
    parse_args "$@"
    choose_device

    # System prerequisites
    check_disk_space
    check_git
    check_python
    check_node
    check_make
    check_docker
    check_gpu
    check_shared_network
    check_shared_mlflow
    check_ports

    # Python environment
    create_venv
    activate_venv
    upgrade_pip
    install_dependencies
    install_llmfit

    # Project structure
    create_directories
    setup_auto_activation
    check_env

    # Tools and frontend
    install_playwright
    ensure_ollama_models
    setup_frontend

    # Results
    print_summary
}

# Run main function when the file is executed (tests source it)
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
