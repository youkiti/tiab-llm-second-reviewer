"""Sample size and power calculations for the primary success criterion.

Primary criterion: one-sided 95% lower confidence limit of pi exceeds PI0,
where pi = P(sensitivity >= 0.95 per review) under the worst-case assumption
that within-review runs are perfectly correlated (one review = one Bernoulli
trial). Clopper-Pearson (exact) limits are used.

Reproduces the tables in docs/statistical_appendix.md.

Usage:
    pip install scipy
    python scripts/sample_size_power.py
"""

import math

from scipy import stats

ALPHA = 0.05  # one-sided


def lower_limit(x: int, n: int, alpha: float = ALPHA) -> float:
    """One-sided (1-alpha) Clopper-Pearson lower confidence limit for x/n."""
    if x == 0:
        return 0.0
    return stats.beta.ppf(alpha, x, n - x + 1)


def min_n_zero_failures(pi0: float, alpha: float = ALPHA) -> int:
    """Minimum n such that the lower limit exceeds pi0 with zero failures."""
    return math.ceil(math.log(alpha) / math.log(pi0))


def max_failures(n: int, pi0: float, alpha: float = ALPHA) -> int:
    """Maximum number of failed reviews such that the lower limit still exceeds pi0.

    Returns -1 if the criterion cannot be met even with zero failures.
    """
    best = -1
    for f in range(n):
        if lower_limit(n - f, n, alpha) > pi0:
            best = f
        else:
            break
    return best


def power(n: int, pi0: float, pi_true: float, alpha: float = ALPHA) -> float:
    """P(criterion met | true success probability pi_true)."""
    f = max_failures(n, pi0, alpha)
    if f < 0:
        return 0.0
    return stats.binom.cdf(f, n, 1.0 - pi_true)


def main() -> None:
    print("== Minimum n with zero failures ==")
    for pi0 in (0.95, 0.90, 0.85):
        print(f"  pi0={pi0}: n >= {min_n_zero_failures(pi0)}")

    print("\n== Allowed failures by external-validation n ==")
    print(f"  {'n':>4} {'pi0=0.95':>9} {'pi0=0.90':>9}")
    for n in (50, 59, 61, 69, 82, 100, 110, 120, 132, 150):
        print(f"  {n:>4} {max_failures(n, 0.95):>9} {max_failures(n, 0.90):>9}")

    # n=61 is the fixed external-validation set of protocol v2.0 (D-35).
    print("\n== Lower limits at n=61 (protocol v2.0 external validation) ==")
    print(f"  {'failures':>8} {'lower':>7} {'> 0.90':>7}")
    for f in range(4):
        limit = lower_limit(61 - f, 61)
        print(f"  {f:>8} {limit:>7.4f} {str(limit > 0.90):>7}")

    print("\n== Power ==")
    header = f"  {'n':>4} {'pi0':>5} {'allow':>6}" + "".join(
        f" {'true=' + str(p):>10}" for p in (0.95, 0.98, 0.99)
    )
    print(header)
    for n in (61, 69, 100, 120, 132):
        for pi0 in (0.95, 0.90):
            f = max_failures(n, pi0)
            row = f"  {n:>4} {pi0:>5} {f:>6}" + "".join(
                f" {power(n, pi0, pt):>10.3f}" for pt in (0.95, 0.98, 0.99)
            )
            print(row)

    print("\n== Discreteness of the 95% sensitivity threshold ==")
    for r in (5, 10, 19, 20, 40, 100):
        print(f"  R={r:>3}: allowed misses = {math.floor(0.05 * r)}")


if __name__ == "__main__":
    main()
