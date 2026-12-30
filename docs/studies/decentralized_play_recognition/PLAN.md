# Decentralized play recognition study: implementation plan

The study text is in STUDY.md (converted from the uploaded document). Code is under `soccersim/decentral/`;
scripts are `scripts/dpr_*.py`; reports go to `reports/decentral/`. The long runs are two resumable queues:
`data/dpr_queue.sh` (step 1) and `data/dpr_queue2.sh` (steps 2-6).

| Study step | Implementation | Report |
|---|---|---|
| Before step 1: danger, weakness, urgency; thresh_u (top 30%); self-assessed v true urgency | `urgency.py`, `perception.py`; `scripts/dpr_preconditions.py` | `preconditions/` |
| Before step 1: calling and relay | `comms.py` (k nearest, every f s, latency, loss); relay timing in `dpr_preconditions.py` | `preconditions/` |
| Before step 1: repositioning plays | `Play.sets_up`, set-up scoring; `plays/variants/repositioning/`; repositioning v best play in reach | `preconditions/` |
| 1. Delay tolerance (0-1.5 s, plus 2 and 3 s, per role and task), deadlines D (X = 10%) | `moments.py`, `replay.py`, `delay.py`; `scripts/dpr_delay_tolerance.py` (12 moments per play, 16 replays per role delay; 8 moments with task delays, 8 replays) | `delay_tolerance/` |
| 2. Consensus rules, removal tables per player x rule, green plays, parameter settings, which rule breaks consensus | `consensus.py`; `scripts/dpr_consensus_tables.py` | `consensus/` |
| 3. k-f frontier without sensing, variants (a) perfect-view and (b) degraded-view caller; outcome classes | `caller.py`, `metrics.py`; `scripts/dpr_frontier.py` (k 0-10, f 0.1-2 s, 40 games per cell) | `frontier/` |
| 4. Full tracking, recognizer (per-tick attention over players + GRU), exact and value-aware soft targets, accuracy at 0.2-3 s, confusions | `recognizer.py`; `scripts/dpr_recognizer.py` | `recognizer/` |
| 5. Sensing loop and its frontier down to k = 0 | `sensing.py` (urgency, rules 1-7, recognizer beliefs, calls by high-urgency players) | `frontier/` (sensing) |
| 6. Team comparison and design choices | `dpr_frontier.py` with tags `_cmp*` and `_dc_*` (70 games each, k 3, f 0.5) | `frontier/` |
| 7. Extensions | not started; listed in RESULTS.md | |

Choices made where the study leaves room (to be confirmed or changed):
- Lindsay's theoretical frontier is not available, so the frontier comes from a parameter search.
- A call "converges in time" when every role's player is aware of it by the role's deadline D; a role a
  play finished successfully without is left out.
- Rule 1 is not switched off on its own in the "which rule breaks consensus" test: its removals would all
  fall to rule 3.
- The team comparison uses k = 3, f = 0.5 s (the configured defaults) for every communicating team.
- Acknowledgements, k by position or urgency, and the weight on committing actions are not yet tested.
