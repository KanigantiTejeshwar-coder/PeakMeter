"""Structured validation errors for PeakMeter API and engine."""


class ValidationError(ValueError):
    """ValueError subclass carrying a consistent API error shape."""

    def __init__(self, code: str, message: str, field: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.field = field

    def to_dict(self) -> dict:
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "field": self.field,
            }
        }

