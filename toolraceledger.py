"""Audit half-open resource access intervals and a declared dependency graph."""

import heapq
import math
from itertools import islice


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def _finite_number(token):
    import math

    value = float(token)
    if not math.isfinite(value):
        raise ValueError("nonfinite JSON number")
    return value


def _read_json(text):
    import json

    return json.loads(
        text,
        object_pairs_hook=_unique_object,
        parse_constant=_finite_number,
        parse_float=_finite_number,
    )


def _windows(resource, access):
    events = {}
    for start, end, _, write in access:
        for time, delta in ((start, 1), (end, -1)):
            change = events.setdefault(time, [0, 0])
            change[0] += delta
            change[1] += delta * write
    active = writers = 0
    current = None
    for time, (n, w) in sorted(events.items()):
        # Group simultaneous endings and starts before judging a half-open interval.
        active += n
        writers += w
        if active > 1 and writers:
            if current is None:
                current = {"resource": resource, "start": time, "peak_active": 0, "peak_writers": 0}
            current["peak_active"] = max(current["peak_active"], active)
            current["peak_writers"] = max(current["peak_writers"], writers)
        elif current is not None:
            yield {**current, "end": time}
            current = None


def _sweep(resource, access, conflicts, affected):
    # Dicts preserve insertion order for the first 100 examples. The heap
    # expires old intervals without a linear scan of every active operation.
    active = {}
    writers = {}
    expiry = []
    untouched_reads = set()
    untouched_writes = set()
    count = 0
    for start, end, identifier, write in sorted(access):
        while expiry and expiry[0][0] <= start:
            _, old = heapq.heappop(expiry)
            del active[old]
            writers.pop(old, None)
            untouched_reads.discard(old)
            untouched_writes.discard(old)
        matches = active if write else writers
        count += len(matches)
        if matches:
            affected.add(identifier)
            # Each earlier operation enters the affected set at most once here.
            affected.update(untouched_writes)
            untouched_writes.clear()
            if write:
                affected.update(untouched_reads)
                untouched_reads.clear()
            for first, (stop, was_write) in islice(matches.items(), 100 - len(conflicts)):
                conflicts.append(
                    {
                        "resource": resource,
                        "first": first,
                        "second": identifier,
                        "type": "write_write" if write and was_write else "read_write",
                        "overlap": [start, min(end, stop)],
                    }
                )
        else:
            (untouched_writes if write else untouched_reads).add(identifier)
        active[identifier] = (end, write)
        if write:
            writers[identifier] = (end, write)
        heapq.heappush(expiry, (end, identifier))
    return count


def audit(b, *, windows=False):
    if not isinstance(b, dict):
        raise ValueError("JSON object required")
    ops = b["operations"]
    if not isinstance(ops, list) or len(ops) > 10000:
        raise ValueError("operations list <=10000")
    idx = {}
    issues = []
    for x in ops:
        i = x["id"]
        if not isinstance(i, str) or not i or i in idx:
            raise ValueError("unique nonempty operation IDs")
        a, z = x["start"], x["end"]
        if (
            type(a) not in (int, float)
            or type(z) not in (int, float)
            or not math.isfinite(a)
            or not math.isfinite(z)
            or z <= a
        ):
            raise ValueError("finite positive half-open intervals")
        for k in ("reads", "writes", "after"):
            if not isinstance(x.get(k, []), list) or not all(
                isinstance(v, str) and v for v in x.get(k, [])
            ):
                raise ValueError("resource/dependency IDs must be strings")
        if not (x.get("reads") or x.get("writes")):
            raise ValueError("each op needs at least one resource declaration")
        idx[i] = x
    indegree = {i: 0 for i in idx}
    edges = {i: [] for i in idx}
    for i, x in idx.items():
        for p in sorted(set(x.get("after", []))):
            if p not in idx:
                raise ValueError("unknown predecessor " + p)
            indegree[i] += 1
            edges[p].append(i)
            if idx[p]["end"] > x["start"]:
                issues.append({"type": "dependency_order", "first": p, "second": i})
    q = [i for i, n in indegree.items() if not n]
    heapq.heapify(q)
    seen = 0
    while q:
        i = heapq.heappop(q)
        seen += 1
        for y in edges[i]:
            indegree[y] -= 1
            if not indegree[y]:
                heapq.heappush(q, y)
    if seen != len(idx):
        issues.append({"type": "cycle", "unresolved": sorted(i for i in idx if indegree[i])})
    resources = {}
    for i, x in idx.items():
        w = set(x.get("writes", []))
        for r in set(x.get("reads", [])) | w:
            resources.setdefault(r, []).append((x["start"], x["end"], i, r in w))
    # Per-resource sweep. Count all conflicts but bound examples.
    count = 0
    conflicts = []
    hotspots = []
    affected = set()
    spans = []
    for r, access in sorted(resources.items()):
        resource_count = _sweep(r, access, conflicts, affected)
        count += resource_count
        if windows and resource_count:
            spans.extend(_windows(r, access))
        hotspots.append({"resource": r, "conflicts": resource_count, "operations": len(access)})
    report = {
        "pass": not issues and count == 0,
        "operations": len(ops),
        "conflict_count": count,
        "conflicts": conflicts,
        "hotspots": sorted(hotspots, key=lambda r: (-r["conflicts"], r["resource"])),
        "affected_operations": sorted(affected),
        "dependency_issues": issues,
    }

    if windows:
        report["conflict_windows"] = spans
    return report


__version__ = "0.2.1"


def main(argv=None):
    import argparse
    import json
    import sys
    from pathlib import Path

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=f"toolraceledger {__version__}")
    output = p.add_mutually_exclusive_group()
    output.add_argument("--summary", action="store_true", help="Print a one-line verdict")
    output.add_argument("--json", action="store_true", help="Print the full JSON report (default)")
    p.add_argument(
        "--windows",
        action="store_true",
        help="Compute continuous conflict windows and peak concurrency per resource",
    )
    p.add_argument("bundle", type=Path)
    a = p.parse_args(argv)
    try:
        if a.bundle.stat().st_size > 16_000_000:
            raise ValueError("input exceeds 16 MB")
        b = _read_json(a.bundle.read_text(encoding="utf-8"))
        r = audit(b, windows=a.windows)
        if a.summary:
            verdict = "PASS" if r["pass"] else "REVIEW"
            suffix = ""
            if a.windows:
                spans = r["conflict_windows"]
                peak = max((span["peak_active"] for span in spans), default=0)
                suffix = f"  windows={len(spans)}  peak={peak}"
            print(
                f"{verdict}  operations={r['operations']}  conflicts={r['conflict_count']}  dependency_issues={len(r['dependency_issues'])}{suffix}"
            )
        else:
            print(json.dumps(r, indent=2, ensure_ascii=True, allow_nan=False))
        return 0 if r["pass"] else 1
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        ImportError,
        OverflowError,
        AttributeError,
        IndexError,
        ArithmeticError,
        RecursionError,
    ) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
