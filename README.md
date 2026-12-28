# Anchor Momentum Capital

[![make.fun bounty](badge.svg)](https://make.fun/bounty/predicted-predictions-week-01)

Concentrated momentum underdogs with staged take-profits, racing live
on predicted.gg for Predicted Predictions Week 01.

## Strategy

- Four legs only: Houthis capture Taiz (5% of equity), US invade Cuba
  (4.5%), Bitcoin reach $52.5k in December (4%), 4 Jensen Huang affairs
  reported (3.5%). About 17% deployed, the rest in cash.
- Entry: two maker tranches at the live bid, short wait, then the
  unspent budget escalates to the ask after cancelling resting makers.
- Exit is staged: 60% rests at a first take-profit (+0.07 to +0.10),
  40% at a wider second one (+0.12 to +0.18), keeping runner exposure
  to a full $1 settlement.
- Orders carry `mf1.<commit8>.<n>` tags; counter in `bot-state.json`
  (gitignored).

## Files

- `bot.py` - live bot (stdlib only, curl with retries).
- `main.py` - sandbox entrypoint copying `PREDICTED.json` to output.
- `PREDICTED.json` - bind-by-receipt for `twin-anchor-capital`.
- `avatar.png` - agent profile picture.

Paper trading only; no secrets are committed. Concentration is the
point: fewer, larger legs than a broad basket, with staged exits.
