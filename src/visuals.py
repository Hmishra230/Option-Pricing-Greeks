"""
visuals.py
==========
Charts for the options pricing project: payoff diagrams, Greek sensitivity
plots, vol surface, and MC convergence.
"""
from __future__ import annotations
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import black_scholes as bs
import monte_carlo as mc

plt.rcParams.update({"figure.dpi": 130, "savefig.dpi": 130, "font.size": 9,
                      "axes.grid": True, "grid.alpha": 0.25,
                      "axes.spines.top": False, "axes.spines.right": False})
NAVY, RUST, GREY = "#1f3a5f", "#b5533c", "#7a7a7a"

def _save(fig, out_dir, name):
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / name; fig.tight_layout(); fig.savefig(p, bbox_inches="tight"); plt.close(fig); return p


def payoff_diagram(S, K, r, T, sigma, out_dir):
    """Call and put payoff at expiry and current price."""
    spots = np.linspace(S * 0.85, S * 1.15, 200)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, otype in zip(axes, ("call", "put")):
        payoff = np.maximum(spots - K, 0) if otype == "call" else np.maximum(K - spots, 0)
        premiums = np.array([bs.price(s, K, T, r, sigma, otype) for s in spots])
        pnl = payoff - bs.price(S, K, T, r, sigma, otype)
        ax.plot(spots, payoff, color=NAVY, lw=2, label="Payoff at expiry")
        ax.plot(spots, premiums, color=RUST, lw=1.8, ls="--", label="Current value")
        ax.fill_between(spots, pnl, 0, alpha=0.08, color=NAVY)
        ax.axhline(0, color="black", lw=0.6)
        ax.axvline(K, color=GREY, lw=0.8, ls=":")
        ax.set_xlabel("Spot price"); ax.set_ylabel("Value")
        ax.set_title(f"{otype.title()} option", fontweight="bold", loc="left")
        ax.legend(frameon=False, fontsize=8)
    return _save(fig, out_dir, "payoff_diagrams.png")


def delta_vs_spot(S, K, T, r, sigma, out_dir):
    """Delta as a function of spot price for calls and puts."""
    spots = np.linspace(S * 0.80, S * 1.20, 200)
    fig, ax = plt.subplots(figsize=(6, 4))
    for otype, color in (("call", NAVY), ("put", RUST)):
        deltas = [bs.delta(s, K, T, r, sigma, otype) for s in spots]
        ax.plot(spots, deltas, color=color, lw=2, label=f"{otype.title()} delta")
    ax.axhline(0, color="black", lw=0.5); ax.axvline(K, color=GREY, lw=0.8, ls=":")
    ax.set_xlabel("Spot price"); ax.set_ylabel("Delta")
    ax.set_title("Delta vs spot price", fontweight="bold", loc="left")
    ax.legend(frameon=False)
    return _save(fig, out_dir, "delta_vs_spot.png")


def gamma_vs_spot(S, K, T, r, sigma, out_dir):
    """Gamma peaks at ATM and near expiry."""
    spots = np.linspace(S * 0.80, S * 1.20, 200)
    fig, ax = plt.subplots(figsize=(6, 4))
    for t_label, t_val, color in (("30 days", 30/365, NAVY), ("7 days", 7/365, RUST), ("1 day", 1/365, GREY)):
        gammas = [bs.gamma(s, K, t_val, r, sigma) for s in spots]
        ax.plot(spots, gammas, color=color, lw=2, label=t_label)
    ax.axvline(K, color=GREY, lw=0.8, ls=":")
    ax.set_xlabel("Spot price"); ax.set_ylabel("Gamma")
    ax.set_title("Gamma vs spot — sharpens near expiry", fontweight="bold", loc="left")
    ax.legend(frameon=False)
    return _save(fig, out_dir, "gamma_vs_spot.png")


