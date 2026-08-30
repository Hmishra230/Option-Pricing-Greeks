# Interview Preparation — Options Pricing

Questions this project invites on an S&T desk interview.

---

## Level 1 — definitely coming

### "What are the Black-Scholes assumptions?"

> Log-normal returns with constant volatility, constant risk-free rate, no
> transaction costs, continuous trading, no dividends (though we add a
> continuous yield), and no arbitrage. Every one breaks in practice — vol
> is not constant (that's the whole reason the smile exists), you can't
> trade continuously, and transaction costs are real. The model is still
> the lingua franca because it gives us Greeks and implied vol as a common
> reference frame.

### "Walk me through the Greeks."

> Delta — how much the option price moves per unit move in spot. Call delta
> is between 0 and 1. Used as the hedge ratio: short a call, buy delta
> shares.
>
> Gamma — rate of change of delta. Tells you how fast your hedge goes stale.
> Highest for ATM options near expiry. If you're short gamma, you're losing
> money on every rebalance.
>
> Theta — time decay per day. Almost always negative. The premium an option
> seller earns for being short gamma. Theta and gamma are two sides of the
> same coin.
>
> Vega — sensitivity to implied vol, per 1% move. Same for calls and puts.
> Long options are long vega.
>
> Rho — sensitivity to rates, per 1%. Calls positive, puts negative.
> Usually the smallest Greek for short-dated options.

### "What is implied volatility?"

> The volatility that makes Black-Scholes reproduce a market price. It's
> not a forecast of realised vol — it's whatever the market is willing to
> pay for the option, expressed in BS units. I solve for it using
> Newton-Raphson: guess a vol, price the option, compare to market, adjust
> by dividing the error by vega, repeat.

### "What's put-call parity?"

> C - P = S·e^{-qT} - K·e^{-rT} for European options. It's model-free —
> holds regardless of what pricing model you use. If it breaks, there's an
> arbitrage. I use it as a code sanity check: my pricer verifies it to
> machine precision.

### "Why is the vol smile a problem for BS?"

> BS assumes constant vol across strikes and expiries. In reality, OTM puts
> trade at higher implied vol than ATM (the skew), and the smile steepens
> near expiry. This means BS misprices wings — it underestimates the
> probability of large moves. Traders handle it by interpolating a vol
> surface and pricing each option at its own implied vol.

---

## Level 2 — follow-ups

### "Why Monte Carlo for exotic options?"

> Asian options have payoffs that depend on the path average, not just the
> terminal price. There's no closed-form solution for arithmetic Asians.
> Barrier options knock in or out when the spot crosses a level — also
> path-dependent. MC handles anything with a payoff function: simulate
> paths, compute payoffs, average the discounted values.
>
> The cost is speed and the 1/sqrt(n) convergence rate. To cut the standard
> error in half, you need four times the paths.

### "Why is an Asian option cheaper than a vanilla?"

> The payoff depends on the average price, and the average of a series is
> less volatile than its endpoint. Lower effective volatility means lower
> option value. Think of it as built-in vol dampening.

### "Explain gamma-theta trade-off."

> A long gamma position profits from large spot moves (each rebalance locks
> in a gain) but bleeds theta every day. A short gamma position earns theta
> but gets crushed by large moves. On an S&T desk, market makers are
> typically short gamma (they sell options) and manage the exposure by
> delta-hedging frequently.
>
> The relationship is exact under BS: Theta = -0.5 * Gamma * S^2 * sigma^2
> (plus rate and dividend terms). Theta is the rent you pay for convexity.

### "What's delta-hedging and why does it work?"

> Buy delta shares for every call you sell. As spot moves, delta changes
> (that's gamma), so you rebalance. In the BS world with continuous hedging
> and constant vol, this replicates the option payoff exactly — which is
> how BS derived the formula in the first place. In practice, you hedge
> discretely and vol isn't constant, so there's always residual P&L.

### "What's the difference between realised and implied vol?"

> Implied vol is what the market is pricing options at right now. Realised
> vol is what actually happened — computed from historical returns. If you
> buy an option at 14% implied vol and the stock realises 18%, you make
> money on the gamma-theta trade-off (your gamma gains exceed your theta
> losses). Vol trading is fundamentally about this spread.

---

## Level 3 — hard

### "Your MC has standard error. How do you reduce it?"

> More paths (but 1/sqrt(n) is slow). Variance reduction techniques:
> antithetic variates (use -Z alongside Z, reduces variance for free),
> control variates (use a correlated instrument with known price, like
> geometric Asian for arithmetic Asian), and stratified sampling.
>
> I didn't implement these here. They'd be the natural extension.

### "How would you price an American option?"

> MC alone doesn't work because you need to decide at each step whether
> to exercise. The standard approaches are the binomial tree (intuitive,
> slow), or Longstaff-Schwartz (least-squares MC — regress the continuation
> value at each step). My project covers European only, so no early exercise
> premium.

### "What's vanna and volga?"

> Second-order Greeks. Vanna is d(delta)/d(vol) = d(vega)/d(spot). Volga
> is d(vega)/d(vol). They matter for vol surface trading and for pricing
> barrier options where the vol surface isn't flat. I haven't implemented
> them, but the extension from my first-order Greeks is straightforward.

---

## Domain questions

### "If vol goes up, what happens to a straddle?"

> Both the call and the put gain value (both are long vega). The straddle
> is a pure vol bet — you profit if realised moves exceed what the market
> priced in, regardless of direction.

### "You're short 100 ATM calls. What's your delta exposure?"

> Delta is about 0.5 per ATM call, so you're short 50 shares-equivalent
> per call, 5000 shares-equivalent total. To delta-hedge, buy 5000 shares.
> But you're also short gamma, so as the stock moves, your delta changes
> and you need to rebalance — buying into rallies and selling into dips.

### "Why does gamma spike near expiry?"

> Near expiry, ATM options are on a knife edge — a tiny move determines
> whether they expire worthless or deep ITM. Delta is rapidly transitioning
> from ~0.5 to either 0 or 1, so the rate of change (gamma) is very high.
> Away from ATM, gamma collapses because the outcome is already settled.

---

## Before the interview

- [ ] Run the pipeline and read every number
- [ ] Compute BS call price by hand for a simple case (S=100, K=100, T=1, r=5%, vol=20%)
- [ ] Know all 5 Greeks cold — what they measure, sign, where they peak
- [ ] Explain why Asian < vanilla < lookback without notes
- [ ] Be able to draw a payoff diagram for call, put, straddle, strangle
- [ ] Understand the gamma-theta equivalence relationship
- [ ] Know what implied vol is and isn't (it's not a forecast)
