CLINIC BOOKING SYSTEM | SYSTEM DESIGN, IMPLEMENTATION AND DEPLOYMENT
====================================================================

GitHub repository: https://github.com/jaredmatayo2000/clinic-booking-system
Live API: https://clinic-booking-system-zk35.onrender.com/
Swagger documentation: https://clinic-booking-system-zk35.onrender.com/docs
Health endpoint: https://clinic-booking-system-zk35.onrender.com/health

SECTION 1: SYSTEM DESIGN
------------------------
Goal: Provide online appointment booking for a clinic starting with five doctors. Patients can view available 30-minute slots for a doctor/date, book, cancel with a reason, and reschedule. No doctor may have two active appointments at the same start time.

Assumptions and boundaries:
- Single clinic, Africa/Nairobi time zone; Monday-Friday, 09:00-17:00 local working hours for seeded demo doctors.
- Fixed 30-minute slots; at least one hour's notice; no weekends, overnight shifts, holidays, or schedule exceptions in this version.
- API accepts timezone-aware timestamps; database stores naive UTC timestamps by convention.
- Five demo doctors (IDs 1-5) and two demo patients (IDs 1-2) are seeded if their tables are empty.
- This is an assessment demonstration, not a production healthcare system.

Data models:
- Doctor: id, name, specialty, active.
- Patient: id, name, email (unique).
- WorkingHours: id, doctor_id, weekday, start_time, end_time.
- Appointment: id, doctor_id, patient_id, starts_at (UTC), status (BOOKED/CANCELLED), cancellation_reason, cancelled_at, created_at.
- A PostgreSQL partial unique index on (doctor_id, starts_at) WHERE status = 'BOOKED' prevents duplicate active bookings for fixed slots.

Components:
- FastAPI routes (app/main.py), request/response schemas (app/schemas.py), availability/validation service (app/service.py).
- SQLAlchemy models and session/engine (app/models.py and app/database.py).
- PostgreSQL for the deployed application and local integration tests; SQLite remains an optional fallback only if configured in database.py.
- pytest + FastAPI TestClient for API tests.
- GitHub Actions for pull-request and main-branch tests, followed by a Render deploy-hook request.
- Swagger UI at /docs; no separate patient-facing frontend is required for this REST API assessment.

Availability algorithm:
1. Load the doctor's working hours for the requested weekday.
2. Generate aligned 30-minute slots in Africa/Nairobi time.
3. Convert slots to UTC and exclude bookings marked BOOKED.
4. Exclude slots less than one hour from now.
5. Return sorted UTC ISO-8601 timestamps.
Availability is informational; the booking endpoint validates again because another request may reserve the slot first.

Booking:
- Validate patient and active doctor, timezone-aware timestamp, 30-minute boundary, notice window and working hours.
- Insert in a database transaction. The unique index prevents two active appointments for the same doctor/start.
- Return HTTP 201 on success, 409 on an occupied slot, 422 for invalid scheduling input, or 404 for missing records.

Cancellation:
- PATCH changes BOOKED to CANCELLED, saves a cancellation reason and timestamp, and releases the unique-index slot.
- A second cancellation returns HTTP 409.

Rescheduling:
- PATCH validates the proposed new time using the same rules as a new booking.
- Update the existing appointment atomically; a conflicting target slot causes rollback and HTTP 409, retaining the original booking.
- A successful move releases the original slot. Cancelled appointments cannot be rescheduled (409).

Key design decisions and trade-offs:
1. Modular monolith (FastAPI + PostgreSQL) instead of microservices: simpler to build and operate for five doctors; less independent scaling.
2. Calculate slots from working hours rather than pre-store future slots: smaller data model and easier schedule representation; more read-time computation.
3. Partial unique index rather than availability checks alone: protects fixed-slot concurrency at the database layer; variable durations would require overlap/exclusion constraints.
4. Soft cancellation rather than deletion: preserves historical reasons; active-appointment queries must filter by status.
5. UTC storage and Nairobi local schedule: consistent stored instants; expansion to DST regions needs per-doctor time zones and more tests.
6. PostgreSQL in deployment and tests: realistic database behavior; needs database provisioning in CI and deployment.
7. Fixed seeded schedules and identities: keeps assessment scope manageable; real clinics require admin scheduling, holidays, authentication and patient ownership enforcement.

Known limitations and next steps:
- No authentication or authorization. Demo patient IDs are supplied in requests; do not use real patient data.
- No holidays, leave, staff schedule editor, notifications, rate limiting, idempotency keys or audit event history.
- No automatic schema migrations; startup create_all() creates missing tables but does not alter existing schemas. Adopt Alembic for production.
- Tests cover sequential duplicate-booking attempts; add a simultaneous-request concurrency test before production.
- Schedule changes and variable-duration appointments require additional conflict safeguards.

SECTION 2: API IMPLEMENTATION AND LOCAL EXECUTION
--------------------------------------------------
Python 3.11+ recommended; GitHub Actions uses Python 3.12.

Windows PowerShell:
  cd clinic_booking
  py -m venv .Clinc_Booking_env
  .\.Clinc_Booking_env\Scripts\Activate.ps1
  pip install -r requirements-dev.txt

If PowerShell blocks activation, run without activating:
  .\.Clinc_Booking_env\Scripts\python.exe -m pip install -r requirements-dev.txt
  .\.Clinc_Booking_env\Scripts\python.exe -m uvicorn app.main:app --reload

