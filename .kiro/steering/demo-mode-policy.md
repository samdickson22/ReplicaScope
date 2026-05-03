# Steering — Demo-mode policy

`DEMO_MODE=1` (default in `.env`) flips three switches:

1. **Banner**: a persistent dbc.Alert renders the verbatim US-08 copy on every page.
2. **GEO fetch**: returns sha256-pinned local fixtures, never hits the network.
3. **Claim extraction**: prefers `data/cache/claims/{sha256}.json` if present;
   only calls Kiro on a cache miss.

What demo mode does NOT touch:
- The Scanpy pipeline.  It runs **live**, every time.  The whole point of
  demo mode is that the load-bearing computation is honest.
- Determinism.  Seeds + thread pinning are unconditional.
- The verdict logic.  Comparator is never bypassed; cached scorecard is
  only used as a US-09 graceful-degradation fallback when the live run
  fails (banner gets amended).
