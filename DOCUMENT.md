# ShiftLedger: Implementation Notes and Results

Team Innovexa · ShiftMate context and memory strategy (Doom Forge)

## 1. Problem and approach

ShiftMate receives 120+ updates per shift from the warehouse system, supervisors, carriers and customers. Appending everything to the prompt leaves old and new versions of a fact side by side, so the model quotes outdated values, while cost grows without accuracy improving. The model and its prompt are fixed, so we change only what goes into the 6,000-token working context.

ShiftLedger is a deterministic, zero-LLM layer in front of the model. It (1) keeps only the latest valid value of each fact in the prompt, (2) keeps every older version in an append-only ledger for on-demand recall, and (3) escalates to a supervisor only when a conflict or gap cannot be resolved by rule.

## 2. Components

| File | Role |
|---|---|
| `src/core.py` | `Memory.ingest`: per-fact (entity, attribute) updates, authority ranking, staleness and duplicate checks, dispatch lock, quarantine, append-only ledger |
| `src/packer.py` | `build_context`: fills the 6,000-token budget by priority; `extract_entities` finds order references in the question |
| `src/recall.py` | `Recall`: optional history search, at most 2 calls and 1,500 tokens per question; `needs_recall` detects time cues such as "before" or "previous" |
| `src/escalate.py` | `decide`: escalate only on an open conflict for the asked fact or when no valid value exists |
| `src/render.py` | Formats facts as `entity attr=value [source @ HH:MM]` |
| `src/baselines.py` | Baseline A (full history) and Baseline B (sliding window of 25 events) |
| `src/sim.py` | Synthetic shift generator and an engine-independent ground truth |
| `evaluate.py`, `evaluate_escalation.py` | Measurement scripts |

### Update rules

- Authority ranks per domain follow the proposal's table (order, stock, ETA, floor rules). A newer event never overrides a higher-authority source.
- An event older than the value already held is logged as `stale` and ignored.
- An identical value is logged as `duplicate`.
- Once WMS reports `DISPATCHED`, later quantity or status edits from other sources are quarantined.
- Nothing is deleted: every event and its decision stay in the ledger.

### Context building

Priority when filling the budget: open conflicts and current facts about the order named in the question first, then other conflicts, then other current facts. Lowest priority is dropped first. Token counts use `tiktoken` (cl100k_base); if the encoding is unavailable, a characters/4 estimate is used.

### No future leakage

The engine ingests only events with timestamp at or before the question time. `tests/test_no_leak.py` checks that a later value never appears.

### Escalation

Escalate only when (a) an unresolved conflict exists on the asked order and attribute, or (b) no valid value is on record for the asked fact. Otherwise answer. A conflict on one attribute does not trigger escalation for a different attribute of the same order.

## 3. Deviations from the original proposal

- **Cancelled, then dispatched.** The proposal's worked example accepts a WMS `DISPATCHED` after a customer cancellation. We escalate it instead, because a cancelled order being dispatched is a real-world conflict that a supervisor should resolve.
- **Prototype storage.** Memory is in-process Python structures, not SQLite/FTS5, FastAPI or a React UI. Recall call 2 is a keyword scorer over the ledger.

## 4. How we measured

A seeded simulator generates a 10-hour shift (about 100 events, 14 orders): customers change quantity or cancel, carriers send ETAs, and carriers also send bogus quantities (low authority, must be ignored). At the end of each 2-hour window we ask 10 current-value questions and up to 4 "what was the previous quantity" questions, and build a context with each strategy using only events up to that moment.

- **Accuracy:** the context contains the correct current value and no superseded value for the asked fact.
- **Stale-fact rate:** the context contains at least one superseded or bogus value for the asked fact (lower is better).
- **History accuracy:** the context contains the correct earlier value.
- **Escalation:** precision, recall, false alarms and missed escalations over 41 questions per seed, compared with "always" and "never" policies.

## 5. Results

### Context quality, all stages combined (seeds 1-5)

| Strategy | Accuracy % (mean) | Stale-fact rate % (mean) | Avg tokens (mean) | History accuracy % (mean) |
|---|---|---|---|---|
| Full history | 10-24 (14.0) | 76-90 (86.0) | 860-1072 (980) | 100 |
| Sliding window | 24-44 (32.8) | 36-50 (40.8) | 369-379 (374) | 20-37 (30.4) |
| ShiftLedger | 100 (100) | 0 (0) | 466-498 (477) | 100 |

### Accuracy and stale rate by shift stage (seed 7, budget 6000)

| Stage | Full history acc / stale | Sliding window acc / stale | ShiftLedger acc / stale |
|---|---|---|---|
| 0-2h | 100 / 0 | 100 / 0 | 100 / 0 |
| 2-4h | 60 / 40 | 50 / 20 | 100 / 0 |
| 4-6h | 0 / 100 | 10 / 60 | 100 / 0 |
| 6-8h | 0 / 100 | 50 / 30 | 100 / 0 |
| 8-10h | 0 / 100 | 30 / 30 | 100 / 0 |

### Escalation (seeds 1-5 and 7)

| Policy | Precision % | Recall % | False alarms | Missed |
|---|---|---|---|---|
| ShiftLedger | 100 | 100 | 0 | 0 |
| Always escalate | 9.3-21.1 | 100 | 30-39 | 0 |
| Never escalate | n/a | 0 | 0 | 4-8 |

## 6. What these results do and do not show

- The shift data is **synthetic**, and the same authors wrote the simulator's ground truth and the engine's rules. The results show the engine applies its rules correctly and that stale facts are kept out of the prompt. They do not show that these rules match real Godavari Freight data.
- **No LLM is in the loop.** "Accuracy" is a context-level proxy. A real model given the full history might use timestamps to pick the newest value and do better than our strict metric suggests.
- The escalation test set is small (4-8 true conflicts per seed).
- Questions cover quantity, ETA and status of orders only.
- Tuning choice: a missing ETA currently escalates. A real deployment may prefer to answer "no ETA received" instead; this is a one-line change in `src/escalate.py`.

## 7. Known gaps

- The first event for a fact is accepted regardless of source authority.
- Equal-authority contradictions from two different sources (for example, supervisor vs customer on quantity) are resolved by recency, not quarantined as the proposal describes.
- Out-of-order delivery is handled only by event time; there is no separate ingest clock.
- Question understanding is rule-based: it recognises "order N" and a small set of attribute keywords. Free-text events and questions need a parsing layer.
- Time is modelled as minutes since an assumed 20:00 shift start.
- Stock, price and floor-rule attributes are defined in the authority table but not yet exercised by the simulator.

## 8. How to run

    python3 -m venv .venv && source .venv/bin/activate
    pip install pytest tiktoken
    python -m pytest -q                       # 17 tests
    python evaluate.py --seed 7               # context quality, by stage
    python evaluate.py --budget 400           # tight-budget stress test
    python evaluate_escalation.py --seed 7    # escalation policies
