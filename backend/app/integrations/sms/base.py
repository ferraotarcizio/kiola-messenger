"""Provider-neutral SMS gateway contract."""

import uuid
from dataclasses import dataclass
from typing import Protocol


class GatewayError(Exception):
    """Raised when a gateway fails to send a message."""


class GatewayConfigurationError(RuntimeError):
    """Raised when a gateway setting is missing or invalid."""


@dataclass(frozen=True)
class SendResult:
    """Outcome of an accepted send."""

    message_id: str
    # True: the final state is known now. False: the message stays SENT.
    delivered: bool


class SmsGateway(Protocol):
    """Interface every SMS gateway implements."""

    def send(
        self,
        to: str,
        from_: str | None,
        body: str,
        group_id: uuid.UUID | None,
    ) -> SendResult:
        """Send one SMS.

        ``group_id`` is internal metadata and must never go on the wire, because
        real gateways cannot echo it on inbound SMS. ``from_`` is ``None`` for a
        group without a sender address. Raises ``GatewayError`` on failure.
        """
        ...
