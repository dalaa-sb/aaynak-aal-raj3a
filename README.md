# AAR · عينك عالرجعة

**AI-powered airport security monitoring for Beirut–Rafic Hariri International Airport**

Senior capstone project · Beirut Arab University · Team of 4 · **Graded A-**

> Concept demo designed for Lebanese General Security. Built and presented as a capstone prototype, not an official deployment.

![AAR operations dashboard](docs/screenshots/dashboard.png)

*Live people counts from the YOLOv8 detector, running on a public sample video in place of an airport camera.*

---

## The Problem

Security queues at busy airports are hard to predict. Staff often find out a zone is overloaded only after passengers are already waiting, and incidents are tracked across separate channels with no single view.

## The Solution

AAR gives airport security one real-time operations view:

- **Live queue monitoring** with YOLOv8 person detection, on a dashboard covering 5 zones
- **Instant alerts** pushed over WebSockets, with a clear incident lifecycle
- **Queue and wait-time estimates**, projected from recent readings, to help staff act before queues build up
- **Trilingual interface** (English, Arabic, French) with role-based access for admins and security staff

## My Role

**Team Lead** of a four-member Agile team.

- Led requirements gathering, use-case definition and solution design
- Co-authored the Business Requirements Document (BRD) and project documentation
- Built the FastAPI and MongoDB backend and the WebSocket layer connecting AI detection to the live dashboard
- Coordinated testing and presented the system to stakeholders

## Key Features

**Monitoring**
- Operational dashboard with KPIs, zone status, live queue chart and a passenger satisfaction estimate based on wait time
- Live detection from a connected camera, with demo footage for the other zones. Designed to scale to airport CCTV

**Alerts & Incidents**
- Real-time alerts with a NEW → ACKNOWLEDGED → RESOLVED / DISMISSED lifecycle
- Suspicious activity reporting using the official Arabic operational labels of airport security
- Full audit log of every privileged action

**Analytics & Reporting**
- Historical analysis, with short-term queue and wait-time projections
- Daily, weekly and monthly reports exported as PDF

## Screenshots

**Person detection.** The boxes, count and confidence scores come from the project's own detector. Footage: OpenCV's `vtest.avi` sample video.

![YOLOv8 detecting nine people](docs/screenshots/detection.png)

The screens below use generated demo data.

| Alerts & incidents | Analytics & predictions |
|---|---|
| ![Alerts](docs/screenshots/alerts.png) | ![Analytics](docs/screenshots/analytics.png) |
| **Automated reports** | **System health** |
| ![Reports](docs/screenshots/reports.png) | ![System health](docs/screenshots/system-health.png) |

