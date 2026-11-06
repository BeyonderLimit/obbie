"""Obbie exception hierarchy.

Ordinary operational errors must not crash the assistant; they are wrapped in
these exceptions, handled by the engine, and returned as standardized results.
"""


class ObbieError(Exception):
    """Base class for all Obbie errors."""


class ConfigurationError(ObbieError):
    """Configuration file missing, unreadable, or invalid."""


class IntentError(ObbieError):
    """Intent definition or routing problem."""


class UnknownIntentError(IntentError):
    """Intent id not present in the registry."""


class IntentValidationError(IntentError):
    """Intent contract or slot validation failure."""


class NoMatchError(IntentError):
    """No deterministic intent matched the input."""

    def __init__(self, message: str = "NO_MATCH", candidates: list | None = None):
        super().__init__(message)
        self.candidates = candidates or []


class PermissionDeniedError(ObbieError):
    """Permission manager refused the action."""


class ExecutionError(ObbieError):
    """Handler or subprocess failed during execution."""


class HandlerTimeoutError(ExecutionError):
    """Handler exceeded its execution timeout."""
