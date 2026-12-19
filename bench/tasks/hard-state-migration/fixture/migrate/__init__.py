class MigrationError(Exception):
    """Raised when a migration is invalid or violates ledger invariants."""
