
import pytest


@pytest.mark.asyncio
async def test_get_existing_call(client):

    # Create a call using the webhook API
    payload = {
        "event_id": "evt_get_001",
        "call_id": "call_get_001",
        "status": "completed",
        "timestamp": "2024-01-15T10:05:00Z",
        "metadata": {}
    }

    webhook_response = await client.post(
        "/webhooks/calls",
        json=payload
    )

    assert webhook_response.status_code == 200

    # Fetch the current call status
    response = await client.get("/calls/call_get_001")

    assert response.status_code == 200

    response_data = response.json()

    assert response_data["call_id"] == "call_get_001"
    assert response_data["status"] == "completed"
    assert response_data["latest_event_timestamp"].startswith(
        "2024-01-15T10:05:00"
    )


@pytest.mark.asyncio
async def test_get_nonexistent_call(client):

    response = await client.get("/calls/call_not_found_001")

    assert response.status_code == 404

    assert response.json()["message"] == "Call not found"

