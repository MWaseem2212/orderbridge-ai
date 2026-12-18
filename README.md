# OrderBridge AI

AI-powered purchase order processing and ERPNext sales order automation.

## Overview

OrderBridge AI is an internal business application designed to automate the processing of customer Purchase Order (PO) PDFs and convert approved orders into draft Sales Orders in ERPNext.

The application extracts structured information from PDF documents, matches products with ERPNext items, validates business rules, and provides a human review workflow before creating an ERPNext Sales Order.

## Problem Statement

Manually processing customer purchase orders is time-consuming and can lead to data-entry errors, incorrect product matching, pricing mistakes, and duplicate orders.

OrderBridge AI aims to reduce manual work while keeping important business decisions under human control.

## Key Objectives

- Extract purchase order information from PDF documents.
- Convert extracted information into structured data.
- Retrieve customer and item information from ERPNext.
- Match customer product descriptions with ERPNext items.
- Validate product prices, stock availability, and duplicate orders.
- Provide a human-in-the-loop review and approval workflow.
- Create draft Sales Orders in ERPNext after approval.

## Technology Stack

| Area | Technology |
|---|---|
| Frontend | React, TypeScript |
| UI | Tailwind CSS, shadcn/ui |
| Data Fetching | TanStack Query |
| Backend | Python, FastAPI |
| Validation | Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| AI | Groq API, LangGraph |
| PDF Extraction | pdfplumber |
| Product Matching | RapidFuzz |
| ERP Integration | ERPNext REST API |
| Testing | pytest, DeepEval |
| Observability | Langfuse, Sentry |
| Deployment | Docker, GitHub Actions |
| Python Environment | uv |

## Project Scope — V1

### Included

- Text-based PDF purchase order extraction.
- Structured AI extraction with validation.
- ERPNext customer and item retrieval.
- Fuzzy product matching.
- AI-assisted resolution of ambiguous product matches.
- Business rule validation.
- Human review and approval.
- Draft Sales Order creation in ERPNext.
- Basic authentication and audit history.

### Excluded

- Scanned and handwritten document OCR.
- Multi-tenant SaaS architecture.
- Microservices.
- Multiple AI agents.
- Kubernetes and Kafka.
- Unnecessary distributed infrastructure.

## Project Structure

```text
orderbridge-ai/
├── backend/
├── frontend/
├── docs/
├── .github/
│   └── workflows/
├── .gitignore
├── .env.example
└── README.md
```

## Development Roadmap

The project is organized into 12 official modules:

1. Project Foundation
2. ERPNext Environment Setup
3. Backend Foundation
4. Authentication Module
5. Orders Module
6. PDF Extraction Module
7. ERP Data Retrieval & Product Matching
8. Validation Module
9. ERP Integration Module
10. Frontend Module
11. Evaluation & Observability Module
12. Deployment & Portfolio Module

## Development Workflow

- Each module is developed on its own feature branch.
- Changes are tested before being committed.
- Feature branches are pushed to GitHub.
- Pull Requests are used to merge completed modules into `main`.
- The `main` branch remains the stable project branch.

## Project Status

Currently in the Project Foundation phase.

## Disclaimer

This project is intended as an applied AI engineering and ERP integration portfolio project. Production readiness will depend on implementation, testing, security review, and deployment validation.