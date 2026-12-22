# NEXORA AI – Unified Multi-Agent Incident Intelligence & Application Flaw Detection Platform

**NEXORA AI** is a strictly **read-only** multi-agent AI operations platform that connects to authorized applications, profiles verified technologies, detects anomalies and static flaws, orchestrates specialist AI agents, identifies root causes with interactive causal graphs, verifies evidence transparently, tracks recurring patterns, generates downloadable PDF reports, and answers questions grounded strictly in stored records.

> **Read-Only Safety Guarantee:** NEXORA AI never modifies target source code, alters configurations, restarts services, deploys code, deletes data, modifies databases, or executes remediation commands. Every recommendation is advisory and requires human review.

---

## Navigation & Core Modules

1. **Dashboard & Live Monitoring** — Overall health ring (green Healthy / red Attention & Degraded), live CPU/Memory/Disk/Network/Latency/Error charts, **Live Telemetry** sub-view, and **App Registry** (with inline **Verified Profile**, **Scan History**, and guided **7-step Connect Application Wizard** supporting GitHub repos, ZIP uploads, running URL probes, and monitoring APIs).
2. **Incident Detection** — Automatic anomaly & static-scan incident creation with deduplication, severity/category/status filters, search, unique `INC-XXX` IDs, and the unified **Incident Details Page**.
3. **Multi-Agent AI Center** — Color-coded 15-agent roster, interactive **React Flow** orchestration graph (Supervisor → relevant Specialists → Root Cause Identified), 4-tab **Agent Inspector** (`Details`, `Analysis`, `Evidence`, `Actions`), Key Insights, Investigation Progress, and Next Step CTA.
4. **Root Cause & Causal** — Ranked root-cause hypotheses with alternative explanations, embedded interactive **Causal Graph** (*Possible Cause*, *Contributing Factor*, *Confirmed Observation*, *Latency Symptom*, *Observed Symptom*), evidence snippet inspector, and the advisory **Solution Recommendation Engine**.
5. **Evidence & Verification** — Complete Evidence Ledger (with `file_path:line_number · scanner_name`), verification statuses, conflict & missing-evidence detection, transparent formula-based confidence breakdown, and recommendation verification checks.
6. **Predictive Intelligence** — Historical incident similarity search, recurring pattern warnings with explicit uncertainty notes, trend bar chart, and category distribution pie chart.
7. **History & Reports** — Investigation session history, step-by-step replay, and downloadable **PDF Report Generation** (pure-Python vector PDF generator).
8. **Security** — Read-only policy enforcement guard tester, blocked target actions list, honest **External Integration Health**, encrypted server-side **Secret Vault (masked only)**, and **Security Audit Trail**.
9. **Settings** — Separate top-level preferences module for profile, polling interval, and workspace settings.
10. **Ask NEXORA (Global Floating Chatbot)** — Available across every module with module-aware prompts, active app/incident context syncing, source citations, missing-evidence warnings, clear history, and expand-to-full-page view.

---

## Visual Theme

- **Sidebar (Modules):** Dedicated **Deep Forest Green** (`#173D2B` → `#0F2A1E`) with warm copper active accents (`#E5A36B` / `#C47A45`).
- **Workspace Canvas:** Contrasting **Deep Midnight Charcoal** (`#0A0F14`) with slate-charcoal glass panels.
- **Visuals & Charts:** Purpose-matched distinct colors across agent cards, causal graph nodes/edges, and Recharts series (CPU `#38bdf8`, Memory `#a78bfa`, Disk `#E5A36B`, Network `#2dd4bf`, Latency `#fbbf24`, Errors `#ef4444`).
- **Health Indicators:** Crisp **green** (`#22c55e`) for Healthy/Normal and **red** (`#ef4444`) for Attention/Degraded/Alert.

---

## Workspace Data & Real Integrations

- **Connected Workspace (`ENABLE_DEMO_DATA=true` in `backend/.env`):** Includes pre-loaded sample applications (`APP-001` ShopEase Commerce, `APP-002` Banking Portal, `APP-003` AI Energy Manager) with incidents `INC-001`–`INC-004` so every workflow can be demonstrated immediately.
- **Real Integration Mode (`ENABLE_DEMO_DATA=false`):** Starts clean with zero pre-loaded records. Connect an authorized GitHub repo, upload a project ZIP (real manifest profiling + static scanning), probe an authorized running URL via HTTP GET, or connect Prometheus/Elasticsearch. Unconfigured external tools honestly report `not_configured` / `unavailable`.

---

## Project Structure

