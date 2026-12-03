"""Duplicate JSON property detection, including nested objects and arrays."""

from typing import Any


class ObjectPairs(list[tuple[str, Any]]):
    """Object-pairs marker preserved by the JSON parser."""


def find_duplicates(value: Any, where: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(value, ObjectPairs):
        order: list[str] = []
        last: dict[str, Any] = {}
        for name, child in value:
            if name in last:
                found.append(f"{where}/{name}")
            else:
                order.append(name)
            last[name] = child
        for name in order:
            found.extend(find_duplicates(last[name], f"{where}/{name}"))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(find_duplicates(item, f"{where}/{index}"))
    return found
