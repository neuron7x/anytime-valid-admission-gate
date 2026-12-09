"""The statistics of the gate. Integers in, integers out.

Rates and probabilities are parts per billion. Transcendental arithmetic uses only `Decimal.exp` and
`Decimal.ln`, which are correctly rounded and therefore give the same digits on every platform; the
hypergeometric bounds are exact integer arithmetic. No float takes part in a decision.
"""
from __future__ import annotations

from decimal import MAX_EMAX, MIN_EMIN, Decimal, localcontext
from math import comb

PPB = 10**9
PREC = 40
GRID = tuple(Decimal(2) ** j for j in range(-8, 4))  # mixing grid of the exponential e-processes
BASEL = 607927101  # 6 / pi^2 in parts per billion, rounded down, so that sum over i of BASEL / i^2 <= 10^9


def eps_upper(k: int, n: int, alpha: int) -> int:
    """Anytime-valid upper confidence bound on a Bernoulli rate after k events in n trials.

    For a candidate rate p,  E_n(p) = mean over the grid of exp(-lam*k) / (1 - p(1 - e^-lam))^n, plus a
    point mass at lam = infinity (which is (1-p)^-n when k = 0), is a nonnegative supermartingale started
    at 1 whenever the true rate is >= p. By Ville's inequality it ever reaches 1/alpha with probability
    <= alpha, so the smallest rejected p bounds the rate from above for every n simultaneously.
    """
    with localcontext() as ctx:
        ctx.prec, ctx.Emax, ctx.Emin = PREC, MAX_EMAX, MIN_EMIN
        threshold = Decimal(PPB) / alpha

        def e(u: int) -> Decimal:
            p = Decimal(u) / PPB
            total = (-n * (1 - p).ln()).exp() / 2 if k == 0 else Decimal(0)
            for lam in GRID:
                total += (-lam * k - n * (1 - p * (1 - (-lam).exp())).ln()).exp() / (2 * len(GRID))
            return total

        lo, hi = 0, PPB
        while hi - lo > 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if e(mid) < threshold else (lo, mid)
        return hi


def fp_upper(n: int, eps: int, alpha: int) -> int:
    """Anytime-valid upper bound on the number of events among n trials whose conditional rate is <= eps.

    E_n(s) = mean over the grid of exp(lam*s) / (1 + eps(e^lam - 1))^n is a nonnegative supermartingale
    started at 1 in the running event count s; the largest s it leaves below 1/alpha is an upper bound
    on the count for every n simultaneously, with probability >= 1 - alpha.
    """
    with localcontext() as ctx:
        ctx.prec, ctx.Emax, ctx.Emin = PREC, MAX_EMAX, MIN_EMIN
        threshold, p = Decimal(PPB) / alpha, Decimal(eps) / PPB

        def e(s: int) -> Decimal:
            return sum((lam * s - n * (1 + p * (lam.exp() - 1)).ln()).exp() for lam in GRID) / len(GRID)

        if e(n) < threshold:
            return n
        lo, hi = 0, n
        while hi - lo > 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if e(mid) < threshold else (lo, mid)
        return lo


def hyper_upper(w: int, pop: int, n: int, alpha: int) -> int:
    """Largest number of wrong items in a population of `pop` that is consistent, at level alpha,
    with finding w wrong in a uniform sample of n drawn without replacement. Exact."""
    def plausible(bad: int) -> bool:  # P(X <= w | bad) > alpha
        return sum(comb(bad, i) * comb(pop - bad, n - i) for i in range(w + 1)) * PPB > alpha * comb(pop, n)

    lo, hi = w, pop + 1  # more wrong than pop - (n - w) is impossible and therefore never plausible
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if plausible(mid) else (lo, mid)
    return lo


def hyper_rejects(w: int, pop: int, bad: int, n: int, alpha: int) -> bool:
    """True if finding >= w wrong in a uniform sample of n has probability <= alpha
    when at most `bad` of the `pop` items are wrong. Exact."""
    bad = min(bad, pop)
    return sum(comb(bad, i) * comb(pop - bad, n - i) for i in range(w, n + 1)) * PPB <= alpha * comb(pop, n)


def spend(alpha: int, i: int) -> int:
    """The i-th share (i = 1, 2, ...) of an error budget: alpha * 6 / (pi^2 i^2), rounded down.
    The shares over all i sum to at most alpha."""
    return alpha * BASEL // (PPB * i * i)
