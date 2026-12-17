# Shopzzy seller onboarding agent

A chat-style assistant ("Zippy") that sets up a new seller's Shopzzy store by asking one question at a time,
replacing the current 4-step form wizard.

## The task

Shopzzy's current seller sign-up is a form wizard: OTP login, then Identity, Contact and Address screens, then a review
screen, with the Terms & Conditions shown only after the store is created. Its problems:

- Consent to the Terms comes after the store already exists.
- Sellers have to scan 40+ category chips to find theirs.
- Fields aren't validated (names, pincodes, emails).
- It ends on an empty dashboard with no next step.

The goal is a conversational onboarding that:

- asks plain questions;
- fills in what it can on its own (categories from a description, city and state from the pincode, a logo from initials);
- checks each answer as it's given;
- asks for the Terms before the store is created;
- ends with a live store link and the first product added.

Split of work: **this repo is the backend** (plus a minimal chat UI for review). The production UI is built by another
developer against the API described in [backend/README.md](backend/README.md). The target flow is drawn in the
11-frame storyboard: [storyboard/index.html](storyboard/index.html).

## What has been built

A rule-based v1 with **no AI model**: fixed questions, keyword and fuzzy matching, and validation in code. It's
predictable, cheap and testable, and the conversation logic is kept separate so an LLM can be added later.

| Area | What it does |
|---|---|
| Sign-in | Mobile number + 6-digit OTP. Codes are stored hashed, resending is limited to once every 30 s, and there are at most 5 wrong tries. Signing in again resumes where the seller left off. |
| Conversation | Full name → what you sell → categories → store name → logo → pincode → (city/state if needed) → area → shop number → street → delivery mode → (radius) → email → referral → (code) → review. |
| Smart defaults | Categories suggested from the seller's own words (up to 4). Store name ideas, and a nudge for weak names. City, state and area list from the pincode. Initials logo. Email typo fixes (`gmal.com` → `gmail.com`). Hinglish replies like "dono", "nahi". |
| Pincode lookup | Tries the bundled GeoNames file (19,238 pincodes, offline) first, then answers cached from earlier lookups, then an online API. If all miss, it asks the seller for the city and state, so a lookup never blocks anyone. Corrects Telangana/Ladakh, which the free data predates. |
| Review + Terms | A review card where every row has Edit (jumps back to that question, then returns to review). The store can't be created until the Terms are accepted. |
| After creation | Store link, first product (name, photo, price with pack size), then a "what's next" checklist. |
| Uploads | Logo and product photo. JPG, PNG or WebP only, checked by file contents, up to 5 MB. |
| Chat UI | `backend/ui/index.html`: a single-file reference UI used for review, not the production UI. |
| Tests | 18 pytest tests, including an end-to-end walkthrough of the storyboard. |

Stack: Python, FastAPI, SQLite, rapidfuzz. English only (Hindi was removed; any other language falls back to English).

### Run it locally

```powershell
cd backend
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:SHOPZZY_DEV = "1"   # shows the OTP on screen instead of sending SMS
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/ for the chat and http://127.0.0.1:8000/docs for the API. Run tests with
`.\.venv\Scripts\python.exe -m pytest`.

## What still needs to be done

### Needed before launch

1. **Connect Shopzzy's real services.** `backend/app/shopzzy.py` is the only file that talks to "Shopzzy", and today it
   writes to the local database instead:
   - `send_otp` / `verify_otp`: use Shopzzy's SMS/OTP service (Firebase Auth per Shopzzy's T&C). Without
     `SHOPZZY_DEV=1`, sending fails on purpose.
   - `create_store`: call Shopzzy's store-creation API and return the link it gives back. **The current store link is a
     placeholder** (`https://shopzzy-placeholder.invalid/<slug>`) and doesn't open.
   - `store_name_taken`: check against Shopzzy's real stores, not just the ones made here.
   - `create_product`: call Shopzzy's product API.
2. **Real category list.** Replace `backend/app/data/categories.json` with Shopzzy's list and extend the keywords.
3. **Terms & Conditions link.** The review card's Terms checkbox should link to the real T&C page. Store the accepted
   version along with the time, which is already saved.
4. **Production setup:** move from SQLite to PostgreSQL and from local uploads to cloud storage (Firebase Storage)
   before running more than one server. Set `SHOPZZY_SECRET` and narrow `SHOPZZY_CORS`. Never set `SHOPZZY_DEV` in
   production.
5. **Data credit.** Pincode data is GeoNames (CC BY 4.0): add "Pincode data © GeoNames" to a public page.
6. **Production UI** by the UI developer, built against the API contract in [backend/README.md](backend/README.md).

### Worth adding next

- **Address autofill with Google Places**, which Shopzzy already uses, alongside the pincode lookup.
- **More languages**: copy `backend/app/text/en.json` and translate it (Hindi, Telugu, ...). The UI's own labels
  would need translating too.
- **An LLM layer** for free-text understanding (messy answers, several fields in one message), keeping the current
  rules as validation and as a fallback.
- **GST / PAN and bank details** for payouts (Razorpay), if Shopzzy needs them at sign-up.
- **Analytics**: where sellers drop off, which steps produce the most errors.
- **Session expiry** for tokens (they currently last until the next sign-in) and rate limits per IP.

## Repo layout

```
backend/        FastAPI app, tests, reference chat UI   (details: backend/README.md)
  app/flow.py       the conversation steps
  app/shopzzy.py    the only file to change when connecting Shopzzy's real APIs
  app/text/en.json  all wording
storyboard/     the 11-frame target design
```
