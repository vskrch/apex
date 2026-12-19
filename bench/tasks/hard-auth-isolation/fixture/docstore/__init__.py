class AuthError(Exception):
    """Raised when authentication or authorization fails."""


class NotFoundError(Exception):
    """Raised when a requested document does not exist in the caller's tenant."""
