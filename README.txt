CLINIC BOOKING SYSTEM | SYSTEM DESIGN + IMPLEMENTATION
======================================================

ASSESSMENT SECTION 1: SYSTEM DESIGN
-----------------------------------
Goal: Five doctors with weekday working hours, 30-minute slots, patient bookings, cancellations with reasons, and rescheduling. Show free slots for a selected doctor/date. A slot must never have two active bookings.

Assumptions: One clinic in Africa/Nairobi; doctors work Monday-Friday 09:00-17:00 local time in this demonstration; 30-minute fixed duration; no weekends; bookings require at least 1 hour's notice. Time is stored as UTC in the database and API accepts timezone-aware timestamps. Patient and doctor records are seeded for demonstration. No schedule exceptions or overnight shifts in v1.

Models:
- Doctor: id, name, specialty, active.
- Patient: id, name, email (unique).
- WorkingHours: doctor_id, weekday, start_time, end_time.
- Appointment: id, doctor_id, patient_id, starts_at (UTC), status (BOOKED/CANCELLED), cancellation_reason, cancelled_at, created_at.
- A partial unique database index on (doctor_id, starts_at) for BOOKED appointments prevents duplicate active reservations.

Components:
- FastAPI REST application: routes, Pydantic input/output schemas, scheduling service.
- SQLAlchemy ORM and relational database: SQLite for zero-config local development; PostgreSQL for deployment.
- API docs: /docs; no separate frontend in this API-focused assessment.
- pytest and FastAPI TestClient for automated booking tests.
- GitHub Actions for pull-request tests and main-branch deploy trigger.

Availability: For the doctor's weekday schedule, generate local 30-minute boundaries, convert to UTC, discard slots less than 1 hour ahead and those with BOOKED appointments. Return sorted ISO-8601 UTC instants. Availability is informational; booking must validate again.

Booking: Validate patient and active doctor, timezone-aware timestamp, 30-minute boundary, future notice window and working hours; insert in transaction. A unique index handles concurrent duplicate requests. Return 409 if occupied, 422 if invalid, 404 if doctor/patient missing.

Cancellation: PATCH sets status CANCELLED and records reason and timestamp. The partial unique index stops applying, so the slot becomes available. Already-cancelled requests return 409.

Rescheduling: PATCH validates the new slot exactly as for booking and updates starts_at in one transaction. If the new slot is occupied, the transaction rolls back, preserving the old booking. The old slot is released only on success. Cancelled appointments cannot be rescheduled (409).

Key decisions and trade-offs:
1. Modular monolith over microservices: simpler to deploy/debug at five doctors; can separate services later.
2. Generate slots on demand rather than pre-store them: flexible and small database; additional computation on each availability call.
3. DB partial unique index rather than checking availability alone: concurrency-safe for fixed 30-minute slots; variable-duration appointments would require exclusion/overlap constraints.
4. Soft cancellation rather than deletion: audit-friendly; queries must filter status.
5. UTC storage with Africa/Nairobi schedule: consistent instants; other clinic time zones and DST would need per-doctor time zones.
6. SQLite local, PostgreSQL cloud: easy local setup; production PostgreSQL provides stronger concurrent writes.
7. Fixed working hours and demo identities: makes requirements testable quickly; real deployment needs authenticated patient identity, admin schedule editing, exceptions/leave, and migrations.

Important limitations: This assessment demonstration has NO authentication or patient ownership checks, so do not use it for real patient information or expose it as a production healthcare service. No holidays, leave, shift exceptions, per-doctor timezone, staff administration, rate limiting, idempotency keys, audit log, or notification delivery. Schedule editing is not exposed. Concurrent booking uniqueness is DB-enforced; broader schedule-editing synchronization is future work. Use Alembic migrations instead of create_all for a mature production system.

ASSESSMENT SECTION 2: LOCAL EXECUTION
-------------------------------------
Python 3.11+ recommended (3.12 used in CI).

Windows PowerShell:
  cd clinic_booking
  py -m venv .venv
  .\.venv\Scripts\Activate.ps1
  pip install -r requirements-dev.txt
  uvicorn app.main:app --reload

macOS/Linux:
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements-dev.txt
  uvicorn app.main:app --reload

