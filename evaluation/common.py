"""Shared deterministic baseline expectations and statistical helpers for Phase C6.

Used by both evaluation/*.py and evaluation/reproduce_check.py so that all
random baselines are exact deterministic expectations (no sampling variance).
"""

from __future__ import annotations

from math import comb
from typing import Dict, Iterable, List, Sequence, Set, Tuple, Union

import numpy as np


def rota_expected_skill(avail_skills: Dict[str, float]) -> float:
    """(a) Deterministic Rota Top-1 Skill: per-incident mean true_skill over available engineers."""
    if not avail_skills:
        return 0.0
    return float(np.mean(list(avail_skills.values())))


def rota_expected_top3_prob(n_avail: int) -> float:
    """Analytic probability that the single best available engineer is in a random draw of 3."""
    if n_avail <= 0:
        return 0.0
    return float(min(1.0, 3.0 / n_avail))


def random_applicable_fix_expected_success(
    applicable_fix_ids: Sequence[str],
    fix_success_map: Dict[str, float],
    default: float = 0.75,
) -> float:
    """(b) Deterministic Random Applicable Fix Success: per-incident mean historical success over applicable fixes."""
    if not applicable_fix_ids:
        return float(default)
    vals = [float(fix_success_map.get(str(fid), default)) for fid in applicable_fix_ids]
    return float(np.mean(vals))


def random_retrieval_expected_purity(
    history_issue_types: Iterable[str],
    target_issue: str,
) -> float:
    """Analytic expected top-3 issue-type purity under uniform random retrieval without replacement."""
    issues = list(history_issue_types)
    if not issues:
        return 0.0
    return float(sum(1 for it in issues if it == target_issue) / len(issues))


def random_cell_expected_precision(
    pool_cells: Sequence[str],
    live_hits: Set[Tuple[str, str]],
    issue_type: str,
    k: int = 3,
) -> float:
    """(c) Analytic expected hit probability when drawing k cells uniformly without replacement.

    P(at least 1 hit in k draws) = 1 - C(N - H, k) / C(N, k)
    where N = len(pool_cells) and H = number of eligible cells in pool_cells that suffer
    a live incident of `issue_type`.
    """
    n_pool = len(pool_cells)
    if n_pool == 0 or k <= 0:
        return 0.0
    k_draw = min(k, n_pool)
    n_hits = sum(1 for c in pool_cells if (c, issue_type) in live_hits)
    if n_hits == 0:
        return 0.0
    if n_pool - n_hits < k_draw:
        return 1.0
    p_no_hit = comb(n_pool - n_hits, k_draw) / comb(n_pool, k_draw)
    return float(1.0 - p_no_hit)


def compute_bootstrap_ci(
    values: Union[np.ndarray, List[float]],
    n_resamples: int = 1000,
    seed: int = 42,
) -> Tuple[float, float]:
    """Compute 95% percentile bootstrap confidence interval for the mean."""
    arr = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    resamples = rng.choice(arr, size=(n_resamples, len(arr)), replace=True)
    means = np.mean(resamples, axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def holm_bonferroni(p_values: List[float]) -> List[float]:
    """Apply Holm-Bonferroni step-down family-wise error correction."""
    m = len(p_values)
    if m == 0:
        return []
    sorted_indices = np.argsort(p_values)
    adjusted = [0.0] * m
    running_max = 0.0
    for rank, idx in enumerate(sorted_indices):
        adj = (m - rank) * p_values[idx]
        running_max = max(running_max, adj)
        adjusted[idx] = min(1.0, running_max)
    return adjusted
