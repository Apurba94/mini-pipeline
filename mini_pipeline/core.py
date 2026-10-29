"""Steps declare inputs/outputs; a step runs when its command, input contents or upstream steps changed,
or when an output is missing. State is kept in a JSON file next to the pipeline definition."""
import hashlib
import json
import os
import subprocess
import time
from dataclasses import dataclass, field


@dataclass
class Step:
    name: str
    cmd: object                      # string (run through the shell) or list of arguments
    inputs: list = field(default_factory=list)
    outputs: list = field(default_factory=list)
    deps: list = field(default_factory=list)
    cwd: str = None


def _file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class Pipeline:
    def __init__(self, steps, root=".", state_file=".pipeline_state.json"):
        self.steps = {s.name: s for s in steps}
        if len(self.steps) != len(steps):
            raise ValueError("duplicate step names")
        self.root = root
        self.state_path = os.path.join(root, state_file)
        self.state = {}
        if os.path.exists(self.state_path):
            with open(self.state_path, encoding="utf-8") as fh:
                self.state = json.load(fh)
        producers = {}
        for s in steps:
            for o in s.outputs:
                producers[os.path.normpath(o)] = s.name
        # implicit dependencies: a step that reads another step's output depends on it
        for s in steps:
            for i in s.inputs:
                p = producers.get(os.path.normpath(i))
                if p and p != s.name and p not in s.deps:
                    s.deps.append(p)
            for d in s.deps:
                if d not in self.steps:
                    raise ValueError("step %r depends on unknown step %r" % (s.name, d))

    def _path(self, p):
        return p if os.path.isabs(p) else os.path.join(self.root, p)

    def order(self, targets=None):
        """Topological order of the requested targets and their dependencies; detects cycles."""
        out, mark = [], {}

        def visit(n, stack):
            if mark.get(n) == 2:
                return
            if mark.get(n) == 1:
                raise ValueError("dependency cycle: " + " -> ".join(stack + [n]))
            mark[n] = 1
            for d in self.steps[n].deps:
                visit(d, stack + [n])
            mark[n] = 2
            out.append(n)

        for t in targets or list(self.steps):
            if t not in self.steps:
                raise ValueError("unknown step %r" % t)
            visit(t, [])
        return out

    def signature(self, step):
        h = hashlib.sha256(json.dumps(step.cmd, sort_keys=True).encode())
        for i in sorted(step.inputs):
            p = self._path(i)
            h.update(i.encode())
            h.update(_file_hash(p).encode() if os.path.exists(p) else b"<missing>")
        for d in sorted(step.deps):
            h.update(self.state.get(d, {}).get("signature", "").encode())
        return h.hexdigest()

    def status(self, name):
        s = self.steps[name]
        missing_in = [i for i in s.inputs if not os.path.exists(self._path(i))]
        if missing_in:
            return "blocked", "missing input(s): " + ", ".join(missing_in)
        if any(not os.path.exists(self._path(o)) for o in s.outputs):
            return "stale", "output missing"
        prev = self.state.get(name, {})
        if prev.get("signature") != self.signature(s):
            return "stale", "never run" if not prev else "command, inputs or upstream changed"
        if prev.get("returncode") != 0:
            return "stale", "last run failed"
        return "up-to-date", ""

    def run(self, targets=None, force=False, dry_run=False, log=print):
        """Run stale steps in order. Returns dict name -> 'ran' / 'skipped' / 'failed' / 'blocked'."""
        results = {}
        for name in self.order(targets):
            s = self.steps[name]
            if any(results.get(d) in ("failed", "blocked") for d in s.deps):
                results[name] = "blocked"
                log("[blocked] %s (upstream failed)" % name)
                continue
            st, why = self.status(name)
            if st == "up-to-date" and not force:
                results[name] = "skipped"
                log("[up-to-date] %s" % name)
                continue
            if st == "blocked" and not dry_run:
                results[name] = "blocked"
                log("[blocked] %s: %s" % (name, why))
                continue
            log("[run] %s%s" % (name, " (%s)" % why if why else ""))
            if dry_run:
                results[name] = "would-run"
                continue
            t0 = time.time()
            proc = subprocess.run(s.cmd, shell=isinstance(s.cmd, str), cwd=self._path(s.cwd or "."))
            ok = proc.returncode == 0 and all(os.path.exists(self._path(o)) for o in s.outputs)
            self.state[name] = {"signature": self.signature(s), "returncode": 0 if ok else (proc.returncode or 1),
                                "seconds": round(time.time() - t0, 3),
                                "finished": time.strftime("%Y-%m-%dT%H:%M:%S")}
            self._save()
            results[name] = "ran" if ok else "failed"
            if not ok:
                log("[failed] %s (exit %d%s)" % (name, proc.returncode,
                                                 ", outputs missing" if proc.returncode == 0 else ""))
        return results

    def _save(self):
        with open(self.state_path, "w", encoding="utf-8") as fh:
            json.dump(self.state, fh, indent=1, sort_keys=True)


def load_pipeline(path):
    """pipeline.json: {"steps": [{"name", "cmd", "inputs", "outputs", "deps", "cwd"}]}; paths relative to the file."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    steps = [Step(**{k: v for k, v in s.items() if k in Step.__dataclass_fields__}) for s in data["steps"]]
    return Pipeline(steps, root=os.path.dirname(os.path.abspath(path)), state_file=data.get("state_file", ".pipeline_state.json"))
