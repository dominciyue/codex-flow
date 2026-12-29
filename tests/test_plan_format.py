import json
import unittest
from pathlib import Path

from workbench.planner import validate, waves


ROOT = Path(__file__).resolve().parents[1]
RECEIPT_EXAMPLES = {ROOT / "examples" / name for name in ("receipt.json", "receipt.en.json")}


class PlanFormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads(
            (ROOT / "examples" / "review.en.json").read_text(encoding="utf-8")
        )

    def test_example_is_valid_and_merges_after_parallel_exploration(self):
        validate(self.plan)
        self.assertEqual(
            waves(self.plan),
            [["inspect-planner", "inspect-tests"], ["verify-review"], ["handoff"]],
        )

    def test_build_requires_write_and_read_only_roles_cannot_write(self):
        bad = json.loads(json.dumps(self.plan))
        bad["tasks"][0]["writes"] = ["docs/out.md"]
        with self.assertRaises(ValueError):
            validate(bad)
        bad = json.loads(json.dumps(self.plan))
        bad["tasks"][3]["writes"] = []
        with self.assertRaises(ValueError):
            validate(bad)

    def test_runtime_rejects_cycle_and_windows_or_absolute_paths(self):
        bad = json.loads(json.dumps(self.plan))
        bad["tasks"][0]["depends_on"] = ["handoff"]
        with self.assertRaises(ValueError):
            validate(bad)
        bad = json.loads(json.dumps(self.plan))
        bad["tasks"][0]["reads"] = ["C:/secret.txt"]
        with self.assertRaises(ValueError):
            validate(bad)

    def test_schema_is_valid_json_and_accepts_extensions(self):
        schema = json.loads((ROOT / "schema" / "plan.schema.json").read_text(encoding="utf-8"))
        self.assertTrue(schema["properties"]["tasks"]["items"]["additionalProperties"])
        self.assertTrue(schema["additionalProperties"])
        try:
            import jsonschema
        except ImportError:
            return
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        for folder in ("examples", "recipes"):
            for path in (ROOT / folder).rglob("*.json"):
                if path.name.endswith(".state.json") or path in RECEIPT_EXAMPLES:
                    continue
                with self.subTest(path=path):
                    plan = json.loads(path.read_text(encoding="utf-8"))
                    validator.validate(plan)
                    validate(plan)

    def test_receipt_examples_match_the_default_plan_and_have_the_same_outcomes(self):
        from workbench import core, receipts, state

        plan = core.read_plan(core.DEFAULT)
        snapshot = state.initial(plan)
        for path in RECEIPT_EXAMPLES:
            with self.subTest(path=path):
                receipt = receipts.load(path, plan, snapshot)
                self.assertFalse(receipt["stale"])
                self.assertEqual(
                    [(r["id"], r["status"]) for r in receipt["results"]],
                    [("map", "ok"), ("sample", "ok"), ("sources", "timeout")],
                )


if __name__ == "__main__":
    unittest.main()
