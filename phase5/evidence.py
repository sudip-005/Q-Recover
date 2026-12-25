"""Label-free evidence contract for a future file-level calibrator."""

import math

from baseline.carve import MAX_BYTES, MAX_RUNS, MIN_MARGIN

from .reader import CALLS, PINNED


def candidates(report):
    """Yield header keys separately. Never use the key or final decision as a feature."""
    if (
        report.get("policy") != "beam-512-v1"
        or report.get("checkpoints") != PINNED
        or (report["method"], report["regime"], report["limit"])
        != ("beam", "calls", CALLS)
    ):
        raise ValueError("Different inference policy")
    outputs = {r["header"]: r["status"] for r in report["outputs"]}
    logs = report["search"]
    if (
        len(outputs) != len(logs)
        or len(outputs) != len(report["outputs"])
        or {r["header"]: r["status"] for r in logs} != outputs
    ):
        raise ValueError("Unpaired decisions")
    checked = []
    for r in logs:
        if r["status"] != "complete":
            continue
        if (
            any(
                type(r[k]) is not int
                for k in (
                    "terminals",
                    "evaluations",
                    "candidate_bytes",
                    "candidate_runs",
                    "passes",
                )
            )
            or r["ambiguous"]
            or r["cut"]
            or r["decision"] != "accepted"
            or not 1 <= r["terminals"] <= r["evaluations"] <= CALLS
            or not 1 <= r["candidate_bytes"] <= MAX_BYTES
            or not 1 <= r["candidate_runs"] <= MAX_RUNS
            or r["passes"] not in (1, 2)
        ):
            raise ValueError("Ineligible complete candidate")
        score, other, margin = r["score"], r["runner_up_score"], r["margin"]
        if (other is None) != (margin is None) or (
            other is not None
            and (
                not math.isfinite(other)
                or not math.isfinite(margin)
                or margin < MIN_MARGIN
                or not math.isclose(score - other, margin)
            )
        ):
            raise ValueError("Invalid runner-up evidence")
        fields = {
            k: r[k]
            for k in (
                "score",
                "stop_logp",
                "candidate_runs",
                "candidate_bytes",
                "evaluations",
                "terminals",
                "passes",
            )
        }
        if not all(
            type(v) in (int, float) and math.isfinite(v) for v in fields.values()
        ):
            raise ValueError("Non-finite evidence")
        fields["margin"] = margin
        fields["has_runner_up"] = other is not None
        checked.append((r["header"], fields))
    yield from checked
