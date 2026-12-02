#!/usr/bin/env python3
"""Validates a JSON payload against an engine contract: the Python twin of src/AgenticForge.Domain/Contracts (ADR-0047).

It reads the same schema files the .NET Domain embeds and implements the same JSON Schema subset, with the same
rules: a keyword outside the subset is refused when the schema is read (never ignored, so no constraint is silently
dropped), an unsupported `contractVersion` is refused before the schema is consulted, a duplicate field is an error,
and the error codes and JSON Pointer locations are the Domain's. A valid payload is a claim about shape, not
permission to do anything (AGENTS.md invariant 3).

Python, standard library only. Used by result_block.py, which deliver.py calls for a result in the JSON protocol (ADR-0047).
"""
import json
import os
import re
from collections import namedtuple

SUPPORTED_VERSION = "1.0"
SCHEMA_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..",
                                          "src", "AgenticForge.Domain", "Contracts", "Schemas"))
_ANNOTATIONS = {"$schema", "$id", "title", "description", "$comment"}
_TYPE_NAMES = {"object", "array", "string", "integer", "number", "boolean", "null"}
_INT64 = (-(2 ** 63), 2 ** 63 - 1)

ContractError = namedtuple("ContractError", "location code message")


class _Object(dict):
    """A parsed JSON object that remembers the names that appeared more than once (dict keeps only the last value)."""

    def __init__(self, pairs):
        super().__init__()
        self.duplicates = []
        for name, value in pairs:
            if name in self:
                self.duplicates.append(name)
            self[name] = value


def _refuse_constant(name):
    raise ValueError(f"{name} is not valid JSON")


def _parse(text):
    """The parsed value, or raises ValueError (not JSON, NaN or Infinity, nested too deep)."""
    try:
        return json.loads(text, object_pairs_hook=_Object, parse_constant=_refuse_constant)
    except RecursionError as e:
        raise ValueError("nested too deep") from e


# ---------------------------------------------------------------- the schema subset
def check_supported(schema, where="#"):
    """Raises ValueError when the schema uses a keyword or form outside the subset."""
    if not isinstance(schema, dict):
        raise ValueError(f"{where}: a schema must be a JSON object.")
    for keyword, value in schema.items():
        if keyword in _ANNOTATIONS:
            continue
        check = _CHECKS.get(keyword)
        if check is None:
            raise ValueError(f"{where}: keyword '{keyword}' is not supported by the contract validator.")
        check(where, keyword, value)


def _unsupported(where, keyword, requirement):
    return ValueError(f"{where}: keyword '{keyword}' {requirement}.")


def _is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _check_type(where, keyword, value):
    if not isinstance(value, str) or value not in _TYPE_NAMES:
        raise _unsupported(where, keyword, "must be one JSON type name")


def _check_any(where, keyword, value):
    return None


def _check_array(where, keyword, value):
    if not isinstance(value, list):
        raise _unsupported(where, keyword, "must be an array")


def _check_all_of(where, keyword, value):
    _check_array(where, keyword, value)
    for index, sub in enumerate(value):
        check_supported(sub, f"{where}/allOf/{index}")


def _check_required(where, keyword, value):
    _check_array(where, keyword, value)
    if any(not isinstance(item, str) for item in value):
        raise _unsupported(where, keyword, "must list strings")


def _check_pattern(where, keyword, value):
    if not isinstance(value, str):
        raise _unsupported(where, keyword, "must be a string")
    try:
        re.compile(_ecma(value))
    except re.error as e:
        raise _unsupported(where, keyword, "is not a valid regular expression") from e


def _check_non_negative_integer(where, keyword, value):
    if not _is_integer(value) or value < 0 or value > 2 ** 31 - 1:
        raise _unsupported(where, keyword, "must be a non-negative integer")


