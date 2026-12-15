# AAR — Limitations and Future Work

A clear view of what is built, what is prototype, and what comes next.

## What is fully implemented

- Authentication and RBAC (bcrypt, JWT, rate limiting, lockout, audit log)
- Input validation (Pydantic strict typing, NoSQL operator rejection, XSS stripping)
- Secret handling (.env-based, never in source, strength classification)
- ID image upload validation (magic bytes, Pillow decode, type/size whitelist)
- Audit log architecture (redacting writer, never blocks, indexed)
- Incident lifecycle state machine with backend transition validation
- Reports generation with deterministic statistical analysis and ReportLab PDF output
- WebSocket real-time updates with polled fallback

## What is a prototype

### YOLOv8 queue detection
- We use the pre-trained YOLOv8n weights (`yolov8n.pt`) for person detection
- **Not trained on airport-specific footage**
- Performance under occlusion, bad lighting, or unusual camera angles is degraded
- We have not run a labeled-ground-truth evaluation across many scenes
- For production deployment: collect 1,000–10,000 labeled airport frames, fine-tune the model, evaluate mAP, set per-zone confidence thresholds

### Centroid tracking
- Simple ID-assignment-by-distance tracker (no deep appearance features)
- Works for sparse scenes; degrades quickly when 10+ people occlude each other
- Production would use SORT/DeepSORT or BYTETrack

### "AI Report Assistant"
- This is **not** a generative LLM. It's a **deterministic statistical assistant** with templated natural-language summaries.
- A deliberate choice for a security-sensitive system: privacy-friendly, offline-capable, no per-call API cost and no risk of hallucinated security advice

### Demo data
- The `seed_demo_data.py` script generates plausible synthetic data for demo presentation
- All seeded documents carry `demo: True` tag for safe cleanup
- Real deployment would replace this with actual camera feeds and operator workflow

## What is deferred to future work

### Email / SMTP integration
- Email verification codes and password reset tokens are currently:
  - Email verification: printed to server console in dev mode (`DEV_PRINT_VERIFICATION_CODES=true`)
  - Password reset: admin generates and delivers token out-of-band
- Production needs SMTP integration (SendGrid / SES / Postmark) with rate-limited retry and DKIM signing

### Annotated camera snapshots
- Currently the AI module does not push frame images
- To add: AI module periodically saves a JPEG with bounding boxes drawn (using OpenCV); backend exposes `GET /api/cameras/{id}/snapshot/latest` with the latest frame; frontend displays it in a card with a "live / 30s ago / demo" indicator

### MFA
- Username + password is the only auth factor today
- TOTP would be a small addition: extend signup flow with QR enrollment, store TOTP secret encrypted, require code at login

### Stateful session revocation
- JWT is stateless; "logout" only discards the client-side token
- For full revocation: maintain a Redis blacklist of revoked `jti` values, check on each request
- Acceptable at prototype scope; required for production

### Telegram / WhatsApp critical alert push
- Webhook-based: critical alerts forwarded to a Telegram group bot
- Not implemented; would require bot token management and rate limiting

### Real prediction model
- The "queue prediction" chart currently extrapolates from recent history
- Production would use ARIMA, Prophet, or a small neural net trained on weekly seasonality

### Docker compose
- Currently the dev workflow is `python server.py` + `npm run dev`
- A `docker-compose.yml` with backend + frontend + MongoDB would simplify cross-machine demos

### Automated tests
- We have manual security primitive tests (14 passed) and ad-hoc API verification
- Pytest suite for routes, RBAC enforcement, lifecycle transitions, audit log writes — all listed in the requirements but not yet implemented

## Known security caveats

- **No HTTPS / TLS termination** in the dev setup. Production needs a reverse proxy (nginx/Caddy) with valid cert.
- **WebSocket has no auth.** The `/ws` endpoint accepts any connection. For production: send the JWT in the connection query or first message, validate, drop unauthenticated connections.
- **AI module endpoint (`POST /api/alerts/`) is open** to allow the AI process to push alerts. For production: add an internal API key in a `X-Internal-Auth` header.

## Roadmap

In priority order:

1. **AI evaluation:** run detection on a labelled test set and report precision and recall
2. **Annotated snapshots:** bounding-box frames from the AI module, shown live in the camera view
3. **Automated tests:** pytest coverage for RBAC, incident lifecycle, audit log and health endpoints
4. **MFA:** TOTP with QR enrolment
5. **Docker Compose:** one-command setup for backend, frontend and MongoDB
