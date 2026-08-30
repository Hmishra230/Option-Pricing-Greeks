# Options Pricing and Greeks Calculator

Black-Scholes analytical pricing, Monte Carlo simulation for exotic options,
full Greeks computation, and implied volatility solver — all from first
principles.

## What this does

1. **Black-Scholes pricer** for European calls and puts with continuous dividend yield
2. **All 5 Greeks** (Delta, Gamma, Theta, Vega, Rho) computed analytically
3. **Monte Carlo pricer** for path-dependent exotics: Asian, barrier, lookback
4. **Implied volatility** solver (Newton-Raphson)
5. **Put-call parity** verification

## Quick start

```bash
git clone https://github.com/Hmishra230/options-pricing-greeks.git
cd options-pricing-greeks
pip install -r requirements.txt
python src/main.py
```

Custom parameters:
```bash
python src/main.py --spot 24000 --strike 24000 --expiry 30 --vol 14 --rate 6.5
```

## Results

Nifty 50 ATM call, 30 days to expiry, 14% vol, 6.5% risk-free rate:

| Metric | Call | Put |
|---|---|---|
| Price | 450.57 | 321.17 |
| Delta | 0.5609 | -0.4391 |
| Gamma | 0.0004 | 0.0004 |
| Theta | -4.01/day | -0.38/day |
| Vega | 27.13/1% | 27.13/1% |

Put-call parity verified to machine precision.

MC (100k paths) converges to BS: 448.98 vs 450.57.

### Exotic options (MC, 100k paths)
- Asian call (arithmetic avg): cheaper than vanilla (averaging reduces volatility)
- Down-and-out call (5% barrier): cheaper than vanilla (knockout risk)
- Lookback call (floating strike): more expensive (optimal exercise)

## Repository layout

```
options-pricing-greeks/
├── src/
│   ├── black_scholes.py    BS pricing + Greeks from first principles
│   ├── monte_carlo.py      GBM simulation, European + exotic pricing
│   ├── visuals.py          payoff, Greek sensitivity, vol surface, convergence
│   └── main.py             full pipeline
├── docs/
│   ├── THEORY.md           BS derivation, Greeks intuition, exotic options
│   ├── METHODOLOGY.md      implementation decisions
│   └── INTERVIEW_PREP.md   S&T interview questions with answers
└── outputs/
    ├── greeks_table.csv
    └── charts/
```

Built by [Harshit Mishra](https://www.linkedin.com/in/harshit-mishra-a0a5bb2b9)
