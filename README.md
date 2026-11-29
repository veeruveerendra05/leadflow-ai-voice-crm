# 🎙️ LeadFlow AI — Voice-First Real Estate CRM for Bharat

> **"Speak. Capture. Follow up. Close."**  
> *Voice-first Real Estate CRM engineered for independent real estate brokers and field sales agents across Bharat.*

---

## 🏆 Scaler × Wispr Flow Round 2 Submission

- **Hackathon:** Scaler × Wispr Flow — *India Runs on Voice: Build for Bharat (2026)*
- **Round:** Round 2 Final Technical Submission
- **Theme:** Livelihoods & Small Business (Real Estate & Field Sales Automation)
- **Target Audience:** Independent real estate consultants, land aggregators, and commercial brokers in emerging growth hubs (e.g., Guntur, Vijayawada, Visakhapatnam, Hyderabad, Pune, Indore).
- **Core Technology:** Wispr Flow Voice Dictation + Google Gemini 3.1 Flash-Lite + FastAPI + MongoDB 7.0 / Atlas + React 19 / Vite / Tailwind CSS v4.

---

## 💎 Luxury Royal Violet & Champagne Gold UI

LeadFlow AI features a bespoke **Royal Violet & Champagne Gold** aesthetic designed specifically for high-ticket real estate professionals:

- **Midnight Purple (`#17132E`)**: Deep luxury canvas for executive navigation and contrast.
- **Royal Violet (`#7C3AED`)**: Core brand accent and intelligence indicator.
- **Champagne & Luxury Gold (`#F2D78B`, `#D4AF37`)**: Metallic gold gradients (`#F8E6B6` → `#D4AF37` → `#91671A`) on primary actions and key performance metrics.
- **Warm Ivory (`#FAF9F6`)**: High-contrast, glare-free workspace canvas.
- **Interactive AI Voice Orb**: Centerpiece listening orb with dual rotating champagne gold rings, pulsating royal violet nucleus, and live reactive audio waveforms.
- **Plus Jakarta Sans**: Premium geometric sans-serif typography loaded for clarity and polish across all viewports (320px mobile to 4K ultra-wide).

---

## 📌 Problem Statement

In India's rapidly growing Tier-2 and Tier-3 cities, high-value real estate transactions are negotiated on the move: at active construction sites, roadside tea stalls, during car commutes, and throughout outdoor plot walkthroughs.

**Conventional CRMs fail field agents because:**
1. **Typing Burden:** Traditional software demands completing 10–15 distinct form inputs (client name, BHK configuration, carpet area, budget, amenities, follow-up calendar, notes) on small mobile screens.
2. **Linguistic Reality:** Indian brokers rarely speak in textbook English. They negotiate in **Tenglish** (*"Ramesh Garu ki Madhapur lo 3BHK flat kavali, budget around 1.35 Cr, repu morning follow up cheyyali"*) or **Hinglish** (*"Amit Sharma ji se baat hui, Benz Circle ground floor shop dekh rahe hain, budget 90 Lakhs"*).
3. **Lost Revenue & Deal Decay:** Because brokers cannot type while driving or walking site plots, leads are scribbled on paper napkins or delayed until evening, leading to missed callbacks and lost commissions.

---

## 💡 Solution: LeadFlow AI

**LeadFlow AI** converts spoken multilingual voice notes into verified CRM records, scheduled follow-ups, and executive activity logs in seconds:

1. **Natural Dictation via Wispr Flow:** The broker speaks naturally in Tenglish, Hinglish, or English.
2. **Intelligent Entity & Intent Extraction:** Gemini API parses unstructured audio notes into structured Indian real estate entities:
   - Client Name & Indian Honorifics (*Garu, Ji, Bhai, Saheb*)
   - Property Configuration (*2 BHK, 3 BHK, Villa Plot, Commercial Shop, Penthouse*)
   - Micro-Market Locality (*Madhapur, Tellapur, Benz Circle, Guntur Ring Road*)
   - Indian Currency Normalization (*Lakhs, Crores, INR*)
   - Follow-up Timing with IST Timezone (*"repu"*, *"kal"*, *"Sunday 10am"*)
