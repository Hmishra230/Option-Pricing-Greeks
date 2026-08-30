# Methodology

Implementation decisions and how correctness was established.

---

## 1. Design principle: verify against ground truth

Options pricing is unusual among quant projects in having **verifiable
answers**. Black-Scholes has a closed form, so a simulation is either
converging to the right number or it is not. Three independent checks are
built into the code rather than asserted in prose.

| Check | What it proves | Result |
|---|---|---|
| Put-call parity | The pricer respects a model-free no-arbitrage identity | 0.00e+00 |
| Analytical vs finite-difference Greeks | The hand-derived derivatives have no sign or algebra errors | max 2.83e-05 relative, 586 material checks |
| Monte Carlo vs closed form | The simulation engine is unbiased | Converges at 1/√n |

Only once all three pass do the exotic prices — which have no closed form to
check against — become trustworthy. That is the argument for building the
vanilla case at all.

---

## 2. Conventions

Ambiguity in conventions is a common source of wrong numbers that look
plausible. Fixed throughout:

| Quantity | Convention |
|---|---|
| Rates | Continuously compounded, decimal (`r = 0.05` for 5%) |
| Volatility | Annualised, decimal (`σ = 0.20` for 20%) |
| Time | Years (`T = 0.25` for three months) |
| Dividends | Continuous yield `q`, not discrete cash |
| **Vega** | Per **1 percentage point** of vol (annual ÷ 100) |
| **Theta** | Per **calendar day** (annual ÷ 365) |
| **Rho** | Per **1 percentage point** of rate (annual ÷ 100) |

The last three matter. Raw analytical vega at the reference case is 37.52;
desks quote 0.3752 because a 1-vol move is the unit anyone actually trades.
Reporting the unscaled figure is not wrong, but it will not match a Bloomberg
screen, and being asked to reconcile it is likely.

**Theta sign.** The analytical derivative is with respect to `T` (time to
expiry). Theta as quoted is the change as *calendar time* advances, which
means `T` decreases — hence the sign flip in the finite-difference check.
Getting this backwards produces a theta with the wrong sign, which is
immediately obvious to anyone who trades but easy to miss in code.

---

## 3. Analytical implementation

Every formula is written out from the Black-Scholes-Merton derivation rather
than called from a library. The reason is defensibility: a number obtained
from a function that has never been opened cannot be explained under
questioning.

**Vectorised.** All functions accept scalars or arrays, so a full option
chain or a Greek surface is one call rather than a loop.

**Expiry handled explicitly.** At `T = 0` the formula degenerates —
`d₁` involves division by `σ√T`. The code returns intrinsic value directly
rather than emitting a warning and producing `nan`.

**Gamma and vega are implemented once**, not once per option type. They are
identical for calls and puts, which follows from put-call parity: the two
differ by a term linear in `S`, which vanishes under `∂²/∂S²` and does not
involve `σ` at all. Implementing them twice would invite the two copies to
drift apart.

---

## 4. Greek validation

### Method

Every analytical Greek is re-derived numerically from the pricer using
**central differences**:

```
f'(x) ≈ [ f(x+h) − f(x−h) ] / 2h        error O(h²)
```

rather than forward differences, whose error is only `O(h)`. The extra
evaluation buys an order of accuracy for free.

Analytical and numerical routes are independent: one comes from calculus on
paper, the other from the pricing function. Agreement is strong evidence both
are correct; disagreement localises the error to a single Greek immediately.

### Bump sizes

| Greek | Bump | Reasoning |
|---|---|---|
| Delta | 1e-4 | Standard first-derivative sweet spot in double precision |
| **Gamma** | **1e-2** | Second derivative — a difference of differences. Catastrophic cancellation dominates at small `h` |
| Vega | 1e-5 | On σ ≈ 0.20 |
| Theta | 1e-6 | On T in years |
| Rho | 1e-6 | On r ≈ 0.05 |

Gamma's larger bump is the one worth explaining. The numerator
`f(x+h) − 2f(x) + f(x−h)` is a difference of nearly equal quantities divided
by `h²`; at `h = 1e-6` the result is dominated by floating-point noise rather
than the derivative.

### Grid

600 checks: 5 spots × 4 maturities × 3 volatilities × 2 option types × 5
Greeks. A single at-the-money check is weak evidence — sign errors often only
surface away from the money or at short maturity.

### Results, and the honest reading

| Category | Count | Max error |
|---|---|---|
| Material Greeks (\|value\| ≥ 1e-8) | 586 | 2.83e-05 relative |
| Near-zero Greeks | 14 | 4.26e-10 absolute |

The 14 near-zero cases are deep out-of-the-money options at short maturity
where the true Greek is genuinely ~1e-14. Relative error there is meaningless
— dividing 1e-10 of floating-point residue by 1e-14 produces a relative error
in the hundreds while the absolute discrepancy is far below anything
economically relevant.

These rows are **flagged, not filtered**. Silently dropping them would
overstate the validation; reporting a headline relative error of 426 would
misrepresent it in the other direction. Both figures are printed.

---

## 5. Monte Carlo implementation

### Exact simulation

GBM is simulated by its **exact solution**, not an Euler discretisation of
the SDE:

```
S_T = S₀ exp[ (r − q − σ²/2) T + σ √T Z ]
```

