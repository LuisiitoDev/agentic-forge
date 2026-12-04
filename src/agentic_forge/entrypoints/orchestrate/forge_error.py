"""`ForgeError`, orchestrate.cs:60-61."""


class ForgeError(Exception):
    """An expected failure: a `gh` call that failed, or a value that cannot be read. Fail closed.

    `sealed class ForgeError(string message) : Exception(message)`, orchestrate.cs:61.
    """
