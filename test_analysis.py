import unittest
from unittest.mock import patch
import json

from analysis_engine import EXAMPLES, Plan, compile_query, execute, local_plan, model_plan
from demo import records


class DemoTests(unittest.TestCase):
    def test_examples(self):
        for text, size in zip(EXAMPLES, (12, 4, 3, 12)):
            rows, _, _, steps, _ = execute(local_plan(text))
            self.assertEqual(len(rows), size)
            self.assertTrue(steps)

    def test_totals_match_independent_reference(self):
        data = list(records())
        rows = execute(Plan("region", ("people", "households", "credits")))[0]
        for row in rows:
            group = [r for r in data if r[2] == row["region"]]
            self.assertEqual(row["people"], len({r[4] for r in group}))
            self.assertEqual(row["households"], len({r[3] for r in group}))
            ledger = {(r[0], r[1], r[3]): r[5] for r in group}
            self.assertEqual(row["credits"], sum(ledger.values()))

    def test_follow_up_and_reset(self):
        first = local_plan(EXAMPLES[3])
        second = local_plan("By region", first)
        self.assertEqual(second.group, "region")
        self.assertEqual(second.program, "Atlas")
        self.assertEqual(local_plan("Add credits", second).metrics, ("people", "credits"))
        self.assertEqual(local_plan(EXAMPLES[2], second).region, "")

    def test_reject_invalid_fields(self):
        for plan in (Plan("year"), Plan("period", ("email",)), Plan(program="Atlas' OR TRUE"),
                     Plan(month="2024-03"), Plan(metrics=()), Plan(region="Central")):
            with self.assertRaises(ValueError):
                compile_query(plan)
        with self.assertRaises(ValueError):
            local_plan("Show credits in 2024")

    def test_parameter_binding(self):
        for postgres, marker in ((True, "%s"), (False, "?")):
            sql, args = compile_query(Plan(program="Atlas"), postgres)
            self.assertEqual(args, ["Atlas", "Atlas"])
            self.assertNotIn("Atlas", sql)
            self.assertEqual(sql.count(marker), len(args))

    @patch.dict("os.environ", {"GROQ_MODEL": "mock", "GROQ_API_KEY": "mock"})
    @patch("urllib.request.urlopen")
    def test_provider_response_is_data(self, send):
        def response(payload):
            send.return_value.__enter__.return_value.read.return_value = json.dumps(
                {"choices": [{"message": {"content": json.dumps(payload)}}]})
        response({"group": "period", "metrics": ["people"], "month": "", "program": "", "region": ""})
        self.assertEqual(model_plan("Show people").metrics, ("people",))
        response({"sql": "SELECT 1"})
        with self.assertRaises(ValueError):
            model_plan("Show people")


if __name__ == "__main__":
    unittest.main()
