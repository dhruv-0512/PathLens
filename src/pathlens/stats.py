"""Independent Bernoulli trials and fixed-margin contingency tables."""
from math import comb, exp, fsum, lgamma, log, log1p, sqrt
from statistics import NormalDist


def wilson(k, n, alpha=0.05):
    if not 0 <= k <= n or not n or not 0 < alpha < 1:
        raise ValueError("Invalid Wilson arguments")
    z = NormalDist().inv_cdf(1 - alpha / 2)
    p = k / n
    center = k + z*z / 2
    delta = z * sqrt(k * (1-p) + z*z / 4)
    return (max(0, (center-delta)/(n+z*z)), min(1, (center+delta)/(n+z*z)))


def fisher(x, y):
    """Two-sided Fisher p-value, including equally probable allocations."""
    a, b = x
    c, d = y
    if min(a, b, c, d) < 0:
        raise ValueError("Negative cell count")
    m, n, k = a+b, c+d, b+d

    def weight(i):
        return comb(m, i) * comb(n, k-i)

    observed = weight(b)
    eligible = (weight(i) for i in range(max(0, k-n), min(m, k)+1))
    return sum(w for w in eligible if w <= observed) / comb(m+n, k)


def upper_tail(k, n, p):
    """P(X >= k) for X ~ Binomial(n,p), without subtracting near-one CDFs."""
    if not 0 <= k <= n or not 0 <= p <= 1:
        raise ValueError("Invalid binomial arguments")
    if k == 0 or p == 1:
        return 1.0
    if p == 0:
        return 0.0
    constant = lgamma(n+1)
    a, b = log(p), log1p(-p)
    return min(1., fsum(exp(constant-lgamma(i+1)-lgamma(n-i+1)+i*a+(n-i)*b)
                        for i in range(k, n+1)))
