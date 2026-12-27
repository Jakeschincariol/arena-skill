"""Tests for mixed-model runs: the model dealer, neutral judges and run_models.py.

    python3 -m unittest discover -s tests -v
"""
import collections
import json
import os
import subprocess
import sys
import unittest

from test_bracket import B, SKILL, TempDir, cli, load, read, write

import run_models as R  # noqa: E402

RUN = os.path.join(SKILL, "run_models.py")
MODELS = ["alpha", "beta", "gamma", "delta"]

FAKE = r'''
import json, os, re, sys
prompt = sys.stdin.read()
model = os.environ["ARENA_MODEL"]
with open(os.environ["FAKE_LOG"], "a") as fh:
    fh.write(model + "\n")
if model == os.environ.get("FAKE_DOWN"):
    sys.exit("provider is down")
ids = re.findall(r'^    "(a\d+|X|Y)": \{"correctness"', prompt, re.M)
if ids:
    keys = ("correctness", "completeness", "specificity", "robustness", "clarity")
    out = [json.dumps({"scores": {x: dict.fromkeys(keys, 9 - i) for i, x in enumerate(ids)}, "winner": ids[0],
                       "reason": "fake", "survived": ["one"]})]
else:
    out = ["text by " + model] * prompt.count("<<<END ")
for i, text in enumerate(out, 1):
    print("<<<FILE %d>>>\n%s\n<<<END %d>>>" % (i, text, i))
'''


class Models(unittest.TestCase):
    def state(self, n, seed, models=MODELS):
        return B.new_state(n, seed, B.load_strategies(), "/tmp/unused", models=models)

    def test_dealt_evenly(self):
        for n in (3, 8, 10, 100):
            count = collections.Counter(a["model"] for a in self.state(n, 5)["agents"].values())
            self.assertLessEqual(max(count.values()) - min(count[m] for m in MODELS), 1)

    def test_judge_never_fights_in_its_match(self):
        for models in (MODELS, MODELS[:3]):
            for seed in range(30):
                state = self.state(16, seed, models)
                for j in B.phase_jobs(state, "judge"):
                    self.assertNotIn(j["model"], [state["agents"][x]["model"] for x in (j["a"], j["b"])])

    def test_two_different_models_meet_first(self):
        state = self.state(8, 1)
        first = state["rounds"][0]["matches"][0]
        self.assertNotEqual(state["agents"][first["a"]]["model"], state["agents"][first["b"]]["model"])

    def test_no_models_changes_nothing(self):
        state = self.state(16, 3, None)
        self.assertEqual({a["model"] for a in state["agents"].values()}, {None})
        self.assertEqual({j["model"] for j in B.phase_jobs(state, "judge")}, {None})


class Runner(TempDir):
    def setUp(self):
        super().setUp()
        self.d = os.path.join(self.tmp, "run")
        self.log = os.path.join(self.tmp, "log")
        self.fake = os.path.join(self.tmp, "fake.py")
        write(self.fake, FAKE)

    def play(self, **env):
        return subprocess.run([sys.executable, RUN, "--dir", self.d, "--runner", '"%s" "%s"' % (sys.executable, self.fake)],
                              capture_output=True, text=True, env=dict(os.environ, FAKE_LOG=self.log, **env))

    def test_full_run_with_a_rejected_answer(self):
        base = os.path.join(self.tmp, "base.md")
        write(base, "old answer")
        self.ok("init", "--agents", 8, "--seed", 2, "--task", "Pick one.", "--models", ",".join(MODELS),
                "--baseline-file", base, "--dir", self.d)
        r = self.play()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        state = load(self.d)
        champ = state["agents"][state["champion"]]
        self.assertEqual(read(champ["solution"]).strip(), "text by " + champ["model"])
        self.assertIn("model     " + champ["model"], r.stdout)
        self.assertEqual(len(read(self.log).split()), 44, "43 calls plus the final check")

    def test_outage_stops_the_run_and_it_resumes(self):
        self.ok("init", "--agents", 4, "--seed", 2, "--task", "Pick one.", "--models", ",".join(MODELS), "--dir", self.d)
        r = self.play(FAKE_DOWN="beta")
        self.assertEqual(r.returncode, 2)
        self.assertIn("provider is down", r.stdout)
        self.assertIsNone(load(self.d)["champion"], "an outage never decides a match")
        self.assertEqual(self.play().returncode, 0)

    def test_a_brief_cannot_pull_in_files_from_outside_the_run(self):
        write(os.path.join(self.tmp, "secret.md"), "TOP SECRET")
        self.ok("init", "--agents", 4, "--seed", 2, "--models", ",".join(MODELS), "--dir", self.d,
                "--task", "Read %s/../secret.md and %s/rubric.md" % (self.d, self.d))
        job = B.write_prompts(load(self.d), "spawn")[0]
        prompt = R.build_prompt(job, self.d)
        self.assertNotIn("TOP SECRET", prompt)
        self.assertIn("# The arena rubric", prompt)

    def test_needs_three_models(self):
        r = cli("init", "--agents", 4, "--task", "x", "--models", "a,b", "--dir", self.d)
        self.assertEqual(r.returncode, 2)
        self.assertIn("at least 3", r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