Open http://127.0.0.1:8000/docs and try the API. Database is created on startup and seeds five doctors (IDs 1-5), Monday-Friday 09:00-17:00, and two sample patients (IDs 1 and 2). Default local DB is clinic.db.

API:
  GET /health
  GET /doctors
  GET /doctors/1/availability?date=YYYY-MM-DD
  POST /appointments
      {"doctor_id":1,"patient_id":1,"starts_at":"2026-12-21T09:00:00+03:00"}
  PATCH /appointments/1/cancel
      {"reason":"Unable to attend"}
  PATCH /appointments/1/reschedule
      {"starts_at":"2026-12-21T09:30:00+03:00"}
  GET /patients/1/appointments

Use a future weekday date and time at least one hour ahead. The dates above are illustrative and will eventually be in the past.

Run tests:
  pytest -q

Tests verify duplicate booking rejection, cancellation and rebooking, rescheduling and original-slot release, occupied target rejection, cancelled-reschedule rejection, and input validation.

ASSESSMENT SECTION 3: DEPLOYMENT AND CI/CD
------------------------------------------
Suggested provider: Render with managed PostgreSQL. Repository contains render.yaml for a Render Blueprint. Do not use SQLite on ephemeral cloud disks.

1. Create a GitHub repository, commit all project files (not .venv or .db), and push to main.
2. In Render, create a new Blueprint from the GitHub repository and approve its web service and PostgreSQL database. Review Render pricing and database retention before confirming.
3. Verify https://YOUR-RENDER-SERVICE.onrender.com/health and /docs. Replace the placeholder below with the real public URL.
4. In Render web service settings, create a Deploy Hook and copy its URL.
5. In GitHub repository Settings > Secrets and variables > Actions, add secret RENDER_DEPLOY_HOOK with that URL.
6. GitHub Actions (.github/workflows/ci.yml) runs pytest for every pull request and every push to main. A successful push to main (including a merged PR) triggers the Render deploy hook. Do not enable a second independent Render auto-deploy mechanism if you require tests to gate deployment.
7. Open a PR with a change; verify tests. Merge into main; verify deploy job and deployed /health.

Public deployed URL: NOT YET DEPLOYED - insert actual URL after deployment.
Deployment branch: main.
Pipeline: PR -> tests; merge to main -> tests -> Render deploy hook.

Caution: A deploy hook acknowledges the deployment request, not successful deployment completion. Check Render deployment status and health endpoint separately. For production, add Alembic migrations, auth, secrets management, backups, observability, and deployment smoke tests.

ASSESSMENT SECTION 4: AI REFLECTION (HONEST DRAFT TO PERSONALIZE)
----------------------------------------------------------------
1. AI use: I used Microsoft Copilot to help draft the architecture/README, generate an initial FastAPI implementation, suggest booking tests, and prepare GitHub Actions/Render configuration. I reviewed and ran the output myself. [Edit to reflect what you actually did.]
2. Helpful suggestion: Prompt: "Build the complete FastAPI application for the clinic booking assessment, including cancellation and rescheduling." The suggestion to enforce one active booking per doctor/start using a database partial unique index improved protection against simultaneous requests.
3. Incomplete suggestion: An earlier design focused on booking/cancellation but omitted rescheduling. I caught this by comparing the design with Section 2 of the assessment PDF, then added the endpoint and rollback behavior.
4. Independent decisions: [YOU MUST COMPLETE THESE YOURSELF. Identify two actual choices you personally made without AI and why. Do not claim suggested examples as your own.]

Submission checklist:
[ ] Public GitHub/GitLab repository URL
[ ] Live deployed API URL
[ ] README design, local run instructions, CI/CD notes
[ ] Passing test evidence and working API endpoints
[ ] Personally verified and completed AI reflection

CI/CD VERIFICATION
-----------------

The Clinic Booking System uses GitHub Actions
for automated testing and deployment.

Continuous Integration:
- Pull requests trigger PostgreSQL integration tests.
- All three automated tests must pass.

Continuous Deployment:
- Changes merged into main trigger GitHub Actions.
- Tests run before deployment.
- Successful tests trigger deployment to Render.

Live Application:
https://clinic-booking-system-zk35.onrender.com/

API Documentation:
https://clinic-booking-system-zk35.onrender.com/docs
