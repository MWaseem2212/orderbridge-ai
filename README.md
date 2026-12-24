# OrderBridge AI

AI-powered purchase order processing and ERPNext sales order automation.

## Overview

OrderBridge AI is an AI-powered business application designed to automate the processing of customer Purchase Order (PO) PDFs and convert approved orders into draft Sales Orders in ERPNext.

The application extracts structured information from PDF documents, identifies customers, matches products with ERPNext items, validates business rules, and provides a human-in-the-loop review workflow before creating an ERPNext Sales Order.

It combines document intelligence, LLM-powered agent workflows, business validation, and ERP integration to reduce manual order-processing effort while keeping important business decisions under human control.

## Problem Statement

Manually processing customer purchase orders is time-consuming and can lead to data-entry errors, incorrect product matching, pricing mistakes, and duplicate orders.

OrderBridge AI aims to reduce manual work while keeping important business decisions under human control.

## Key Objectives

- Extract purchase order information from PDF documents.
- Convert extracted information into structured data.
- Retrieve customer and item information from ERPNext.
- Identify customers against ERPNext records.
- Match customer product descriptions with ERPNext items using an AI-powered agent.
- Validate product prices, stock availability, quantities, totals, and duplicate orders.
- Provide a human-in-the-loop review and approval workflow.
- Create draft Sales Orders in ERPNext after approval.
- Evaluate AI agent performance using structured evaluation datasets.
- Trace and inspect AI workflow execution using LangSmith.
- Automate backend verification and Docker image publishing through GitHub Actions.

## Key Features

### PDF Purchase Order Processing

- Upload customer purchase order PDFs.
- Extract customer details, PO numbers, dates, currency, totals, and line items.
- Convert extracted document information into structured data.
- Support digital and scanned document processing through the extraction pipeline.
- Track document extraction status, confidence, and warnings.

### AI-Powered Product Matching Agent

OrderBridge AI uses a dedicated product-matching agent implemented with **LangGraph and LangChain**.

The agent uses an LLM to understand customer product descriptions and identify corresponding products from ERPNext records.

Its workflow includes:

- Retrieving active ERPNext customers and sales items through application tools.
- Analyzing customer product descriptions and available ERPNext product information.
- Comparing product names, identifiers, item codes, descriptions, item groups, and units of measurement.
- Selecting suitable ERPNext product candidates.
- Verifying selected candidates against the records retrieved from ERPNext.
- Producing structured matching decisions.

The agent supports the following matching outcomes:

- `matched`
- `review_required`
- `unmatched`
- `not_provided`

The agent does not independently create or modify ERPNext products. Its responsibility is to identify and verify matching candidates for the purchase order workflow.

### Business Rule Validation

- Required-field validation.
- Customer matching verification.
- Duplicate purchase order detection.
- Quantity and unit-price verification.
- Line-total verification.
- ERPNext product matching verification.
- ERPNext selling-price checks.
- Stock availability checks.
- Grand-total verification.
- Extraction warning review.

### Human-in-the-Loop Workflow

- Review extracted purchase order information.
- Review AI-generated product matches.
- Resolve unmatched or ambiguous products.
- Inspect validation results.
- Approve or reject purchase orders.
- Create ERPNext Sales Orders after the required validation and approval conditions are satisfied.

### ERPNext Integration

- Retrieve ERPNext customer records.
- Retrieve ERPNext sales items.
- Identify and link customers.
- Match purchase order products against ERPNext items.
- Retrieve relevant product pricing and stock information.
- Create and track ERPNext Sales Orders.

### Authentication and Security

- JWT-based authentication.
- Protected API endpoints.
- Environment-based application configuration.
- Production configuration validation.
- Configurable CORS allowed origins.

## AI Agent Architecture

The product-matching agent is built with **LangGraph and LangChain**, using Groq's `openai/gpt-oss-20b` model through `ChatGroq`.

It retrieves ERPNext records, reasons over customer product descriptions, and returns structured, catalog-verified matching results for downstream validation and human review.

## Evaluation & Observability

**LangSmith** provides tracing and evaluation for the product-matching agent.

A dedicated golden dataset, `OrderBridge-Product-Matching-Golden-v1`, contains 20 test cases evaluated across five dimensions: customer matching, product matching, line-item consistency, tool usage, and ERPNext catalog integrity.

This provides measurable insight into agent behavior and helps identify opportunities for improvement.

## Technology Stack

