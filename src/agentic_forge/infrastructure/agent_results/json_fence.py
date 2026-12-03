"""Find the single, exactly labelled JSON fence after a result heading."""

from collections.abc import Sequence

from agentic_forge.domain.text import DOTNET_WHITESPACE, dotnet_trim
from agentic_forge.infrastructure.agent_results.json_fence_extraction import JsonFenceExtraction


def extract_json_fence(lines: Sequence[str]) -> JsonFenceExtraction:
    count = 0
    content: list[str] = []
    closing_line = -1
    open_label: str | None = None
    open_json = False
    for index in range(1, len(lines)):
        line = _trim_end(lines[index])
        if open_label is None:
            if line.startswith("```"):
                open_label = dotnet_trim(line[3:])
                open_json = open_label == "json"
                if open_json:
                    count += 1
        elif line == "```":
            if open_json and count == 1:
                closing_line = index
            open_label = None
            open_json = False
        elif open_json and count == 1:
            content.append(lines[index])
    if open_label is not None:
        return JsonFenceExtraction.failed("unclosed-fence", "A code fence is never closed.")
    if count == 0:
        return JsonFenceExtraction.failed("no-json-fence", "The comment has no json fence after the heading.")
    if count > 1:
        return JsonFenceExtraction.failed("multiple-json-fences", "The comment has more than one json fence.")
    return JsonFenceExtraction.found("\n".join(content), closing_line)


def _trim_end(value: str) -> str:
    end = len(value)
    while end > 0 and value[end - 1] in DOTNET_WHITESPACE:
        end -= 1
    return value[:end]
