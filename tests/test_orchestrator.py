"""design() against a scripted model. No network, so the suite stays offline."""

import json
import unittest
from copy import deepcopy
from pathlib import Path

from harnessspec.llm import Reply, load_pin
from harnessspec.orchestrator import (
    PARSE_ERROR,
    design,
    fixture_task,
    parse_object,
    spec_messages,
)
from harnessspec.parent import reference_parent
from harnessspec.validator import validate

ROOT = Path(__file__).resolve().parents[1]
VALID = json.loads((ROOT / "examples" / "valid_spec.json").read_text(encoding="utf-8"))
# sha256 prefix of SYSTEM_D as used for pilot/h3_results_v2.json (commit 8cbb81d).
HASH_SYSTEM_D = "644a1aed6d9e2076"


class ScriptedModel:
    """Returns the queued replies in order and records every call."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def chat(self, messages, seed, json_mode=False):
        self.calls.append({"messages": messages, "seed": seed, "json_mode": json_mode})
        content = self.replies.pop(0)
        if not isinstance(content, str):
            content = json.dumps(content)
        return Reply(content=content, prompt_tokens=100, output_tokens=10, seconds=0.0)


def valid_spec():
    spec = deepcopy(VALID)
    spec["task_id"] = "off_by_one"
    spec["model"]["name"] = load_pin()["name"]
    return spec


class DesignTests(unittest.TestCase):
    def setUp(self):
        self.card = reference_parent()
        self.task = fixture_task()

    def test_a_makes_no_model_call(self):
        result = design(self.task, self.card, "A", seed=1, client=None)
        self.assertEqual(result["design_tokens"], 0)
        self.assertEqual(result["rounds"], 0)
        self.assertTrue(result["first_pass_valid"])
        self.assertEqual(result["spec"]["model"]["name"], load_pin()["name"])

    def test_b_is_stored_not_validated(self):
        model = ScriptedModel("Fix add in src/app.py and run the tests.")
        result = design(self.task, self.card, "B", seed=1, client=model)
        self.assertEqual(result["spec"]["kind"], "free_text")
        self.assertFalse(result["spec"]["compiled"])
        self.assertIsNone(result["first_pass_valid"])
        self.assertEqual(result["design_tokens"], 110)
        self.assertFalse(model.calls[0]["json_mode"])

    def test_c_is_scored_before_repair(self):
        model = ScriptedModel({
            "instruction": "Fix add.", "context": ["src"], "tools": ["read_file"],
            "model": "qwen2.5-coder:7b",
        })
        result = design(self.task, self.card, "C", seed=1, client=model)
        self.assertFalse(result["first_pass_valid"])
        self.assertEqual(result["rounds"], 0)
        self.assertEqual(len(model.calls), 1)
        self.assertTrue(result["missing_acceptance_test"])
        self.assertNotIn("budgets", result["spec"])

    def test_c_keeps_ill_typed_fields_as_emitted(self):
        model = ScriptedModel({"instruction": "Fix add.", "context": "src", "tools": "read_file",
                               "model": "m"})
        result = design(self.task, self.card, "C", seed=1, client=model)
        self.assertEqual(result["spec"]["context"]["include"], "src")
        self.assertFalse(result["valid"])

    def test_d_valid_first_reply_uses_no_rounds(self):
        model = ScriptedModel(valid_spec())
        result = design(self.task, self.card, "D", seed=7, client=model)
        self.assertTrue(result["first_pass_valid"])
        self.assertTrue(result["valid"])
        self.assertEqual(result["rounds"], 0)
        self.assertEqual(result["design_tokens"], 110)
        self.assertEqual(model.calls[0]["seed"], 7)
        self.assertTrue(model.calls[0]["json_mode"])

    def test_d_compiler_clamp_needs_no_model_call(self):
        spec = valid_spec()
        spec["budgets"]["max_steps"] = 500
        model = ScriptedModel(spec)
        result = design(self.task, self.card, "D", seed=1, client=model)
        self.assertFalse(result["first_pass_valid"])
        self.assertTrue(result["valid"])
        self.assertEqual(result["rounds"], 1)
        self.assertEqual(len(model.calls), 1)
        self.assertEqual(result["spec"]["budgets"]["max_steps"], 30)

    def test_d_sends_typed_errors_back_for_what_the_compiler_cannot_write(self):
        draft = valid_spec()
        draft["goal"]["acceptance_tests"] = []
        model = ScriptedModel(draft, valid_spec())
        result = design(self.task, self.card, "D", seed=1, client=model)
        self.assertEqual(result["rounds"], 1)
        self.assertTrue(result["valid"])
        self.assertEqual(result["design_tokens"], 220)
        repair_prompt = model.calls[1]["messages"][-1]["content"]
        self.assertIn("goal.acceptance_tests", repair_prompt)
        self.assertEqual(result["log"][1]["sent_to_model"], ["goal.acceptance_tests"])

    def test_d_stops_after_three_rounds(self):
        drafts = []
        for statement in ("one", "two", "three", "four"):
            draft = valid_spec()
            draft["goal"] = {"statement": statement, "acceptance_tests": []}
            drafts.append(draft)
        model = ScriptedModel(*drafts, valid_spec())
        result = design(self.task, self.card, "D", seed=1, client=model)
        self.assertEqual(result["rounds"], 3)
        self.assertEqual(len(model.calls), 4)
        self.assertFalse(result["valid"])
        self.assertTrue(result["missing_acceptance_test"])
        self.assertIn("goal.acceptance_tests", [e["code"] for e in result["remaining_errors"]])

    def test_d_stops_early_when_the_model_repeats_itself(self):
        draft = valid_spec()
        draft["goal"]["acceptance_tests"] = []
        model = ScriptedModel(draft, draft, valid_spec())
        result = design(self.task, self.card, "D", seed=1, client=model)
        self.assertEqual(result["rounds"], 1)
        self.assertEqual(len(model.calls), 2)
        self.assertEqual(result["log"][-1]["stopped"], "unchanged")

    def test_repair_prompt_names_the_allowed_commands(self):
        draft = valid_spec()
        # A name the compiler cannot reduce, so the hint has to reach the model.
        draft["goal"]["acceptance_tests"] = [{"id": "t", "command": "make test"}]
        model = ScriptedModel(draft, valid_spec())
        design(self.task, self.card, "D", seed=1, client=model)
        repair_prompt = model.calls[1]["messages"][-1]["content"]
        self.assertIn("not a shell command", repair_prompt)
        self.assertIn('\\"unittest\\" (kind test)', repair_prompt)

    def test_d_recovers_from_a_reply_that_is_not_json(self):
        model = ScriptedModel("not json at all", valid_spec())
        result = design(self.task, self.card, "D", seed=1, client=model)
        self.assertEqual(result["first_pass_errors"], [PARSE_ERROR])
        self.assertTrue(result["valid"])
        self.assertEqual(result["rounds"], 1)

    def test_prompt_shows_no_filled_spec_for_the_task(self):
        # A filled example would let the model copy its way to validity.
        prompt = spec_messages(self.task, self.card, "m")[-1]["content"]
        self.assertNotIn('"max_steps": 6', prompt)
        self.assertNotIn(json.dumps(VALID["stop"]), prompt)

    def test_parse_object_rejects_non_objects(self):
        self.assertEqual(parse_object("[1, 2]")[1][0].code, PARSE_ERROR)
        self.assertEqual(parse_object('```json\n{"a": 1}\n```')[0], {"a": 1})

    def test_valid_spec_fixture_is_valid(self):
        self.assertEqual(validate(valid_spec(), self.card), [])


if __name__ == "__main__":
    unittest.main()


class CommandRepairTests(unittest.TestCase):
    """The compiler reduces an allowlisted command with arguments to its name."""

    def setUp(self):
        self.card = reference_parent()

    def _spec(self, test_command, hook_command, hook_kind="test"):
        spec = valid_spec()
        spec["goal"]["acceptance_tests"] = [{"id": "t", "command": test_command}]
        spec["verification"]["hooks"] = [{"kind": hook_kind, "command": hook_command}]
        return spec

    def test_selector_arguments_are_dropped(self):
        from harnessspec.repair import repair_until_valid

        spec = self._spec("pytest tests/test_app.py::test_add", "pytest -q")
        outcome = repair_until_valid(spec, self.card)
        self.assertTrue(outcome.valid)
        self.assertEqual(outcome.spec["goal"]["acceptance_tests"][0]["command"], "pytest")
        self.assertEqual(outcome.spec["verification"]["hooks"][0]["command"], "pytest")

    def test_python_dash_m_form_is_reduced(self):
        from harnessspec.repair import repair_until_valid

        spec = self._spec("python -m unittest tests.test_app", "python3 -m unittest")
        outcome = repair_until_valid(spec, self.card)
        self.assertTrue(outcome.valid)
        self.assertEqual(outcome.spec["goal"]["acceptance_tests"][0]["command"], "unittest")

    def test_unknown_names_and_wrong_kinds_stay_invalid(self):
        from harnessspec.repair import command_name, repair_until_valid

        self.assertIsNone(command_name("run_tests"))
        self.assertIsNone(command_name("bash -c pytest"))
        self.assertIsNone(command_name("pytest", kind="ast"))
        spec = self._spec("make test", "pytest", hook_kind="ast")
        outcome = repair_until_valid(spec, self.card)
        self.assertFalse(outcome.valid)
        self.assertEqual({e.code for e in outcome.remaining}, {"command.unknown"})

    def test_d_clears_a_selector_without_a_model_round(self):
        draft = valid_spec()
        draft["goal"]["acceptance_tests"] = [{"id": "t", "command": "pytest tests/x.py::t"}]
        model = ScriptedModel(draft)
        result = design(fixture_task(), self.card, "D", seed=1, client=model)
        self.assertFalse(result["first_pass_valid"])
        self.assertTrue(result["valid"])
        self.assertEqual(len(model.calls), 1)


class QaPromptTests(unittest.TestCase):
    """The SWE-QA system message applies only to externally assessed tasks."""

    def setUp(self):
        self.card = reference_parent()

    def test_coding_prompt_is_unchanged(self):
        import hashlib

        from harnessspec.orchestrator import SYSTEM_D

        messages = spec_messages(fixture_task(), self.card, "m")
        self.assertEqual(messages[0]["content"], SYSTEM_D)
        # Pins the system message H3 v2 ran with; editing it would invalidate H3.
        self.assertEqual(hashlib.sha256(SYSTEM_D.encode()).hexdigest()[:16],
                         HASH_SYSTEM_D)

    def test_qa_task_gets_the_qa_message_on_design_and_repair(self):
        from harnessspec.orchestrator import SYSTEM_D_QA

        task = {"task_id": "q1", "statement": "Where is X defined?", "assessment": "external_qa"}
        draft = valid_spec()
        draft["task_id"] = "q1"
        draft["goal"]["acceptance_tests"] = []
        fixed = valid_spec()
        fixed["task_id"] = "q1"
        model = ScriptedModel(draft, fixed)
        design(task, self.card, "D", seed=1, client=model)
        self.assertEqual(len(model.calls), 2)
        for call in model.calls:
            self.assertEqual(call["messages"][0]["content"], SYSTEM_D_QA)
        self.assertIn("require_test_output to false", SYSTEM_D_QA)

    def test_c_and_b_are_unaffected_by_assessment(self):
        task = {"task_id": "q1", "statement": "Where is X defined?", "assessment": "external_qa"}
        model = ScriptedModel({"instruction": "i", "context": ["src"], "tools": ["read_file"], "model": "m"})
        result = design(task, self.card, "C", seed=1, client=model)
        self.assertNotIn("HarnessSpec for read-only", model.calls[0]["messages"][0]["content"])
        self.assertEqual(result["rounds"], 0)


class DigestEquivalenceTests(unittest.TestCase):
    """Ollama 0.32 reports the manifest hash; 0.40 reports the config digest."""

    def _client(self, reported):
        from unittest import mock

        from harnessspec.llm import OllamaClient

        with mock.patch.object(OllamaClient, "_post",
                               return_value={"models": [{"name": load_pin()["name"], "digest": reported}]}):
            return OllamaClient(load_pin())

    def test_pinned_config_digest_passes(self):
        self._client(load_pin()["digest"])

    def test_equivalent_manifest_hash_passes(self):
        self._client("4aaba1ee422af93aad53ecbdfc8a159770cf254a9950b7a4304cf9ee3555ef31")

    def test_other_digest_is_refused(self):
        with self.assertRaises(RuntimeError):
            self._client("sha256:" + "0" * 64)


class PinOverrideTests(unittest.TestCase):
    """HARNESSSPEC_MODEL_PIN points a run at another pin without editing pilot/model.json."""

    def test_env_var_selects_the_pin_for_every_loader(self):
        import os
        import subprocess
        import sys

        code = ("from harnessspec.llm import load_pin, MODEL_PIN; "
                "from harnessspec.orchestrator import design, fixture_task; "
                "from harnessspec.parent import reference_parent; "
                "r = design(fixture_task(), reference_parent(), 'A', seed=1); "
                "print(load_pin()['name'], r['model'], r['spec']['model']['tier'])")
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"),
                   HARNESSSPEC_MODEL_PIN=str(ROOT / "pilot" / "model_35b.json"))
        out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True,
                             text=True, check=True).stdout.split()
        self.assertEqual(out, ["qwen3.6:35b-a3b", "qwen3.6:35b-a3b", "24-30B"])

    def test_default_pin_is_unchanged(self):
        self.assertEqual(load_pin()["name"], "qwen2.5-coder:7b")
        result = design(fixture_task(), reference_parent(), "A", seed=1, client=None)
        self.assertEqual(result["spec"]["model"]["tier"], "7-14B")

    def test_35b_pin_digest_maps_from_the_manifest_hash(self):
        from harnessspec.llm import EQUIVALENT_DIGESTS

        pin = load_pin(ROOT / "pilot" / "model_35b.json")
        self.assertIn(pin["digest"], EQUIVALENT_DIGESTS.values())
        self.assertEqual(validate(valid_spec() | {"model": {"tier": pin["tier"], "name": pin["name"],
                                                            "digest": pin["digest"]}},
                                  reference_parent()), [])

    def test_think_is_sent_only_when_the_pin_sets_it(self):
        from harnessspec.llm import OllamaClient

        bodies = []
        for pin in (load_pin(), load_pin(ROOT / "pilot" / "model_35b.json")):
            client = OllamaClient(pin, check_digest=False)
            client._post = lambda path, body=None: bodies.append(body) or {"message": {"content": "{}"}}
            client.chat([{"role": "user", "content": "hi"}], seed=1)
        self.assertNotIn("think", bodies[0])
        self.assertIs(bodies[1]["think"], False)
        self.assertEqual(bodies[1]["options"]["temperature"], 0.2)


class FixedHarnessSwitchTests(unittest.TestCase):
    """The 35B run's opt-in switches; defaults reproduce every recorded run."""

    def _run(self, env_extra, code):
        import os
        import subprocess
        import sys

        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), **env_extra)
        return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True,
                              text=True, check=True).stdout.strip()

    CODE = (
        "import tempfile, pathlib\n"
        "from harnessspec.runtime import Session, Action\n"
        "from harnessspec.designers import fixed_generic_harness\n"
        "from harnessspec.swebench import swebench_card\n"
        "root = pathlib.Path(tempfile.mkdtemp())\n"
        "(root / 'big.py').write_text(''.join(f'x{i}\\n' for i in range(1, 501)))\n"
        "card = swebench_card()\n"
        "s = Session(fixed_generic_harness('t', card, 'fix'), card, root)\n"
        "o = s.step(Action('tool', 1, 0, 'read_file', 'read', 'big.py', line_range=(3, 203)))\n"
        "out = (getattr(o, 'output', '') or '').splitlines()\n"
        "print(card.max_steps, o.code, out[0] if out else '', out[-1] if out else '')\n"
    )

    def test_defaults_refuse_a_201_line_range(self):
        self.assertEqual(self._run({}, self.CODE).split()[:2], ["30", "tool.line_range"])

    def test_clamp_serves_200_lines_and_budgets_come_from_the_environment(self):
        out = self._run({"HARNESSSPEC_CLAMP_RANGES": "1", "HARNESSSPEC_MAX_STEPS": "60"}, self.CODE)
        self.assertTrue(out.startswith("60 None File has 500 lines. Showing lines 3-202"), out)
        self.assertTrue(out.endswith("202: x202"), out)


class HistoryWindowTests(unittest.TestCase):
    def test_window_keeps_the_task_and_recent_pairs(self):
        from harnessspec.subagent import windowed

        msgs = [{"role": "system", "content": "S"}, {"role": "user", "content": "TASK"}]
        for i in range(10):
            msgs += [{"role": "assistant", "content": f"a{i}" * 50}, {"role": "user", "content": f"o{i}" * 50}]
        self.assertIs(windowed(msgs, 0), msgs)
        out = windowed(msgs, 700)
        self.assertEqual([m["content"] for m in out[:2]], ["S", "TASK"])
        self.assertIn("earlier steps omitted", out[2]["content"])
        self.assertEqual(out[-1]["content"], "o9" * 50)
        self.assertEqual(out[3]["role"], "assistant")
        self.assertLessEqual(sum(len(m["content"]) for m in out) - len(out[2]["content"]), 700)
