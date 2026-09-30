"""Toy calculations for the first-pass design question:
vary N and prevalence p; draw an initial simple random sample (SRS) of n0
from the whole set (no LLM stratification yet); how informative is the
prevalence estimate, and what does the remainder cost?

Table 1: informativeness of an initial SRS of n0 from N (finite population)
  - R = round_half_up(p*N), at least 1. PROTOCOL 14.2 says round(pN) without a
    tie rule; half-up is this toy's own choice (Python round() is banker's).
  - X ~ Hypergeom(N, R, n0). P(X=0): probability the sample holds no eligible
    record. "mode x": most probable X; the interval shown is for that x.
  - 95% interval of p_hat (PROTOCOL 9.2): p_hat = (x + M)/N,
    M ~ BetaBinomial(N - n0, x + 0.5, n0 - x + 0.5), 2.5/97.5 percentiles as
    exact quantiles (the protocol's 10,000-draw Monte Carlo converges to them).
  - Categories are half-open: low = [0, c1), mid = [c1, c2), high = [c2, 1].
    An interval [lo, hi] "sits in one category" iff category(lo) == category(hi)
    (so hi == c1 exactly counts as touching the next category; lo == c1 does
    not). c1 = 0.5%, c2 = 5% (middle of the PROTOCOL 10.1 grid).
  - P(single, correct): interval sits in one category AND that category is the
    true one (true p = R/N). P(single, wrong): sits in one category that is not
    the true one (a decisive misclassification; with interval-based selection
    this is the only way to pick a strategy from the wrong category).
  - p = 0.5% and 5% sit exactly on c1/c2, so their P(single) columns are
    degenerate (~alpha) by construction; 0.3%/0.7% and 4%/6% are added as the
    "just below/above the boundary" scenarios PROTOCOL 14.2 asks for.
  - Rows with n0 >= N are skipped.

Table 2: cost of the random-sampling safety layer (PROTOCOL 10.2), as a
fraction of whatever remains unchecked
  - r_found eligible records have been found by human checking (audit +
    prioritized checking); U records remain unchecked.
  - H0 "recall < 0.95" <=> at least K0 eligible remain in U,
    K0 = floor(r_found * (1 - 0.95) / 0.95) + 1 = r_found // 19 + 1.
  - m_min = smallest SRS from U with P(0 eligible in sample | K0 in U) <= 0.05
    (hypergeometric; exact rational arithmetic because the K0 = 1 rows sit
    exactly on P = 0.05). Reported as m_min/U for U in U_GRID and as the
    large-U limit 1 - 0.05**(1/K0).
  - "0 eligible in the sample" is the best case (otherwise checking continues).
    Compose a workload lower bound by hand as S/N + (1 - S/N) * m_min/U, where
    S is the number of records checked before the stopping test (audit sample
    included). No workload column is printed.

Usage: PYTHONUTF8=1 python srs_prevalence_toy.py
"""

import math
from fractions import Fraction

import numpy as np
from scipy import stats

P_GRID = [0.001, 0.003, 0.005, 0.007, 0.01, 0.02, 0.04, 0.05, 0.06, 0.10, 0.30]
P_PROTOCOL = {0.001, 0.005, 0.01, 0.02, 0.05, 0.10, 0.30}   # PROTOCOL 14.2
N_GRID = [500, 2000, 10000, 50000]                           # PROTOCOL 14.2
N0_GRID = [100, 300, 1000, 3000]
R_FOUND_GRID = [1, 2, 5, 10, 18, 19, 20, 38, 39, 50, 100, 200, 500, 1000]
U_GRID = [1000, 10000]
C1, C2 = 0.005, 0.05
ALPHA = Fraction(1, 20)
TARGET_RECALL = Fraction(19, 20)


def round_half_up(v: float) -> int:
    return math.floor(v + 0.5)


def interval_bounds(n_total: int, n0: int) -> tuple[np.ndarray, np.ndarray]:
    """95% interval of p_hat for every x in 0..n0 (PROTOCOL 9.2, exact quantiles).

    Quantiles are taken from the cumulative pmf with searchsorted (smallest m
    with cdf(m) >= q), which equals scipy's betabinom.ppf but avoids its
    generic per-element bisection.
    """
    rest = n_total - n0
    m = np.arange(rest + 1)
    lo = np.empty(n0 + 1)
    hi = np.empty(n0 + 1)
    for x in range(n0 + 1):
        cdf = np.cumsum(stats.betabinom.pmf(m, rest, x + 0.5, n0 - x + 0.5))
        lo[x] = (x + np.searchsorted(cdf, float(ALPHA) / 2)) / n_total
        hi[x] = (x + np.searchsorted(cdf, 1 - float(ALPHA) / 2)) / n_total
    return lo, hi


