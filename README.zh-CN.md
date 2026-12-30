<h1 align="center">ToolRaceLedger</h1>

<p align="center"><strong>找出工具调用争用同一资源的时段。</strong></p>

<p align="center"><img src="assets/banner.zh-CN.svg" alt="三个操作访问 file:A，风险时段从 1 延续到 3。" width="960"></p>

<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="examples/">示例</a> · <a href="tests/">测试</a></p>

<p align="center"><img src="assets/badges.zh-CN.svg" alt="Python 3.10+ · 运行依赖 0 · 版本 0.2.1 · Ruff 0.17.8 · 许可 0BSD" width="531"></p>

**一分钟复核并发轨迹** · [三个调用](examples/broken.json) 都访问 `file:A`。读取操作声明会等待第一次写入结束，下面核对它们实际重叠的时段。

```bash
python toolraceledger.py examples/broken.json --windows --summary
```

```text
REVIEW  operations=3  conflicts=3  dependency_issues=1  windows=1  peak=3
```

退出码为 `1`。三个冲突对落在同一个连续窗口 `[1, 3)` 内，峰值时有三个操作同时执行。仅凭日志无法认定数据已丢失。

[快速开始](#快速开始) · [集成方式](#集成方式) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [适用范围与限制](#适用范围与限制) · [开发与验证](#开发与验证)

## 为什么使用 ToolRaceLedger

反例中 `a` 在 `[0, 2)` 写入 `file:A`。`b` 和 `c` 都从 1 开始。检查得到三对冲突，还单独指出 `b` 在前序操作 `a` 结束前就启动了。

- 两个写操作在同一资源上重叠。
- 另一个工具还在更新输入时，读取已开始。
- 即使访问不同资源，执行轨迹也可能违反已声明的依赖。

![把 b 延至时刻 2，并让 c 改写 file:B，即可消除三对冲突。](assets/concept.zh-CN.svg)

## 快速开始

在仓库根目录运行，使用 Python 3.10+ · 仅需标准库。

```bash
python -m pip install .
toolraceledger examples/safe.json --summary
python -m toolraceledger examples/safe.json --json
```

下面直接运行源码中的反例，预期退出码为 `1`。去掉 `--summary` 即可获得完整 JSON 报告。

```bash
python toolraceledger.py examples/broken.json --summary
```

![对同一份日志切换统计口径，得到三对冲突和一个风险时段。](assets/demo.zh-CN.svg)

[通过报告](examples/safe-report.json) · [失败报告](examples/broken-report.json) · [原始图表](assets/demo.png)。对照案例使用合成数据。

## 集成方式

逐个资源按开始时间扫描。若已有操作的结束时刻不晚于新操作开始时刻，就移出活动集合。只统计至少一方写入的重叠对。另行检查前序完成时间，并通过拓扑遍历检测循环依赖。

```python
import json
from pathlib import Path
from toolraceledger import audit

trace = json.loads(Path("examples/broken.json").read_text(encoding="utf-8"))
result = audit(trace)
assert result["conflict_count"] == 3
assert result["dependency_issues"][0]["second"] == "b"
```

在 CI 安装项目后加入下列步骤。接入实际任务时，请改用自己的输入。

```yaml
- name: Check ToolRaceLedger control
  run: python -m toolraceledger examples/safe.json --summary
```

### 定位需要回放的时段

给 `audit` 传入 `windows=True` 即可获得 `conflict_windows`。每项包含资源、左闭右开区间、同时活跃的操作数峰值和写操作数峰值。只要至少两个操作重叠且其中至少一个正在写入，窗口就保持开放。即使写入方发生变化，首尾相接的冲突时段仍会合并。仅有读取的间隙会分隔窗口。

工具用最小堆淘汰已结束的操作，并为写入方维护独立索引。只保留前 100 个冲突示例，冲突总数、时间窗和受影响操作仍覆盖整条轨迹。

## 输入与输出

| 字段 | 约束与含义 |
|---|---|
| `operations` | 最多 10,000 个操作，每个 `id` 非空且唯一。 |
| `start, end` | 同一时钟下的有限时间，满足 `start < end`，区间左闭右开。 |
| `reads, writes, after` | 至少声明一个资源，可选的 `after` 只能填写已知前序操作。 |
| `conflicts, hotspots` | 最多列出 100 个详细示例。`conflict_count` 与各资源统计会计入每个资源上的全部冲突对。 |

失败报告中 `conflicts` 的第一项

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

## 命令行参考

| 参数 | 作用 |
|---|---|
| `bundle` | UTF-8 JSON 文件，最多 16,000,000 字节，拒绝重复键和非有限数。 |
| `--windows` | 按资源和开始时间输出冲突窗口，在摘要中显示窗口数与并发峰值。 |
| `--summary` | 输出一行结论和统计量。 |
| `--json` | 输出完整报告，默认采用此格式。 |
| `--version` | 显示版本号。 |
| `-h, --help` | 查看参数和用法。 |

| 退出码 | 含义 |
|---|---|
| `0` | 检查通过，或成功显示帮助、版本。 |
| `1` | 运行完成并发现问题。 |
| `2` | 参数、数据或输入文件无效。 |

## 适用范围与限制

导出前请统一资源别名。重叠提示需要复查，工具无法观察未声明的副作用、证明可串行化或断言数据已损坏。

[StatePact](https://github.com/mithun-27/StatePact)

## 开发与验证

请在独立环境中运行，并确保 `dist/` 为空。[CI](.github/workflows/ci.yml) 覆盖 Linux、Windows 和 macOS 上的 Python 3.11、3.12。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python tools/check_release.py --install
python -m unittest discover -s tests -v
```

[发布检查](tools/check_release.py) 会在临时目录中调用安装后的命令。若要单独重新生成原始图表，安装 `matplotlib` 后运行 `python assets/render_demo.py`，结果为 `assets/` 下的 `demo.png` 与 `fixture-chart.svg`。

[变更记录](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/ToolRaceLedger/actions/workflows/ci.yml)

## 许可证

[0BSD](LICENSE)
