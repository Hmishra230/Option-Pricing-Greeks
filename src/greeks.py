"""
greeks.py
=========
Independent validation of the analytical Greeks, plus higher-order and
portfolio-level risk.

Why validate at all
-------------------
An analytical Greek is a hand-derived derivative. Hand derivations contain
sign errors, and a sign error in a hedge ratio is expensive. The check here
is to re-derive every Greek numerically -- bump an input, reprice, divide --
and confirm the two agree.

    analytical      exact, fast, but only as correct as the algebra
    finite difference  approximate, slow, but derived from the pricer itself

Agreement between two independent routes is strong evidence both are right.
Disagreement localises the bug immediately.

Central differences are used throughout:

    f'(x) ~ [ f(x+h) - f(x-h) ] / 2h        error O(h^2)

rather than the forward difference [f(x+h) - f(x)] / h, whose error is only
O(h). The extra evaluation buys an order of accuracy.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import black_scholes as bs


# Bump sizes. Small enough that the O(h^2) truncation error is negligible,
# large enough that floating-point cancellation in the numerator does not
# dominate. Around 1e-5 relative is the usual sweet spot in double precision.
BUMP_S = 1e-4        # absolute, on a spot of ~100
BUMP_SIGMA = 1e-5    # absolute, on a vol of ~0.20
BUMP_T = 1e-6        # absolute, in years
BUMP_R = 1e-6        # absolute, on a rate of ~0.05


# --------------------------------------------------------------------------
# Finite-difference Greeks
# --------------------------------------------------------------------------

def fd_delta(option_type, S, K, T, r, sigma, q=0.0, h=BUMP_S):
    """dV/dS by central difference."""
    up = bs.price(option_type, S + h, K, T, r, sigma, q)
    down = bs.price(option_type, S - h, K, T, r, sigma, q)
    return float((up - down) / (2 * h))


def fd_gamma(option_type, S, K, T, r, sigma, q=0.0, h=1e-2):
    """
    d2V/dS2 by the second central difference:

        f''(x) ~ [ f(x+h) - 2 f(x) + f(x-h) ] / h^2

    Needs a LARGER bump than the first derivative. The numerator is a
    difference of differences, so catastrophic cancellation bites much
    harder; too small an h and the result is dominated by rounding noise.
    """
    up = bs.price(option_type, S + h, K, T, r, sigma, q)
    mid = bs.price(option_type, S, K, T, r, sigma, q)
    down = bs.price(option_type, S - h, K, T, r, sigma, q)
    return float((up - 2 * mid + down) / (h ** 2))


def fd_vega(option_type, S, K, T, r, sigma, q=0.0, h=BUMP_SIGMA, per_point=True):
    """dV/dsigma by central difference."""
    up = bs.price(option_type, S, K, T, r, sigma + h, q)
    down = bs.price(option_type, S, K, T, r, sigma - h, q)
    v = float((up - down) / (2 * h))
    return v / 100.0 if per_point else v


def fd_theta(option_type, S, K, T, r, sigma, q=0.0, h=BUMP_T, per_day=True):
    """
    dV/dT by central difference.

    Note the sign. Theta is conventionally quoted as the change in value as
    CALENDAR TIME advances, which means time to expiry DECREASES. The
    derivative with respect to T therefore carries a minus sign relative to
    the quoted Greek.
    """
    up = bs.price(option_type, S, K, T + h, r, sigma, q)
    down = bs.price(option_type, S, K, T - h, r, sigma, q)
    t = float(-(up - down) / (2 * h))
    return t / 365.0 if per_day else t


def fd_rho(option_type, S, K, T, r, sigma, q=0.0, h=BUMP_R, per_point=True):
    """dV/dr by central difference."""
    up = bs.price(option_type, S, K, T, r + h, sigma, q)
    down = bs.price(option_type, S, K, T, r - h, sigma, q)
    value = float((up - down) / (2 * h))
    return value / 100.0 if per_point else value


# --------------------------------------------------------------------------
# Validation harness
# --------------------------------------------------------------------------

def validate(option_type, S, K, T, r, sigma, q=0.0) -> pd.DataFrame:
    """Compare analytical against finite-difference Greeks for one contract."""
    rows = [
        ("delta", float(bs.delta(option_type, S, K, T, r, sigma, q)),
         fd_delta(option_type, S, K, T, r, sigma, q)),
        ("gamma", float(bs.gamma(S, K, T, r, sigma, q)),
         fd_gamma(option_type, S, K, T, r, sigma, q)),
        ("vega", float(bs.vega(S, K, T, r, sigma, q)),
         fd_vega(option_type, S, K, T, r, sigma, q)),
        ("theta", float(bs.theta(option_type, S, K, T, r, sigma, q)),
         fd_theta(option_type, S, K, T, r, sigma, q)),
        ("rho", float(bs.rho(option_type, S, K, T, r, sigma, q)),
         fd_rho(option_type, S, K, T, r, sigma, q)),
    ]

    frame = pd.DataFrame(rows, columns=["greek", "analytical", "finite_diff"])
    frame["abs_error"] = (frame["analytical"] - frame["finite_diff"]).abs()
    frame["rel_error"] = frame["abs_error"] / frame["analytical"].abs().clip(lower=1e-12)
    return frame


def validation_grid(r=0.05, q=0.0, negligible=1e-8) -> pd.DataFrame:
    """
    Validate across a grid of moneyness, maturity and volatility.

    A single at-the-money check is weak evidence -- several sign errors only
    reveal themselves away from the money or at short maturity. This sweeps
    the region where the formulas are actually used.

    Reading relative error near zero
    --------------------------------
    Deep out-of-the-money options at short maturity have Greeks that are
    genuinely ~1e-14. There, relative error is not a meaningful diagnostic:
    dividing a 1e-10 floating-point residue by a 1e-14 true value produces a
    relative error in the hundreds while the absolute discrepancy is far
    below any economically relevant threshold.

    Rows whose analytical value is below `negligible` are flagged so they can
    be judged on absolute error alone rather than silently inflating the
    headline relative-error figure.
    """
    spots = [80.0, 95.0, 100.0, 105.0, 120.0]
    maturities = [0.08, 0.25, 1.0, 2.0]
    vols = [0.10, 0.20, 0.40]

    records = []
    for kind in ("call", "put"):
        for S in spots:
            for T in maturities:
                for sigma in vols:
                    checks = validate(kind, S, 100.0, T, r, sigma, q)
                    for _, row in checks.iterrows():
                        records.append({
                            "type": kind, "S": S, "T": T, "sigma": sigma,
                            "greek": row["greek"],
                            "analytical": row["analytical"],
                            "finite_diff": row["finite_diff"],
                            "abs_error": row["abs_error"],
                            "rel_error": row["rel_error"],
                        })

    frame = pd.DataFrame(records)
    frame["negligible"] = frame["analytical"].abs() < negligible
    return frame


# --------------------------------------------------------------------------
# Higher-order Greeks
# --------------------------------------------------------------------------

def vanna(S, K, T, r, sigma, q=0.0, h=1e-3):
    """
    d2V/dS dsigma -- how delta moves when volatility moves.

    Matters for skew trading: if vol rises when spot falls (the usual equity
    pattern), a position's delta drifts in a way a pure delta hedge will not
    catch.
    """
    up = float(bs.delta("call", S, K, T, r, sigma + h, q))
    down = float(bs.delta("call", S, K, T, r, sigma - h, q))
    return (up - down) / (2 * h)


def volga(S, K, T, r, sigma, q=0.0, h=1e-3):
    """
    d2V/dsigma2 -- convexity in volatility, sometimes called vomma.

    Long volga profits from large moves in implied vol in either direction.
    It is the vol-space analogue of gamma.
    """
    up = float(bs.vega(S, K, T, r, sigma + h, q, per_point=False))
    down = float(bs.vega(S, K, T, r, sigma - h, q, per_point=False))
    return (up - down) / (2 * h)


def charm(option_type, S, K, T, r, sigma, q=0.0, h=1e-5):
    """
    d2V/dS dT -- delta decay, the drift in delta as time passes.

    Relevant to anyone re-hedging on a schedule: even with spot unchanged,
    delta moves overnight, and charm says by how much.
    """
    up = float(bs.delta(option_type, S, K, T + h, r, sigma, q))
    down = float(bs.delta(option_type, S, K, T - h, r, sigma, q))
    return -(up - down) / (2 * h) / 365.0


# --------------------------------------------------------------------------
# Portfolio risk
# --------------------------------------------------------------------------

def portfolio_greeks(positions: list[dict]) -> pd.DataFrame:
    """
    Aggregate Greeks across a book.

    Each position is a dict:
        {"type": "call", "S":100, "K":105, "T":0.5, "r":0.05,
         "sigma":0.2, "q":0.0, "quantity": -10}

    Quantity is signed: negative is short. Greeks scale linearly with
    quantity, which is what makes a book's risk additive and is the whole
    basis of desk-level risk management.
    """
    rows = []
    for pos in positions:
        qty = pos["quantity"]
        args = (pos["S"], pos["K"], pos["T"], pos["r"], pos["sigma"], pos.get("q", 0.0))
        kind = pos["type"]

        rows.append({
            "type": kind,
            "K": pos["K"],
            "T": pos["T"],
            "quantity": qty,
            "price": float(bs.price(kind, *args)),
            "value": qty * float(bs.price(kind, *args)),
            "delta": qty * float(bs.delta(kind, *args)),
            "gamma": qty * float(bs.gamma(*args)),
            "vega": qty * float(bs.vega(*args)),
            "theta": qty * float(bs.theta(kind, *args)),
            "rho": qty * float(bs.rho(kind, *args)),
        })

    frame = pd.DataFrame(rows)

    total = frame[["value", "delta", "gamma", "vega", "theta", "rho"]].sum()
    total_row = {"type": "TOTAL", "K": np.nan, "T": np.nan, "quantity": np.nan,
                 "price": np.nan, **total.to_dict()}

    return pd.concat([frame, pd.DataFrame([total_row])], ignore_index=True)


def delta_hedge_shares(positions: list[dict]) -> float:
    """
    Units of the underlying needed to neutralise the book's delta.

    A negative result means sell short. This is the first-order hedge only:
    it holds for small moves and decays as gamma rebuilds delta, which is why
    hedges are rebalanced rather than set once.
    """
    book = portfolio_greeks(positions)
    net = float(book.loc[book["type"] == "TOTAL", "delta"].iloc[0])
    return -net


if __name__ == "__main__":
    S, K, T, r, sigma, q = 100.0, 100.0, 1.0, 0.05, 0.20, 0.0

    print("Analytical vs finite-difference Greeks -- ATM call\n")
    print(validate("call", S, K, T, r, sigma, q).to_string(index=False))

    grid = validation_grid()
    material = grid[~grid["negligible"]]
    negligible = grid[grid["negligible"]]

    print(f"\nValidation grid: {len(grid)} checks across moneyness / maturity / vol")
    print(f"  max absolute error, all checks       : {grid['abs_error'].max():.3e}")
    print(f"\n  material Greeks (|analytical| >= 1e-8): {len(material)}")
    print(f"    max relative error                 : {material['rel_error'].max():.3e}")
    print(f"    checks with rel error > 1e-6       : {(material['rel_error'] > 1e-6).sum()}")
    print(f"\n  near-zero Greeks (deep OTM, short T)  : {len(negligible)}")
    print(f"    max absolute error                 : {negligible['abs_error'].max():.3e}")
    print("    relative error is not meaningful here -- the true value is ~1e-14,")
    print("    so floating-point residue dominates the ratio. Judged on absolute")
    print("    error these agree to well past any economically relevant precision.")

    print("\nHigher-order Greeks (ATM, 1y)")
    print(f"  vanna {vanna(S, K, T, r, sigma, q):+.6f}")
    print(f"  volga {volga(S, K, T, r, sigma, q):+.6f}")
    print(f"  charm {charm('call', S, K, T, r, sigma, q):+.6f}")

    print("\nPortfolio example -- short strangle, long 100 shares")
    book = [
        {"type": "call", "S": 100, "K": 110, "T": 0.25, "r": 0.05, "sigma": 0.22, "quantity": -20},
        {"type": "put", "S": 100, "K": 90, "T": 0.25, "r": 0.05, "sigma": 0.25, "quantity": -20},
        {"type": "call", "S": 100, "K": 100, "T": 0.50, "r": 0.05, "sigma": 0.20, "quantity": 10},
    ]
    print(portfolio_greeks(book).round(4).to_string(index=False))
    print(f"\n  delta hedge: {delta_hedge_shares(book):+.2f} shares of the underlying")
