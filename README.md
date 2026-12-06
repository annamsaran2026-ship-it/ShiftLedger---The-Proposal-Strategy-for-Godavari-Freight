# ShiftLedger

**An adaptive temporal memory layer that keeps long-running AI operations reliable.**
*Proposal for Godavari Freight's ShiftMate · Team Innovexa*

> Preserve the past. Govern the present. Retrieve with purpose.

---

## The problem in one minute

Godavari Freight's night-shift assistant, **ShiftMate**, receives **120+ asynchronous updates in a 10-hour shift** from four feeds: the warehouse system (WMS), shift supervisors, freight carriers, and customers.

The naive fix is to keep appending everything to the prompt. That breaks in four ways:

| Failure mode | What goes wrong |
|---|---|
| **Context contamination** | Superseded and live facts sit side by side, so the LLM quotes outdated numbers. |
| **Information dilution** | Critical active constraints get buried in a noisy chronological log. |
| **Temporal and authority ambiguity** | The newest message is not always the most authoritative one. |
| **Token budget exhaustion** | Unbounded history blows the hard **6,000-token** working cap without improving accuracy. |

**The result:** stale dispatch instructions on the warehouse floor.

## The idea

ShiftMate should not have to remember everything. It should know **what is still true**, **what changed**, and **when history is actually worth retrieving**.

ShiftLedger is a **deterministic, zero-LLM middleware** that wraps ShiftMate's *fixed* model and system prompt. It decides which facts are allowed into the prompt before the model sees anything.

```mermaid
flowchart LR
    A[WMS] --> I
    B[Supervisors] --> I
    C[Carriers] --> I
    D[Customers] --> I
    I[1. Attribute-scoped ingestion<br/>bi-temporal clocks + idempotency hash] --> R[2. Authority resolution<br/>rank + state-machine locks]
    R -->|valid| W[(Current-State<br/>Working Memory)]
    R -->|always| L[(Append-only<br/>Event Ledger)]
    R -->|unresolvable tie| Q[5. Quarantine + supervisor escalation]
    W --> K[4. Two-pass knapsack retrieval<br/>≤ 6,000 tokens]
    L -.->|only if the query needs history<br/>≤ 2 calls, ≤ 1,500 tokens| K
    K --> S[ShiftMate<br/>fixed LLM + prompt]
```

## Five core mechanisms

1. **Attribute-scoped event ingestion.** Every update becomes an atomic `(entity_id, attribute_key)` mutation, for example `order:205:qty` vs `order:205:eta`. Each is stamped with `t_event` (when it happened), `t_ingest` (when we received it) and an idempotency hash, so an ETA change can never clobber a quantity.
2. **Deterministic source-authority resolution.** Each mutation is checked against per-domain authority ranks and state-machine locks (target under 5 ms). Low-authority or stale events cannot overwrite valid ground truth.
3. **Dual-layer temporal memory.** A compact *Current-State Working Memory* (hot, O(1) slots) sits beside an *Append-Only Event Ledger* (cold, immutable version chain). History is never deleted, only kept out of the prompt.
4. **Two-pass knapsack retrieval.** Pass 1 packs active facts and floor rules within 6,000 tokens. Pass 2 recalls historical deltas only when the query has temporal cues, capped at 2 calls and 1,500 tokens.
5. **Confidence-guided escalation.** Equal-authority contradictions and post-dispatch conflicts are quarantined and sent to a supervisor with structured evidence, rather than guessed.

## Authority before recency

A newer timestamp does not automatically win.

| Attribute domain | Authority order | Guardrail |
|---|---|---|
| Safety and floor rules | Supervisor > WMS > Carrier > Customer | Supervisor overrides lock the slot against non-supervisor edits |
| Order quantity and status | Supervisor = Customer > WMS > Carrier | Once WMS emits `DISPATCHED`, customer edits are quarantined |
| Inventory and bin stock | WMS > Supervisor > Carrier > Customer | Physical scan counts supersede forecast allocations |
| Transit and dock ETA | Carrier > Supervisor > WMS > Customer | Scoped strictly to `:eta`; never mutates `:qty` |

### Worked example: Order #205

