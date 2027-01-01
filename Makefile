# Job Raider - Makefile
# Convenient commands for development

.PHONY: help dev dev-api dev-frontend dev-deps app install install-frontend test lint format clean \
        docker-build docker-up docker-down docker-logs docker-restart type-check \
        n8n-install n8n-up n8n-down digest-key wake-task device sources-check \
        taps-up taps-down taps-status taps-token

# Default target
help:
	@echo "Job Raider - Development Commands"
	@echo ""
	@echo "Local Development:"
	@echo "  make dev              - Start backend API + Next.js frontend in one split view (mprocs)"
	@echo "  make dev-api          - Start backend API only (port 8000, or the next free one)"
	@echo "  make dev-frontend     - Start Next.js dev server only (port 3000, or the next free one)"
	@echo "  make dev-deps         - Create, repair, or update .venv and node_modules only"
	@echo "  make app              - Lean everyday run: production frontend, backend without reload"
	@echo ""
	@echo "Frontend:"
	@echo "  make install-frontend - Install / update frontend Node dependencies"
	@echo "  make type-check       - Run TypeScript type check on frontend"
	@echo ""
	@echo "Docker:"
	@echo "  make docker-up        - Start all Docker containers"
	@echo "  make docker-build     - Build Docker images"
	@echo "  make docker-down      - Stop Docker containers"
	@echo "  make docker-logs      - View container logs"
	@echo "  make n8n-install      - Install the pinned n8n package for the morning digest"
	@echo "  make n8n-up           - Start the local n8n service on 127.0.0.1:5678"
	@echo "  make n8n-down         - Stop the local n8n service"
	@echo "  make digest-key       - Create the digest webhook key file when it is missing"
	@echo "  make taps-token       - Save the Telegram bot token for digest Applied buttons"
	@echo "  make taps-up          - Start the Telegram tap listener (laptop only)"
	@echo "  make taps-down        - Stop the Telegram tap listener"
	@echo "  make taps-status      - Show the tap listener service status"
	@echo "  make wake-task        - Write the Windows task files for the morning digest"
	@echo "  make device           - Show the computer type (DEVICE=laptop or desktop sets it)"
	@echo ""
	@echo "Backend:"
	@echo "  make install          - Install / update Python dependencies"
	@echo "  make sources-check    - One small search per job source (health check)"
	@echo "  make test             - Run backend test suite"
	@echo "  make lint             - Run ruff + the mypy baseline gate on backend"
	@echo "  make format           - Auto-format backend code"
	@echo "  make clean            - Remove build artefacts"
	@echo ""
	@echo "URLs (when running; the start output shows the ports when 3000 or 8000 is in use):"
	@echo "  Frontend:  http://localhost:3000"
	@echo "  API docs:  http://localhost:8000/docs"
	@echo "  Health:    http://localhost:8000/api/health"

# ── Local dev ──────────────────────────────────────────────────────────────────

dev:
	@./scripts/dev.sh both

dev-api:
	@./scripts/dev.sh api

dev-frontend:
	@./scripts/dev.sh frontend

dev-deps:
	@./scripts/dev.sh deps

# Lean everyday run: production frontend, backend without reload (less RAM).
app:
	@./scripts/dev.sh app

# ── Dependencies ───────────────────────────────────────────────────────────────

install:
	@echo "Installing Python dependencies..."
	@cd apps/backend-py && .venv/bin/pip install -r requirements.txt

install-frontend:
	@echo "Installing Node dependencies..."
	@cd apps/frontend-ts && npm ci

# ── Quality ────────────────────────────────────────────────────────────────────

test:
	@echo "Running backend tests..."
	@cd apps/backend-py && PYTHONPATH=. .venv/bin/python -m pytest tests/ -v

lint:
	@echo "Running Python linting..."
	@cd apps/backend-py && .venv/bin/python -m ruff check main.py scripts/ src/ tests/
	@cd apps/backend-py && .venv/bin/python scripts/mypy_gate.py

format:
	@echo "Formatting Python code..."
	@cd apps/backend-py && .venv/bin/python -m black main.py scripts/ src/ tests/
	@cd apps/backend-py && .venv/bin/python -m ruff check --fix main.py scripts/ src/ tests/

type-check:
	@echo "Running TypeScript type check..."
	@cd apps/frontend-ts && npm run type-check

clean:
	@echo "Cleaning build artefacts..."
	@find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@find . -type f -name "*.pyo" -delete 2>/dev/null || true
	@rm -rf .pytest_cache 2>/dev/null || true
	@rm -rf apps/frontend-ts/.next 2>/dev/null || true
	@rm -rf logs/*.log 2>/dev/null || true
	@echo "Clean complete"

# ── Docker ─────────────────────────────────────────────────────────────────────

docker-build:
	@echo "Building Docker images..."
	@docker compose build

docker-up:
	@echo "Starting Docker containers..."
	@./docker-run.sh

docker-down:
	@echo "Stopping Docker containers..."
	@docker compose down

docker-logs:
	@docker compose logs -f

n8n-install:
	bash automation/n8n/n8n.sh install

n8n-up:
	bash automation/n8n/n8n.sh up

n8n-down:
	bash automation/n8n/n8n.sh down

digest-key:
	bash automation/wake/digest-key.sh

wake-task:
	bash automation/wake/make_task.sh

device:
	@bash automation/wake/device.sh $(DEVICE)

taps-token:
	bash automation/wake/taps.sh token

taps-up:
	bash automation/wake/taps.sh up

taps-down:
	bash automation/wake/taps.sh down

taps-status:
	bash automation/wake/taps.sh status

sources-check:
	apps/backend-py/.venv/bin/python apps/backend-py/scripts/sources_check.py

docker-restart: docker-down docker-up