PostgreSQL local setup:
- Create a local PostgreSQL database named Clinc for the application and a separate Clinc_test for tests.
- Set DATABASE_URL to your actual connection URL (do not commit passwords):
  $env:DATABASE_URL = "postgresql+psycopg://postgres:<PASSWORD>@localhost:5432/Clinc"
- Set TEST_DATABASE_URL for automated tests:
  $env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:<PASSWORD>@localhost:5432/Clinc_test"
- URL-encode reserved characters in passwords. Never point TEST_DATABASE_URL to Clinc: the tests drop/recreate tables in Clinc_test.

Run the API (after activation):
  python -m uvicorn app.main:app --reload
Open http://127.0.0.1:8000/docs

macOS/Linux:
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements-dev.txt
  export DATABASE_URL='postgresql+psycopg://postgres:<PASSWORD>@localhost:5432/Clinc'
  export TEST_DATABASE_URL='postgresql+psycopg://postgres:<PASSWORD>@localhost:5432/Clinc_test'
  python -m uvicorn app.main:app --reload

Endpoints:
  GET   /health
  GET   /doctors
  GET   /doctors/{doctor_id}/availability?date=YYYY-MM-DD
  POST  /appointments
  PATCH /appointments/{appointment_id}/cancel
  PATCH /appointments/{appointment_id}/reschedule
  GET   /patients/{patient_id}/appointments  (bonus)

Example booking body (replace with a future available weekday slot):
  {"doctor_id":1,"patient_id":1,"starts_at":"2027-01-04T09:00:00+03:00"}
Example cancellation body:
  {"reason":"Unable to attend"}
Example rescheduling body (replace with a future available slot):
  {"starts_at":"2027-01-04T09:30:00+03:00"}

Run tests:
  python -m pytest tests/test_api.py -v

The three tests cover booking/cancellation/rebooking and duplicate rejection; rescheduling and original-slot release; and invalid input. The local PostgreSQL tests were observed passing (3 passed). GitHub Actions PostgreSQL tests also passed on the verified merge workflow.

SECTION 3: DEPLOYMENT AND CI/CD (VERIFIED)
------------------------------------------
Provider: Render Free Web Service with PostgreSQL.
Repository: https://github.com/jaredmatayo2000/clinic-booking-system
Live URL: https://clinic-booking-system-zk35.onrender.com/
Swagger: https://clinic-booking-system-zk35.onrender.com/docs
Health: https://clinic-booking-system-zk35.onrender.com/health
Branch: main
CI/CD: .github/workflows/ci.yml (GitHub Actions)

Deployment configuration:
- Render builds the Python service from requirements.txt and starts Uvicorn on $PORT.
- DATABASE_URL is set as a Render environment variable to the cloud PostgreSQL connection string; do not commit it.
- Render's independent Auto-Deploy is Off so tests can gate deployment.
- The Render Deploy Hook URL is stored in GitHub repository secret RENDER_DEPLOY_HOOK.

Verified workflow:
1. Push feature/verify-cicd and open pull request #1 into main.
2. GitHub Actions runs PostgreSQL-backed pytest checks on the pull request (3 tests passed).
3. Merge pull request #1; GitHub Actions runs tests again on main.
4. Only after tests succeed does the deploy job POST to the Render deploy hook.
5. GitHub Actions showed both 'Test FastAPI with PostgreSQL' and 'Deploy to Render' successful.
6. Render showed commit 71fc756 on branch main, trigger 'Deploy Hook', status 'Live' (deployment duration shown as 42 seconds).

The hook job confirms Render accepted the deployment request; the Render Live status for the same commit separately verifies deployment completion.

Hosting considerations:
- Render's free web service may spin down when idle and take time to wake.
- Free PostgreSQL plans may have expiry/retention restrictions. Check the Render dashboard and avoid real patient data.
- For production, add authentication, secrets rotation, backups, migrations, monitoring, and smoke tests.

SECTION 4: AI REFLECTION (REVIEW BEFORE SUBMISSION)
---------------------------------------------------
1. How I used AI:
   I used Microsoft Copilot to draft the initial system design, scaffold the FastAPI routes/models, suggest booking and validation tests, and troubleshoot PostgreSQL, GitHub Actions, and Render deployment configuration. I tested the API and reviewed the results using PowerShell, Swagger UI, PostgreSQL, GitHub Actions, and Render.

2. Example where AI improved the work:
   Prompt: "Build the complete FastAPI application for Section 2 using Python and FastAPI, including cancellation and rescheduling."
   AI suggested a PostgreSQL partial unique index on (doctor_id, starts_at) for BOOKED appointments. This provides a database-level safeguard against duplicate active bookings, even if two clients select the same available slot.

3. Example where AI output was incomplete:
   The initial design focused on booking and cancellation and did not account for the assessment's required rescheduling endpoint. I compared the design with the assessment instructions and added rescheduling validation, conflict handling, and release of the original slot. Another gap was the original GitHub Actions workflow, which did not provision PostgreSQL for the tests; I fixed the workflow by adding a PostgreSQL service and TEST_DATABASE_URL.

4. Two decisions I made independently:
   [COMPLETE IN YOUR OWN WORDS. Do not submit invented independent decisions. Describe two actual choices you made without AI and why you made them.]

Submission checklist:
[x] GitHub repository URL included
[x] Public live API URL included
[x] System design, decisions and trade-offs documented
[x] Local setup and API endpoints documented
[x] Three PostgreSQL tests passed locally and in GitHub Actions
[x] Pull request, main-branch tests and Render deploy hook verified
[x] Render Live status verified for commit 71fc756
[ ] Personally complete and verify AI reflection item 4
[ ] Final review of README and submitted repository
