"""
monte_carlo.py
==============
Monte Carlo option pricing for European and path-dependent options.

Why Monte Carlo exists alongside Black-Scholes:
    - BS gives closed-form prices for European vanillas only
    - Path-dependent options (Asian, barrier, lookback) have no closed form
    - MC can price anything with a payoff function, at the cost of speed

The core idea: simulate thousands of possible price paths under the
risk-neutral measure, compute the payoff at expiry for each path, and
average the discounted payoffs. The law of large numbers guarantees
convergence to the true price as the number of paths grows.

Geometric Brownian Motion (GBM):
    S(t+dt) = S(t) * exp((r - q - 0.5*sigma^2)*dt + sigma*sqrt(dt)*Z)
    where Z ~ N(0,1)

This is the risk-neutral dynamics — we use r (not the real drift mu)
because we're pricing, not forecasting.
"""

from __future__ import annotations
import numpy as np


def simulate_paths(S, T, r, sigma, n_paths=10000, n_steps=252, q=0.0, seed=42):
    """
    Generate GBM price paths under the risk-neutral measure.

    Returns array of shape (n_paths, n_steps+1) where column 0 is the
    spot price and column n_steps is the terminal price.
    """
    rng = np.random.default_rng(seed)
    dt = T / n_steps
    drift = (r - q - 0.5 * sigma**2) * dt
    diffusion = sigma * np.sqrt(dt)

    # Log-space simulation avoids the discretisation bias of Euler on levels
    log_S = np.zeros((n_paths, n_steps + 1))
    log_S[:, 0] = np.log(S)

    Z = rng.standard_normal((n_paths, n_steps))
    for t in range(n_steps):
        log_S[:, t+1] = log_S[:, t] + drift + diffusion * Z[:, t]

    return np.exp(log_S)


def european_call(S, K, T, r, sigma, n_paths=50000, q=0.0, seed=42):
    """MC price for a European call. Should converge to BS."""
    paths = simulate_paths(S, T, r, sigma, n_paths, 1, q, seed)
    terminal = paths[:, -1]
    payoffs = np.maximum(terminal - K, 0)
    return float(np.exp(-r * T) * payoffs.mean())


def european_put(S, K, T, r, sigma, n_paths=50000, q=0.0, seed=42):
    """MC price for a European put."""
    paths = simulate_paths(S, T, r, sigma, n_paths, 1, q, seed)
    terminal = paths[:, -1]
    payoffs = np.maximum(K - terminal, 0)
    return float(np.exp(-r * T) * payoffs.mean())


def asian_call(S, K, T, r, sigma, n_paths=50000, n_steps=252, q=0.0, seed=42):
    """
    Arithmetic Asian call: payoff is max(avg(S) - K, 0).

    The average is taken over the entire path. No closed-form solution
    exists for arithmetic Asians, which is the whole reason MC is needed.
    Geometric Asians do have a closed form and can serve as a control variate.
    """
    paths = simulate_paths(S, T, r, sigma, n_paths, n_steps, q, seed)
    avg_price = paths[:, 1:].mean(axis=1)  # exclude S(0) from averaging
    payoffs = np.maximum(avg_price - K, 0)
    return float(np.exp(-r * T) * payoffs.mean())


def asian_put(S, K, T, r, sigma, n_paths=50000, n_steps=252, q=0.0, seed=42):
    """Arithmetic Asian put: payoff is max(K - avg(S), 0)."""
    paths = simulate_paths(S, T, r, sigma, n_paths, n_steps, q, seed)
    avg_price = paths[:, 1:].mean(axis=1)
    payoffs = np.maximum(K - avg_price, 0)
    return float(np.exp(-r * T) * payoffs.mean())


def barrier_down_and_out_call(S, K, T, r, sigma, barrier,
                               n_paths=50000, n_steps=252, q=0.0, seed=42):
    """
    Down-and-out barrier call: standard call payoff, but the option
    expires worthless if the spot ever touches or crosses below the barrier.

    Barrier options are cheaper than vanillas because the buyer accepts
    the risk of knockout. They are common in structured products.
    """
    paths = simulate_paths(S, T, r, sigma, n_paths, n_steps, q, seed)
    terminal = paths[:, -1]
    min_along_path = paths.min(axis=1)
    survived = min_along_path > barrier
    payoffs = np.where(survived, np.maximum(terminal - K, 0), 0.0)
    return float(np.exp(-r * T) * payoffs.mean())


def lookback_call(S, T, r, sigma, n_paths=50000, n_steps=252, q=0.0, seed=42):
    """
    Floating-strike lookback call: payoff is S(T) - min(S).

    The holder effectively buys at the lowest price during the option's
    life. Always worth at least as much as a vanilla call, usually
    significantly more.
    """
    paths = simulate_paths(S, T, r, sigma, n_paths, n_steps, q, seed)
    terminal = paths[:, -1]
    path_min = paths.min(axis=1)
    payoffs = terminal - path_min
    return float(np.exp(-r * T) * payoffs.mean())


def mc_standard_error(S, K, T, r, sigma, option_type="call",
                      n_paths=50000, q=0.0, seed=42):
    """
    Return both the MC price and the standard error of the estimate.

    SE = std(payoffs) / sqrt(n). This is how you judge whether your
    simulation has enough paths — if SE is 5% of the price, you need
    more paths.
    """
    paths = simulate_paths(S, T, r, sigma, n_paths, 1, q, seed)
    terminal = paths[:, -1]
    if option_type.lower() == "call":
        payoffs = np.maximum(terminal - K, 0)
    else:
        payoffs = np.maximum(K - terminal, 0)

    discounted = np.exp(-r * T) * payoffs
    mc_price = float(discounted.mean())
    se = float(discounted.std() / np.sqrt(n_paths))
    return {"price": mc_price, "std_error": se, "95_ci": (mc_price - 1.96*se, mc_price + 1.96*se)}


def convergence_study(S, K, T, r, sigma, option_type="call", q=0.0,
                      path_counts=(100, 500, 1000, 5000, 10000, 50000, 100000)):
    """
    Show how MC price converges as path count increases.
    Returns a list of dicts with n_paths, price, std_error.
    """
    results = []
    for n in path_counts:
        out = mc_standard_error(S, K, T, r, sigma, option_type, n, q, seed=42)
        results.append({"n_paths": n, "price": out["price"], "std_error": out["std_error"]})
    return results


if __name__ == "__main__":
    S, K, T, r, sigma = 24000, 24000, 30/365, 0.065, 0.14

    from black_scholes import call_price as bs_call
    bs = bs_call(S, K, T, r, sigma)
    mc = european_call(S, K, T, r, sigma, n_paths=100000)

    print(f"European Call — BS: {bs:.2f}, MC (100k paths): {mc:.2f}, diff: {abs(bs-mc):.2f}")
    print()

    asian = asian_call(S, K, T, r, sigma, n_paths=100000)
    print(f"Asian Call (arithmetic avg): {asian:.2f}")

    barrier = barrier_down_and_out_call(S, K, T, r, sigma, barrier=23000, n_paths=100000)
    print(f"Down-and-out Call (barrier 23000): {barrier:.2f}")

    lookback = lookback_call(S, T, r, sigma, n_paths=100000)
    print(f"Lookback Call (floating strike): {lookback:.2f}")
