"""The committed parity corpus of the canonical result comment is what the Python reference produces today."""
import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "tools", "gen_canonical_parity.py")


def load_generator():
    spec = importlib.util.spec_from_file_location("gen_canonical_parity", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CanonicalParityCorpusTest(unittest.TestCase):
    def test_committed_corpus_is_current(self):
        gen = load_generator()
        expected = gen.render(gen.generate())
        with open(gen.CORPUS, encoding="ascii", newline="") as f:
            committed = f.read()
        self.assertEqual(
            expected, committed,
            "cases.json is stale: result_block.py or deliver.has_plan_commit_line changed behaviour. Regenerate with "
            "`python3 .github/forge/tests/tools/gen_canonical_parity.py --write` and keep the C# CanonicalComment in step.")


if __name__ == "__main__":
    unittest.main()
