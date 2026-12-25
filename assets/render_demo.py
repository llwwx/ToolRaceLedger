"""Generate an editable SVG and high-resolution PNG from bundled fixture reports.
Run from any directory: python assets/render_demo.py (requires matplotlib).
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


GOOD = load("safe-report.json")
BAD = load("broken-report.json")
BG = "#F2F5F4"
INK = "#152B35"
MUTED = "#5F727B"
LINE = "#D8E3E1"
TEAL = "#147D75"
RED = "#C64C45"
PALE = "#E2F1ED"
ROSE = "#F9E7E3"
WHITE = "#FFFFFF"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 12,
        "svg.fonttype": "none",
        "axes.unicode_minus": False,
    }
)
fig = plt.figure(figsize=(12, 7), facecolor=BG)


def tx(x, y, s, size=12, color=INK, weight="normal", ha="left", family="DejaVu Sans"):
    fig.text(
        x,
        y,
        str(s),
        fontsize=size,
        color=color,
        fontweight=weight,
        ha=ha,
        va="center",
        fontfamily=family,
    )


def box(x, y, w, h, bg=WHITE, edge=LINE):
    fig.add_artist(
        FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.008,rounding_size=0.013",
            transform=fig.transFigure,
            fc=bg,
            ec=edge,
            lw=1,
            zorder=-1,
        )
    )


def layout(name, headline, subtitle, index):
    fig.add_artist(Rectangle((0, 0.986), 1, 0.014, transform=fig.transFigure, fc=TEAL, ec="none"))
    tx(0.051, 0.94, "AI RELIABILITY / " + name, 11, TEAL, "bold")
    tx(0.95, 0.94, index + "   •   V0.2.0", 10, MUTED, "bold", "right")
    tx(0.05, 0.862, headline, 29, INK, "bold")
    tx(0.05, 0.795, subtitle, 13, MUTED)
    box(0.05, 0.16, 0.58, 0.57)
    box(0.658, 0.16, 0.292, 0.57)
    tx(0.05, 0.085, "CONTROLLED FIXTURE  /  ACTUAL LOCAL RESULTS", 10, MUTED, "bold")
    tx(0.95, 0.085, "No model/API benchmark claims", 10, MUTED, ha="right")


def chart(x=0.09, y=0.245, w=0.50, h=0.40):
    ax = fig.add_axes([x, y, w, h], facecolor=WHITE)
    ax.spines[["right", "top", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(LINE)
    ax.tick_params(color=LINE, labelcolor=MUTED, labelsize=11, length=0)
    ax.grid(axis="y", color=LINE, lw=0.8)
    ax.set_axisbelow(True)
    return ax


def panel_title(s):
    tx(0.075, 0.682, s, 13, INK, "bold")


def right(title, big, desc, checks):
    tx(0.682, 0.682, title.upper(), 11, MUTED, "bold")
    tx(0.682, 0.608, big, 31, RED, "bold")
    tx(0.682, 0.54, desc, 12, INK, "bold")
    y = 0.445
    for status, label in checks:
        color = TEAL if status == "PASS" else RED if status == "FAIL" else MUTED
        tx(0.684, y, status, 10, color, "bold")
        tx(0.684, y - 0.044, label, 11, INK)
        y -= 0.102


def arrow(x1, y1, x2, y2, color=MUTED):
    fig.add_artist(
        FancyArrowPatch(
            (x1, y1),
            (x2, y2),
            transform=fig.transFigure,
            color=color,
            arrowstyle="-|>",
            mutation_scale=13,
            lw=1.3,
        )
    )


def finish():
    fig.savefig(ROOT / "assets" / "fixture-chart.svg", facecolor=BG)
    svg = ROOT / "assets" / "fixture-chart.svg"
    svg.write_text(
        "\n".join(line.rstrip() for line in svg.read_text(encoding="utf-8").splitlines()) + "\n",
        encoding="utf-8",
    )
    fig.savefig(ROOT / "assets" / "demo.png", dpi=180, facecolor=BG)
    plt.close(fig)


layout(
    "ToolRaceLedger",
    "Parallel work can collide.",
    "Declared read/write intervals expose shared-resource conflicts and dependency violations.",
    "05",
)
panel_title("Conflicting operation timeline")
ops = load("broken.json")["operations"]
ax = chart(0.11, 0.26, 0.48, 0.35)
for i, o in enumerate(ops):
    c = RED if o.get("writes") else TEAL
    ax.barh(i, o["end"] - o["start"], left=o["start"], height=0.42, color=c)
    ax.text(
        (o["start"] + o["end"]) / 2,
        i,
        "WRITE" if o.get("writes") else "READ",
        color=WHITE,
        ha="center",
        va="center",
        fontsize=10,
        fontweight="bold",
    )
ax.axvspan(1, 2, color=RED, alpha=0.08)
ax.set_yticks(range(len(ops)), [o["id"] + " · file:A" for o in ops])
ax.invert_yaxis()
ax.set_xticks([0, 1, 2, 3])
ax.set_xlim(0, 3.2)
ax.set_xlabel("Declared time", color=MUTED)
right(
    "Resource conflicts",
    str(BAD["conflict_count"]),
    "One resource hotspot",
    [
        ("FAIL", str(len(BAD["affected_operations"])) + " affected operations"),
        ("FAIL", str(len(BAD["dependency_issues"])) + " dependency violation"),
        ("PASS", "Separated control: 0 conflicts"),
    ],
)

finish()
