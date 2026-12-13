
from sqlalchemy import select
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from app.models.call_event_log import CallEventLog
from app.models.call_records import CallRecord
from app.schemas.call import CallWebhookRequest


TERMINAL_STATUSES = {"completed", "failed"}

ALLOWED_TRANSITIONS = {
    "initiated": {"ringing", "in-progress", "completed", "failed"},
    "ringing": {"in-progress", "completed", "failed"},
    "in-progress": {"completed", "failed"},
    "completed": set(),
    "failed": set(),
}


def is_valid_transition(current_status: str, new_status: str) -> bool:

    if current_status == new_status:
        return True

    return new_status in ALLOWED_TRANSITIONS.get(current_status, set())


async def process_call_webhook(
    db: AsyncSession,
    payload: CallWebhookRequest
):
    try:
        async with db.begin():

            # 1. Check whether this event was already processed
            result = await db.execute(
                select(CallEventLog).where(
                    CallEventLog.event_id == payload.event_id
                )
            )

            existing_event = result.scalar_one_or_none()

            if existing_event:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "This webhook event has already been processed. "
                        "Duplicate event submissions are not allowed."
                    )
                )

            # 2. Find the existing call record
            result = await db.execute(
                select(CallRecord).where(
                    CallRecord.call_id == payload.call_id
                )
            )

            call_record = result.scalar_one_or_none()

            # 3. Create a call record if it doesn't exist
            if call_record is None:

                call_record = CallRecord(
                    call_id=payload.call_id,
                    status=payload.status.value,
                    latest_event_timestamp=payload.timestamp
                )

                db.add(call_record)
                await db.flush()

            else:

                # 4. Validate the incoming event against the current state
                if payload.timestamp > call_record.latest_event_timestamp:

                    if not is_valid_transition(
                        call_record.status,
                        payload.status.value
                    ):
                        if call_record.status in TERMINAL_STATUSES:
                            error_message = (
                                f"This call has already been {call_record.status}. "
                                "Its status cannot be changed by subsequent "
                                "webhook events."
                            )
                        else:
                            error_message = (
                                f"Invalid call status transition from "
                                f"{call_record.status} to {payload.status.value}."
                            )

                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=error_message
                        )

            # 5. Insert the event into the event log
            event_log = CallEventLog(
                event_id=payload.event_id,
                call_id=payload.call_id,
                status=payload.status.value,
                event_timestamp=payload.timestamp,
                event_metadata=payload.metadata
            )

            db.add(event_log)
            await db.flush()

            # 6. Update the current call state
            if payload.timestamp > call_record.latest_event_timestamp:

                call_record.status = payload.status.value
                call_record.latest_event_timestamp = payload.timestamp

                await db.flush()

        return {
            "message": "Call status updated successfully",
            "event_id": payload.event_id,
            "call_id": payload.call_id,
            "status": call_record.status,

        }

    except IntegrityError:

        # Roll back the failed transaction
        await db.rollback()

        # Check whether another request inserted this event
        result = await db.execute(
            select(CallEventLog).where(
                CallEventLog.event_id == payload.event_id
            )
        )

        existing_event = result.scalar_one_or_none()

        if existing_event:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "This webhook event has already been processed. "
                    "Duplicate event submissions are not allowed."
                )
            )

        raise
