"""Public local-agent error types."""


class AgentError(Exception):
    """Base class for local-agent failures."""


class AgentUnavailableError(AgentError):
    """Raised when the local agent cannot be reached."""


class AgentPermissionError(AgentError):
    """Raised when local runtime or peer permissions are unsafe."""


class AgentLockedError(AgentError):
    """Raised when a vault is not currently unlocked by the agent."""


class AgentUnlockError(AgentError):
    """Raised when a vault could not be unlocked."""


class AgentSecretNotFoundError(AgentError):
    """Raised when the requested secret is absent."""


class AgentResponseError(AgentError):
    """Raised when the agent returns an invalid or failed response."""
