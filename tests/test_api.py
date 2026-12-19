import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

# --------------------------------------------------
# PostgreSQL TEST DATABASE CONFIGURATION
# --------------------------------------------------

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/Clinc_test"
)

# Prevent tests from accidentally using the main database
if TEST_DATABASE_URL.rsplit("/", 1)[-1] != "Clinc_test":
    raise RuntimeError(
        "Tests must use the Clinc_test database"
    )

# Must be configured before importing app modules
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from app.main import app
from app.database import Base, engine


# --------------------------------------------------
# TEST CLIENT
# --------------------------------------------------

@pytest.fixture
def client():

    # Remove tables from the TEST database only
    Base.metadata.drop_all(engine)

    # TestClient starts the FastAPI lifespan,
    # which creates tables and seeds demo data.
    with TestClient(app) as c:
        yield c


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def next_slot():

    local = datetime.now(
        ZoneInfo("Africa/Nairobi")
    ) + timedelta(days=3)

    # Skip weekends
    while local.weekday() >= 5:
        local += timedelta(days=1)

    return local.replace(
        hour=9,
        minute=0,
        second=0,
        microsecond=0
    ).isoformat()


def slot_to_utc(slot):

    return datetime.fromisoformat(
        slot
    ).astimezone(
        timezone.utc
    ).isoformat()


# --------------------------------------------------
# TEST 1: BOOK, CANCEL AND REBOOK
# --------------------------------------------------

def test_book_cancel_rebook(client):

    slot = next_slot()

    payload = {
        "doctor_id": 1,
        "patient_id": 1,
        "starts_at": slot
    }

    # Book appointment
    response = client.post(
        "/appointments",
        json=payload
    )

    assert response.status_code == 201, response.text

    appointment_id = response.json()["id"]

    # Prevent double booking
    response = client.post(
        "/appointments",
        json={
            **payload,
            "patient_id": 2
        }
    )

    assert response.status_code == 409

    # Verify booked slot is unavailable
    response = client.get(
        "/doctors/1/availability",
        params={"date": slot[:10]}
    )

    assert response.status_code == 200

    assert slot_to_utc(slot) not in (
        response.json()["available_slots"]
    )

    # Cancel appointment
    response = client.patch(
        f"/appointments/{appointment_id}/cancel",
        json={
            "reason": "Schedule changed"
        }
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"

    # Prevent cancelling twice
    response = client.patch(
        f"/appointments/{appointment_id}/cancel",
        json={
            "reason": "Again"
        }
    )

    assert response.status_code == 409

    # Another patient can book the released slot
    response = client.post(
        "/appointments",
        json={
            **payload,
            "patient_id": 2
        }
    )

    assert response.status_code == 201


# --------------------------------------------------
# TEST 2: RESCHEDULE APPOINTMENT
# --------------------------------------------------

def test_reschedule_releases_old_slot(client):

    slot = next_slot()

    new_slot = (
        datetime.fromisoformat(slot)
        + timedelta(minutes=30)
    ).isoformat()

    # Create appointment
    response = client.post(
        "/appointments",
        json={
            "doctor_id": 1,
            "patient_id": 1,
            "starts_at": slot
        }
    )

    assert response.status_code == 201

    appointment_id = response.json()["id"]

    # Reschedule appointment
    response = client.patch(
        f"/appointments/{appointment_id}/reschedule",
        json={
            "starts_at": new_slot
        }
    )

    assert response.status_code == 200

    # Original slot becomes available
    response = client.post(
        "/appointments",
        json={
            "doctor_id": 1,
            "patient_id": 2,
            "starts_at": slot
        }
    )

    assert response.status_code == 201

    # Cannot reschedule to occupied slot
    response = client.patch(
        f"/appointments/{appointment_id}/reschedule",
        json={
            "starts_at": slot
        }
    )

    assert response.status_code == 409

    # Cancel appointment
    response = client.patch(
        f"/appointments/{appointment_id}/cancel",
        json={
            "reason": "Cannot attend"
        }
    )

    assert response.status_code == 200

    # Cannot reschedule cancelled appointment
    response = client.patch(
        f"/appointments/{appointment_id}/reschedule",
        json={
            "starts_at": new_slot
        }
    )

    assert response.status_code == 409


# --------------------------------------------------
# TEST 3: VALIDATION
# --------------------------------------------------

def test_validation(client):

    # Reject past appointment
    response = client.post(
        "/appointments",
        json={
            "doctor_id": 1,
            "patient_id": 1,
            "starts_at": "2020-01-01T09:00:00+03:00"
        }
    )

    assert response.status_code == 422

    # Reject appointment outside working hours
    response = client.post(
        "/appointments",
        json={
            "doctor_id": 1,
            "patient_id": 1,
            "starts_at": next_slot().replace(
                "09:00", "18:00"
            )
        }
    )

    assert response.status_code == 422

    # Reject timestamp without timezone
    response = client.post(
        "/appointments",
        json={
            "doctor_id": 1,
            "patient_id": 1,
            "starts_at": next_slot().split("+")[0]
        }
    )

    assert response.status_code == 422

    # Reject nonexistent doctor
    response = client.get(
        "/doctors/999/availability",
        params={
            "date": next_slot()[:10]
        }
    )

    assert response.status_code == 404