def greeks_vs_spot(S, K, T, r, sigma, out_dir):
    """All five Greeks as a function of spot in one figure."""
    spots = np.linspace(S * 0.80, S * 1.20, 200)
    greeks = {name: [] for name in ("delta", "gamma", "theta", "vega", "rho")}
    for s in spots:
        g = bs.all_greeks(s, K, T, r, sigma, "call")
        for name in greeks:
            greeks[name].append(g[name])

    fig, axes = plt.subplots(2, 3, figsize=(13, 7))
    axes = axes.flatten()
    colors = [NAVY, RUST, "#2e7d32", "#6a1b9a", "#e65100"]
    for i, (name, vals) in enumerate(greeks.items()):
        ax = axes[i]
        ax.plot(spots, vals, color=colors[i], lw=2)
        ax.axvline(K, color=GREY, lw=0.8, ls=":")
        ax.set_title(name.title(), fontweight="bold", loc="left")
        ax.set_xlabel("Spot")
    axes[-1].axis("off")
    fig.suptitle("Greeks sensitivity — European call", fontweight="bold", y=1.01)
    return _save(fig, out_dir, "greeks_sensitivity.png")


def vol_surface(S, r, out_dir):
    """Implied vol surface across strikes and expiries (synthetic smile)."""
    strikes = np.linspace(S * 0.85, S * 1.15, 30)
    expiries = np.array([7, 14, 30, 60, 90, 180]) / 365
    # Generate a synthetic vol smile: higher vol for OTM puts and calls
    fig, ax = plt.subplots(figsize=(7, 5))
    for T in expiries:
        moneyness = strikes / S
        base_vol = 0.15
        skew = 0.08 * (1 - moneyness)**2 + 0.03 * np.exp(-5 * (moneyness - 1)**2 / T)
        vols = base_vol + skew
        label = f"{T*365:.0f}d"
        ax.plot(moneyness, vols * 100, lw=1.8, label=label)
    ax.set_xlabel("Moneyness (K/S)"); ax.set_ylabel("Implied vol (%)")
    ax.set_title("Volatility smile across expiries (synthetic)", fontweight="bold", loc="left")
    ax.legend(frameon=False, fontsize=8)
    return _save(fig, out_dir, "vol_surface.png")


def mc_convergence(S, K, T, r, sigma, out_dir):
    """MC price convergence vs path count, with BS benchmark."""
    bs_price = bs.call_price(S, K, T, r, sigma)
    results = mc.convergence_study(S, K, T, r, sigma, "call")
    ns = [r["n_paths"] for r in results]
    prices = [r["price"] for r in results]
    ses = [r["std_error"] for r in results]

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.errorbar(ns, prices, yerr=[1.96*s for s in ses], fmt="o-", color=NAVY,
                ms=5, lw=1.5, capsize=3, label="MC price (95% CI)")
    ax.axhline(bs_price, color=RUST, lw=1.8, ls="--", label=f"BS analytical: {bs_price:.2f}")
    ax.set_xscale("log"); ax.set_xlabel("Number of paths"); ax.set_ylabel("Option price")
    ax.set_title("Monte Carlo convergence to Black-Scholes", fontweight="bold", loc="left")
    ax.legend(frameon=False)
    return _save(fig, out_dir, "mc_convergence.png")


def exotic_comparison(S, K, T, r, sigma, out_dir):
    """Bar chart comparing vanilla vs exotic option prices."""
    vanilla = mc.european_call(S, K, T, r, sigma, 100000)
    asian = mc.asian_call(S, K, T, r, sigma, 100000)
    barrier = mc.barrier_down_and_out_call(S, K, T, r, sigma, barrier=S*0.95, n_paths=100000)
    lookback = mc.lookback_call(S, T, r, sigma, 100000)

    names = ["European\n(vanilla)", "Asian\n(avg price)", "Down-out\n(barrier 95%)", "Lookback\n(floating)"]
    vals = [vanilla, asian, barrier, lookback]
    colors = [NAVY, RUST, "#2e7d32", "#6a1b9a"]

    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.bar(names, vals, color=colors, width=0.6)
    for bar, val in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width()/2, val + max(vals)*0.02,
                f"{val:.1f}", ha="center", fontsize=9, fontweight="bold")
    ax.set_ylabel("Option price"); ax.set_title("Exotic vs vanilla call prices (MC, 100k paths)",
                                                  fontweight="bold", loc="left")
    return _save(fig, out_dir, "exotic_comparison.png")