3. **Human-in-the-Loop Clarification:** If critical deal parameters are missing or ambiguous, LeadFlow AI alerts the broker with actionable clarification tags before committing to the database.
4. **Automated Follow-ups & Audio TTS:** Saves to MongoDB, schedules the follow-up reminder, logs the audit activity, and provides natural spoken confirmation via Text-to-Speech (TTS).

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph ClientLayer ["Client Layer (Desktop & Mobile)"]
        Browser["Web Browser (Port 3000 via Docker / 5173 via Vite)"]
        WisprMic["Wispr Flow Dictation & Web Speech API"]
        TTS["Audio Speech Synthesis (TTS Confirmation)"]
    end

    subgraph ReverseProxy ["Reverse Proxy (Production Container)"]
        Nginx["Nginx Alpine (Port 3000)\n• Static SPA Hosting\n• API Reverse Proxy (/api, /health)"]
    end

    subgraph BackendLayer ["FastAPI Backend (Port 8000)"]
        API["FastAPI REST Application"]
        AuthMiddleware["JWT Bearer Authentication & Multi-Tenant Context"]
        DualAI["Dual-Engine NLP Extractor"]
        DualDB["Dual-Tier Database Manager"]
    end

    subgraph AIEngines ["AI Extraction Engines"]
        Gemini["Google Gemini 3.1 Flash-Lite\n(Live Multilingual Extraction)"]
        FallbackNLP["Deterministic Multilingual NLP\n(Tenglish, Hinglish & English Fallback)"]
    end

    subgraph StorageEngines ["Database Storage Options"]
        LocalMongo["Local MongoDB 7.0 Container\n(leadflow_mongo_data Volume)"]
        AtlasMongo["MongoDB Atlas Managed Cluster"]
        MemMirror["Resilient In-Memory Multi-Tenant Mirror"]
    end

    Browser -->|Spoken Voice Note| WisprMic
    Browser -->|HTTP Requests| Nginx
    Nginx -->|Reverse Proxy| API
    API --> AuthMiddleware
    AuthMiddleware --> DualAI
    AuthMiddleware --> DualDB

    DualAI -->|Primary (If Key Present)| Gemini
    DualAI -->|Zero-Cred Fallback| FallbackNLP

    DualDB -->|Docker Default / Local| LocalMongo
    DualDB -->|Cloud URI Configured| AtlasMongo
    DualDB -->|Offline Failover| MemMirror

    API -->|Audio Confirmation Response| TTS
```

---

## ⚡ Quick Start: One-Command Docker Setup

The application is fully containerized and configured to start on **port 3000** with **zero external credentials required**.

### Prerequisites
- Docker Engine & Docker Compose (`docker compose`)

### Start the Application
Clone the repository and run:

```bash
docker compose up --build
```

### Access Points
- **Web Application:** `http://localhost:3000`
- **FastAPI Backend Docs:** `http://localhost:8000/docs`
- **Backend Health Telemetry:** `http://localhost:8000/health`
- **MongoDB Container:** `localhost:27017`

### Zero-Credential Out-of-the-Box Guarantee
If you run `docker compose up` without any `.env` file or external credentials:
1. **Local MongoDB:** Spawns a genuine `mongo:7.0` container on port 27017 with a persistent Docker volume (`leadflow_mongo_data`). Reads and writes persist across restarts.
2. **Deterministic NLP Engine:** Automatically parses Tenglish, Hinglish, and English real estate voice notes without needing a Gemini API key.
3. **Honest Telemetry:** The application diagnostic pill and `/health` endpoint clearly disclose status:
   ```json
   {
     "status": "healthy",
     "database": {
       "connected": true,
       "storage_type": "mongodb",
       "is_persistent": true
     },
     "ai_engine": {
       "provider": "deterministic_multilingual_nlp",
       "status": "fallback_active"
     }
   }
   ```

