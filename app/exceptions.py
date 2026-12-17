from typing import Literal

ErrorCode = Literal[
    "forbidden",
    "not_found",
    "invalid_request",
    "needs_clarification",
]


class ToolError(Exception):
    """Base exception for all structured tool errors."""

    def __init__(self, code: ErrorCode, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class ForbiddenError(ToolError):
    def __init__(self, message: str = "You are not authorized to perform this action.") -> None:
        super().__init__("forbidden", message)


class NotFoundError(ToolError):
    def __init__(self, message: str = "Requested resource was not found.") -> None:
        super().__init__("not_found", message)


class InvalidRequestError(ToolError):
    def __init__(self, message: str = "Invalid request parameters.") -> None:
        super().__init__("invalid_request", message)


class NeedsClarificationError(ToolError):
    def __init__(self, message: str = "Additional clarification is required.") -> None:
        super().__init__("needs_clarification", message)
