"""Virtual SMS gateway: accepts and delivers every message at once, no network."""

import uuid

from app.integrations.sms.base import SendResult


def new_message_id() -> str:
    """Return a gateway message id: "VG" followed by 32 lowercase hex characters."""
    return "VG" + uuid.uuid4().hex


class VirtualGateway:
    """Gateway that never fails and reports every message as delivered."""

    def send(
        self,
        to: str,
        from_: str | None,
        body: str,
        group_id: uuid.UUID | None,
    ) -> SendResult:
        return SendResult(message_id=new_message_id(), delivered=True)
