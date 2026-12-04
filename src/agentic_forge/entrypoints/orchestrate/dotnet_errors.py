"""The .NET exception types orchestrate.cs raises or catches (:1114-1115), under their .NET names.

`Orchestrator.Run` logs `[forge] error: <type name>: <message>`, so the class names here are the .NET type names
(`type(e).__name__` is what the log prints). The classes after `Win32Exception` are raised by the .NET base class
library in places orchestrate.cs does not catch: they stay uncaught, as in C#."""


class KeyNotFoundException(Exception):
    """`Required`, orchestrate.cs:299-300."""


class JsonException(Exception):
    """System.Text.Json refused a document, orchestrate.cs:397-401."""


class JsonReaderException(JsonException):
    """What `Utf8JsonReader` really throws for malformed text (an internal subclass of JsonException): the .NET
    type name that the log shows for a syntax error is `JsonReaderException` (probed on .NET 10)."""


class FormatException(Exception):
    """`int.Parse`, `double.Parse` and the FORGE_NOW check, orchestrate.cs:305, 960, 1080."""


class OverflowException(Exception):
    """`int.Parse` outside Int32, and `TimeSpan.FromSeconds` of a huge value, orchestrate.cs:305, 953."""


class IOException(Exception):
    """Part of the catch list of `Run`, orchestrate.cs:1115. Nothing in the orchestrator raises it."""


class Win32Exception(Exception):
    """`Process.Start` could not start `gh`, orchestrate.cs:343, 1115."""


class InvalidOperationException(Exception):
    """`JsonElement.GetString()` of a string with a lone surrogate, orchestrate.cs:391, 407. Not caught by `Run`."""


class ArgumentOutOfRangeException(Exception):
    """`DateTime.AddSeconds` out of range (orchestrate.cs:944) and `Thread.Sleep` above Int32.MaxValue milliseconds
    (orchestrate.cs:953). Not caught by `Run`."""