| Area                       | Technology                 |
| -------------------------- | -------------------------- |
| Frontend                   | Next.js, React, TypeScript |
|                            |                            |
| Data Fetching              | TanStack Query             |
| Backend                    | Python, FastAPI            |
| Data Validation            | Pydantic                   |
| Database                   | PostgreSQL                 |
| ORM                        | SQLAlchemy                 |
| Migrations                 | Alembic                    |
| LLM Provider               | Groq API                   |
| LLM Integration            | LangChain                  |
| Agent Framework            | LangGraph                  |
| Model Integration          | ChatGroq                   |
| PDF Extraction             | pdfplumber, Docling        |
| OCR                        | RapidOCR, ONNX Runtime     |
| ERP Integration            | ERPNext REST API           |
| Evaluation & Observability | LangSmith                  |
| Testing                    | pytest                     |
| Containerization           | Docker                     |
| CI/CD                      | GitHub Actions             |
| Container Registry         | GitHub Container Registry  |
| Frontend Deployment        | Vercel                     |
| Backend Deployment         | Render                     |
| Python Environment         | uv                         |

## Project Structure

```text
orderbridge-ai/
│
├── backend/
│   ├── api/
│   │   └── v1/
│   │       └── endpoints/
│   ├── core/
│   ├── models/
│   ├── schemas/
│   ├── scripts/
│   └── services/
│
├── frontend/
│
├── alembic/
│   └── versions/
│
├── tests/
│
├── docs/
│
├── .github/
│   └── workflows/
│
└── reports/
```

## Development Setup

### Prerequisites

- Python 3.12
- uv
- Node.js
- npm
- PostgreSQL
- ERPNext instance with API access
- Groq API credentials
- LangSmith credentials for tracing and evaluation

### Clone the Repository

```bash
git clone https://github.com/MWaseem2212/orderbridge-ai.git
cd orderbridge-ai
```

### Backend Setup

Install Python dependencies:

```bash
uv sync
```

Configure the backend environment variables using `.env.example`.

Apply database migrations:

```bash
uv run alembic upgrade head
```

Start the backend development server:

```bash
uv run uvicorn backend.main:app --reload
```

Backend API:

`http://127.0.0.1:8000`

API documentation:

`http://127.0.0.1:8000/docs`

### Frontend Setup

```bash
cd frontend
npm install
```

Configure the frontend API URL:

```env
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1
```

Start the frontend:

```bash
npm run dev
```

Frontend:

`http://localhost:3000`

## Environment Configuration

Backend configuration is managed through environment variables.

Refer to `.env.example` for the configuration reference.

Configuration includes:

- Application environment and debug settings.
- PostgreSQL connection settings.
- JWT authentication settings.
- CORS allowed origins.
- Groq API configuration.
- ERPNext API configuration.
- PDF storage configuration.
- LangSmith tracing and evaluation configuration.

Never commit `.env` files, passwords, API keys, database credentials, or JWT secrets to GitHub.

## Database Migrations

OrderBridge AI uses Alembic for database schema management.

Apply migrations:

```bash
uv run alembic upgrade head
```

Check the current migration:

```bash
uv run alembic current
```

Check migration heads:

```bash
uv run alembic heads
```

## Testing

The backend test suite uses pytest.

Run the active project test suite:

```bash
uv run pytest tests -q
```

Run Python compilation checks:

```bash
uv run python -m compileall -q backend tests
```

## CI/CD and Containerization

GitHub Actions automates backend verification and Docker image publishing.

### Continuous Integration

The CI workflow runs automated project verification to help maintain code quality and detect regressions.

### Backend Container Workflow

The Docker build workflow:

1. Builds the backend Docker image on a GitHub-hosted runner.
2. Runs container smoke tests.
3. Publishes the verified image to GitHub Container Registry.
4. Generates image metadata, SBOM, and provenance.

Docker images are built on GitHub-hosted runners rather than on the local development machine.

## Deployment

OrderBridge AI is deployed using cloud-based services.

| Component                     | Platform                  |
| ----------------------------- | ------------------------- |
| Frontend                      | Vercel                    |
| Backend API                   | Render                    |
| Database                      | Render PostgreSQL         |
| Container Build               | GitHub Actions            |
| Container Registry            | GitHub Container Registry |
| ERP Integration               | ERPNext Cloud             |
| AI Services                   | Groq API                  |
| AI Evaluation & Observability | LangSmith                 |

### Live Application

- **Frontend:** [https://orderbridge-ai.vercel.app/](https://orderbridge-ai.vercel.app/)
- **Backend API:** [https://orderbridge-ai-backend.onrender.com](https://orderbridge-ai-backend.onrender.com)
- **Health Check:** [https://orderbridge-ai-backend.onrender.com/health](https://orderbridge-ai-backend.onrender.com/health)
- **API Documentation:** [https://orderbridge-ai-backend.onrender.com/docs](https://orderbridge-ai-backend.onrender.com/docs)

## Disclaimer

OrderBridge AI is an applied AI engineering project focused on document intelligence, agent-based product matching, business workflow automation, and ERP integration.

The deployed environment is intended for demonstration and evaluation. Production use requires appropriate infrastructure sizing, persistent document storage, security review, monitoring, backup, and recovery arrangements.