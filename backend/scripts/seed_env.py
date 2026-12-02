"""Read the values of a seed script from the environment.

The seed scripts never hold an email or a password: they take them from the environment, so that
no personal data and no password is in the repository.
"""

from collections.abc import Mapping, Sequence


class MissingEnvironmentError(RuntimeError):
    """Raised when a variable that a seed script needs is not set. It never carries a value."""

    def __init__(self, names: Sequence[str]) -> None:
        self.names = list(names)
        super().__init__("Missing environment variables: " + ", ".join(self.names))


def require_env(names: Sequence[str], environ: Mapping[str, str]) -> dict[str, str]:
    """Return the value of every variable in `names`, trimmed. Every missing one is reported."""
    values = {name: environ.get(name, "").strip() for name in names}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise MissingEnvironmentError(missing)
    return values
