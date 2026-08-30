# Theory

The derivations behind the code, and the arguments an interviewer will
probe.

---

## 1. What an option is worth, and why that is a hard question

A European call gives the right, not the obligation, to buy at strike *K* at
time *T*. Its payoff is known: `max(S_T − K, 0)`. The difficulty is that
*S_T* is unknown today.

The naive move is to take the expected payoff under the real-world
distribution and discount it. That fails, because it requires knowing the
asset's expected return and the right discount rate for a payoff whose risk
changes continuously with the spot price. Nobody agrees on either.

Black-Scholes sidesteps the problem entirely. The insight is that an option
can be **replicated** by a continuously rebalanced portfolio of the
underlying and cash. If replication is exact, then by no-arbitrage the
option must cost what the replicating portfolio costs — and the expected
return never enters.

---

## 2. The model and its assumptions

The underlying follows geometric Brownian motion:

```
dS = μ S dt + σ S dW
```

with `μ` the drift, `σ` the volatility, and `dW` a Wiener increment.

The assumptions, each of which is false in some useful way:

| Assumption | Reality |
|---|---|
| Constant volatility | Vol clusters, spikes in crashes, and varies by strike — hence the smile |
| Lognormal returns | Real returns have fat tails and negative skew |
| Continuous trading | Discrete, and transaction costs are real |
| No transaction costs | Hedging costs money; it is why bid-ask spreads exist |
| Constant risk-free rate | Rates move, and matter for long-dated options |
| No dividends (unless modelled via `q`) | Handled here through a continuous yield |
| European exercise only | American options can be exercised early |

The model is used anyway, for the same reason a map with known distortions
is still useful: it is tractable, its failure modes are understood, and the
market quotes prices *in its language* through implied volatility.

---

## 3. Risk-neutral valuation

The replication argument produces a striking result. Under the **risk-neutral
measure Q**, every asset drifts at the risk-free rate:

```
dS = (r − q) S dt + σ S dW^Q
```

and the option's value is the discounted expected payoff under Q:

```
V = e^{−rT} · E^Q[ payoff(S_T) ]
```

This is not a claim that investors are risk-neutral. It is a change of
measure: the risk preference has been absorbed into the discounting. Since
replication is exact, the price cannot depend on how anyone feels about
risk — if it did, an arbitrage would exist.

The practical consequence, and a standard interview question: **the drift μ
does not appear in the Black-Scholes formula.** Two analysts who disagree
completely about a stock's expected return must still agree on its option
price, provided they agree on volatility.

---

## 4. The formula

For a European call with continuous dividend yield `q`:

```
C = S e^{−qT} N(d₁) − K e^{−rT} N(d₂)

P = K e^{−rT} N(−d₂) − S e^{−qT} N(−d₁)

d₁ = [ ln(S/K) + (r − q + σ²/2) T ] / (σ√T)
d₂ = d₁ − σ√T
```

Reading the call formula term by term:

- `S e^{−qT} N(d₁)` — present value of receiving the asset, conditional on
  exercise
- `K e^{−rT} N(d₂)` — present value of paying the strike, conditional on
  exercise

**N(d₂) is the risk-neutral probability of finishing in the money.** Not the
real-world probability — the drift used is `r`, not `μ`. This distinction is
asked about constantly.

**N(d₁) is not a probability at all.** It is the delta (before the dividend
adjustment): a probability weighted by the asset's value in each state.

### Reference values

At `S = K = 100, T = 1, r = 5%, σ = 20%, q = 0`:

| | Price | Delta | Gamma | Vega | Theta/day | Rho/1% |
|---|---|---|---|---|---|---|
| Call | 10.4506 | +0.6368 | 0.01876 | 0.3752 | −0.0176 | +0.5323 |
| Put | 5.5735 | −0.3632 | 0.01876 | 0.3752 | −0.0045 | −0.4189 |

The call price of **10.4506** is the standard textbook figure (Hull) and is
worth memorising as a sanity anchor.

---

## 5. Put-call parity

```
C − P = S e^{−qT} − K e^{−rT}
```

This is **model-free**. It follows from a pure no-arbitrage argument, not
from Black-Scholes: a long call plus short put replicates a forward, so the
two must cost the same.

Two uses. First, as a correctness test — any pricer that violates parity has
a bug, and the implementation here holds it to exactly 0.00e+00. Second, as
an arbitrage screen: a persistent parity violation in live quotes is a
tradeable dislocation, though in practice it is usually a stale quote or a
borrow cost you have not accounted for.

---