def category(v: float) -> int:
    return 0 if v < C1 else (1 if v < C2 else 2)


def table1() -> None:
    print("== Table 1: initial SRS of n0 from N (finite population) ==", flush=True)
    print(f"  interval: PROTOCOL 9.2 Beta-Binomial, 2.5/97.5 percentiles; "
          f"categories [0,{C1:.1%}) / [{C1:.1%},{C2:.0%}) / [{C2:.0%},1]; "
          f"R = round_half_up(p*N), min 1; * = p on the PROTOCOL 14.2 grid", flush=True)
    print(f"  {'N':>6} {'n0':>5} {'p':>7} {'R':>6} {'P(X=0)':>7} {'mode x':>6} "
          f"{'95% interval at mode x':>24} {'P(single,correct)':>18} {'P(single,wrong)':>16}",
          flush=True)
    for n_total in N_GRID:
        for n0 in N0_GRID:
            if n0 >= n_total:
                continue
            lo, hi = interval_bounds(n_total, n0)
            cat_lo = np.array([category(v) for v in lo])
            single = cat_lo == np.array([category(v) for v in hi])
            xs = np.arange(n0 + 1)
            for p in P_GRID:
                r = max(1, round_half_up(p * n_total))
                true_cat = category(r / n_total)
                pmf = stats.hypergeom(n_total, r, n0).pmf(xs)
                x_mode = int(np.argmax(pmf))
                p_correct = float(pmf @ (single & (cat_lo == true_cat)))
                p_wrong = float(pmf @ (single & (cat_lo != true_cat)))
                tag = "*" if p in P_PROTOCOL else " "
                print(f"  {n_total:>6} {n0:>5} {p:>6.1%}{tag} {r:>6} {pmf[0]:>7.1%} {x_mode:>6} "
                      f"{'[' + f'{lo[x_mode]:.2%}' + ', ' + f'{hi[x_mode]:.2%}' + ']':>24} "
                      f"{p_correct:>18.1%} {p_wrong:>16.1%}", flush=True)


def k0(r_found: int) -> int:
    """Smallest K with r_found/(r_found+K) < TARGET_RECALL (closed form)."""
    return math.floor(r_found * (1 - TARGET_RECALL) / TARGET_RECALL) + 1


def p_zero(u: int, k: int, m: int) -> Fraction:
    """P(no eligible in an SRS of m from U holding K eligible) = C(U-m,K)/C(U,K).

    Exact rational on purpose: stats.hypergeom.pmf(0) agrees numerically, but the
    K0 = 1 rows land exactly on P = ALPHA and the <= comparison must not depend
    on floating-point rounding.
    """
    p = Fraction(1)
    for i in range(k):
        if u - m - i <= 0:
            return Fraction(0)
        p *= Fraction(u - m - i, u - i)
    return p


def m_min(u: int, k: int) -> int:
    """Smallest m with P(X=0) <= ALPHA; 0 when H0 is impossible (k > u)."""
    if k > u:
        return 0
    lo, hi = 0, u - k + 1          # P(X=0) is non-increasing in m and is 0 at u-k+1
    while lo < hi:
        mid = (lo + hi) // 2
        if p_zero(u, k, mid) <= ALPHA:
            hi = mid
        else:
            lo = mid + 1
    return lo


def table2() -> None:
    print("\n== Table 2: stopping-test sample as a fraction of the unchecked remainder U ==",
          flush=True)
    print(f"  H0: recall < {float(TARGET_RECALL):.0%} <=> K0 = floor(r_found/19)+1 eligible "
          f"remain in U; reject when P(0 in sample) <= {float(ALPHA):.2f} (hypergeometric)",
          flush=True)
    cols = "".join(f" {'m/U (U=' + str(u) + ')':>14}" for u in U_GRID)
    print(f"  {'r_found':>7} {'K0':>4}{cols} {'large-U limit':>14}", flush=True)
    for r in R_FOUND_GRID:
        k = k0(r)
        parts = "".join(f" {m_min(u, k) / u:>14.1%}" for u in U_GRID)
        print(f"  {r:>7} {k:>4}{parts} {1 - float(ALPHA) ** (1 / k):>14.1%}", flush=True)


if __name__ == "__main__":
    table1()
    table2()
