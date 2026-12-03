#!/usr/bin/env python3
"""The Python contract validator (ADR-0047 step 2a): the same verdicts as the .NET Domain validator on the shared
example fixtures, and the rules that matter for a payload an agent wrote."""
import glob
import json
import os
import re
import sys
import unittest

from harness import FORGE, ROOT

sys.path.insert(0, os.path.join(ROOT, "src"))
from agentic_forge.domain.contracts import contract  # noqa: E402

EXAMPLES = os.path.join(ROOT, "tests", "AgenticForge.UnitTest", "Fixtures", "examples")
COMMENTS = os.path.join(ROOT, "tests", "AgenticForge.IntegrationTest", "Fixtures", "result-comments")
RESULT = contract.agent_result_v1()
CHANGES = contract.change_set_v1()


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def codes(errors):
    return sorted((e.location, e.code) for e in errors)


def result(**changes):
    base = {"schema": "agentic-forge/agent-result/1", "contractVersion": "1.0", "agent": "reviewer",
            "status": "pass", "body": "text"}
    base.update(changes)
    return json.dumps(base)


class SharedExamples(unittest.TestCase):
    """tests/AgenticForge.UnitTest/Fixtures/examples is the corpus of the .NET tests; the verdicts must be the same."""

    def check(self, name, validator):
        valid = sorted(glob.glob(os.path.join(EXAMPLES, name, "valid", "*.json")))
        invalid = sorted(glob.glob(os.path.join(EXAMPLES, name, "invalid", "*.json")))
        self.assertTrue(valid and invalid, f"no examples found for {name}")
        for path in valid:
            self.assertEqual(validator.validate(read(path)), [], os.path.basename(path))
        for path in invalid:
            self.assertNotEqual(validator.validate(read(path)), [], f"{os.path.basename(path)} was accepted")

    def test_agent_result_examples(self):
        self.check("agent-result", RESULT)

    def test_change_set_examples(self):
        self.check("change-set", CHANGES)


class ResultCommentExamples(unittest.TestCase):
    """The ADR-0047 comments: the JSON fence, completed with schema, agent and body, is judged like the .NET test does."""

    @staticmethod
    def payload(text):
        heading = re.match(r"## (BA|Planner|Coder|Reviewer) result: ", text).group(1).lower()
        block = re.search(r"```json\n(.*?)\n```", text, re.S).group(1)
        body = text[text.rindex("```") + 3:].strip()
        fields = json.loads(block)
        return json.dumps({"schema": "agentic-forge/agent-result/1", "agent": heading, "body": body, **fields})

    def test_valid_comments_are_accepted(self):
        paths = sorted(glob.glob(os.path.join(COMMENTS, "valid", "*.md")))
        self.assertTrue(paths)
        for path in paths:
            self.assertEqual(RESULT.validate(self.payload(read(path))), [], os.path.basename(path))

    def test_invalid_comments_are_refused(self):
        paths = sorted(glob.glob(os.path.join(COMMENTS, "invalid", "*.md")))
        self.assertTrue(paths)
        for path in paths:
            self.assertNotEqual(RESULT.validate(self.payload(read(path))), [], f"{os.path.basename(path)} was accepted")