def _check_number(where, keyword, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _unsupported(where, keyword, "must be a number")


def _check_boolean(where, keyword, value):
    if not isinstance(value, bool):
        raise _unsupported(where, keyword, "must be true or false (subschemas are not supported)")


def _check_properties(where, keyword, value):
    if not isinstance(value, dict):
        raise _unsupported(where, keyword, "must be an object of subschemas")
    for name, sub in value.items():
        check_supported(sub, f"{where}/properties/{_escape(name)}")


def _check_subschema(where, keyword, value):
    check_supported(value, f"{where}/{keyword}")


_CHECKS = {
    "type": _check_type, "const": _check_any, "enum": _check_array, "pattern": _check_pattern,
    "minLength": _check_non_negative_integer, "minItems": _check_non_negative_integer, "minimum": _check_number,
    "required": _check_required, "properties": _check_properties, "additionalProperties": _check_boolean,
    "items": _check_subschema, "allOf": _check_all_of, "if": _check_subschema, "then": _check_subschema,
}


def _ecma(pattern):
    """ECMA-262 `$` matches only at the end of the input; Python's also matches before a final newline. Rewrite each `$`
    outside a character class to `\\Z`, as the Domain does for .NET (EcmaPattern.cs)."""
    out, in_class, i = [], False, 0
    while i < len(pattern):
        c = pattern[i]
        if c == "\\" and i + 1 < len(pattern):
            out.append(c + pattern[i + 1])
            i += 2
            continue
        if in_class:
            in_class = c != "]"
            out.append(c)
        else:
            if c == "[":
                in_class = True
            out.append("\\Z" if c == "$" else c)
        i += 1
    return "".join(out)


def _escape(name):
    return name.replace("~", "~0").replace("/", "~1")


def _child(pointer, name):
    return f"{pointer}/{_escape(name)}"


# ---------------------------------------------------------------- evaluating an instance
def _matches_type(type_name, value):
    if type_name == "object":
        return isinstance(value, dict)
    if type_name == "array":
        return isinstance(value, list)
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "boolean":
        return isinstance(value, bool)
    if type_name == "null":
        return value is None
    if type_name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if type_name == "integer":
        return _is_integer(value) and _INT64[0] <= value <= _INT64[1]
    return False


def _json_equals(expected, actual):
    """Same kind and same value. 1 and 1.0 differ, true and 1 differ."""
    if isinstance(expected, bool) or isinstance(actual, bool):
        return isinstance(expected, bool) and isinstance(actual, bool) and expected == actual
    if type(expected) is not type(actual):
        return False
    if isinstance(expected, dict):
        return expected.keys() == actual.keys() and all(_json_equals(v, actual[k]) for k, v in expected.items())
    if isinstance(expected, list):
        return len(expected) == len(actual) and all(_json_equals(a, b) for a, b in zip(expected, actual))
    return expected == actual


def evaluate(schema, instance, pointer, errors):
    """Appends one ContractError per failed constraint, with JSON Pointers into the instance."""
    type_name = schema.get("type")
    if type_name is not None and not _matches_type(type_name, instance):
        errors.append(ContractError(pointer, "type", f"Expected a {type_name}."))
        return
    if "const" in schema and not _json_equals(schema["const"], instance):
        errors.append(ContractError(pointer, "const", f"Must be {json.dumps(schema['const'])}."))
    if "enum" in schema and not any(_json_equals(option, instance) for option in schema["enum"]):
        errors.append(ContractError(pointer, "enum", "Must be one of " + ", ".join(json.dumps(o) for o in schema["enum"]) + "."))
    if isinstance(instance, str):
        _evaluate_string(schema, instance, pointer, errors)
    elif isinstance(instance, bool):
        pass
    elif isinstance(instance, (int, float)):
        _evaluate_number(schema, instance, pointer, errors)
    elif isinstance(instance, list):
        _evaluate_array(schema, instance, pointer, errors)
    elif isinstance(instance, dict):
        _evaluate_object(schema, instance, pointer, errors)
    for sub in schema.get("allOf", []):
        evaluate(sub, instance, pointer, errors)
    if "if" in schema:
        probe = []
        evaluate(schema["if"], instance, pointer, probe)
        if not probe and "then" in schema:
            evaluate(schema["then"], instance, pointer, errors)


def _evaluate_string(schema, text, pointer, errors):
    if "pattern" in schema and re.search(_ecma(schema["pattern"]), text) is None:
        errors.append(ContractError(pointer, "pattern", f"Must match {schema['pattern']}."))
    if "minLength" in schema and len(text) < schema["minLength"]:
        errors.append(ContractError(pointer, "minLength", f"Must not be shorter than {schema['minLength']} character(s)."))


def _evaluate_number(schema, number, pointer, errors):
    if "minimum" in schema and number < schema["minimum"]:
        errors.append(ContractError(pointer, "minimum", f"Must be at least {schema['minimum']}."))


def _evaluate_array(schema, items, pointer, errors):
    if "minItems" in schema and len(items) < schema["minItems"]:
        errors.append(ContractError(pointer, "minItems", f"Must have at least {schema['minItems']} item(s)."))
    if "items" in schema:
        for index, item in enumerate(items):
            evaluate(schema["items"], item, f"{pointer}/{index}", errors)


def _evaluate_object(schema, obj, pointer, errors):
    for name in getattr(obj, "duplicates", []):
        errors.append(ContractError(_child(pointer, name), "duplicate", f"The field '{name}' appears more than once."))
    for name in schema.get("required", []):
        if name not in obj:
            errors.append(ContractError(pointer, "required", f"Missing the required field '{name}'."))
    declared = schema.get("properties")
    for name, sub in (declared or {}).items():
        if name in obj:
            evaluate(sub, obj[name], _child(pointer, name), errors)
    if schema.get("additionalProperties") is False:
        for name in obj:
            if declared is None or name not in declared:
                errors.append(ContractError(_child(pointer, name), "additionalProperties", f"Unexpected field '{name}'."))


# ---------------------------------------------------------------- a contract
class Contract:
    """One versioned payload contract: a schema id, its JSON Schema and the one supported `contractVersion`."""

    def __init__(self, schema_id, schema_text):
        schema = json.loads(schema_text)
        check_supported(schema)
        if schema.get("$id") != schema_id:
            raise ValueError(f"The schema's $id must be '{schema_id}'.")
        self.schema_id = schema_id
        self._schema = schema

    def validate(self, text):
        """The list of ContractError; empty when the payload is valid. An unsupported contractVersion is the only
        reason reported for it: the payload is never guessed at under another version's rules."""
        try:
            root = _parse(text)
        except ValueError:
            return [ContractError("", "invalid-json", "The payload is not valid JSON.")]
        if isinstance(root, dict) and "contractVersion" in root:
            version = root["contractVersion"]
            if not (isinstance(version, str) and version == SUPPORTED_VERSION):
                return [ContractError("/contractVersion", "unsupported-version",
                                      f"Contract version {json.dumps(version)} is not supported. This reader supports {SUPPORTED_VERSION}.")]
        errors = []
        evaluate(self._schema, root, "", errors)
        # The same constraint can be reached through allOf and if/then; each distinct reason is reported once, in order
        # (the Domain's ContractValidation does the same).
        return list(dict.fromkeys(errors))


def _load(file_name, schema_id):
    with open(os.path.join(SCHEMA_DIR, file_name), encoding="utf-8") as f:
        return Contract(schema_id, f.read())


def agent_result_v1():
    return _load("agent-result.v1.schema.json", "agentic-forge/agent-result/1")


def change_set_v1():
    return _load("change-set.v1.schema.json", "agentic-forge/change-set/1")
