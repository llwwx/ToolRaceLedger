# ToolRaceLedger

![Actual positive/negative fixture demo](assets/demo.png)

**Audit conflicting parallel agent tool effects and dependency-order violations.**

## Why
Parallel tool calls can run faster while overlapping writes to the same file or record. This post-run checker uses declared resource IDs, intervals and dependencies instead of guessing whether tool names imply side effects.

```sh
python toolraceledger.py examples/broken.json
python toolraceledger.py examples/safe.json
```
Each operation has id, start/end (same monotonic clock; half-open intervals), reads, writes (exact canonical resource IDs), after (predecessor IDs). Reports write/write and read/write overlap plus causal dependency violations and cycles. A clean result is not proof of serializability: it depends on complete truthful resource declarations and a common clock. No tool execution, no file writes, no API. See [StatePact](https://github.com/mithun-27/StatePact) for runtime transaction management; this is offline evidence audit.

中文：检查多 Agent 并行工具调用在同一资源上发生的读写冲突、并行顺序违规、循环依赖。时间重叠不等于已发生数据破坏，资源别名需要调用者统一。

## Development

Run `python -m unittest discover -s tests -v` from this directory. Install from this checkout with `python -m pip install .` to use `toolraceledger`. Not a published registry package. License: 0BSD.

## Release example

Actual CLI output is saved in `examples/safe-report.json` and `examples/broken-report.json`. The demos deliberately exercise positive and negative cases; these are synthetic fixtures, not performance benchmarks. Both exit codes are tested.

GitHub Actions builds the sdist and wheel on Linux, macOS and Windows (Python 3.11/3.12), installs the wheel and verifies the console entry point outside the source tree. Hosted CI has not run yet. For a local release check, use a fresh virtual environment: install `build`, run `python -m build`, then `python tools/check_release.py --install` and the tests from the repository root.

## v0.2.0 improvements

Adds exact per-resource hotspot totals and affected-operation identities even when detailed conflict examples are capped at 100. 用资源级冲突统计优先定位并发热点，而非只返回前若干冲突。

### Regenerate the demonstration graphic

`python -m pip install matplotlib` then `python assets/render_demo.py`. The included PNG and editable SVG come from the saved local fixture reports, not invented benchmarks.
