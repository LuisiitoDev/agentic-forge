"""Failures raised by intake delivery, from intake.cs:18 and 148-171."""


class IntakeError(Exception):
    """A delivery failure that Run and the test hook report as a handled error."""
