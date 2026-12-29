# Flex Line | Sales-linked micro-credit prototype

Flex Line explores how small retail merchants could cover short working-capital gaps without a fixed daily repayment squeezing cash on slow sales days. The project is a **synthetic hackathon prototype**, not a lender, payment service, investment recommendation, or production-ready credit system. It has no affiliation with Paytm and makes no actual lending or UPI transactions.

## Try the interactive demo

The React interface is self-contained and uses fictional merchant, settlement and loan data. No account, external API or backend is needed to try it.

```sh
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Try the merchant gap alert and Key Fact Statement, the slow-week repayment comparison, the ops/risk kill switch and the privacy controls. Read the [five-minute walkthrough](docs/demo-script.md). State is held in the browser; refreshing resets the synthetic scenario. The UI is not currently connected to the separate API, so do not treat UI actions as persisted backend operations.

## Architecture

- **Frontend:** React, TypeScript, Vite, Tailwind, i18next; English, Hindi and Kannada examples.
- **Backend:** FastAPI, SQLAlchemy, Alembic; modular identity, consent, ingestion, ledger, forecasting, decisioning, loan, repayment, collections and ops services.
- **Infrastructure:** PostgreSQL, Redis and ARQ worker. Payment and lender adapters are mocks.
- **Risk controls:** [threat model](docs/threat-model.md), [compliance matrix](docs/compliance-matrix.md), [ledger ADR](docs/adr/002-own-ledger.md), [explanation boundary](docs/adr/005-llm-explainer-boundary.md). The latter describes keeping the explanation layer separate from the decision engine.
- **Model evaluation:** [backtest report](backend/ml/evaluate/backtest_report.md) and [model cards](backend/ml/models/model_cards.md). Results use synthetic data, not real merchant performance.

## Backend: install and run checks

Use Python 3.12 and a clean virtual environment (the test suite uses local synthetic fixtures).

```sh
cd backend
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
ruff check .
ruff format --check .
mypy --strict app
bandit -r app -ll
pip-audit
pytest
```

For frontend verification, run `npm ci`, `npm audit --audit-level=moderate`, `npm run typecheck` and `npm run build` from `frontend/`.

## Local services with Docker Compose

From the repository root, copy `.env.example` to `.env` (never commit `.env`). Generate a new random hex value for **each** of `POSTGRES_PASSWORD`, `JWT_SECRET_KEY`, `PII_ENCRYPTION_KEY` and `INTERNAL_ADAPTER_HMAC_SECRET`; use the following command independently for each key:

```sh
python -c "import secrets; print(secrets.token_hex(32))"
```

Set `LLM_PROVIDER=template` for the local mock; leave external provider credentials blank. Compose sets the database and Redis URLs for its internal network. Then start the dependencies, run migrations, and start the demo services:

```sh
docker compose up -d postgres redis
docker compose run --rm api alembic upgrade head
docker compose up --build -d
docker compose ps
```

- API health: `http://localhost:8000/health`
- API documentation: `http://localhost:8000/api/docs`
- Web demo: `http://localhost:5173`

Only seed fictional data, never real customer records. Stop local services with `docker compose down` (the database volume persists). The software is not intended for deployment to the public internet without further integration, security and compliance validation.

See [PRD](prd.md), [implementation phases](phases.md) and [architecture decisions](docs/adr/) for design context.
