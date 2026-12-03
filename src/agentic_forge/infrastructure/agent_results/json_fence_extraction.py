"""Result of locating and extracting one JSON fence."""

from dataclasses import dataclass


@dataclass(frozen=True)
class JsonFenceExtraction:
    text: str | None
    closing_line: int
    code: str | None
    message: str | None

    @property
    def is_found(self) -> bool:
        return self.text is not None

    @staticmethod
    def found(text: str, closing_line: int) -> "JsonFenceExtraction":
        return JsonFenceExtraction(text, closing_line, None, None)

    @staticmethod
    def failed(code: str, message: str) -> "JsonFenceExtraction":
        return JsonFenceExtraction(None, -1, code, message)