For path-dependent payoffs, the **log price** is stepped. Two benefits: no
discretisation bias (exact for GBM), and guaranteed positivity — a price
simulated in log space cannot go negative, whereas an Euler step on the price
itself can.

### Variance reduction

**Antithetic variates.** Each draw `Z` is paired with `−Z`. Payoffs correlate
at about −0.50 on the reference case, so the pair average has materially
lower variance.

The standard error must be computed on **pair averages**, not pooled draws:

```
Yᵢ = (payoff(Zᵢ) + payoff(−Zᵢ)) / 2
se = sd(Y) / √m
```

This was a bug in the first implementation. Pooling all 2m draws and dividing
by `√(2m)` reported 0.0331 — essentially the plain-sampling error — while the
correct estimator gives 0.0234. The estimate was fine; the *reported
uncertainty* was wrong, which would have hidden the entire benefit of the
technique.

**Control variates.** The discounted terminal price has known expectation
`E[e^{−rT} S_T] = S e^{−qT}`. The optimal coefficient β is estimated from the
sample covariance and the payoff corrected accordingly.

Measured at 500,000 paths:

| Estimator | Standard error | Reduction |
|---|---|---|
| Plain | 0.02097 | — |
| Antithetic | 0.01484 | 29.2% |
| Antithetic + control | 0.01115 | 46.8% |

### Barrier monitoring — a stated limitation

Barriers are checked at **252 discrete grid points**, not continuously.

A continuously monitored barrier is strictly more likely to be breached, so
discrete monitoring **overprices knock-outs and underprices knock-ins**.

The effect is visible and reported rather than hidden. In-out parity requires
knock-in + knock-out = vanilla:

```
8.9194 + 1.5139 = 10.4333    vanilla 10.4506    gap 0.0173
```

The 0.0173 residual is discrete-monitoring bias plus simulation error. It
shrinks as steps increase. An analytical correction exists
(Broadie-Glasserman-Kou, shifting the barrier by `≈ 0.5826 σ √(T/n)`) and is
**not implemented** — noting the gap and its cause is more honest than
applying a correction the code does not contain.

---

## 6. Implied volatility solver

Newton-Raphson on `price(σ) − market = 0`, using vega as the derivative.
Vega is strictly positive for a live option, so price is monotonic in σ and
the root is unique.

**Bisection fallback.** Vega collapses toward zero deep in- or
out-of-the-money, which makes the Newton step `−diff/vega` explode. When the
iterate leaves `(1e-6, 10.0)` or vega drops below 1e-10, the solver switches
to bisection: slower, but it cannot diverge.

**No-arbitrage bounds are checked first.** A call must satisfy

```
max(0, S e^{−qT} − K e^{−rT})  ≤  C  ≤  S e^{−qT}
```

Outside these bounds no volatility reproduces the price, and the solver
returns `nan` rather than iterating toward a meaningless answer.

**Round-trip test.** `outputs/charts/vol_smile.png` generates prices under an
assumed linear skew, then recovers the implied vol from those prices. The
recovered curve tracks the input, confirming the solver inverts the pricer
correctly across moneyness.

---

## 7. Portfolio aggregation

Greeks scale linearly with position size and add across positions. That is
what makes desk-level risk management tractable and is worth being able to
state directly.

The worked example is a short strangle plus a long ATM call:

| Position | Quantity | Delta | Gamma | Vega | Theta |
|---|---|---|---|---|---|
| 110-strike call, 3m | −20 | −4.85 | −0.569 | −3.13 | +0.44 |
| 90-strike put, 3m | −20 | +3.15 | −0.385 | −2.41 | +0.28 |
| 100-strike call, 6m | +10 | +5.98 | +0.274 | +2.74 | −0.22 |
| **Net** | | **+4.27** | **−0.680** | **−2.80** | **+0.50** |

Delta hedge: sell 4.27 units of the underlying.

The book is **short gamma and long theta** — the standard premium-selling
profile. It earns time decay and loses on rebalancing when the underlying
moves. The hedge is first-order only: as spot moves, negative gamma rebuilds
delta against the position, which is why hedges are rebalanced rather than
set once.

---

## 8. Known limitations

1. **Constant volatility.** No local or stochastic vol model. The smile chart
   demonstrates the inconsistency rather than resolving it — a Heston or SABR
   implementation would be the natural extension.
2. **European exercise only.** No American options. Early exercise requires
   a lattice or Longstaff-Schwartz least-squares Monte Carlo.
3. **Discrete barrier monitoring.** Biased as described in §5; correction not
   implemented.
4. **Continuous dividend yield.** Discrete cash dividends are not modelled,
   which matters for single-stock options around ex-dates.
5. **No market data.** All inputs are user-supplied. Connecting a live chain
   would allow real smile fitting rather than a synthetic round-trip.
6. **Greeks by analytical formula only.** Monte Carlo Greeks (pathwise or
   likelihood-ratio) are not implemented, which would be needed for exotics.

---

## 9. Reproducing

```bash
pip install -r requirements.txt

python src/main.py                                   # reference case
python src/main.py --spot 100 --strike 110 --vol 0.3 # custom
python src/main.py --paths 500000                    # more simulation
```

Seed 42 throughout. Outputs are written to `outputs/`.