```
20:10  Customer    order:205:qty  = 50            → accepted, active
21:15  Customer    order:205:qty  = 30            → accepted, supersedes 50 (50 kept in ledger)
22:00  Customer    order:205:status = CANCELLED   → accepted, slot closed
22:05  Carrier     order:205:eta  = 23:40         → accepted on :eta only, qty untouched
22:30  WMS         order:205:status = DISPATCHED  → status locked
22:40  Customer    order:205:qty  = 45            → QUARANTINED (post-dispatch edit)
```

The prompt carries the current state of order 205 in a handful of tokens, each fact tagged `[Source @ HH:MM]`. If someone asks *"what was the quantity before the change?"*, the ledger is queried and returns `[21:15 | Customer] 50 → 30`.

## Engineering design (laptop-first)

| Layer | Choice | Why |
|---|---|---|
| API and orchestration | Python 3.11 + FastAPI | Async pipeline that wraps the fixed ShiftMate endpoint |
| Validation | Pydantic v2 + regex/NER | Typed event normalisation |
| Storage | SQLite (WAL) + FTS5, PostgreSQL-compatible schema | ACID current-state table, append-only ledger, BM25 search, no daemons |
| Token packer | `tiktoken` | Exact, deterministic enforcement of the 6,000 / 1,500 caps |
| Operator UI | React + React Flow | Live slot state, quarantined conflicts, event lineage |

**Hard constraints**

| Constraint | Limit | Enforcement |
|---|---|---|
| Working context | ≤ 6,000 tokens | Active facts packed first; lowest-priority context trimmed first |
| Historical recall | ≤ 1,500 tokens | Compressed delta chains `[t│src] old → new` |
| Recall calls | ≤ 2 per query | Call 1: exact entity version chain. Call 2: FTS5 keyword and time fallback |
| Context build latency | < 2,000 ms | Zero-LLM SQL pipeline; design target < 35 ms, measured separately from LLM time |

**Safeguards:** SHA-256 idempotency keys block replays; bi-temporal checks stop delayed packets overwriting newer state; every injected fact carries provenance; ties escalate instead of being guessed.

## How it will be evaluated

Three-way benchmark on identical 120+ event shift streams, identical queries, and the same fixed ShiftMate model and prompt:

- **Baseline A:** full history
- **Baseline B:** sliding window
- **ShiftLedger**

Five two-hour windows (0–2h … 8–10h) cover amendments, cancellations, price revisions, out-of-order carrier delays and historical audit queries.

```
Answer Accuracy (%)     = correct answers / total questions × 100
Superseded-Fact Rate (%) = answers citing outdated facts / applicable questions × 100   (minimise)
```

Also tracked: token utilisation, context build latency, historical recall accuracy, unnecessary escalation rate.

## Risk management (NIST AI RMF 1.0)

| Function | Failure mode | Mitigation |
|---|---|---|
| Govern | Conflicting supervisor and customer updates | Explicit authority matrix + human-in-the-loop quarantine |
| Map | Delayed, out-of-order or duplicate events | Bi-temporal clocks + SHA-256 idempotency |
| Measure | Silent drift, excessive alerts | Five-stage shift replay tracking superseded-fact rate and unnecessary escalations |
| Manage | Context overflow | Priority knapsack truncation keeps mandatory active facts first |

## Why it matters

India's logistics costs are estimated at 13–14% of GDP, against roughly 8–9.5% in mature economies (NITI Aayog and RMI, *Goods on the Move*, 2018). WMS and ERP tools store records. Standard RAG finds similar text. Generic agent memory stores chat. None of them checks whether a fact is **still valid** or **allowed to override** another before it reaches an LLM. ShiftLedger is designed as an embeddable layer that needs no ERP replacement, and it generalises to 3PLs, linehaul networks, cold chain and other AI-assisted control towers.

## Status and honesty note

This is a **strategy and design proposal**. All latency, token and accuracy figures are **pre-execution design targets, not measured production results**. No market-size numbers are claimed because the brief provides none.

## References

1. NITI Aayog and Rocky Mountain Institute, *Goods on the Move: Efficiency & Sustainability in Indian Logistics* (2018)
2. AWS Prescriptive Guidance, *Event Sourcing Pattern*
3. Microsoft Azure Architecture Center, *Event Sourcing Pattern*
4. NIST, *Artificial Intelligence Risk Management Framework (AI RMF 1.0)*, NIST AI 100-1 (2023)

---

**Team Innovexa** · Led by Kabilan Moovendan