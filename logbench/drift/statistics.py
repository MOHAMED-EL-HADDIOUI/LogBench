"""Statistical functions for drift detection."""

from __future__ import annotations

import math


def KL_divergence(p: dict[str, float], q: dict[str, float]) -> float:
    """KL divergence between two discrete distributions."""
    all_keys = set(p.keys()) | set(q.keys())
    kl = 0.0
    for key in all_keys:
        p_val = p.get(key, 1e-10)
        q_val = q.get(key, 1e-10)
        if p_val > 0:
            kl += p_val * math.log(p_val / q_val)
    return max(0.0, kl)


def JS_divergence(p: dict[str, float], q: dict[str, float]) -> float:
    """Jensen-Shannon divergence (symmetric, bounded)."""
    all_keys = set(p.keys()) | set(q.keys())
    m: dict[str, float] = {}
    for key in all_keys:
        m[key] = (p.get(key, 0) + q.get(key, 0)) / 2
    return (KL_divergence(p, m) + KL_divergence(q, m)) / 2


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Cosine similarity between two vectors."""
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def PSI(expected: dict[str, float], actual: dict[str, float], bins: int = 10) -> float:
    """Population Stability Index."""
    all_keys = sorted(set(expected.keys()) | set(actual.keys()))
    if not all_keys:
        return 0.0

    step = max(1, len(all_keys) // bins)
    psi = 0.0

    for i in range(0, len(all_keys), step):
        chunk = all_keys[i:i + step]
        e_val = sum(expected.get(k, 0) for k in chunk) / len(chunk) + 1e-10
        a_val = sum(actual.get(k, 0) for k in chunk) / len(chunk) + 1e-10
        psi += (a_val - e_val) * math.log(a_val / e_val)

    return psi


def mann_whitney_u(x: list[float], y: list[float]) -> float:
    """Approximate Mann-Whitney U statistic for distribution comparison."""
    combined = sorted([(v, "x") for v in x] + [(v, "y") for v in y])
    ranks = {}
    for i, (val, group) in enumerate(combined):
        ranks.setdefault(group, []).append(i + 1)

    n1, n2 = len(x), len(y)
    if n1 == 0 or n2 == 0:
        return 0.5

    U1 = sum(ranks.get("x", [])) - n1 * (n1 + 1) / 2

    # Return p-value approximation
    mu = n1 * n2 / 2
    sigma = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    if sigma == 0:
        return 0.5
    z = (U1 - mu) / sigma
    # Approximate two-tailed p-value
    return 2 * (1 - _norm_cdf(abs(z)))


def _norm_cdf(x: float) -> float:
    """Approximate normal CDF."""
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))
