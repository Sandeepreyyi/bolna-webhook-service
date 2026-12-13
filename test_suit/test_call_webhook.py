
import pytest
from sqlalchemy import select,func
import asyncio
from app.models.call_records import CallRecord
from app.models.call_event_log import CallEventLog
from app.main import app

@pytest.mark.asyncio
async def test_normal_webhook_processing(client):

    payload = {
        "event_id": "evt_test_001",
        "call_id": "call_test_001",
        "status": "initiated",
        "timestamp": "2024-01-15T10:00:00Z",
        "metadata": {}
    }

    # Send webhook request
    response = await client.post(
        "/webhooks/calls",
        json=payload
    )

    # Verify API response
    assert response.status_code == 200

    response_data = response.json()

    assert response_data["event_id"] == "evt_test_001"
    assert response_data["call_id"] == "call_test_001"
    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Call status updated successfully"
    assert data["event_id"] == payload["event_id"]
    assert data["call_id"] == payload["call_id"]
    assert data["status"] == payload["status"]

    # Verify database records
    async with app.state.test_session_factory() as db:
        result = await db.execute(
            select(CallRecord).where(
                CallRecord.call_id == "call_test_001"
            )
        )
        call_record = result.scalar_one_or_none()

        assert call_record is not None
        assert call_record.status == "initiated"

        result = await db.execute(
            select(CallEventLog).where(
                CallEventLog.event_id == "evt_test_001"
            )
        )
        event_log = result.scalar_one_or_none()

        assert event_log is not None
        assert event_log.call_id == "call_test_001"
        assert event_log.status == "initiated"


@pytest.mark.asyncio
async def test_duplicate_webhook_event(client):

    payload = {
        "event_id": "evt_duplicate_001",
        "call_id": "call_duplicate_001",
        "status": "initiated",
        "timestamp": "2024-01-15T10:00:00Z",
        "metadata": {}
    }

    # First webhook request
    first_response = await client.post(
        "/webhooks/calls",
        json=payload
    )

    # Second webhook request with the same event_id
    second_response = await client.post(
        "/webhooks/calls",
        json=payload
    )

    # Verify first request
    assert first_response.status_code == 200

    first_data = first_response.json()

    assert first_data["message"] == "Call status updated successfully"
    assert first_data["event_id"] == payload["event_id"]
    assert first_data["call_id"] == payload["call_id"]
    assert first_data["status"] == payload["status"]
    assert "duplicate" not in first_data

    # Verify second request
    assert second_response.status_code == 400

    second_data = second_response.json()

    assert "message" in second_data
    assert "Duplicate event" in second_data["message"]

    # Verify database records
    async with app.state.test_session_factory() as db:

        # Check event count
        event_result = await db.execute(
            select(func.count())
            .select_from(CallEventLog)
            .where(
                CallEventLog.event_id == "evt_duplicate_001"
            )
        )

        event_count = event_result.scalar_one()

        assert event_count == 1

        # Check call record count
        call_result = await db.execute(
            select(func.count())
            .select_from(CallRecord)
            .where(
                CallRecord.call_id == "call_duplicate_001"
            )
        )

        call_count = call_result.scalar_one()

        assert call_count == 1


@pytest.mark.asyncio
async def test_out_of_order_webhook_events(client):

    # Newer event arrives first
    completed_payload = {
        "event_id": "evt_completed_001",
        "call_id": "call_order_001",
        "status": "completed",
        "timestamp": "2024-01-15T10:05:00Z",
        "metadata": {}
    }

    # Older event arrives later
    in_progress_payload = {
        "event_id": "evt_in_progress_001",
        "call_id": "call_order_001",
        "status": "in-progress",
        "timestamp": "2024-01-15T10:02:00Z",
        "metadata": {}
    }

    # Send newer event first
    first_response = await client.post(
        "/webhooks/calls",
        json=completed_payload
    )

    # Send older event afterward
    second_response = await client.post(
        "/webhooks/calls",
        json=in_progress_payload
    )

    # Verify both events were accepted
    assert first_response.status_code == 200
    assert second_response.status_code == 200

    # Verify current call state
    async with app.state.test_session_factory() as db:

        result = await db.execute(
            select(CallRecord).where(
                CallRecord.call_id == "call_order_001"
            )
        )

        call_record = result.scalar_one_or_none()

        assert call_record is not None
        assert call_record.status == "completed"
        assert call_record.latest_event_timestamp.isoformat().startswith(
            "2024-01-15T10:05:00"
        )

        # Verify both events are stored in event history
        event_result = await db.execute(
            select(func.count())
            .select_from(CallEventLog)
            .where(
                CallEventLog.call_id == "call_order_001"
            )
        )

        event_count = event_result.scalar_one()

        assert event_count == 2



