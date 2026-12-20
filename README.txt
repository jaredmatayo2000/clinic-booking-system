CLINIC BOOKING SYSTEM | SYSTEM DESIGN, IMPLEMENTATION AND DEPLOYMENT
********************************************************************

GitHub repository: https://github.com/jaredmatayo2000/clinic-booking-system
Live API: https://clinic-booking-system-zk35.onrender.com/
Swagger documentation: https://clinic-booking-system-zk35.onrender.com/docs
Health endpoint: https://clinic-booking-system-zk35.onrender.com/health

SECTION 1: SYSTEM DESIGN
************************
Goal: Provide online appointment booking for a clinic starting with five doctors. Patients can view available 30-minute slots for a doctor/date, book, cancel with a reason, and reschedule. No doctor should have two active appointments at the same start time.

Assumptions and boundaries:
- Single clinic, Africa/Nairobi time zone; Monday-Friday, 09:00-17:00 local working hours for seeded demo doctors.
- Fixed 30-minute slots; at least one hour's notice; no weekends, overnight shifts, holidays, or schedule exceptions in this version.
- API accepts timezone-aware timestamps; database stores naive UTC timestamps by convention.
- Five demo doctors (IDs 1-5) and two demo patients (IDs 1-2) are seeded if their tables are empty.

Data models:
- Doctor: id, name, specialty, active.
- Patient: id, name, email (unique).
- WorkingHours: id, doctor_id, weekday, start_time, end_time.
- Appointment: id, doctor_id, patient_id, starts_at (UTC), status (BOOKED/CANCELLED), cancellation_reason, cancelled_at, created_at.
- A PostgreSQL partial unique index on (doctor_id, starts_at) WHERE status = 'BOOKED' prevents duplicate active bookings for fixed slots.

Components:
- FastAPI routes (app/main.py), request/response schemas (app/schemas.py), availability/validation service (app/service.py).
- SQLAlchemy models and session/engine (app/models.py and app/database.py).
- PostgreSQL for the deployed application and local integration tests;
- pytest + FastAPI TestClient for API tests.
- GitHub Actions for pull-request and main-branch tests, followed by a Render deploy-hook request.
- Swagger UI at /docs;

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

SECTION 2: API IMPLEMENTATION AND LOCAL EXECUTION
*************************************************
Python 3.11+ recommended; GitHub Actions uses Python 3.12.

Windows PowerShell:
  cd clinic_booking
  py -m venv .Clinc_Booking_env
  .\.Clinc_Booking_env\Scripts\Activate.ps1
  pip install -r requirements-dev.txt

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

Endpoints:
  GET   /health
  GET   /doctors
  GET   /doctors/{doctor_id}/availability?date=YYYY-MM-DD
  POST  /appointments
  PATCH /appointments/{appointment_id}/cancel
  PATCH /appointments/{appointment_id}/reschedule
  GET   /patients/{patient_id}/appointments

Run tests:
  python -m pytest tests/test_api.py -v

The three tests cover booking/cancellation/rebooking and duplicate rejection; rescheduling and original-slot release; and invalid input.

SECTION 3: DEPLOYMENT AND CI/CD
*******************************
Provider: Render Free Web Service with PostgreSQL.
Repository: https://github.com/jaredmatayo2000/clinic-booking-system
Live URL : https://clinic-booking-system-zk35.onrender.com/
Swagger  : https://clinic-booking-system-zk35.onrender.com/docs
Health   : https://clinic-booking-system-zk35.onrender.com/health
Branch   : main
CI/CD    : .github/workflows/ci.yml (GitHub Actions)

Deployment configuration:
- Render builds the Python service from requirements.txt and starts Uvicorn on $PORT.
- DATABASE_URL is set as a Render environment variable to the cloud PostgreSQL connection string; do not commit it.
- Render's independent Auto-Deploy is Off so tests can gate deployment.
- The Render Deploy Hook URL is stored in GitHub repository secret RENDER_DEPLOY_HOOK.

Verified workflow:
a. Push feature/verify-cicd and open pull request #1 into main.
b. GitHub Actions runs PostgreSQL-backed pytest checks on the pull request (3 tests passed).
c. Merge pull request #1; GitHub Actions runs tests again on main.
d. Only after tests succeed does the deploy job POST to the Render deploy hook.
e. GitHub Actions showed both 'Test FastAPI with PostgreSQL' and 'Deploy to Render' successful.
f. Render showed commit 71fc756 on branch main, trigger 'Deploy Hook', status 'Live'.

The hook job confirms Render accepted the deployment request; the Render Live status for the same commit separately verifies deployment completion.

SECTION 4: AI REFLECTION (REVIEW BEFORE SUBMISSION)
**************************************************
1. How I used AI:
   I used Microsoft Copilot to suggest booking and validation tests, troubleshoot PostgreSQL, GitHub Actions. I tested the API and reviewed the results using PowerShell, Swagger UI, PostgreSQL, GitHub Actions.

2. Example where AI improved the work:
   Prompt: "how to prevent duplicate active bookings, even if two patients select the same available slot using FASTAPI"
   AI suggested a PostgreSQL partial unique index on (doctor_id, starts_at) for BOOKED appointments. This provides a database-level safeguard against duplicate active bookings, even if two clients select the same available slot.

3. Example where AI output was incomplete:
   The original GitHub Actions workflow, which did not provision PostgreSQL for the tests; I fixed the workflow by adding a PostgreSQL service and TEST_DATABASE_URL.

4. Two decisions I made independently:

a. Keep cancelled appointments instead of deleting them
   I chose to mark appointments as `CANCELLED` and record `cancellation_reason` and
   `cancelled_at`, rather than deleting the row. This keeps a history of what happened
   to every booking, and a cancelled slot can be booked again because the uniqueness
   rule only applies to `BOOKED` rows. The trade-off is that the table grows over time
   and every availability query must filter on status. I accepted that because losing
  booking history seemed a worse outcome for a clinic than a slightly larger table.

b. Separate routes, schemas and service layers
   I split the code into `app/main.py` (routes), `app/schemas.py` (request/response
   models) and `app/service.py` (availability and validation logic). I did this so
   problems are easy to troubleshoot and the code is easy to maintain: when a booking
   rule is wrong I look in one place, and route handlers stay thin. The trade-off is
  more files and a bit more boilerplate for a project this size, which I judged
  worthwhile.