---

## 💻 Local Development Setup (Without Docker)

If you prefer running services directly on your host machine:

### 1. Backend Setup (FastAPI)
```bash
cd backend

# Create and activate virtual environment
python -m venv .venv

# Windows:
.\.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run FastAPI backend server
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
Backend API will be running at `http://127.0.0.1:8000`.

### 2. Frontend Setup (React 19 + Vite)
```bash
cd frontend

# Install Node dependencies
npm install

# Start Vite development server
npm run dev
```
Frontend development server will open at `http://localhost:5173`.

---

## 🔐 Environment Variables (`.env.example`)

Both Docker and local setups use the same environment variable schema. Copy `.env.example` to `.env` to connect live cloud services:

```ini
# =================================================================
# LEADFLOW AI CONFIGURATION
# =================================================================

# MongoDB Connection String (Atlas or Local Container)
# Leave empty or set to mongodb://mongodb:27017/leadflow_db in Docker
MONGODB_URI=mongodb://localhost:27017/leadflow_db

# Google Gemini API Key (Optional)
# If omitted, deterministic multilingual NLP fallback activates automatically
GEMINI_API_KEY=your_gemini_api_key_here

# JWT Secret Key for Session Encryption
JWT_SECRET=leadflow_luxury_production_jwt_secret_2026

# Backend Server Port
PORT=8000
```

---

## 🧪 Automated Testing & Verification

LeadFlow AI includes an end-to-end automated test suite covering multi-tenant auth isolation, CRUD persistence, and Indian real estate multilingual NLP extraction.

### Backend Pytest Suite (14 Tests)
```bash
cd backend
python -m pytest tests/ -v
```

**Results:**
```
tests/test_api.py::test_root PASSED
tests/test_api.py::test_health PASSED
tests/test_api.py::test_unauthenticated_endpoints_rejected PASSED
tests/test_api.py::test_auth_registration_and_login PASSED
tests/test_api.py::test_multi_tenant_isolation PASSED
tests/test_api.py::test_authenticated_lead_and_followup_crud PASSED
tests/test_nlp.py::test_budget_normalization PASSED
tests/test_nlp.py::test_date_parsing PASSED
tests/test_nlp.py::test_scenario_1_tenglish_3bhk PASSED
tests/test_nlp.py::test_scenario_2_hinglish_commercial PASSED
tests/test_nlp.py::test_scenario_3_english_villa PASSED
tests/test_nlp.py::test_scenario_4_ambiguous_clarification PASSED
tests/test_nlp.py::test_scenario_5_status_update PASSED
tests/test_nlp.py::test_scenario_6_voice_execute_lead_and_followup PASSED

============================= 14 passed in 32s =============================
```

### Frontend Code Quality & Build
```bash
cd frontend

# Lint verification (0 warnings, 0 errors)
npm run lint

# Production build verification (Vite + Tailwind v4)
npm run build
```

---

## 🎙️ Multilingual Demonstration Scenarios

Try these real-world broker voice notes in the Voice Assistant:

### Scenario 1: Tenglish 3BHK Gated Community Lead
> *"Ramesh Garu phone chesaaru, Madhapur lo 3BHK flat kavali, budget around 1.35 Cr, gated community preference, Sunday 10am ki site visit arrange cheyali."*
- **Extracted:** Customer: `Ramesh Garu`, Config: `3 BHK`, Locality: `Madhapur`, Budget: `₹1.35 Cr`, Follow-up: `Sunday 10:00 AM`.

### Scenario 2: Hinglish Commercial Shop Inquiry
> *"Amit Sharma ji se baat hui, Benz Circle main road par commercial shop dekh rahe hain, ground floor 1500 sqft, budget 90 Lakhs, loan already approved hai."*
- **Extracted:** Customer: `Amit Sharma`, Type: `Commercial Shop`, Locality: `Benz Circle`, Budget: `₹90 Lakhs`.

