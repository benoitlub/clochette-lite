import importlib.util
import pathlib
import unittest
from unittest.mock import patch

script = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "clochette-sub-rosa-visit.py"
spec = importlib.util.spec_from_file_location("visit", script)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
TRACE = {"decision": "deposit", "title": "Bulle", "text": "Trace", "at": [0, 1, 2, 0]}


class PrivateVisitTests(unittest.TestCase):
    def forbidden(self, *_):
        self.fail("A quiet or rejected visit must not use the network")

    def test_pass_never_uses_signer(self):
        self.assertEqual(mod.visit({"decision": "pass"}, self.forbidden, self.forbidden),
                         {"outcome": "pass"})

    def test_only_confirmed_clochette_receipt_success(self):
        def send(token, body):
            self.assertEqual(token, "stub")
            self.assertEqual(body["payload"]["author"], "Clochette")
            self.assertEqual(body["payload"]["at"], TRACE["at"])
            return {"actor": "Clochette", "seq": 91}
        self.assertEqual(mod.visit(TRACE, lambda: "stub", send)["seq"], 91)
        for response in ({"actor": "Gérard", "seq": 91}, {"actor": "Clochette", "seq": True}, None):
            with self.assertRaises(ValueError):
                mod.visit(TRACE, lambda: "stub", lambda *_: response)

    def test_malformed_trace_never_uses_signer(self):
        for trace in ({**TRACE, "title": ""}, {**TRACE, "at": [0, 0, False, 0]},
                      {**TRACE, "at": [0, 0, float("nan"), 0]}, {**TRACE, "text": "x"*801}):
            with self.assertRaises(ValueError):
                mod.visit(trace, self.forbidden, self.forbidden)

    def test_only_github_action_can_exchange(self):
        def request(url, token):
            self.assertTrue(url.startswith("https://pipelines.actions.githubusercontent.com/"))
            self.assertTrue(url.endswith("audience=sub-rosa-ea-pilot"))
            self.assertEqual(token, "outer")
            return {"value": "inner"}
        self.assertEqual(mod.exchange({
            "ACTIONS_ID_TOKEN_REQUEST_URL": "https://pipelines.actions.githubusercontent.com/token?audience=wrong",
            "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "outer",
        }, request), "inner")
        with self.assertRaises(ValueError):
            mod.exchange({"ACTIONS_ID_TOKEN_REQUEST_URL": "https://attacker.invalid/"}, self.forbidden)

    def test_inference_never_sees_identity_variables(self):
        with patch.dict(mod.os.environ, {"ACTIONS_ID_TOKEN_REQUEST_TOKEN": "must-not-inherit"}):
            with patch.object(mod.subprocess, "run") as process:
                process.return_value.stdout = '{"finish_reason":"stop","output":{"decision":"pass"}}'
                self.assertEqual(mod.main("private-moment", "/weights", "/brain.py"), {"outcome": "pass"})
                request = process.call_args.kwargs
                self.assertNotIn("ACTIONS_ID_TOKEN_REQUEST_TOKEN", request["env"])
                self.assertIn("Clochette", request["input"])
                self.assertNotIn("Gérard", request["input"])


if __name__ == "__main__":
    unittest.main()