class Verdicts(unittest.TestCase):
    def test_a_valid_result_has_no_errors(self):
        self.assertEqual(RESULT.validate(result()), [])

    def test_unknown_field_is_refused_at_its_pointer(self):
        self.assertEqual(codes(RESULT.validate(result(labels=["x"]))), [("/labels", "additionalProperties")])

    def test_unsupported_version_is_the_only_reason(self):
        errors = RESULT.validate(result(contractVersion="2.0", labels=["x"], status="nope"))
        self.assertEqual(codes(errors), [("/contractVersion", "unsupported-version")])
        self.assertEqual(codes(RESULT.validate(result(contractVersion=1))), [("/contractVersion", "unsupported-version")])

    def test_not_json_is_refused(self):
        for text in ("", "not json", "{", "[1,", "{'a': 1}", '{"a": NaN}', '{"a": Infinity}'):
            self.assertEqual(codes(RESULT.validate(text)), [("", "invalid-json")], repr(text))

    def test_deeply_nested_json_is_refused_not_a_crash(self):
        self.assertEqual(codes(RESULT.validate("[" * 100000 + "]" * 100000)), [("", "invalid-json")])

    def test_a_duplicate_field_is_an_error(self):
        text = ('{"schema":"agentic-forge/agent-result/1","contractVersion":"1.0","agent":"ba","status":"complete",'
                '"status":"blocked","body":"b"}')
        self.assertEqual(codes(RESULT.validate(text)), [("/status", "duplicate")])

    def test_a_top_level_value_that_is_not_an_object_is_a_type_error(self):
        self.assertEqual(codes(RESULT.validate("[]")), [("", "type")])
        self.assertEqual(codes(RESULT.validate('"x"')), [("", "type")])

    def test_status_must_belong_to_the_role(self):
        self.assertEqual(codes(RESULT.validate(result(agent="coder", status="pass"))), [("/status", "enum")])
        self.assertEqual(codes(RESULT.validate(result(agent="ba", status="ready-for-review"))), [("/status", "enum")])

    def test_a_ready_plan_needs_paths(self):
        plan = dict(agent="planner", status="ready-for-review", tasks={"app": 1})
        self.assertEqual(codes(RESULT.validate(result(**plan))), [("", "required")])
        self.assertEqual(codes(RESULT.validate(result(paths=[], **plan))), [("/paths", "minItems")])
        self.assertEqual(RESULT.validate(result(paths=["src/a.cs"], **plan)), [])

    def test_a_count_must_be_a_plain_non_negative_integer(self):
        for bad in ("1", 1.0, 1.5, True, None, -1, 2 ** 70):
            self.assertNotEqual(RESULT.validate(result(blocking=bad)), [], repr(bad))
        self.assertEqual(RESULT.validate(result(blocking=0, advisory=3)), [])

    def test_a_blank_path_is_refused(self):
        plan = dict(agent="planner", status="ready-for-review", tasks={"app": 1})
        for bad in ("", " ", "\t"):
            self.assertNotEqual(RESULT.validate(result(paths=[bad], **plan)), [], repr(bad))

    def test_a_pattern_end_anchor_does_not_match_before_a_final_newline(self):
        plan = dict(agent="planner", status="needs-clarification", tasks={"app": 0}, paths=[])
        self.assertEqual(RESULT.validate(result(plan_dir=".forge/requests/12/", **plan)), [])
        self.assertEqual(codes(RESULT.validate(result(plan_dir=".forge/requests/12/\n", **plan))), [("/plan_dir", "pattern")])

    def test_the_change_set_carries_no_agent_or_issue(self):
        text = json.dumps({"schema": "agentic-forge/change-set/1", "contractVersion": "1.0", "paths": [], "patch": "",
                           "agent": "coder"})
        self.assertEqual(codes(CHANGES.validate(text)), [("/agent", "additionalProperties")])


class SchemaSubset(unittest.TestCase):
    def schema(self, **keywords):
        return json.dumps({"$id": "x/1", **keywords})

    def test_a_keyword_outside_the_subset_is_refused_when_the_schema_is_read(self):
        for keyword in ({"oneOf": []}, {"$ref": "#/x"}, {"maxLength": 3}, {"uniqueItems": True}, {"format": "uri"},
                        {"properties": {"a": {"anyOf": []}}}, {"allOf": [{"not": {}}]}):
            with self.assertRaises(ValueError, msg=str(keyword)):
                contract.Contract("x/1", self.schema(**keyword))

    def test_additional_properties_as_a_schema_is_refused(self):
        with self.assertRaises(ValueError):
            contract.Contract("x/1", self.schema(additionalProperties={"type": "string"}))

    def test_a_wrong_id_is_refused(self):
        with self.assertRaises(ValueError):
            contract.Contract("y/1", self.schema(type="object"))

    def test_an_invalid_pattern_is_refused(self):
        with self.assertRaises(ValueError):
            contract.Contract("x/1", self.schema(pattern="("))

    def test_annotations_are_allowed(self):
        contract.Contract("x/1", self.schema(**{"$schema": "s", "title": "t", "description": "d", "$comment": "c"}))


if __name__ == "__main__":
    unittest.main()
