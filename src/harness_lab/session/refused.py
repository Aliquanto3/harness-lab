"""The refusal the session raises when an intention cannot be taken now (`AppSession`'s,
re-exported there): its reason, a `Message` or a text, is what the page shows."""

from __future__ import annotations


class SendRefused(Exception):
    def __init__(self, reason_text: str) -> None:
        super().__init__(reason_text)
        self.reason_text = reason_text
