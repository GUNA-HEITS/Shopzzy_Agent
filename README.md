# MyShopzzy Seller Onboarding Agent (`temp-chatbot`)

A conversational seller onboarding assistant (**Zee**) that guides new merchants through setting up their MyShopzzy store one step at a time—replacing multi-screen form wizards with an interactive chat, live right-hand store preview, Terms & Conditions gate, and clean phone-keyed persistence.

> **Status:** Rule-based v1 prototype (no external AI/LLM dependency). Built with FastAPI, SQLite, atomic JSON persistence, and a zero-build single-file frontend (`backend/ui/index.html`).

---

## Table of Contents

1. [What Is Built](#what-is-built)
2. [Project Structure](#project-structure)
3. [Quick Start (Local Setup)](#quick-start-local-setup)
4. [Environment Variables](#environment-variables)
5. [Data Persistence & API Overview](#data-persistence--api-overview)
6. [Running Tests](#running-tests)
7. [Post-Install Improvements & Production Checklist](#post-install-improvements--production-checklist)

---

## What Is Built

| Area | Details |
|---|---|
| **Entry & Auth Flow** | Minimal start screen → 3D flip login card (**I'm a Seller** ↔ **I'm an Employee**) with `+91` mobile input, 6-digit OTP verification, 30s resend cooldown, max 5 wrong attempts, and `SHOPZZY_DEV=1` dev OTP pill. |
| **Interactive Mascot (Zee)** | Reusable mascot mounted on the Login Card, `"Hey, I'm Zee"` Welcome Intro stage, and Onboarding Chat Widget with cursor-following eyes, typing/caret attention, and state reactions (`idle`, `watching`, `otp_sent`, `waiting`, `locked`, `verified`, `celebration`, `error`). |
| **Conversational Onboarding** | Step-by-step flow: Full Name → What You Sell → Categories (1–4 multi-select + search across 37 bundled categories) → Store Name (suggestions + weak-name nudge + duplicate check) → Logo (auto monogram or JPG/PNG/WebP upload ≤ 5 MB) → Pincode Lookup → City/State fallback → Area chips → Door/Shop No. → Street/Landmark → Delivery Mode & Radius → Email (with typo fix like `gmal.com` → `gmail.com` or skip) → Referral Code. |
| **Pincode Lookup** | Checks bundled GeoNames India CSV (`19,238` pincodes offline), then SQLite cache, then `zippopotam.us` online fallback, with manual City/State fallback if offline/unknown. Corrects Telangana and Ladakh state mappings. |
| **Right-Hand Preview, Terms & Dashboard** | Live Store Preview updates every turn. Reaching `review` renders the full summary with per-row **Edit** buttons in the right-hand Preview Pane, followed by a dedicated **Terms & Conditions** acceptance gate (`accept_terms: true`) before creating the store and showing the Live Store Dashboard. |
| **Instant Reset ("Start Over")** | `POST /onboarding/reset` wipes that phone's saved fields and uploaded images (`backend/seller_data/images/<phone>/`) atomically while keeping the user logged in at step 1 (`full_name`), protected against stale in-flight requests via `reset_epoch`. |

---

## Project Structure

```text
Shopzzy_Agent/
├── README.md                         # You are here
├── Assests/                          # Raw mascot sheet & reference animations
├── storyboard/                       # 11-frame reference design storyboard
└── backend/
    ├── README.md                     # Detailed HTTP API & Turn contract reference
    ├── requirements.txt              # FastAPI, Uvicorn, RapidFuzz, httpx, pytest
    ├── scripts/
    │   └── import_geonames.py        # Script to refresh app/data/pincodes.csv from GeoNames IN.txt
    ├── app/
    │   ├── main.py                   # FastAPI endpoints, upload validation, static UI mount
    │   ├── flow.py                   # Conversation state machine & step definitions
    │   ├── rules.py                  # Phone, name, category fuzzy match, store name, email & price rules
    │   ├── pincode.py                # Local CSV + SQLite cache + online pincode lookup
    │   ├── db.py                     # Atomic sellers.json CRUD + SQLite runtime/OTP/token store
    │   ├── shopzzy.py                # Integration stub (replace with real Shopzzy SMS & Store APIs)
    │   ├── data/
    │   │   ├── categories.json       # 37 category definitions + keywords
    │   │   └── pincodes.csv          # Offline India pincode dataset (GeoNames CC BY 4.0)
    │   └── text/
    │       └── en.json               # All assistant prompts, chips, and error messages
    ├── tests/                        # Pytest suite (API walkthrough, CRUD/reset, pincode, rules)
    └── ui/
        ├── index.html                # Complete single-file frontend UI
        ├── favicon.ico               # Browser tab icon
        ├── myshopzzy-logo.png        # Brand logo
        └── zzy-bot.png               # Extracted mascot asset
```

---

## Quick Start (Local Setup)

### Prerequisites
- Python **3.11+** (tested on Python 3.12)
- Node.js (optional, only if you want to syntax-check inline `<script>` blocks in `backend/ui/index.html`)

### 1. Create virtual environment & install dependencies

**Windows (PowerShell):**
```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**macOS / Linux:**
```bash
cd backend
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
```

### 2. Run the server (Dev Mode)

> **Important:** You **must** set `SHOPZZY_DEV=1` in the same terminal session before starting `uvicorn`. Without it, `POST /auth/otp/send` intentionally returns `503 Service Unavailable` because no real SMS provider is connected yet (and retrying within 30s triggers `429 Too Many Requests`).

**Windows (PowerShell):**
```powershell
cd backend
$env:SHOPZZY_DEV = "1"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

**macOS / Linux:**
```bash
cd backend
SHOPZZY_DEV=1 ./.venv/bin/uvicorn app.main:app --reload
```

### 3. Open the App
- **Onboarding UI:** http://127.0.0.1:8000/ (in dev mode, the OTP code is shown directly inside the login card)
- **Interactive API Docs (Swagger):** http://127.0.0.1:8000/docs

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SHOPZZY_DEV` | unset | Set to `1` locally to return `dev_otp` in `/auth/otp/send` and log OTPs instead of sending SMS. **Never set in production.** |
| `SHOPZZY_DB` | `shopzzy.db` | SQLite file storing OTP hashes, bearer token hashes, runtime session state, and pincode cache. |
| `SHOPZZY_DATA` | `seller_data` | Base directory for `sellers.json` and `images/`. |
| `SHOPZZY_ONBOARDING_STORE` | `seller_data/sellers.json` | Atomic JSON file keyed by normalized 10-digit phone number. |
| `SHOPZZY_UPLOADS` | `seller_data/images` | Directory for uploaded logo images (`<phone>/logo_*.{jpg,png,webp}`). |
| `SHOPZZY_SECRET` | `dev` | Salt used to hash OTP codes. **Must be replaced with a strong random secret in production.** |
| `SHOPZZY_CORS` | `*` | Comma-separated allowed CORS origins. Restrict to your production domain(s). |
| `SHOPZZY_STORE_BASE_URL` | `https://shopzzy-placeholder.invalid/` | Placeholder base URL for generated store links until connected to Shopzzy's real store API. |
| `SHOPZZY_PINCODES` | `app/data/pincodes.csv` | Local offline pincode CSV (`pincode,city,state,area`). |
| `SHOPZZY_PINCODE_API` | `https://api.zippopotam.us/in/{pin}` | Online pincode fallback URL; set to empty string `""` for offline-only mode. |

---

## Data Persistence & API Overview

- **Clean Seller Store (`backend/seller_data/sellers.json`):** Keyed by normalized 10-digit `phone`, storing only clean seller fields (`full_name`, `store_name`, `store_slug`, `store_link`, `sells`, `categories`, `logo_url`, `address`, `delivery`, `email`, `referral_code`, `terms_accepted`, `status`, `updated_at`). Skipped/null fields and internal state-machine keys are omitted.
- **Runtime State (`backend/shopzzy.db`):** Stores OTP hashes, active bearer token hashes, `answered`/`pending`/`areas`/`lang`/`reset_epoch`, and cached online pincode lookups.
- **Full API Contract:** See [backend/README.md](backend/README.md) for exact request/response payloads for:
  - `POST /auth/otp/send` & `POST /auth/otp/verify`
  - `GET /onboarding`, `POST /onboarding/reply`, `POST /onboarding/edit/{step}`
  - `POST /onboarding/uploads/logo`, `POST /onboarding/create-store`, `POST /onboarding/reset`

---

## Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

To verify there are no syntax errors in the frontend inline scripts:
```powershell
cd backend
.\.venv\Scripts\python.exe -c "import re, subprocess, os; html = open('ui/index.html', encoding='utf-8').read(); scripts = re.findall(r'<script>(.*?)</script>', html, re.S); open('_check.js','w',encoding='utf-8').write('\n;\n'.join(scripts)); r = subprocess.run(['node','--check','_check.js']); os.remove('_check.js'); raise SystemExit(r.returncode)"
```

---

## Post-Install Improvements & Production Checklist

If you are the next developer picking up this codebase, complete the following items before deploying to production:

### Must-Do Before Production Launch
1. **Connect Real Shopzzy Backend Services (`backend/app/shopzzy.py`):**
   - `send_otp` / `verify_otp`: Replace the local `otps` table + dev logger with Shopzzy's real SMS / Firebase Auth OTP service.
   - `create_store`: Call Shopzzy's real store-creation API and return the actual live storefront URL instead of `https://shopzzy-placeholder.invalid/<slug>`.
   - `store_name_taken`: Query Shopzzy's production store directory instead of only checking local `sellers.json`.
2. **Replace Placeholder Storage with Production Databases & Object Storage:**
   - Migrate `backend/app/db.py` from `sellers.json` + SQLite (`shopzzy.db`) to **PostgreSQL** (or Firestore/MySQL) so multi-worker/multi-instance deployments share state safely.
   - Move local image uploads (`backend/seller_data/images/`) to **S3 / Cloud Storage / Firebase Storage** and serve via CDN.
3. **Update Categories & Keywords (`backend/app/data/categories.json`):**
   - Replace the 37 starter categories with Shopzzy's official catalog taxonomy and expand multilingual/Hinglish matching keywords.
4. **Wire Real Terms & Conditions + Legal Credit:**
   - Link the checkbox in `backend/ui/index.html` (`#preview-terms-section`) to Shopzzy's live Terms & Conditions URL and persist the accepted Terms version alongside `terms_accepted_at`.
   - Include `"Pincode data © GeoNames"` attribution on a public page (required by GeoNames CC BY 4.0).
5. **Security & Environment Hardening:**
   - Set a cryptographically random `SHOPZZY_SECRET`.
   - Narrow `SHOPZZY_CORS` to exact production frontend origins.
   - Ensure `SHOPZZY_DEV` is unset in production.
   - Add per-IP rate limiting on `/auth/otp/send` and `/auth/otp/verify` and add bearer token expiration (`TTL` / refresh flow) in `db.py`.

### Recommended Feature Improvements
- **Complete the "I'm an Employee" Auth Flow:** Currently, the Employee face on the 3D flip card in `backend/ui/index.html` displays a "coming soon" notice. Wire it to staff authentication endpoints when ready.
- **Implement Post-Creation "Coming Soon" Actions:** Wire `Choose a design`, `Pick a plan`, `Add products`, and `Update store logo` in the Live Store Dashboard to real dashboard routes/API endpoints.
- **Google Places Address Autocomplete:** Combine Google Places autocomplete with the existing offline GeoNames pincode lookup for faster street/landmark entry.
- **Multi-Language Support:** Duplicate and translate `backend/app/text/en.json` (e.g., `hi.json`, `te.json`) and localize the UI labels in `backend/ui/index.html`.
- **LLM / Hybrid NLU Layer:** Keep `rules.py` for deterministic validation, and optionally add an LLM parser in `flow.py` to extract multiple fields from a single free-form seller message.
- **KYC & Payout Onboarding:** Add optional/required GSTIN, PAN, and bank account verification steps if needed at signup.
- **Drop-off & Error Analytics:** Track per-step conversion, validation error counts, and reset frequency.
- **Frontend Modularization:** If the UI grows beyond onboarding, split `backend/ui/index.html` into a structured Vite/React/TypeScript project while keeping the same FastAPI API contract.
#   t e m p - c h a t b o t  
 