@pytest.mark.asyncio
async def test_multiple_events_for_same_call(client):

    call_id = "call_multiple_001"

    events = [
        {
            "event_id": "evt_multiple_001",
            "call_id": call_id,
            "status": "initiated",
            "timestamp": "2024-01-15T10:00:00Z",
            "metadata": {}
        },
        {
            "event_id": "evt_multiple_002",
            "call_id": call_id,
            "status": "ringing",
            "timestamp": "2024-01-15T10:01:00Z",
            "metadata": {}
        },
        {
            "event_id": "evt_multiple_003",
            "call_id": call_id,
            "status": "in-progress",
            "timestamp": "2024-01-15T10:02:00Z",
            "metadata": {}
        },
        {
            "event_id": "evt_multiple_004",
            "call_id": call_id,
            "status": "completed",
            "timestamp": "2024-01-15T10:05:00Z",
            "metadata": {}
        }
    ]

    # Send all four webhook events
    for event in events:
        response = await client.post(
            "/webhooks/calls",
            json=event
        )

        assert response.status_code == 200
        assert "duplicate" not in response.json()

    # Verify database records
    async with app.state.test_session_factory() as db:

        # Verify only one call record exists
        call_result = await db.execute(
            select(func.count())
            .select_from(CallRecord)
            .where(CallRecord.call_id == call_id)
        )

        call_count = call_result.scalar_one()

        assert call_count == 1

        # Verify final call status
        result = await db.execute(
            select(CallRecord).where(
                CallRecord.call_id == call_id
            )
        )

        call_record = result.scalar_one()

        assert call_record.status == "completed"
        assert call_record.latest_event_timestamp.isoformat().startswith(
            "2024-01-15T10:05:00"
        )

        # Verify all four events are stored
        event_result = await db.execute(
            select(func.count())
            .select_from(CallEventLog)
            .where(CallEventLog.call_id == call_id)
        )

        event_count = event_result.scalar_one()

        assert event_count == 4



@pytest.mark.asyncio
async def test_concurrent_duplicate_webhook_events(client):

    payload = {
        "event_id": "evt_concurrent_001",
        "call_id": "call_concurrent_001",
        "status": "initiated",
        "timestamp": "2024-01-15T10:00:00Z",
        "metadata": {}
    }

    # Send two requests simultaneously
    first_response, second_response = await asyncio.gather(
        client.post("/webhooks/calls", json=payload),
        client.post("/webhooks/calls", json=payload)
    )

    # One request should succeed and the other should be rejected
    responses = [first_response, second_response]

    status_codes = sorted(
        response.status_code for response in responses
    )

    assert status_codes == [200, 400]

    # Verify successful response
    success_response = next(
        response for response in responses
        if response.status_code == 200
    )

    success_data = success_response.json()

    assert success_data["event_id"] == payload["event_id"]
    assert success_data["call_id"] == payload["call_id"]
    assert success_data["status"] == payload["status"]

    # Verify duplicate response
    duplicate_response = next(
        response for response in responses
        if response.status_code == 400
    )

    assert "message" in duplicate_response.json()
    assert "Duplicate event" in duplicate_response.json()["message"]

    # Verify only one event and one call record exist
    async with app.state.test_session_factory() as db:

        event_result = await db.execute(
            select(func.count())
            .select_from(CallEventLog)
            .where(
                CallEventLog.event_id == "evt_concurrent_001"
            )
        )

        event_count = event_result.scalar_one()

        call_result = await db.execute(
            select(func.count())
            .select_from(CallRecord)
            .where(
                CallRecord.call_id == "call_concurrent_001"
            )
        )

        call_count = call_result.scalar_one()

        assert event_count == 1
        assert call_count == 1


@pytest.mark.asyncio
async def test_webhook_missing_event_id(client):

    payload = {
        "call_id": "call_invalid_001",
        "status": "initiated",
        "timestamp": "2024-01-15T10:00:00Z",
        "metadata": {}
    }

    response = await client.post(
        "/webhooks/calls",
        json=payload
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_webhook_invalid_status(client):

    payload = {
        "event_id": "evt_invalid_002",
        "call_id": "call_invalid_002",
        "status": "unknown",
        "timestamp": "2024-01-15T10:00:00Z",
        "metadata": {}
    }

    response = await client.post(
        "/webhooks/calls",
        json=payload
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_webhook_missing_timestamp(client):

    payload = {
        "event_id": "evt_invalid_003",
        "call_id": "call_invalid_003",
        "status": "initiated",
        "metadata": {}
    }

    response = await client.post(
        "/webhooks/calls",
        json=payload
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_webhook_invalid_timestamp(client):

    payload = {
        "event_id": "evt_invalid_004",
        "call_id": "call_invalid_004",
        "status": "initiated",
        "timestamp": "not-a-valid-timestamp",
        "metadata": {}
    }

    response = await client.post(
        "/webhooks/calls",
        json=payload
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_webhook_empty_call_id(client):

    payload = {
        "event_id": "evt_invalid_005",
        "call_id": "",
        "status": "initiated",
        "timestamp": "2024-01-15T10:00:00Z",
        "metadata": {}
    }

    response = await client.post(
        "/webhooks/calls",
        json=payload
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_webhook_unexpected_field(client):

    payload = {
        "event_id": "evt_invalid_006",
        "call_id": "call_invalid_006",
        "status": "initiated",
        "timestamp": "2024-01-15T10:00:00Z",
        "metadata": {},
        "unexpected_field": "not allowed"
    }

    response = await client.post(
        "/webhooks/calls",
        json=payload
    )

    assert response.status_code == 422
