
from fastapi import APIRouter, Depends,HTTPException,status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.schemas.call import CallWebhookRequest,CallWebhookResponse,CallWebhookErrorResponse
from app.services.call_service import process_call_webhook

router = APIRouter(
    prefix="/webhooks",
    tags=["Webhooks"]
)


@router.post("/calls",response_model=CallWebhookResponse,
responses = {
    400: {
        "model": CallWebhookErrorResponse,
        "description": "Duplicate event or invalid call state"
    },
    422: {
        "model": CallWebhookErrorResponse,
        "description": "Validation Error"
    }
}
)
async def receive_call_webhook(
    payload: CallWebhookRequest,
    db: AsyncSession = Depends(get_db)
):
    result = await process_call_webhook(db, payload)

    return result
