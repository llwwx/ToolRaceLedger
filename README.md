<h1 align="center">ToolRaceLedger</h1>

<p align="center"><strong>Find when tool calls compete for the same resource.</strong></p>

<p align="center"><img src="assets/banner.svg" alt="Three operations on file:A overlap between time 1 and time 3." width="960"></p>

<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="examples/">Examples</a> · <a href="tests/">Tests</a></p>

<p align="center"><img src="assets/badges.svg" alt="Python 3.10+ · Dependencies 0 · Version 0.2.1 · Ruff 0.17.8 · License 0BSD" width="635"></p>

**One-minute trace review** · [Three calls](examples/broken.json) touch `file:A`. The reader declares that it runs after the first writer. Check when they actually overlap.

```bash
python toolraceledger.py examples/broken.json --windows --summary
```

```text
REVIEW  operations=3  conflicts=3  dependency_issues=1  windows=1  peak=3
```

Exit `1`. The three conflicts share one continuous window `[1, 3)` with three simultaneous operations at its peak. The log cannot establish whether any data was lost.

[Quick start](#quick-start) · [Integration](#integration) · [Data contract](#data-contract) · [CLI reference](#cli-reference) · [Scope and limits](#scope-and-limits) · [Development and verification](#development-and-verification)

## Why ToolRaceLedger?

In the broken trace, `a` writes `file:A` during `[0, 2)`. Both `b` and `c` start at 1. The audit finds three conflicting pairs, and separately reports that `b` started before its predecessor `a` finished.

- Two writers overlap on one canonical resource ID.
- A reader starts while another tool is replacing its input.
- A trace violates a declared dependency even on different resources.

![Starting read b at time 2 and redirecting write c to file:B removes all three conflicts.](assets/concept.svg)

## Quick start

From the repository root, use Python 3.10+ · standard library only.

```bash
python -m pip install .
toolraceledger examples/safe.json --summary
python -m toolraceledger examples/safe.json --json
```

To exercise a deliberate failure directly from the checkout, run the next command. Exit `1` is expected. Omit `--summary` for the full JSON report.

```bash
python toolraceledger.py examples/broken.json --summary
```

![The same log produces three conflicts and a single risk window.](assets/demo.svg)

[Passing report](examples/safe-report.json) · [Failing report](examples/broken-report.json) · [Original plot](assets/demo.png). Both controls use synthetic data.

## Integration

For each resource, sweep intervals in start order, retiring every interval that ends at or before the new start. Count overlapping pairs where at least one operation writes. A separate dependency pass checks finish times and detects cycles by topological traversal.

```python
import json
from pathlib import Path
from toolraceledger import audit

trace = json.loads(Path("examples/broken.json").read_text(encoding="utf-8"))
result = audit(trace)
assert result["conflict_count"] == 3
assert result["dependency_issues"][0]["second"] == "b"
```

After installing the project in CI, add this step. Replace the control with your own input when auditing a real run.

```yaml
- name: Check ToolRaceLedger control
  run: python -m toolraceledger examples/safe.json --summary
```

### Find the time to replay

Pass `windows=True` to `audit` to add `conflict_windows`. Each entry identifies a resource, a half-open interval, the peak number of active operations and the peak writer count. A window stays open whenever at least two calls overlap and one writes. Touching conflict periods merge even if the writer changes. A read-only gap separates windows.

An expiry heap and separate active writer index count all pairs while retaining at most 100 examples. Even when the example list fills, window and affected-operation counts cover the full trace.

## Data contract

| Field | Contract |
|---|---|
| `operations` | Up to 10,000 operations. Each `id` is unique and nonempty. |
| `start, end` | Finite times on one clock. `start < end`. Intervals are half-open. |
| `reads, writes, after` | Declare at least one resource. Optional `after` names known predecessors. |
| `conflicts, hotspots` | At most 100 detailed examples. `conflict_count` and per-resource totals count every conflicting pair on each resource. |

First `conflicts` record from the failing report

```json
{
  "resource": "file:A",
  "first": "a",
  "second": "b",
  "type": "read_write",
  "overlap": [
    1,
    2
  ]
}
```

## CLI reference

| Argument | Behavior |
|---|---|
| `bundle` | UTF-8 JSON file up to 16,000,000 bytes. Rejects duplicate keys and nonfinite numbers. |
| `--windows` | Add conflict windows in resource and start order. The summary shows their count and peak concurrency. |
| `--summary` | Print a one-line verdict and counts. |
| `--json` | Print the full report. This is the default. |
| `--version` | Show the release version. |
| `-h, --help` | List options and usage. |

| Exit | Meaning |
|---|---|
| `0` | Control passed or the requested help or version was displayed. |
| `1` | A valid run produced findings. |
| `2` | Invalid arguments, data or input file. |

## Scope and limits

Normalize aliases before export. Overlap is a review signal. The audit cannot observe unrecorded effects, prove serializability or establish that a file was corrupted.

[StatePact](https://github.com/mithun-27/StatePact)

## Development and verification

Use a fresh environment and a clean `dist/` directory. [CI](.github/workflows/ci.yml) covers Python 3.11 and 3.12 on Linux, Windows and macOS.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python tools/check_release.py --install
python -m unittest discover -s tests -v
```

The [release check](tools/check_release.py) runs the installed command from a temporary directory. To regenerate the original plot separately, install `matplotlib` and run `python assets/render_demo.py`. This writes `demo.png` and `fixture-chart.svg` under `assets/`.

[Changelog](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/ToolRaceLedger/actions/workflows/ci.yml)

## License

[0BSD](LICENSE)
