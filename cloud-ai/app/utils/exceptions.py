class TrustExtractError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GeminiNotConfiguredError(TrustExtractError):
    def __init__(self) -> None:
        super().__init__(
            "Gemini is not configured. Set GEMINI_API_KEY and GEMINI_MODEL in cloud-ai/.env. "
            "Run python scripts/test_gemini_connection.py to list accessible models.",
            status_code=503,
        )


class PrivacyReviewRequiredError(TrustExtractError):
    def __init__(self) -> None:
        super().__init__(
            "Remote extraction requires privacy_review.status=approved. "
            "This is a user decision, not proof that the text is free of sensitive data.",
            status_code=403,
        )
