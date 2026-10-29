# mini-pipeline

**Make for research analyses, in one JSON file: declare steps with inputs and outputs, and only
the steps whose code, data or upstream results changed are re-run.**

Part of the *Research Automation Toolkit*: 100 open tools for daily research work.

## Why

Analyses are chains: clean -> model -> figures -> tables. Re-running everything after every
change is slow; re-running by hand is how stale figures end up in papers. GNU Make works on
timestamps, is awkward on Windows and knows nothing about content. Snakemake and friends are powerful
but heavy. `mini-pipeline` is a 200-line, content-hash-based runner that works everywhere Python does.

## Features

- Steps with `cmd` (shell string or argument list), `inputs`, `outputs`, optional explicit `deps`
- Dependencies inferred automatically when a step reads another step's output
- A step re-runs when its command, the **content** of its inputs, or an upstream step changed, when an
  output is missing, or when its last run failed
- Topological ordering with cycle detection; failures block downstream steps
- `--status`, `--dry-run`, `--force`, run only selected targets, Graphviz `--graph`
- State in `.pipeline_state.json` (with run durations)

## Usage

```bash
pip install .
mini-pipeline -f examples/pipeline.json --status
mini-pipeline -f pipeline.json            # bring everything up to date
mini-pipeline -f pipeline.json figure     # only what the figure needs
mini-pipeline -f pipeline.json --graph | dot -Tpng > pipeline.png
```

## Testing

```bash
python -m unittest discover -s tests -t .
```

## License

MIT (c) JANIN A APURBA