### Scenario 3: English Villa Plot Requirement
> *"Client Lakshmi Reddy called regarding 300 square yards villa plot in Tellapur, budget 2.2 Crores, clear title required, schedule call back tomorrow 4 PM."*
- **Extracted:** Customer: `Lakshmi Reddy`, Type: `Villa Plot`, Locality: `Tellapur`, Budget: `₹2.2 Cr`, Follow-up: `Tomorrow 4:00 PM`.

### Scenario 4: Ambiguous Dictation with Clarification Trigger
> *"Someone called wanting a flat in Guntur soon."*
- **Extracted:** Flags missing customer name, budget, and exact property type. Displays amber clarification alert with suggested follow-up tags before saving.

---

## 📂 Repository Layout

```
leadflow-ai-voice-crm/
│
├── frontend/                     # React 19 + Tailwind v4 + Vite Single Page Application
│   ├── public/                   # Static icons & brand assets
│   ├── src/
│   │   ├── components/           # Navbar, LeadFlowLogo, BackendStatus, etc.
│   │   ├── pages/                # VoiceAssistant, Dashboard, Leads, FollowUps, Activities, Auth
│   │   ├── services/             # Axios API client with dynamic base URL routing
│   │   ├── hooks/                # Web Speech Recognition hooks
│   │   ├── App.jsx               # Main layout and protected routing
│   │   ├── main.jsx              # React DOM bootstrap
│   │   └── index.css             # Luxury theme tokens, animations & Tailwind v4
│   ├── Dockerfile                # Multi-stage production build (Node 20 -> Nginx Alpine)
│   ├── nginx.conf                # Nginx port 3000 config with /api reverse proxy
│   ├── package.json              # Clean dependencies (React 19, Lucide, Axios)
│   └── vite.config.js            # Vite configuration & dev proxy
│
├── backend/                      # Python 3.13 + FastAPI + MongoDB REST Service
│   ├── routes/                   # API Routers (auth, leads, followups, voice, activities, analytics)
│   ├── services/                 # Gemini AI & Deterministic Multilingual NLP extractors
│   ├── schemas/                  # Pydantic v2 validation models
│   ├── tests/                    # Pytest test suite (14 end-to-end tests)
│   ├── database.py               # Dual-tier database driver with in-memory fallback mirror
│   ├── Dockerfile                # Python 3.11-slim container with healthchecks
│   ├── main.py                   # FastAPI initialization & CORS config
│   └── requirements.txt          # Python dependencies
│
├── docs/                         # Technical documentation
│   ├── ARCHITECTURE.md           # System architecture, schemas, and security boundaries
│   ├── DEMO_SCRIPT.md            # Hackathon pitch & voice demonstration scripts
│   └── SUBMISSION_CHECKLIST.md   # Final hackathon compliance checklist
│
├── docker-compose.yml            # One-command orchestration (Mongo 7.0 + Backend + Frontend 3000)
├── .env.example                  # Sanitized environment template
├── .dockerignore                 # Excludes cache and local secrets from container images
├── .gitignore                    # Excludes .env, .venv, node_modules, and cache
└── README.md                     # Comprehensive project documentation
```

---

## 🔒 Security & Privacy

- **Zero Credential Exposure:** `.env` files are strictly excluded via `.gitignore` and `.dockerignore`.
- **Sanitized Telemetry:** `/health` and `/health/db` endpoints return connectivity states without leaking credentials or database connection strings.
- **Multi-Tenant Data Silos:** Every database collection enforces compound indexes partitioned by `user_id`, guaranteeing brokers cannot access each other's client leads or activity feeds.

---

## ⚠️ Known Limitations & Third-Party Dependencies

1. **Browser Microphone Permissions:** Real-time microphone capture requires user browser permission on HTTPS or `localhost`.
2. **External Gemini API:** Requires active internet connectivity and a valid API key. When offline or unconfigured, the application gracefully activates the built-in deterministic multilingual NLP engine with full transparency.
3. **Session Expiry:** JWT tokens expire after 7 days by default, prompting re-authentication.
