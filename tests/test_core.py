import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

from mini_pipeline.cli import main
from mini_pipeline.core import Pipeline, Step

COPY_UPPER = "import sys; open(sys.argv[2], 'w').write(open(sys.argv[1]).read().upper())"


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        with open(os.path.join(self.root, "raw.txt"), "w") as fh:
            fh.write("hello")
        self.log = []

    def tearDown(self):
        self.tmp.cleanup()

    def make(self):
        steps = [Step("b", [sys.executable, "-c", COPY_UPPER, "mid.txt", "out.txt"], ["mid.txt"], ["out.txt"]),
                 Step("a", [sys.executable, "-c", COPY_UPPER, "raw.txt", "mid.txt"], ["raw.txt"], ["mid.txt"])]
        return Pipeline(steps, root=self.root)

    def test_implicit_deps_and_order(self):
        p = self.make()
        self.assertEqual(p.steps["b"].deps, ["a"])
        self.assertEqual(p.order(), ["a", "b"])

    def test_runs_then_skips_then_reruns_on_change(self):
        res = self.make().run(log=self.log.append)
        self.assertEqual(res, {"a": "ran", "b": "ran"})
        with open(os.path.join(self.root, "out.txt")) as fh:
            self.assertEqual(fh.read(), "HELLO")
        self.assertEqual(self.make().run(log=self.log.append), {"a": "skipped", "b": "skipped"})
        with open(os.path.join(self.root, "raw.txt"), "w") as fh:
            fh.write("changed")
        self.assertEqual(self.make().run(log=self.log.append), {"a": "ran", "b": "ran"})

    def test_missing_output_triggers_rerun_only_downstream(self):
        self.make().run(log=self.log.append)
        os.remove(os.path.join(self.root, "out.txt"))
        self.assertEqual(self.make().run(log=self.log.append), {"a": "skipped", "b": "ran"})

    def test_failure_blocks_downstream(self):
        steps = [Step("x", [sys.executable, "-c", "raise SystemExit(3)"], [], ["x.txt"]),
                 Step("y", [sys.executable, "-c", "pass"], ["x.txt"], ["y.txt"])]
        res = Pipeline(steps, root=self.root).run(log=self.log.append)
        self.assertEqual(res, {"x": "failed", "y": "blocked"})

    def test_cycle_and_unknown(self):
        with self.assertRaises(ValueError):
            Pipeline([Step("a", "x", deps=["b"]), Step("b", "y", deps=["a"])]).order()
        with self.assertRaises(ValueError):
            Pipeline([Step("a", "x", deps=["zzz"])])

    def test_cli_status_and_dry_run(self):
        spec = {"steps": [{"name": "a", "cmd": [sys.executable, "-c", COPY_UPPER, "raw.txt", "mid.txt"],
                           "inputs": ["raw.txt"], "outputs": ["mid.txt"]}]}
        path = os.path.join(self.root, "pipeline.json")
        with open(path, "w") as fh:
            json.dump(spec, fh)
        with redirect_stdout(io.StringIO()) as buf:
            main(["-f", path, "--status"])
            main(["-f", path, "-n"])
        self.assertIn("stale", buf.getvalue())
        self.assertFalse(os.path.exists(os.path.join(self.root, "mid.txt")))


if __name__ == "__main__":
    unittest.main()