## 6. The Greeks

Sensitivities of value to each input. They are what a desk actually manages;
the price is set once, the Greeks are watched continuously.

### Delta — `∂V/∂S`

```
call:  e^{−qT} N(d₁)         ∈ (0, 1)
put:   e^{−qT} (N(d₁) − 1)   ∈ (−1, 0)
```

The hedge ratio: units of underlying to hold against one short option to be
locally neutral. Often described loosely as the probability of finishing
in-the-money — an approximation that is close for near-ATM options and drifts
elsewhere.

### Gamma — `∂²V/∂S²`

```
Γ = e^{−qT} n(d₁) / (S σ √T)
```

**Identical for calls and puts** — they differ by a term linear in S, which
vanishes under a second derivative. This falls straight out of put-call
parity and is a common quick question.

Gamma is the rate at which delta changes, so it measures how fast a hedge
goes stale. It peaks at-the-money and rises sharply as expiry approaches —
which is why short-dated ATM options dominate a book's gamma risk and are
expensive to be short.

### Vega — `∂V/∂σ`

```
ν = S e^{−qT} n(d₁) √T
```

Also identical for calls and puts. Quoted per 1 percentage point of vol by
desk convention (hence the division by 100 in the code).

Vega is largest for long-dated at-the-money options: more time means more
opportunity for volatility to matter. Note that vega is not a Greek in the
strict sense — it differentiates with respect to a *parameter* the model
assumes constant, which is precisely the model's weakest assumption.

### Theta — `∂V/∂T`

Time decay. Negative for long options in almost all cases: the option is
losing optionality as expiry approaches.

**A deep in-the-money European put can have positive theta.** Its value is
dominated by the discounted strike `K e^{−rT}`, which *grows* as T falls.
This shows up clearly in `outputs/charts/greek_profiles.png` and is a
favourite trap question.

Quoted per calendar day (annual figure ÷ 365).

### Rho — `∂V/∂r`

```
call:   K T e^{−rT} N(d₂)
put:   −K T e^{−rT} N(−d₂)
```

Usually the least important Greek for short-dated equity options — a 25bp
rate move is noise next to a 1% spot move. It matters for long-dated
contracts, and it matters everywhere in rates products.

### Higher order

| Greek | Definition | Why it matters |
|---|---|---|
| **Vanna** | `∂²V/∂S∂σ` | Delta drifts when vol moves. Critical when spot and vol are correlated, which in equities they are — vol rises when spot falls |
| **Volga** (vomma) | `∂²V/∂σ²` | Convexity in vol. The vol-space analogue of gamma |
| **Charm** | `∂²V/∂S∂T` | Delta decay. Matters to anyone re-hedging on a schedule — delta moves overnight even with spot unchanged |

---

## 7. Implied volatility and the smile

Every input to Black-Scholes is observable except volatility. So the formula
gets **inverted**: given a market price, find the σ that reproduces it.
That is implied volatility.

Vega is strictly positive for a live option, so price is monotonic in σ and
the root is unique. Newton-Raphson converges in a handful of iterations. The
implementation here falls back to bisection when vega collapses — deep in- or
out-of-the-money, the Newton step explodes.

### The smile

If Black-Scholes were true, every strike on the same underlying and expiry
would imply the *same* volatility. They do not. Plotting implied vol against
strike gives a smile or, in equities, a **skew**: out-of-the-money puts imply
higher vol than at-the-money options.

Two reasons, and both are usually wanted in an answer:

**Distributional.** Real returns have fatter left tails than lognormal.
Crashes happen more often than the model allows, so OTM puts are worth more
than Black-Scholes says, and a higher implied vol is the market's way of
saying so in the model's own language.

**Structural.** Persistent demand for downside protection from institutions
hedging long equity books, without a matching natural seller. Supply and
demand, not just distribution.

The smile is the market telling you where the model is wrong, in the model's
own units.

---

## 8. Monte Carlo

### Why simulate at all

For a European vanilla, you would not — the closed form is exact and
instant. Simulation earns its place on payoffs with no closed form:

| Payoff | Depends on | Closed form |
|---|---|---|
| European | terminal price only | Yes |
| **Asian** | average over the life | Arithmetic: no. Geometric: yes |
| **Barrier** | whether a level was touched | Continuous: yes. Discrete: no |
| **Lookback** | running max or min | Some cases |
| Basket | several correlated assets | Rarely |

The vanilla implementation here exists as a **validation harness**. If the
engine reproduces Black-Scholes, exotic prices from the same engine can be
trusted.

