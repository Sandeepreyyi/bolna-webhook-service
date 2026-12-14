
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.models.call_records import CallRecord
from app.schemas.call import CallResponse, CallWebhookErrorResponse

router = APIRouter(prefix="/calls",tags=["Calls"])


@router.get("/{call_id}",response_model=CallResponse, responses = {
        400: {
            "model": CallWebhookErrorResponse,
            "description": "Bad Request"
        },
        404: {
            "model": CallWebhookErrorResponse,
            "description": "Call not found"
        },
})
async def get_call_status(
    call_id: str,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(CallRecord).where(
            CallRecord.call_id == call_id
        )
    )

    call_record = result.scalar_one_or_none()

    if call_record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Call not found"
        )

    return call_record
