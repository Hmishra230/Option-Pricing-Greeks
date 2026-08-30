"""
black_scholes.py
================
Closed-form European option pricing and Greeks.

Everything derived from the Black-Scholes-Merton formula — no library
calls for pricing itself. The point is demonstrating the mathematics,
not calling scipy.stats.norm.cdf.

Black-Scholes assumptions (know these for interviews):
    1. Log-normal stock returns (constant volatility)
    2. No dividends during the option's life (we add continuous yield q)
    3. Risk-free rate is constant and known
    4. No transaction costs or taxes
    5. Continuous trading is possible
    6. No arbitrage

Every one breaks in practice. The model is still used because it gives
a common language (implied vol, Greeks) rather than because anyone
believes the assumptions.
"""

from __future__ import annotations
import numpy as np
from scipy.stats import norm


def d1(S, K, T, r, sigma, q=0.0):
    return (np.log(S / K) + (r - q + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))

def d2(S, K, T, r, sigma, q=0.0):
    return d1(S, K, T, r, sigma, q) - sigma * np.sqrt(T)

def call_price(S, K, T, r, sigma, q=0.0):
    _d1 = d1(S, K, T, r, sigma, q)
    _d2 = _d1 - sigma * np.sqrt(T)
    return S * np.exp(-q*T) * norm.cdf(_d1) - K * np.exp(-r*T) * norm.cdf(_d2)

def put_price(S, K, T, r, sigma, q=0.0):
    _d1 = d1(S, K, T, r, sigma, q)
    _d2 = _d1 - sigma * np.sqrt(T)
    return K * np.exp(-r*T) * norm.cdf(-_d2) - S * np.exp(-q*T) * norm.cdf(-_d1)

def price(S, K, T, r, sigma, option_type="call", q=0.0):
    if option_type.lower() == "call":
        return call_price(S, K, T, r, sigma, q)
    return put_price(S, K, T, r, sigma, q)

# --- Greeks (analytical) ---

def delta(S, K, T, r, sigma, option_type="call", q=0.0):
    """dPrice/dSpot. Call: [0,1], Put: [-1,0]. Used as hedge ratio."""
    _d1 = d1(S, K, T, r, sigma, q)
    if option_type.lower() == "call":
        return np.exp(-q*T) * norm.cdf(_d1)
    return -np.exp(-q*T) * norm.cdf(-_d1)

def gamma(S, K, T, r, sigma, q=0.0):
    """d(Delta)/dSpot. Same for calls and puts. High near ATM at expiry."""
    _d1 = d1(S, K, T, r, sigma, q)
    return np.exp(-q*T) * norm.pdf(_d1) / (S * sigma * np.sqrt(T))

def theta(S, K, T, r, sigma, option_type="call", q=0.0):
    """dPrice/dTime. Daily decay (/365). Almost always negative."""
    _d1 = d1(S, K, T, r, sigma, q)
    _d2 = _d1 - sigma * np.sqrt(T)
    t1 = -S * np.exp(-q*T) * norm.pdf(_d1) * sigma / (2*np.sqrt(T))
    if option_type.lower() == "call":
        return (t1 - q*S*np.exp(-q*T)*norm.cdf(_d1) + r*K*np.exp(-r*T)*norm.cdf(_d2)) / 365
    return (t1 + q*S*np.exp(-q*T)*norm.cdf(-_d1) - r*K*np.exp(-r*T)*norm.cdf(-_d2)) / 365

def vega(S, K, T, r, sigma, q=0.0):
    """dPrice/dVol per 1% vol move. Same for calls and puts."""
    _d1 = d1(S, K, T, r, sigma, q)
    return S * np.exp(-q*T) * norm.pdf(_d1) * np.sqrt(T) / 100

def rho(S, K, T, r, sigma, option_type="call", q=0.0):
    """dPrice/dRate per 1% rate move."""
    _d2 = d2(S, K, T, r, sigma, q)
    if option_type.lower() == "call":
        return K * T * np.exp(-r*T) * norm.cdf(_d2) / 100
    return -K * T * np.exp(-r*T) * norm.cdf(-_d2) / 100

def all_greeks(S, K, T, r, sigma, option_type="call", q=0.0):
    return {
        "price": price(S, K, T, r, sigma, option_type, q),
        "delta": delta(S, K, T, r, sigma, option_type, q),
        "gamma": gamma(S, K, T, r, sigma, q),
        "theta": theta(S, K, T, r, sigma, option_type, q),
        "vega": vega(S, K, T, r, sigma, q),
        "rho": rho(S, K, T, r, sigma, option_type, q),
    }

# --- Put-call parity verification ---

def put_call_parity_check(S, K, T, r, sigma, q=0.0):
    C = call_price(S, K, T, r, sigma, q)
    P = put_price(S, K, T, r, sigma, q)
    lhs = C - P
    rhs = S * np.exp(-q*T) - K * np.exp(-r*T)
    return {"call": C, "put": P, "error": abs(lhs - rhs), "holds": abs(lhs - rhs) < 1e-10}

# --- Implied volatility (Newton-Raphson) ---

def implied_vol(market_price, S, K, T, r, option_type="call", q=0.0, tol=1e-8, max_iter=100):
    """Find sigma such that BS(sigma) = market_price."""
    sigma = 0.20
    for _ in range(max_iter):
        bs = price(S, K, T, r, sigma, option_type, q)
        v = vega(S, K, T, r, sigma, q) * 100
        if abs(v) < 1e-12:
            break
        sigma -= (bs - market_price) / v
        sigma = max(sigma, 0.001)
        if abs(bs - market_price) < tol:
            break
    return sigma


if __name__ == "__main__":
    S, K, T, r, sigma = 24000, 24000, 30/365, 0.065, 0.14
    print("Nifty 50 ATM Call — 30 days to expiry")
    for k, v in all_greeks(S, K, T, r, sigma, "call").items():
        print(f"  {k:>8s}: {v:>10.4f}")
    parity = put_call_parity_check(S, K, T, r, sigma)
    print(f"  Put-call parity holds: {parity['holds']}")
