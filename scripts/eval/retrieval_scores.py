"""Recall@k and MRR of a question set, with 95% confidence intervals. No LLM, GPU or Docker.

usage: python scripts/eval/retrieval_scores.py <rows.json>   (retrieval_metrics.py --out)

- Recall@k of one question: its required values found in the first k chunks / its required
  values. The score is the mean over the questions.
- Reciprocal rank of one question: 1 / the rank of the first chunk that holds a required value,
  0 when there is none. MRR is the mean.
- Two rankings, never mixed in one table:
  - before the version filter (`value_ranks`): the order retrieval returned, 20 chunks recorded;
  - after it (`value_ranks_applied`): the order the prompt selection receives. Only the first 10
    are sure, because the trace holds 20 chunks before the filter, so @20 is not reported.
    Not for a run with RAG_SIMPLE_RERANK_ENABLED or RAG_VERSION_COUNTERPART_ENABLED on (both
    off by default): they reorder or add chunks after the filter, which the 20 do not show.
- The interval is a percentile bootstrap over questions with a fixed seed: Recall@k is a mean of
  fractions, so a Wilson interval does not fit it.
- Two runs with the same ranks are not more questions: score one run at a time.
Prints counts and scores only, never a question or a gold value.
"""

from __future__ import annotations

import argparse
import json
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from statistics import fmean
from typing import Any

SEED = 20261231
SAMPLES = 10_000
# (title, field of the value ranks, the cutoffs, the MRR cutoff)
RANKINGS = (
    ("After the version filter", "value_ranks_applied", (1, 3, 5, 10), 10),
    ("Before the version filter", "value_ranks", (1, 3, 5, 10, 20), 20),
)


def recall_at_k(ranks: Sequence[int | None], k: int) -> float:
    """The fraction of one question's required values whose rank is at most k.

    `ranks` has one entry per required value: its rank (1 is the first chunk), or None when the
    value was not found. [2, 7] gives 0.0 at k=1, 0.5 at k=5 and 1.0 at k=10.
    Raises ValueError when `ranks` is empty (nothing to find) or k is below 1.
    """
    if not ranks or k < 1:
        raise ValueError("recall_at_k needs at least one required value and k >= 1")
    return sum(rank is not None and rank <= k for rank in ranks) / len(ranks)


def reciprocal_rank(ranks: Sequence[int | None], cutoff: int) -> float:
    """1 / the best rank of one question's values; 0 when none is within `cutoff`."""
    found = [rank for rank in ranks if rank is not None and rank <= cutoff]
    return 1 / min(found) if found else 0.0


def bootstrap_interval(
    scores: Sequence[float], *, samples: int = SAMPLES, seed: int = SEED
) -> tuple[float, float]:
    """95% percentile bootstrap of the mean: draw as many questions as there are, with
    replacement, `samples` times, and keep the middle 95% of the means."""
    if not scores:
        raise ValueError("no questions to score")
    draw = random.Random(seed)
    means = sorted(fmean(draw.choices(scores, k=len(scores))) for _ in range(samples))
    return means[int(0.025 * samples)], means[int(0.975 * samples) - 1]


def score(rows: Sequence[Mapping[str, Any]], field: str, cutoffs: Sequence[int], mrr: int
          ) -> dict[str, dict[str, float]]:  # fmt: skip
    """Metric name -> mean and interval, over the questions of `rows`."""
    ranks = [list(row[field].values()) for row in rows]
    per_question = {f"Recall@{k}": [recall_at_k(r, k) for r in ranks] for k in cutoffs}
    per_question[f"MRR@{mrr}"] = [reciprocal_rank(r, mrr) for r in ranks]
    out = {}
    for name, scores in per_question.items():
        low, high = bootstrap_interval(scores)
        out[name] = {"mean": fmean(scores), "low": low, "high": high}
    return out


def check(rows: Sequence[Mapping[str, Any]]) -> None:
    """The ranks must agree with what retrieval_metrics.py says in its own fields."""
    for row in rows:
        ranks = list(row["value_ranks"].values())
        found = [rank for rank in ranks if rank is not None]
        if (
            len(ranks) != row["required"]
            or row["gold_rank"] != min(found, default=None)
            or row["all_top20"] != (len(found) == len(ranks))
        ):
            raise SystemExit(f"{row['id']}: value_ranks disagree with gold_rank or all_top20")


def render(rows: Sequence[Mapping[str, Any]]) -> str:
    lines = [f"Questions: {len(rows)}. 95% bootstrap over questions, seed {SEED}."]
    for title, field, cutoffs, mrr in RANKINGS:
        lines += ["", f"### {title}", ""]
        if any(field not in row for row in rows):
            lines.append(f"NOT_VERIFIED: the input has no `{field}`.")
            continue
        lines += ["| Metric | Mean | 95% interval |", "|---|---|---|"]
        for name, s in score(rows, field, cutoffs, mrr).items():
            lines.append(f"| {name} | {s['mean']:.3f} | {s['low']:.3f}-{s['high']:.3f} |")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("rows", type=Path)
    args = parser.parse_args(argv)
    rows = json.loads(args.rows.read_text(encoding="utf-8"))
    if not rows:
        raise SystemExit("no questions to score")
    check(rows)
    print(render(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
