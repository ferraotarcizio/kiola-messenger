"""Select the SMS gateway from the environment."""

import os

from app.integrations.sms.base import GatewayConfigurationError, SmsGateway
from app.integrations.sms.virtual import VirtualGateway


def get_gateway() -> SmsGateway:
    """Return the gateway named by SMS_GATEWAY, read at call time.

    An unset or blank value means "virtual". Any unsupported value raises
    GatewayConfigurationError.
    """
    value = (os.getenv("SMS_GATEWAY") or "").strip().lower() or "virtual"
    if value == "virtual":
        return VirtualGateway()
    raise GatewayConfigurationError(f"Unsupported SMS gateway: {value!r}.")
