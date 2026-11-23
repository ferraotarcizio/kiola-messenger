"""API routes of the Test Kit and its virtual phones (`/messaging/test-kit/**`).

Every route is admin only (`Security.permission("admin")` at router level, like the providers
routes). Callers with any other role, or without a valid token, get the standard 401
`permission` envelope. The institution id and the user id come from the JWT only, never from
the request. The routes are plain `def` (sync), like the rest of the module:
the reply route calls `kit_service.post_inbound`, which hands a coroutine to the server's event
loop with `anyio.from_thread.run` and therefore must run in a worker thread.

This file is named `kit_router` (no `test_` prefix) so that pytest never collects it.
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.jwt import CallerIdentity, get_member_identity
from app.core.security import Security
from app.db.session import get_db
from app.integrations.multi_providers.base import ProviderConfigurationError
from app.modules.messaging import kit_service, service
from app.modules.messaging.router import _error_message
from app.modules.messaging.schemas import (
    DeviceInfo,
    DeviceReplyRequest,
    DeviceReplyResponse,
    DeviceViewResponse,
    TestKitData,
    TestKitResponse,
)

# Full prefix, because this router is included by `api_router` (not by the messaging router).
# The paths do not overlap with the routes of `messaging/router.py`.
router = APIRouter(
    prefix="/messaging/test-kit",
    tags=["messaging-test-kit"],
    dependencies=[Security.permission("admin")],
)


def _failure_message(exc: Exception) -> str:
    """Message of a failed call.

    Expected business errors and an invalid provider configuration keep their own message.
    Anything else uses the generic envelope text of the module.
    """
    if isinstance(exc, ProviderConfigurationError):
        return str(exc)
    return _error_message(exc)


@router.post("/ensure", response_model=TestKitResponse)
def ensure_test_kit(
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> TestKitResponse:
    """Create (or adopt) the Test Kit of the caller's institution. Idempotent."""
    local = "test_kit_ensure"
    try:
        kit = kit_service.ensure_test_kit(db, identity.institution_id, identity.user_id)
        return TestKitResponse(
            success=True,
            message="Test Kit ready!",
            local=local,
            data=TestKitData(
                group_test_id=kit.group_test.id,
                group_test_2_id=kit.group_test_2.id,
                devices=[
                    DeviceInfo(id=device.id, contact_name=device.contact_name, phone=device.phone)
                    for device in kit.devices
                ],
            ),
        )
    except Exception as exc:
        return TestKitResponse(success=False, message=_failure_message(exc), local=local)


@router.get("/devices/{device_id}", response_model=DeviceViewResponse)
def get_device(
    device_id: str,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> DeviceViewResponse:
    """The threads of one virtual phone (`001` to `003`) with their latest messages."""
    local = "test_kit_device"
    try:
        view = kit_service.get_device_view(db, identity.institution_id, device_id)
        return DeviceViewResponse(
            success=True,
            message="Device retrieved successfully!",
            local=local,
            data=view,
        )
    except Exception as exc:
        return DeviceViewResponse(success=False, message=_failure_message(exc), local=local)


@router.post("/devices/{device_id}/reply", response_model=DeviceReplyResponse)
def reply_from_device(
    device_id: str,
    payload: DeviceReplyRequest,
    request: Request,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> DeviceReplyResponse:
    """Send a reply typed on a virtual phone through the signed Virtual inbound webhook.

    The webhook of the caller's institution (`/webhooks/sms/virtual/{institution_id}/inbound`)
    is called in-process. The institution id comes from the JWT.
    """
    local = "test_kit_reply"
    try:
        prepared = kit_service.prepare_device_reply(
            db, identity.institution_id, device_id, payload.sender_address, payload.body
        )
        # End the read transaction before the in-process call: the webhook uses its own session,
        # and this one must not hold a transaction (or locks) while it waits for the response.
        db.rollback()

        status_code, outcome = kit_service.post_inbound(
            request.app, identity.institution_id, prepared.raw, prepared.signature
        )
        if status_code != 200 or not outcome.get("success"):
            # The webhook text is not relayed: a 403 or 500 body is not meant for the operator.
            raise service.ReplyNotRecordedError()

        # Landing check: the message must be in the conversation of this contact and group.
        recorded = kit_service.get_recorded_reply(
            db, identity.institution_id, prepared.message_id, prepared.to, prepared.phone
        )
        if recorded is None:
            raise service.ReplyNotRecordedError()

        return DeviceReplyResponse(success=True, message="Reply sent.", local=local, data=recorded)
    except Exception as exc:
        return DeviceReplyResponse(success=False, message=_failure_message(exc), local=local)