**Live app:** [aaynak-aal-raj3a.vercel.app](https://aaynak-aal-raj3a.vercel.app) *(login required; cameras show offline when no detection feed is connected)*

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, Recharts |
| Backend | FastAPI, async Python, Motor |
| Database | MongoDB Atlas |
| AI / Computer Vision | YOLOv8, centroid tracking |
| Real-time | WebSockets |
| Reporting | ReportLab (PDF) |

## Security

- **Sign-in:** bcrypt password hashing, 60-minute JWT sessions, account lockout and rate limiting
- **Sessions:** logging out, deleting a user or changing a password ends the session and its live feed at once
- **Access:** every route that returns operational data needs a login, and admin actions need the admin role
- **AI module:** detections are only accepted with a shared key in production
- **Input:** typed validation, NoSQL operator blocking, HTML stripping and checked image uploads
- **Audit:** logins, account changes, alerts and reports are logged with passwords and tokens removed

Known gaps, such as no multi-factor login, are listed in [Limitations & Future Work](docs/LIMITATIONS_AND_FUTURE_WORK.md).

## Documentation

| Document | Purpose |
|---|---|
| [System Architecture](docs/SYSTEM_ARCHITECTURE.md) | Diagrams, data flow and incident state machine |
| [Security Overview](docs/SECURITY_OVERVIEW.md) | Every protection in one place |
| [Limitations & Future Work](docs/LIMITATIONS_AND_FUTURE_WORK.md) | Honest scope, prototype areas and next steps |

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

They cover which routes need a login, error handling, who can create accounts, code guessing, weak secrets and error messages. No database is needed.

## Run It Locally

<details>
<summary>Setup instructions</summary>

### 1. Configure environment

```bash
cp .env.example .env
cp frontend/.env.example frontend/.env  # optional - only if you need custom URLs
```

Edit the new `.env`:
- `MONGO_URL` → your MongoDB Atlas connection string
- `MONGO_DB_NAME` → e.g. `aarvision`
- `JWT_SECRET` → generate with `python -c "import secrets; print(secrets.token_hex(32))"`
- `CORS_ORIGINS` → leave default for local dev
- `ALLOWED_HOSTS` → `localhost,127.0.0.1` for dev; production domain(s) for prod

> **Never commit `.env`.** It is listed in `.gitignore`. Only the `.env.example`
> templates are tracked.

### 2. Install dependencies

```bash
# Backend
pip install -r requirements.txt

# Frontend
cd frontend
npm install
cd ..
```

### 3. Drop in camera demo videos (optional but recommended)

For the cleanest defense demo, place 5 short looping MP4s in
`frontend/public/demo-videos/` — see `frontend/public/demo-videos/README.md`
for the exact filenames and content suggestions.

### 4. Run

```bash
# Terminal 1 — backend
python server.py

# Terminal 2 — frontend
cd frontend
npm run dev
```

Open `http://localhost:3000`.

### 5. Create accounts

Create the first admin on the server with `python seed_admin.py`. Admin accounts can't be created from the website.

For a security staff account:

- Open `/signup`
- Fill in name, username, email, password (8+ chars with letters and digits). Public sign-up only creates security staff accounts
- Upload any JPEG/PNG/WebP image (max 5 MB). The backend rejects:
  - all non-image MIMEs (including SVG/XML — these are blocked to prevent XXE)
  - dangerous extensions (`.exe`, `.php`, `.svg`, `.zip`, etc.)
  - polyglot files (Pillow decode validation catches malformed images)
  - path-traversal attempts in the original filename
- Submit

### 6. Verify the email (dev shortcut)

The 6-digit verification code is printed to the backend console. Read it from the server terminal and enter it on `/verify-email`.

After 5 wrong tries the code stops working and a new one is needed. With `ENVIRONMENT=production` codes are never printed, so connect an email service first.

### 7. Seed demo data

```bash
python scripts/seed_demo_data.py --reset
```

Inserts ~80 alerts with realistic lifecycle distribution, queue readings every 15 minutes over 7 days, ~18 suspicious reports. All seeded docs carry `demo: True` for surgical cleanup. To remove just the demo data: `python scripts/clear_demo_data.py`.

### 8. Log in and explore

- **Dashboard** — KPI strip (passengers, active alerts, critical zones, avg wait), zone status table, live queue chart, and passenger satisfaction widget
- **Cameras** — 6 cameras: CAM-01 webcam, others demo videos. Click any tile for a modal with full video, queue/wait/satisfaction, and recent alerts for that zone
- **Alerts** — simplified lifecycle (Acknowledge → Resolve / Dismiss). Status filter chips: All / Acknowledged / Resolved / Dismissed. Severity filter unchanged. Admins also get bulk **Dismiss filtered** and **Delete filtered** buttons with confirmation dialogs
- **Reports** — generate daily / weekly / monthly AI-assisted reports and download as PDF
- **Settings** — edit your profile, switch language (English / Arabic / French), and (admin) configure system thresholds
- **Audit Log** (admin) — every privileged action is recorded, including bulk alert dismissals and deletions
- **System Health** (admin) — live infrastructure status with config validation

</details>

## License

Our own code is under the MIT license. See [LICENSE](LICENSE).

Two included or required parts keep their own licenses: people detection uses [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics) (AGPL-3.0), which has stricter terms for anyone reusing the full app, and the PDF font is IBM Plex Sans Arabic ([OFL](backend/assets/fonts/OFL.txt)).
