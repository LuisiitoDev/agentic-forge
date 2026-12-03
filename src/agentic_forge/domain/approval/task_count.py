"""Task count comparison from Approval/TaskCount.cs:5-35."""


def is_positive(text: str | None) -> bool:
    """Return whether text is a nonzero ASCII digit string, as TaskCount.cs:10-34 specifies."""
    if text is None or text == "":
        return False
    return all("0" <= character <= "9" for character in text) and any(character != "0" for character in text)