### The simulation

Under Q, GBM has the exact solution

```
S_T = S₀ exp[ (r − q − σ²/2) T + σ √T · Z ],   Z ~ N(0,1)
```

The `−σ²/2` term is the **Itô correction**, not an adjustment factor. It is
what makes `E[S_T] = S₀ e^{(r−q)T}`. Omitting it systematically overprices
every option, and being asked why it is there is routine.

Discretisation is **exact** for GBM when stepping the log price — there is
no discretisation bias, only sampling error. That is a property of this SDE
specifically, not of Monte Carlo in general.

### Convergence

Standard error falls as `1/√n`. To halve the error, quadruple the paths.
This is the method's central weakness, and it is why variance reduction
matters more than raw compute.

**Antithetic variates.** For every draw Z, also use −Z. The two payoffs are
negatively correlated — measured at about −0.50 on the reference case — so
their average has lower variance than two independent draws. Free, and worth
about 29%.

One trap: the standard error must be computed on the **pair averages**, not
the pooled draws. Treating 2m antithetic draws as 2m independent
observations reports roughly the plain-sampling error and hides the
reduction that was actually achieved.

**Control variates.** Use a related quantity whose expectation is known
exactly — here the discounted terminal price, with `E[e^{−rT} S_T] = S e^{−qT}`.
The realised error in the control's sample mean indicates the direction of
the sampling error in the payoff, and the estimate is corrected accordingly.
Worth about 47% in combination with antithetics.

Measured on the reference case at 500,000 paths:

| Estimator | Standard error | Reduction |
|---|---|---|
| Plain | 0.02097 | — |
| Antithetic | 0.01484 | 29.2% |
| Antithetic + control | 0.01115 | 46.8% |

Neither technique changes the `1/√n` **slope** — they shift the line down.
Beating the rate requires a different method entirely, such as quasi-Monte
Carlo with low-discrepancy sequences.

---

## 9. Exotic payoffs

### Asian

Payoff uses the average price over the life rather than the terminal price.
Averaging damps volatility, so an Asian is **cheaper** than the equivalent
vanilla — 5.78 against 10.45 in the reference case.

Common in commodities and FX, where a single fixing is manipulable and an
average is not.

### Barrier

Knocks in or out if a level is touched. Four basic types: down-and-out,
down-and-in, up-and-out, up-and-in.

**In-out parity**: knock-in + knock-out = vanilla. A path either touches the
barrier or it does not, so the two contracts partition the payoff space. This
is a useful correctness check.

The implementation monitors **discretely** — the barrier is checked at 252
grid points, not continuously. A continuously monitored barrier is strictly
more likely to be breached, so discrete monitoring **overprices knock-outs
and underprices knock-ins**. The reference run shows the resulting parity
gap of 0.0173 rather than concealing it. The bias shrinks as steps increase
and can be corrected analytically (Broadie-Glasserman-Kou); that correction
is not implemented.

### Lookback

Floating-strike lookback pays `S_T − min(S)` for a call. The optionality is
never wasted — it always strikes at the best level in hindsight — so it is
always worth at least the vanilla and usually far more: 16.61 against 10.45.

---

## 10. Delta hedging in practice

A short option position is delta-hedged by holding `−Δ` units of the
underlying. This neutralises **first-order** exposure only.

As spot moves, delta changes at a rate given by gamma, and the hedge goes
stale. It must be rebalanced. That is the whole game for a market maker:

- **Short options** → short gamma, long theta. Collects time decay, loses on
  rebalancing when the underlying moves. Profitable in quiet markets, painful
  in a gap.
- **Long options** → long gamma, short theta. Pays time decay, profits from
  rebalancing through large moves.

The break-even is roughly whether **realised volatility exceeds implied**.
Selling an option at 20% implied and hedging through 15% realised makes
money; through 30% realised loses it. That framing — *implied versus
realised* — is the core of volatility trading and worth being able to state
in one sentence.

The worked example in `main.py` shows a short strangle with net gamma −0.68
and net theta +0.50: negative gamma is the risk, positive theta is the
compensation.

---

## Reading

- John Hull, *Options, Futures and Other Derivatives* — the standard text;
  the reference values here match its worked examples
- Espen Haug, *The Complete Guide to Option Pricing Formulas* — every
  closed form, including the ones this project simulates instead
- Paul Glasserman, *Monte Carlo Methods in Financial Engineering* — variance
  reduction and discretisation done properly
- Emanuel Derman, *The Volatility Smile* — why the model is wrong and why it
  is used anyway
