"""Schema constants and errors for the layered config package."""

KINDS = ("str", "int", "bool", "json")


class ConfigError(ValueError):
    """Raised when configuration data or schema is invalid."""