```text
nexora final/
├── backend/
│   ├── main.py                  # FastAPI app, CORS, lifespan seeding, WebSocket /ws/live
│   ├── config.py                # Environment configuration
│   ├── requirements.txt
│   ├── .env.example
│   ├── api/                     # 11 REST routers (auth, dashboard, applications, incidents, agents, root_cause, evidence, predictions, reports, chat, security)
│   ├── agents/                  # Supervisor + 14 specialist agents + base contract
│   ├── services/                # Profiler, scanner_service (Semgrep/Trivy + built-in static), data collector, detector with dedup, grounded LLM engine, RCA, recommendations, verifier, predictor, PDF report generator, WebSocket manager
│   ├── integrations/            # Read-only adapters (GitHub, Prometheus, OpenTelemetry, Elasticsearch, SonarQube, Semgrep, Trivy, OWASP ZAP)
│   ├── database/                # Connection manager (SQLite default / PostgreSQL-ready), 16+ tables including scan_history, additive migrations, seeder
│   ├── schemas/                 # Pydantic v2 request/response schemas
│   ├── security/                # Read-only guard, validators (SSRF & Zip Slip protection), PBKDF2/HMAC auth, encrypted masked secret vault, audit logger
│   └── tests/                   # Pytest test suite (11 tests covering core E2E flows)
└── frontend/
    ├── package.json
    ├── vite.config.ts           # Proxies /api and /ws to backend :8000
    ├── tailwind.config.js
    └── src/
        ├── App.tsx              # Forest Green sidebar, charcoal workspace, top bar, WebSocket listener, toasts
        ├── index.css            # Design tokens, glass panels, causal grid & React Flow styling
        ├── types/index.ts
        ├── services/api.ts
        ├── components/          # ui.tsx (incl. self-scaling HealthRing), FloatingAskNexora.tsx, ConnectAppWizard.tsx, AgentFlowGraph.tsx, CausalFlowGraph.tsx
        └── pages/               # LoginPage, DashboardPage, MonitoringPage, ApplicationsPage, IncidentsPage, IncidentDetailsPage, AgentsPage, RootCausePage, EvidencePage, PredictionsPage, HistoryReportsPage, ChatPage, SecurityPage
```

---

## Quick Start (Windows PowerShell)

### 1. Backend Setup & Run
```powershell
cd backend
copy .env.example .env
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
Backend API docs: `http://127.0.0.1:8000/docs`

### 2. Frontend Setup & Run (second terminal)
```powershell
cd frontend
npm install
npm run dev
```
Open **`http://localhost:5173`** in your browser.

### Quick Access Sign-In
- Click **"Enter Workspace (Quick Access)"**, or sign in with:
  - Email: `demo@nexora.ai`
  - Password: `nexora-demo`

---

## Running Checks & Tests

```powershell
# Backend tests (11 tests)
python -m pytest backend/tests/test_nexora_backend.py -v

# Frontend TypeScript check + production build
npm --prefix frontend run build
```

---

## Optional External Credentials (`backend/.env`)

NEXORA AI runs out of the box with SQLite, its built-in static analyzer (`nexora_builtin_static`), and its **Evidence-Grounded Reasoning Engine**. Add optional read-only keys to enable live external integrations:

| Variable | Purpose |
| --- | --- |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | Enable OpenAI LLM reasoning in Ask NEXORA |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Enable Gemini LLM reasoning in Ask NEXORA |
| `GITHUB_TOKEN` | Read-only access to private GitHub repositories & higher rate limits |
| `PROMETHEUS_URL` | Live read-only Prometheus metrics querying |
| `OPENTELEMETRY_ENDPOINT` | Distributed trace endpoint configuration |
| `ELASTICSEARCH_URL` / `ELASTICSEARCH_API_KEY` | Read-only Elasticsearch log cluster |
| `SONARQUBE_URL` / `SONARQUBE_TOKEN` | SonarQube static analysis integration |
| `SEMGREP_APP_TOKEN` | Extended Semgrep security rules (install `semgrep` CLI for local scans) |
| `TRIVY_SERVER_URL` | Trivy CVE database server (install `trivy` CLI for local scans) |
| `OWASP_ZAP_URL` / `OWASP_ZAP_API_KEY` | Explicitly authorized passive OWASP ZAP scans |
| `DATABASE_URL` | Switch to PostgreSQL (`postgresql://...`) in production |

---

## Security & Read-Only Policy Enforcement

- Mutating target actions (`modify_source_code`, `change_configuration`, `restart_service`, `deploy_code`, `delete_data`, `modify_database`, `execute_remediation`, `run_shell_command`) are hard-blocked with HTTP `403` and logged to `security_audit_logs`.
- URL probes and ZIP uploads pass SSRF and Zip Slip / zip-bomb validation (`backend/security/validators.py`).
- Credentials submitted through the wizard or **Security** module are encrypted before database storage and **never** returned in plaintext to the browser.
