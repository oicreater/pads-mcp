class PadsError(Exception):
    """A failure the agent can act on."""


class TransactionError(PadsError):
    """An edit was rejected and the previous design is still in place."""
