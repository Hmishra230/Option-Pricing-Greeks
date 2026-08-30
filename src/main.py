"""
main.py
=======
End-to-end run: price options using Black-Scholes and Monte Carlo,
compute Greeks, generate all charts and output tables.

Usage:
    python src/main.py
    python src/main.py --spot 24000 --strike 24000 --expiry 30 --vol 14 --rate 6.5
"""
from __future__ import annotations
import argparse
from pathlib import Path
import pandas as pd
import numpy as np
import black_scholes as bs
import monte_carlo as mc
import visuals

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = ROOT / "outputs"
CHARTS = OUTPUTS / "charts"

def _rule(title):
    print(f"\n{title}\n" + "-" * len(title))

def run(S, K, T_days, sigma_pct, r_pct):
    T = T_days / 365
    sigma = sigma_pct / 100
    r = r_pct / 100
    OUTPUTS.mkdir(exist_ok=True); CHARTS.mkdir(parents=True, exist_ok=True)

    _rule("1. Black-Scholes pricing")
    print(f"  Spot: {S}, Strike: {K}, Expiry: {T_days} days, Vol: {sigma_pct}%, Rate: {r_pct}%")
    for otype in ("call", "put"):
        g = bs.all_greeks(S, K, T, r, sigma, otype)
        print(f"\n  {otype.upper()}")
        for name, val in g.items():
            print(f"    {name:>8s}: {val:>12.4f}")

    _rule("2. Put-call parity")
    parity = bs.put_call_parity_check(S, K, T, r, sigma)
    print(f"  Call: {parity['call']:.4f}, Put: {parity['put']:.4f}")
    print(f"  Parity error: {parity['error']:.2e} — {'HOLDS' if parity['holds'] else 'BROKEN'}")

    _rule("3. Monte Carlo pricing (100,000 paths)")
    mc_call = mc.european_call(S, K, T, r, sigma, 100000)
    mc_put = mc.european_put(S, K, T, r, sigma, 100000)
    bs_call = bs.call_price(S, K, T, r, sigma)
    bs_put = bs.put_price(S, K, T, r, sigma)
    print(f"  European Call — BS: {bs_call:.2f}, MC: {mc_call:.2f}, diff: {abs(bs_call-mc_call):.2f}")
    print(f"  European Put  — BS: {bs_put:.2f}, MC: {mc_put:.2f}, diff: {abs(bs_put-mc_put):.2f}")

    _rule("4. Exotic options (MC, 100,000 paths)")
    asian_c = mc.asian_call(S, K, T, r, sigma, 100000)
    barrier_c = mc.barrier_down_and_out_call(S, K, T, r, sigma, barrier=S*0.95, n_paths=100000)
    lookback_c = mc.lookback_call(S, T, r, sigma, 100000)
    print(f"  Asian call (arithmetic avg):         {asian_c:.2f}")
    print(f"  Down-and-out call (barrier {S*0.95:.0f}): {barrier_c:.2f}")
    print(f"  Lookback call (floating strike):     {lookback_c:.2f}")

    _rule("5. MC convergence study")
    conv = mc.convergence_study(S, K, T, r, sigma, "call")
    for row in conv:
        print(f"  {row['n_paths']:>8,} paths: {row['price']:.2f} ± {row['std_error']:.2f}")

    _rule("6. Greeks sensitivity table")
    spots = np.linspace(S * 0.85, S * 1.15, 13)
    rows = []
    for s in spots:
        g = bs.all_greeks(s, K, T, r, sigma, "call")
        g["spot"] = s
        rows.append(g)
    table = pd.DataFrame(rows)[["spot", "price", "delta", "gamma", "theta", "vega", "rho"]]
    print(table.round(4).to_string(index=False))
    table.to_csv(OUTPUTS / "greeks_table.csv", index=False)

    _rule("7. Implied volatility example")
    # Price an option at 16% vol, then recover the vol from the price
    test_price = bs.call_price(S, K, T, r, 0.16)
    recovered = bs.implied_vol(test_price, S, K, T, r, "call")
    print(f"  Priced at vol 16.00%, recovered implied vol: {recovered*100:.2f}%")

    _rule("8. Writing charts")
    written = [
        visuals.payoff_diagram(S, K, r, T, sigma, CHARTS),
        visuals.delta_vs_spot(S, K, T, r, sigma, CHARTS),
        visuals.gamma_vs_spot(S, K, T, r, sigma, CHARTS),
        visuals.greeks_vs_spot(S, K, T, r, sigma, CHARTS),
        visuals.vol_surface(S, r, CHARTS),
        visuals.mc_convergence(S, K, T, r, sigma, CHARTS),
        visuals.exotic_comparison(S, K, T, r, sigma, CHARTS),
    ]
    for p in written:
        print(f"  {p.relative_to(ROOT)}")

    _rule("Done")
    print(f"  BS call: {bs_call:.2f} | MC call: {mc_call:.2f} | {len(written)} charts written")

def main():
    p = argparse.ArgumentParser(description="Options Pricing & Greeks")
    p.add_argument("--spot", type=float, default=24000)
    p.add_argument("--strike", type=float, default=24000)
    p.add_argument("--expiry", type=float, default=30, help="days to expiry")
    p.add_argument("--vol", type=float, default=14, help="annualised vol in percent")
    p.add_argument("--rate", type=float, default=6.5, help="risk-free rate in percent")
    args = p.parse_args()
    run(args.spot, args.strike, args.expiry, args.vol, args.rate)

if __name__ == "__main__":
    main()
