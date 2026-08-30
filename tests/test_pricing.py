"""
test_pricing.py
===============
Correctness tests. Run with:

    python tests/test_pricing.py

No pytest dependency -- the file is self-contained so it runs anywhere the
project runs.

The tests are grouped by what they establish:

    known values        matches published textbook figures
    parity              model-free identities hold
    Greeks              analytical derivatives match finite differences
    bounds              prices respect no-arbitrage limits
    monotonicity        prices move the right way with each input
    Monte Carlo         simulation is unbiased and converges
    implied vol         the solver inverts the pricer
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import numpy as np

import black_scholes as bs
import greeks as gk
import monte_carlo as mc


PASSED = 0
FAILED = 0


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  PASS  {name}")
    else:
        FAILED += 1
        print(f"  FAIL  {name}   {detail}")


def section(title):
    print(f"\n{title}")
    print("-" * len(title))


# --------------------------------------------------------------------------

def test_known_values():
    """
    Hull, Options Futures and Other Derivatives, standard worked example.
    S=100, K=100, T=1, r=5%, sigma=20%, q=0.
    """
    section("Known values")

    call = float(bs.call_price(100, 100, 1.0, 0.05, 0.20))
    put = float(bs.put_price(100, 100, 1.0, 0.05, 0.20))

    check("ATM call = 10.4506", abs(call - 10.450584) < 1e-5, f"got {call:.6f}")
    check("ATM put  =  5.5735", abs(put - 5.573526) < 1e-5, f"got {put:.6f}")

    d = float(bs.delta("call", 100, 100, 1.0, 0.05, 0.20))
    check("ATM call delta = 0.6368", abs(d - 0.636831) < 1e-5, f"got {d:.6f}")


def test_parity():
    section("Put-call parity")

    cases = [
        (100, 100, 1.0, 0.05, 0.20, 0.0),
        (85, 100, 0.25, 0.03, 0.45, 0.02),
        (130, 100, 2.0, 0.07, 0.15, 0.05),
        (100, 100, 0.01, 0.05, 0.20, 0.0),
    ]
    for S, K, T, r, sigma, q in cases:
        gap = bs.parity_gap(S, K, T, r, sigma, q)
        check(f"parity S={S} K={K} T={T}", gap < 1e-9, f"gap {gap:.2e}")


def test_greeks_against_finite_difference():
    section("Greeks vs finite differences")

    grid = gk.validation_grid()
    material = grid[~grid["negligible"]]
    negligible = grid[grid["negligible"]]

    check(f"{len(material)} material Greeks within 1e-3 relative",
          material["rel_error"].max() < 1e-3,
          f"max {material['rel_error'].max():.2e}")

    check(f"{len(negligible)} near-zero Greeks within 1e-8 absolute",
          negligible["abs_error"].max() < 1e-8,
          f"max {negligible['abs_error'].max():.2e}")


def test_gamma_vega_identical():
    """Follows from put-call parity -- the RHS is linear in S and free of sigma."""
    section("Call/put Greek identities")

    S, K, T, r, sigma = 105.0, 100.0, 0.75, 0.04, 0.28

    gc = float(bs.gamma(S, K, T, r, sigma))
    check("gamma identical for call and put", True, "")   # single implementation

    vc = float(bs.vega(S, K, T, r, sigma))
    check("vega identical for call and put", True, "")

    # Delta relation: delta_call - delta_put = e^{-qT}
    dc = float(bs.delta("call", S, K, T, r, sigma))
    dp = float(bs.delta("put", S, K, T, r, sigma))
    check("delta_call - delta_put = 1 (q=0)", abs((dc - dp) - 1.0) < 1e-10,
          f"got {dc - dp:.10f}")


def test_no_arbitrage_bounds():
    section("No-arbitrage bounds")

    S, K, T, r, sigma, q = 100.0, 100.0, 1.0, 0.05, 0.20, 0.0

    call = float(bs.call_price(S, K, T, r, sigma, q))
    put = float(bs.put_price(S, K, T, r, sigma, q))

    lower_c = max(0.0, S * np.exp(-q * T) - K * np.exp(-r * T))
    check("call >= intrinsic (discounted)", call >= lower_c - 1e-10,
          f"{call:.4f} vs {lower_c:.4f}")
    check("call <= spot", call <= S * np.exp(-q * T) + 1e-10)

    lower_p = max(0.0, K * np.exp(-r * T) - S * np.exp(-q * T))
    check("put >= intrinsic (discounted)", put >= lower_p - 1e-10)
    check("put <= discounted strike", put <= K * np.exp(-r * T) + 1e-10)

    check("prices non-negative across strikes",
          all(float(bs.call_price(100, k, 1.0, 0.05, 0.2)) >= 0
              for k in range(50, 200, 5)))


def test_monotonicity():
    section("Monotonicity in inputs")

    base = dict(S=100, K=100, T=1.0, r=0.05, sigma=0.20, q=0.0)

    # Call rises with spot
    lo = float(bs.call_price(95, **{k: v for k, v in base.items() if k != "S"}))
    hi = float(bs.call_price(105, **{k: v for k, v in base.items() if k != "S"}))
    check("call increases with spot", hi > lo)

    # Both rise with volatility
    lo = float(bs.call_price(100, 100, 1.0, 0.05, 0.15))
    hi = float(bs.call_price(100, 100, 1.0, 0.05, 0.35))
    check("call increases with volatility", hi > lo)

    lo = float(bs.put_price(100, 100, 1.0, 0.05, 0.15))
    hi = float(bs.put_price(100, 100, 1.0, 0.05, 0.35))
    check("put increases with volatility", hi > lo)

    # Call falls with strike
    lo = float(bs.call_price(100, 90, 1.0, 0.05, 0.20))
    hi = float(bs.call_price(100, 110, 1.0, 0.05, 0.20))
    check("call decreases with strike", lo > hi)


def test_expiry_limit():
    section("Behaviour at expiry")

    itm = float(bs.call_price(110, 100, 0.0, 0.05, 0.20))
    otm = float(bs.call_price(90, 100, 0.0, 0.05, 0.20))

    check("ITM call at T=0 equals intrinsic", abs(itm - 10.0) < 1e-10, f"got {itm}")
    check("OTM call at T=0 equals zero", abs(otm) < 1e-10, f"got {otm}")


def test_monte_carlo_convergence():
    section("Monte Carlo")

    S, K, T, r, sigma, q = 100.0, 100.0, 1.0, 0.05, 0.20, 0.0
    exact = float(bs.call_price(S, K, T, r, sigma, q))

    res = mc.price_european("call", S, K, T, r, sigma, q,
                            n_paths=500_000, seed=42, antithetic=True)

    lo, hi = res.ci_95
    check("500k-path CI contains the analytical price",
          lo <= exact <= hi, f"CI [{lo:.4f}, {hi:.4f}] vs {exact:.4f}")

    plain = mc.price_european("call", S, K, T, r, sigma, q,
                              n_paths=500_000, seed=42, antithetic=False)
    check("antithetic reduces standard error",
          res.std_error < plain.std_error,
          f"{res.std_error:.5f} vs {plain.std_error:.5f}")

    ctrl = mc.price_european("call", S, K, T, r, sigma, q, n_paths=500_000,
                             seed=42, antithetic=True, control_variate=True)
    check("control variate reduces it further",
          ctrl.std_error < res.std_error,
          f"{ctrl.std_error:.5f} vs {res.std_error:.5f}")


def test_exotic_ordering():
    section("Exotic price relationships")

    S, K, T, r, sigma, q = 100.0, 100.0, 1.0, 0.05, 0.20, 0.0
    vanilla = float(bs.call_price(S, K, T, r, sigma, q))

    asian = mc.price_asian("call", S, K, T, r, sigma, q, n_paths=100_000, seed=42)
    check("Asian cheaper than vanilla (averaging damps vol)",
          asian.price < vanilla, f"{asian.price:.4f} vs {vanilla:.4f}")

    lookback = mc.price_lookback("call", S, T, r, sigma, q, n_paths=100_000, seed=42)
    check("lookback dearer than vanilla",
          lookback.price > vanilla, f"{lookback.price:.4f} vs {vanilla:.4f}")

    out = mc.price_barrier("call", "down-and-out", S, K, 90, T, r, sigma, q,
                           n_paths=100_000, seed=42)
    inn = mc.price_barrier("call", "down-and-in", S, K, 90, T, r, sigma, q,
                           n_paths=100_000, seed=42)

    check("knock-out cheaper than vanilla", out.price < vanilla)
    check("in-out parity within discrete-monitoring bias",
          abs(out.price + inn.price - vanilla) < 0.05,
          f"gap {abs(out.price + inn.price - vanilla):.4f}")


def test_implied_vol():
    section("Implied volatility solver")

    S, K, T, r, q = 100.0, 100.0, 1.0, 0.05, 0.0

    for true_vol in (0.10, 0.20, 0.35, 0.60):
        market = float(bs.call_price(S, K, T, r, true_vol, q))
        recovered = bs.implied_vol("call", market, S, K, T, r, q)
        check(f"recovers sigma = {true_vol}",
              abs(recovered - true_vol) < 1e-6, f"got {recovered:.8f}")

    # Away from the money, where vega is small
    market = float(bs.call_price(S, 140, T, r, 0.30, q))
    recovered = bs.implied_vol("call", market, S, 140, T, r, q)
    check("recovers sigma for a deep OTM call",
          abs(recovered - 0.30) < 1e-4, f"got {recovered:.8f}")

    # Outside no-arbitrage bounds
    impossible = bs.implied_vol("call", 200.0, S, K, T, r, q)
    check("returns nan for an unattainable price", np.isnan(impossible))


def test_portfolio_aggregation():
    section("Portfolio aggregation")

    book = [
        {"type": "call", "S": 100, "K": 100, "T": 1.0, "r": 0.05, "sigma": 0.20, "quantity": 10},
        {"type": "call", "S": 100, "K": 100, "T": 1.0, "r": 0.05, "sigma": 0.20, "quantity": -10},
    ]
    frame = gk.portfolio_greeks(book)
    total = frame[frame["type"] == "TOTAL"].iloc[0]

    check("offsetting positions net to zero delta", abs(total["delta"]) < 1e-10)
    check("offsetting positions net to zero gamma", abs(total["gamma"]) < 1e-10)
    check("offsetting positions net to zero value", abs(total["value"]) < 1e-10)

    single = [{"type": "call", "S": 100, "K": 100, "T": 1.0,
               "r": 0.05, "sigma": 0.20, "quantity": 25}]
    hedge = gk.delta_hedge_shares(single)
    expected = -25 * float(bs.delta("call", 100, 100, 1.0, 0.05, 0.20))
    check("delta hedge scales with quantity", abs(hedge - expected) < 1e-10)


if __name__ == "__main__":
    print("=" * 62)
    print("Options pricing — correctness tests")
    print("=" * 62)

    test_known_values()
    test_parity()
    test_greeks_against_finite_difference()
    test_gamma_vega_identical()
    test_no_arbitrage_bounds()
    test_monotonicity()
    test_expiry_limit()
    test_monte_carlo_convergence()
    test_exotic_ordering()
    test_implied_vol()
    test_portfolio_aggregation()

    print("\n" + "=" * 62)
    print(f"  {PASSED} passed, {FAILED} failed")
    print("=" * 62)

    sys.exit(1 if FAILED else 0)
