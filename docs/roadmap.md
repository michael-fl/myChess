# 12. Roadmap: Improving Playing Strength

This chapter lists the missing ingredients that would move myChess closest to a competitive classical engine, in rough order of expected return on effort. Each entry quotes a ballpark Elo estimate, an effort tag (S / M / L), and points to the place in the existing code where it would land.

The numbers are *order-of-magnitude*, not measurements — actual gains depend on tuning, the search depth they are measured at, and interaction with other components. They are drawn from the public chess-programming literature ([CPW](https://www.chessprogramming.org/)) and from typical engines of comparable scope. Wherever a feature only helps when paired with another, that pairing is noted.

The README's [§ 1.2 *Scope and status*](../README.md#12-scope-and-status) already names the absent items at the level of "what the engine does not do (yet)". This chapter is its actionable counterpart.

---

## Roadmap index

This roadmap is split across three files. Section numbers (§ 12.x) are **stable IDs** and are referenced throughout the docs regardless of which file a section now lives in.

**Active plan — in this file.** Forward, Elo-driving work (see the [current plan](#current-plan-2026-08-12) below for priority; the older [suggested implementation order](#suggested-implementation-order) is kept as history):

| § | Item | Effort / Elo |
|---|---|---|
| 12.3 | Late move reductions (LMR) | S, ≈ 50–100 |
| 12.4 | Check extensions — *next up, step 4 of the current plan* | S, ≈ 15–30 |
| 12.5 | History heuristic | S, ≈ 30–50 |
| 12.6 | Quiescence search upgrade (remaining parts) | S, ≈ 5–15 (delta pruning) |
| 12.7 | Evaluation upgrades / tapered PST — *in flight* | M, ≈ 40–80 |
| 12.8 | Aspiration windows | S, ≈ 20–40 |
| 12.12 | Real time management heuristics | S–M, ≈ 30–60 |
| 12.20 | Principal Variation Search (PVS) | S, ≈ 10–25 |
| 12.21 | King safety | M, ≈ 30–60 |
| 12.23 | ~~Repetition draws invisible to the search~~ — *correctness* | **DONE 2026-08-15** — SPRT H1 at 321 games, +42.4 ± 29.4; read as ≈ +15 |
| 12.24 | Endgame scaling — unconvertible material advantages | S, ≈ 5–20 |
| 12.27 | Reverse futility pruning (static null-move pruning) | S, ≈ 10–40, sign not obvious |

**[Completed & investigated → `roadmap-done.md`](roadmap-done.md).** Shipped features and closed investigations (kept as knowledge):

| § | Item | Status |
|---|---|---|
| 12.1 | Transposition table | DONE, +93 Elo |
| 12.2 | Null-move pruning | DONE, +76 Elo |
| 12.13 | Fail-soft alpha-beta | DONE |
| 12.14 | Color asymmetry (W>B bias) | investigation, evidence weakening |
| 12.15 | Pawn-structure connection term | investigated, neutral |
| 12.16 | Remove `threadWeight` | investigated, neutral |
| 12.17 | Remove `chessFactor` | investigated, confirmed productive |
| 12.18 | Remove material-only shortcut | investigated, confirmed productive |
| 12.19 | Hanging-pieces penalty | DONE, +28 Elo |

**[Backlog & infrastructure → `roadmap-backlog.md`](roadmap-backlog.md).** Optional / enabling, no direct standard-chess Elo:

| § | Item |
|---|---|
| 12.9 | UCI protocol |
| 12.10 | In-process measurement harness |
| 12.11 | Chess960 support (incl. § 12.11.1 evaluation tuning for 960) |

---

## 12.3 Late move reductions (LMR) — **S, ≈ 50–100 Elo**

After the first few moves at a node (those that have already passed [§ 7.1 PV / 7.2 killer ordering](search.md#71-best-known-move-pv-ordering)), reduce the search depth by 1–2 for quiet moves. If the reduced search beats alpha, re-search at full depth.

- Adds two integer comparisons in the move loop in `calculateNextMoveSub`. Disable on captures, promotions, and check-givers.
- Synergises strongly with TT and a [§ 12.5 history heuristic](roadmap.md#125-history-heuristic--s--3050-elo): both make the *first few* moves much more likely to be best, which is exactly the precondition for LMR's gamble to pay off.
- Best introduced together with [§ 12.20 PVS](roadmap.md#1220-principal-variation-search-pvs--negascout--s--1025-elo): LMR-reduced moves already run on a null window, so the two share the re-search path.

## 12.4 Check extensions — **S, ≈ 15–30 Elo**

When the side to move is in check, increment search depth by 1 instead of decrementing. Small and self-contained, but see the two hazards below — the earlier "hard to get wrong" here was too generous.

**Scheduled as [step 4 of the current plan](#current-plan-2026-08-12) (2026-09-03)** — ahead of the search cluster, so its Elo is not credited to LMR or § 12.27. That note carries the reasoning and the motivating case.

- Already detectable: [`Board.isKingChecked()`](../src/main/java/org/michaelfl/mychess/Board.java) returns a boolean. It is an attack scan via `isFieldAttackedBy`, not a move generation — cheap, but paid per node, so the bench signature moves by construction and NPS drops slightly. Branch-first with an SPRT.
- **The PV table must be resized at the root.** `pvMaxLength = maxDepth + 1` (`PositionSearch.java:243`), the table is `int[pvMaxLength * pvMaxLength]` indexed `depth * pvMaxLength + depth`, and `pvMaxLength` is handed down unchanged. A child carrying `ctx.maxDepth() + 1` therefore reaches `depth = maxDepth + 1` and runs past the array; `SearchNodeContext.copyUpPV` also computes `pvMaxLength() - depth` as a negative `arraycopy` length. Size the root at `maxDepth + maxExtensions + 1`. This fails as an exception mid-game, not as a wrong score.
- Watch the *extension budget* — uncontrolled extensions can blow up depth on long forced lines. A common cap is "total extensions per path ≤ ply at root", which needs a counter threaded through `SearchNodeContext`. The cap is also what decides whether the extension lands where it is needed: identifying a missing ply does not guarantee the budget spends it there.
- **Distinct from checks in quiescence.** The quiescence move generator is capture-only (`MoveGenerator.forQuiescenceSearch()`, `onlyCaptures == true`), so QSearch never sees a check at all. Published gains attributed to "check extensions" often bundle both; the ≈ 15–30 above is the main-tree extension only.
- Unblocks the deferred `chessFactor` removal re-test, [§ 12.17](roadmap-done.md#1217-remove-chessfactor-term-from-the-evaluation-function--investigated-term-confirmed-productive) point 4 (+5–15 if the extension subsumes the term).

## 12.5 History heuristic — **S, ≈ 30–50 Elo**

A `int[2][64][64]` table indexed by `(color, fromField, toField)` is incremented (typically by `depth²`) whenever a quiet move causes a beta cutoff. The move sorter uses these counts as the weight key for quiet moves in [`bucketRemainingMoves`](../src/main/java/org/michaelfl/mychess/engines/MoveSorterImpl.java).

- Complements [§ 7.2 killer moves](search.md#72-killer-moves), which only remember two moves per depth — history is dense across all `from→to` pairs.
- Decay (e.g. shift right by 1 every iteration) keeps the table responsive across iterative-deepening iterations and across games.

## 12.6 Quiescence search upgrade

**Status:** §12.6.1 DONE (+60 Elo, v4.2.0); §12.6.2 + §12.6.3 DONE (+40.6 Elo, SEE, v4.2.1); §12.6.4 pending; §12.6.5 tried & shelved.

**§12.6.1 (enter at every leaf + follow all captures) shipped in v4.2.0 — measured +60.4 ± 9.7 Elo** (details below). The remaining sub-items refine that all-captures search. See [search § 6.4](search.md#64-quiescence-search) for the current behavior. In short:

- **What the QSearch does now (v4.2.1):** entered at *every* leaf; stand-pat with fail-soft α/β; follows all legal captures **ordered by SEE, with losing captures (SEE < 0) pruned** (§12.6.2+§12.6.3); a cooperative timeout keeps it inside the move budget; depth-capped at 20.
- **What it still does not do:** delta-prune, extend on checks, or use the transposition table — the remaining §12.6.4–12.6.5 items below.

The original "follow all captures" approach was tried once, long ago, and abandoned as too expensive — before the TT and capture ordering existed. With capture ordering now in `MoveSorterImpl`, the wider search pays off (see 12.6.1). This section splits the upgrade into five independently shippable sub-items.

### 12.6.1 Enter at every leaf and follow all captures — **DONE (+60 Elo)**

Shipped in v4.2.0. Three changes, which had to land together:

- **(a) Entry at every leaf.** The old leaf wrapper entered the real quiescence only after a *capturing* leaf move; a quiet move that left a piece en prise was scored statically. The wrapper now enters quiescence **unconditionally** — the stand-pat cutoff returns immediately when the position really is quiet, so the extra cost is paid only where captures exist.
- **(b) All captures.** The capture-loop condition changed from `capturedOnField == Move.getToField(move)` (same-square only) to `Move.getCapturedPiece(move) != 0` (every legal capture). Both (a) and (b) hinged on the old "last move was a capture" assumption (the search derived `capturedOnField` from it), so neither could move without the other.
- **(c) Timeout guard.** The now much wider search polls a cooperative timeout (`QuiescenceSearch.isTimeout()`); on timeout it returns a dummy score that the leaf converts to `SearchNodeResult.TIMEOUT`. Without it the all-captures tree could overrun the move budget.

**Measured / learned.** **+60.4 ± 9.7 Elo** vs v4.1.1 (3200-game fixed-N, LOS 100 %), **color-robust** (~+70 White / ~+51 Black) — the largest single-feature jump since NMP. Closes the two blind spots the old same-square search had: hanging pieces on any square (forks, discovered attacks) and captures available after a *quiet* leaf move.

**Note — it shipped *alone*.** Contrary to the "staged order" caveat below, 12.6.1 was measured without 12.6.2/12.6.3 and was already strongly positive. The reason: myChess's `MoveSorterImpl` already orders captures (winning captures first), so the wider capture tree got good α/β cutoffs for free — the "all-captures without ordering is a net loss" worry assumed *no* ordering, which is not myChess's situation.

### 12.6.2 Capture ordering in QSearch — **DONE (v4.2.1, shipped as SEE ordering)**

Shipped in v4.2.1 together with §12.6.3 and measured as one bundle (**+40.6 Elo** — see there). Instead of the plain MVV-LVA key originally planned here, the quiescence-configured `MoveSorterImpl` scores each capture by its full **static exchange value** (`StaticExchangeEvaluation.see(move)`) rather than the main search's victim − attacker approximation, then buckets winning (SEE > 0) captures ahead of the rest. SEE ordering is strictly more precise than MVV-LVA — it accounts for the whole exchange sequence, not just the first victim/attacker pair — so the planned MVV-LVA step was subsumed by it.

Without ordering, the all-captures version of 12.6.1 wastes most of its work — α/β cutoffs depend on trying the best capture first; SEE ordering supplies exactly that.

### 12.6.3 SEE pruning of losing captures in QSearch — **DONE (+40.6 Elo)**

The all-captures loop otherwise considers obviously losing captures like `QxP` defended by a pawn. **Static Exchange Evaluation** simulates the exchange sequence purely from the static piece values (no recursive search), returning the net material change; captures with `SEE < 0` are dropped before the search ever makes them.

**Shipped in v4.2.1** as a dedicated `StaticExchangeEvaluation` class (least-valuable-attacker swap-off with X-ray battery reveals in both ray directions and both colors), wired into a quiescence-configured `MoveSorterImpl`: the sorter scores each capture by `see(move)` and uses that both to order captures (§12.6.2) and to skip the ones with `SEE < 0` (the `isQuiescenceSearch && deltaWeight < 0` guard in `addMove`). Covered by `StaticExchangeEvaluationTest` (per-method: the `see()` entry point, exchange folding, revealed attackers per compass direction, container reuse) and `MoveSorterImplTest`. The class turned out larger than the originally sketched ~30-line `Board.see(...)` — the X-ray reveal handling and reusable-container design account for the difference.

**Measured / learned.** **+40.6 ± 9.4 Elo** vs v4.2.0 (3200-game fixed-N, LOS 100 %, draw ratio 39.3 %), **color-robust** — winning with both colors (0.580 as White, 0.537 as Black). The measurement bundles SEE ordering (§12.6.2) and SEE < 0 pruning together — they shipped in one commit and were not A/B-split, so the division between "better ordering" and "fewer wasted nodes" is not separately quantified. Well above the pre-estimate (≈ 10–20 Elo for pruning alone), because it also replaced the capture *ordering* with the more precise SEE key.

SEE is also useful in the **main search** for splitting winning vs. losing captures more precisely than the current `bucketWinningCaptures` / `bucketOtherCaptures` heuristic in [`MoveSorterImpl`](../src/main/java/org/michaelfl/mychess/engines/MoveSorterImpl.java) (which still uses victim − attacker, a one-ply MVV/LVA approximation, for the main search). Now that `StaticExchangeEvaluation` exists, extending it to the main-search sorter is a concrete follow-up — worth a separate SPRT.

### 12.6.4 Delta pruning in QSearch — **S, ≈ 5–15 Elo**

A second pruning layer that complements SEE: skip captures where `standPat + capturedMaterial + DELTA_MARGIN < α`. The intuition: even if this capture wins its full nominal material, it can't lift the position above α — there is no point in searching it.

Standard `DELTA_MARGIN` ≈ 200 cp (≈ two pawns of safety). Disable in endgames where small material differences dominate the eval surface.

Cheap to implement (~5 lines), small but real Elo gain.

### 12.6.5 TT integration in QSearch — *tried, shelved (−11 Elo, LOS 4 %)*

**Tried** on branch `qsearch-tt` (commit `faa2304`): a **separate** full-size transposition table for the QSearch (`getDefaultQSearchInstance()`), probed on entry and stored on exit with EXACT/LOWER/UPPER bounds plus a TT move for ordering, keyed by remaining QSearch depth and cleared on `ucinewgame`.

**Measured 4.2.1-qsearch-tt vs 4.2.0: −10.6 ± 11.5 Elo, LOS 3.6 % over ~2040 games** — a real, small regression. The apparent color split (candidate 0.503 as White, 0.467 as Black) is **not** a bug: once the intrinsic first-move advantage (White vs Black 0.518 in the match) is factored out, the deficit is symmetric (−0.015 in both colors), i.e. a uniform ~−11 Elo.

The cause is structural, not a code-cleanup artifact: a *second* full table doubles memory/cache pressure on top of the main TT, and QSearch nodes are individually so cheap that probe+store cost plus TT thrashing outweighs the few saved nodes. This matches the literature — QSearch-TT is a notoriously marginal feature. Strong engines that use it (e.g. Stockfish) **share the single main TT** with a QS depth sentinel (`DEPTH_QS`, a 0/small-constant marker so QSearch entries are always preferred-below main-search entries) rather than a separate table, and draw most of the benefit from the TT move / early cutoffs, not from raw score caching.

If revisited, the only variant worth an SPRT is the shared-TT design: reuse the [§ 12.1 table](roadmap-done.md#121-transposition-table--done-93-elo) with the depth sentinel above — **not** a second table. Otherwise deprioritized behind the remaining QSearch refinement (§12.6.4 delta pruning); §12.6.3 SEE pruning has since shipped (v4.2.1).

### Why the staged order matters — *superseded by the 12.6.1 result*

The original worry here was: **12.6.1 alone is a net loss** without 12.6.2/12.6.3, because an all-captures tree *with no ordering* is too expensive to fit the time budget (lower main-search depth costs more than the wider QSearch gains). **This turned out not to apply to myChess** — 12.6.1 shipped alone and measured +60.4 Elo, because `MoveSorterImpl` already orders captures (winning first), so the wider tree got good cutoffs without a dedicated ordering pass. The premise ("no ordering") was simply false for this engine.

The sub-items were *independent* refinements on top of the shipped all-captures search, each SPRT'd separately. 12.6.2 (SEE ordering) + 12.6.3 (SEE pruning) shipped together in v4.2.1 (**+40.6 Elo**) — the highest-value step, shrinking the now-wider capture tree rather than just reordering it; 12.6.5 (TT-in-QSearch) was tried and shelved (see above). Only 12.6.4 (delta pruning) remains open.

## 12.7 Evaluation upgrades — **M, ≈ 40–80 Elo combined**

[§ 5 *Evaluation Function*](evaluation.md#5-evaluation-function) ends with a list of features deliberately omitted. Adding the cheapest ones individually buys little; bundling them is worthwhile. In rough cost order:

- **Bishop pair** (+30 cp when a side has both bishops). One bit-test added to the material scan.
- **Passed pawns** — bonus scaled by rank. Detection is one row-and-adjacent-file scan per pawn; do it inside the existing `calculateForWhitePawn` / `calculateForBlackPawn` loops to amortise.
- **King safety** — pulled out into its own [§ 12.21](roadmap.md#1221-king-safety--m--3060-elo): it is the single largest eval term missing today and a full complex (attacker weighting, pawn shield, open lines) rather than a one-liner, so it is tracked separately from this bundle.
- **Proper endgame detection** — replace [`GameStatus.isEndGame() { return plyCount > 60; }`](../src/main/java/org/michaelfl/mychess/GameStatus.java) with a material-based criterion (e.g. `total non-pawn material < threshold`). This alone fixes the endgame king-PST cutoff in [§ 5.2](evaluation.md#52-piece-square-tables) and makes [§ 12.2 null-move pruning](roadmap-done.md#122-null-move-pruning--done-76-elo) safer.
- **Tapered evaluation with PeSTO PSTs** — replace the hand-tuned [Simplified PSTs](https://www.chessprogramming.org/Simplified_Evaluation_Function) currently in [`PieceSquareTables`](../src/main/java/org/michaelfl/mychess/PieceSquareTables.java) with the auto-tuned [PeSTO](https://www.chessprogramming.org/PeSTO%27s_Evaluation_Function) tables (separate midgame and endgame tables per piece type), interpolated by remaining non-pawn material. Requires the proper endgame detection above. Two design choices specific to myChess:
  - **Column-symmetrize the tables before use.** PeSTO is trained on standard-chess games where kingside castling dominates, so its tables encode column asymmetries (a-file ≠ h-file) that are statistical artifacts of the training corpus, not chess principles — the knight table has a-rank/h-rank values differing by ~80 cp on the back rank. For Chess960 ([§ 12.11](roadmap-backlog.md#1211-chess960-fischer-random-support--done)) this asymmetry is actively harmful (no side dominates after castling); for standard chess it likely costs only 5–10 Elo. Mirror-average every column pair (a↔h, b↔g, c↔f, d↔e) at table-load time — one shared symmetric table for both variants is much simpler than maintaining two separate sets, and the Elo trade-off is well worth the reduced complexity.
  - **The existing `invert()` for the black tables stays unchanged.** It only flips ranks (1↔8 etc.) and doesn't touch column ordering, which is exactly what antisymmetry of the eval (`MirrorEvalTest`) requires.
- **Mobility weight retuning** — the six per-piece-type weights in `WeightingFunction.mobilityWeightOfPiece` are hand-tuned heuristics that have never been ELO-validated (see [§ 5.3 tuning observations](evaluation.md#tuning-observations) for the analysis). Pawn = 20 is high (conflates "not blocked" with "well-placed"); rook = 10 is flat across positions where an open-file rook should outscore a back-rank shuffle. A short SPSA-style sweep, or even a handful of candidate-tuple gauntlets, would likely yield 10–30 Elo without any new feature work. **Prioritized alongside king safety (§12.21) as the next evaluation theme, ahead of further search work.**

### 12.7.1 Tapered evaluation — staged rollout strategy

**Status (2026-08-07) — pawn EG (+22.3, v4.3.0), king EG (+7.7, v4.3.1) and the queen material fix 900→1000 (+12.6, v4.3.2) shipped; the joint endgame-PST tune was shelved (neutral — § 12.7.3).** The null test (step 0) came back Elo-neutral (bench-signature-identical after the `byte→short` + int-packed-PST refactor), confirming the plumbing. The first real divergence — a phase-aware, **endgame-only pawn-PST** Texel tune (midgame table held fixed) on the Zurichess set — measured **+22.3 ± 19.5 Elo vs 4.2.3 (LOS 98.7 %, SPRT H1 accepted, 766 games)**, color-robust. Both prerequisites below were indeed the blocker: with the storage widened *and* the phase split live, Texel finally tracks Elo rather than inverting. Tooling for a future Zurichess + self-play hybrid exists (`PgnQuietEpdExtractor`, branch `tuning-dataset-extractor`). The **king endgame table** followed in v4.3.1: a Texel-tuned EG table rewarding centralization (center up, back-rank-center ≈ −135), which also finally retired the crude `plyCount > 60` endgame switch for the king (see the phase-computation note below). Its SPRT vs 4.3.0 gave a small, stable **+7.7 ± 16.9 (LOS 81.5 %, stopped early)** — a real but sub-midpoint gain a −3/15 SPRT cannot resolve quickly, shipped on the sub-95 %-LOS convention. The planned **joint endgame tune** of the remaining pieces then measured **neutral** and was shelved — but its dominant *material* signal led to the **queen material value 900 → 1000** fix (v4.3.2, **+12.6, LOS 96.8 %**); see § 12.7.3. Finally, the **MG+EG full-joint tune shipped as v4.3.4 (+23.0 ± 12.9 Elo, fixed-N vs 4.3.3, LOS 100 %, color-robust)**: all twelve tables retuned together on a Zurichess + myChess Chess960 self-play hybrid (~1.49 M positions, ~4 % self-play, two-thirds of it 960), giving the four mobile pieces their first genuine midgame/endgame split — material fixed, each table re-centered to strip the material leak. The early SPRT read +69 but was winner's-curse-inflated; the unbiased fixed-N is +23. The **PeSTO ceiling check** then came back **≈ 0 Elo** (−3.1 ± 12.2 over 2000 games), which was read as "tables exhausted" — wrongly: the follow-up hybrid (PeSTO tables + all myChess terms) measured **+32.6 ± 12.4** and shipped as **v4.4.0**, see [§ 12.7.5](roadmap.md#1275-pesto-piece-square-tables--done-326-elo-v440). That closes the tapered-evaluation theme.

**Motivation (empirical).** Offline Texel tuning of the *single-phase* evaluation consistently **lost Elo** even while improving the tuning proxy. `eval-tuning-v1` (Texel-tuned pawn PST + factors, −2.5 % train MSE) measured **−15.6 ± 11.4 Elo** over 2100 games vs 4.2.1 (LOS 0.4 %); the naive all-PST tune was diagnosed as material-leaked with a phase-confounded, endgame-shaped king table and never matched. Root cause: the Zurichess `quiet-labeled` set is phase-mixed, and a single table per piece cannot be right for both the middlegame (king hides, advanced pawns modest) and the endgame (king centralizes, advanced pawns near-decisive) — the tuner fits the average and hurts both. Tapered evaluation removes this confound and is therefore a **prerequisite** before any further eval tuning is worth attempting. The tuning tooling already exists on master ([`TexelTuner`](../src/test/java/org/michaelfl/mychess/tuning/TexelTuner.java) plus the `*TexelData` adapters).

**A second, mechanical cause — byte-storage overflow (found later).** The post-mortem above credited only the phase confound, but a later [`PieceSquareTables`](../src/main/java/org/michaelfl/mychess/PieceSquareTables.java) audit found a compounding bug that likely dominated the *pawn* tune. The tables are stored as `byte[]` — `createBoard` does `(byte) Integer.parseInt(...)`, which **silently wraps** — while the tuner works in unbounded `double`. Scanning the tuned branches: the untouched master tables stay within ±50, but **`eval-tuning-v1` has 10 pawn-PST values outside `[−128, 127]`, up to +300** (the advanced passed-pawn squares). The `(byte)` cast mangled them — `+300 → +44`, `+227 → −29`, `+137 → −119` — several with a **flipped sign**, so the built engine *avoided* exactly the squares the tuner rewarded. The MSE (computed in `double` with +300) improved while the engine ran on −29: the textbook proxy≠Elo signature, now mechanically explained. (`full-pst-tuning-v1` had 2 such wraps, `−147 → +109`; untuned master has none.)

**Consequence — widening the storage is a second prerequisite.** Widening the PST storage from `byte[]` to `short[]` / `int[]` (or the int-packed 16-bit representation from the packed-PST optimization) is a **prerequisite for any PST tuning**, past or future — not merely a perf nicety. Both fixes are needed *together*: the phase split (this section) *and* the wider storage. It is plausible the byte overflow, not the phase confound alone, was the dominant cause of the `eval-tuning-v1` regression — worth re-testing even a single-phase tune once the storage is widened.

**Phase computation — fixed weights, computed in the eval scan.** Derive the phase from constant per-piece weights (PeSTO: N = 1, B = 1, R = 2, Q = 4, so the start position = 24), summed over both colors on the fly inside [`WeightingFunction`](../src/main/java/org/michaelfl/mychess/WeightingFunction.java)'s existing piece loop — no new `GameStatus` field is needed. Do **not** derive the phase from [`GameStatus.nonPawnMaterialWeight`](../src/main/java/org/michaelfl/mychess/GameStatus.java): that quantity is built from the *tunable* `WeightingFunction.weightOfPiece`, so a phase based on it would make the eval a product of two tunable parameters (`MG[s] · phase(material)`), which is non-linear and breaks the `eval = baseEval + features · params` decomposition the whole Texel approach relies on. Fixed phase weights keep it linear. This also finally replaces the crude `GameStatus.isEndGame() { return plyCount > 60; }` binary switch with a smooth blend (the "proper endgame detection" item above).

**Staged rollout — one measurable change per step:**

0. **Null test first.** Build the taper machinery with **MG = EG = the current tables**. Blending two identical tables reproduces today's eval exactly, so this step must be **Elo-neutral by construction** — any regression means a bug in the phase count, the blend, or the feature rebuild. Validate it *before* touching any value.
1. **Seed the tune from our own tables, not PeSTO.** Duplicate the current tables into MG/EG and tune from there. PeSTO is trained for a *PST-only* evaluation and bakes in king safety, pawn structure, etc. that myChess already scores with separate terms (mobility, king-safety, doubled-pawn, undefended-pieces) — dropping it in risks double-counting. Starting from our tables keeps compatibility with those terms, gives cleaner attribution (the measured effect is purely "phase awareness + our tuning" over a known baseline), and avoids integration mismatches (`positionFactor` scaling, PeSTO's own material values). The tuner discovers the MG/EG split itself: endgame positions drive the EG tables because only they carry feature weight at low phase.
2. **Texel-tune the MG/EG tables** (and material as MG/EG pairs). With the phase confound gone, the MSE gain should finally track Elo instead of inverting. Measure against the step-0 null-test baseline via SPRT.

**PeSTO stays a reference, not the seed.** Measure PeSTO-as-is once (its MG/EG tables + material, column-symmetrized as described in the bullet above) against the current single-phase eval — a ceiling check that says whether proven tapered tables beat our eval *independently of our tuner*, which has twice cost Elo. Then compare our tuned tapered result against that reference: if ours ≥ PeSTO, the tuner and our eval design carry; if PeSTO is clearly better, adopt it (or seed a fresh tune from it). This refines the "Tapered evaluation with PeSTO PSTs" bullet above — prefer tuning from our tables with PeSTO as a yardstick over swapping PeSTO in wholesale.

**Result — ceiling reached (2026-08-09).** > **Superseded — read [§ 12.7.5](roadmap.md#1275-pesto-piece-square-tables--done-326-elo-v440) first.** The "PST lever is exhausted" reading below was wrong: the zero was two opposing effects cancelling. PeSTO's tables *plus* myChess's own terms measured +32.6 Elo and shipped in v4.4.0.

**Result — ceiling reached (2026-08-09).** A pure-PeSTO evaluation (PeSTO tapered material + PeSTO MG/EG tables symmetrized ×2, no other terms) versus the shipped v4.3.4 measured **−3.1 ± 12.2 Elo over 2000 fixed-N games** (pesto POV; LOS 30.7 %, draw ratio 36 %, color-balanced: pesto scored 0.506 as White, 0.484 as Black). The 95 % interval spans zero, so the two are statistically indistinguishable. Reading: our Texel-tuned tapered tables plus the full evaluation are at PeSTO's level, so the **PST / material lever is exhausted** — further linear table or material tuning has low expected value. This bounds only *static tables + material*; it says nothing about the dynamic terms PeSTO also lacks (king safety [§ 12.21](roadmap.md#1221-king-safety--m--3060-elo), mobility weights), which can still add Elo the tables cannot. The **highest-leverage remaining work is therefore in the search, not the evaluation** (LMR / PVS / history / aspiration). A controlled follow-up — PeSTO tables plus *our own* eval terms versus v4.3.4, with only the tables differing, so it isolates "PeSTO-tables minus ours" with everything else held equal — is prepared on branch `hybrid-pesto-tables` but not yet run.

### 12.7.2 Tried — rook-file / battery bonus, shelved (neutral)

**Tried — rook-file and battery bonus, shelved (neutral).** Branch `rook-battery` (commit `95cba0a`). A rook on an open file scored +20 cp, a half-open file (an opponent pawn but no own pawn) +10 cp, 0 on a file carrying an own pawn; two of a color's rooks connected on the same file (a battery) added a further +30 cp, folded into the evaluation through a new tunable `rookFileFactor`. **Result: −2.0 ± 10.8 Elo vs 4.2.1 (2420 games, LOS 35.8% — neutral).** An early 1100-game snapshot read +13.9 ± 15.9 but regressed cleanly to zero — a textbook reminder not to trust sub-2000-game samples.

**Why neutral — the term duplicates signal the evaluation already has:**

- The open-file bonus overlaps with the existing **file-weighted rook mobility**: [`calculateForRook`](../src/main/java/org/michaelfl/mychess/WeightingFunction.java) already counts a rook's vertical (file) moves at full weight and its rank moves at half, so a rook on an open file is rewarded through mobility before the new term ever fires.
- A rook on the 7th rank is already worth ~+5 cp through the **rook piece-square table** (its rank-7 values of +10 scaled by `positionFactor = 0.5`).
- Only the **battery** bonus is genuinely new signal — but it is too rare and too search-resolvable (the concrete "pigs on the 7th" wins the tactical search already finds) to move the needle.

**Narrower variants considered and not pursued:** open/half-open file bearing on the enemy king (king-safety-redundant, and hand-crafted king safety already measured net-negative — see [§ 12.21](roadmap.md#1221-king-safety--m--3060-elo)); a single rook on the 7th (PST-redundant); a battery with a concrete target (search-redundant).

**Take-away.** For an engine with a strong tactical search, static evaluation terms that duplicate what **mobility, the piece-square tables, or the search itself** already capture tend to measure neutral. If a rook-battery / rook-on-7th bonus is ever revisited, it belongs inside a tapered evaluation ([§ 12.7.1](roadmap.md#1271-tapered-evaluation--staged-rollout-strategy)) as an **endgame-scaled** term (rooks on the 7th matter most in the endgame), not as a flat standalone. The code is preserved on branch `rook-battery` rather than merged.

### 12.7.3 Tried — joint endgame-PST tune, shelved (neutral) → the queen material fix (v4.3.2)

**Tried — joint knight/bishop/rook/queen endgame-PST tune, shelved (neutral).** Branch `4.3.2-joint-eg-tables`. After the pawn (v4.3.0) and king (v4.3.1) endgame tables, the four remaining pieces' endgame PSTs were Texel-tuned **together** in one 128-parameter run (`JointEndgamePstTaperedTexelData` / `TexelJointEgTaperedTuner`, midgame tables fixed, Zurichess quiet-labeled). The raw tune had a large **material leak** — a uniform per-piece offset (queen ~+49 cp, knight ~−36 cp in the pure endgame) that, with material fixed, the tuner used to express a phase-dependent *material* re-rating a placement table cannot hold. Removing it (anchoring each EG table to its midgame mean) left only positional *shape*. **Result: neutral (~+3 Elo, LOS ~64 %, LLR drifting to H0 at 960 games).** Lesson: the mobile pieces' endgame *placement* is largely **search/mobility-redundant** — the § 12.7.2 pattern again, in contrast to pawn/king, which are static-positional and did gain.

**The signal that mattered — an undervalued queen (→ v4.3.2, +12.6 Elo).** The leak was not noise. Modelled cleanly as **tapered endgame material** (branch `4.3.2-tapered-eg-material`: separate endgame material values per piece, blended by phase, `MaterialEgTaperedTexelData`), the tune wanted the queen **~+72 cp higher in the endgame** (knight −37, rook −17, bishop +4) and measured a small positive on its own (~+11.5). But the queen direction disagreed with PeSTO (which puts the queen *lower* in the endgame) — a red flag. The resolution: the queen was simply **undervalued in the midgame too**. myChess used the classical 900 (queen/rook = 1.8), well below "2R = Q" (2.0) and PeSTO's ~2.15; the endgame-only tuner had pushed the queen up in the only place it could reach. **Raising the midgame queen value 900 → 1000 directly** (queen/rook → 2.0) is the fundamental, larger fix and shipped as **v4.3.2 (+12.6 ± 13.3, LOS 96.8 %)** — the strongest-confirmed gain of the tapered/material series, also resolving the Chess960 passive-rook weakness (`EvalRegressionTest`).

**Shelved.** The joint endgame-PST and tapered-endgame-material branches are kept but not merged — both re-fix the same undervalued queen and are redundant with v4.3.2. If tapered endgame material is revisited, re-tune it **on top of** the corrected queen=1000 baseline; the queen's endgame divergence should then shrink toward PeSTO's direction.

### 12.7.4 Bishop-pair bonus — DONE (+31 Elo, v4.3.3)

**Bishop-pair bonus, shipped in v4.3.3 — +31.3 ± 24.1 Elo (LOS 99.4 %, SPRT H1 accepted at 512 games).** A side holding both bishops scores a fixed +0.4 pawns (~40 cp). myChess had no material-combination terms (knight = bishop = 300 flat), and the bishop pair is the most reliable such bonus in computer chess — two bishops cover both color complexes and dominate open positions. Counted per color in `WeightingFunction.calculateForBishop` (the per-piece handler) and awarded once in `calculatePositionWeight`; wired in as the 8th tunable Texel factor so the 0.4 value can be tuned later (the eval value is unchanged by that wiring). The largest single eval gain of the tapered/material series and its first formal H1 acceptance — a reminder that a missing *well-established* term can outweigh a lot of fine placement tuning (contrast the neutral joint endgame-PST, § 12.7.3). Note: there is deliberately **no** knight-pair bonus — two knights do not complement each other (and KNNvK is a draw).

### 12.7.5 PeSTO piece-square tables — DONE (+32.6 Elo, v4.4.0)

**Shipped in v4.4.0 — +32.6 ± 12.4 Elo over v4.3.4 (LOS 100 %, fixed-N, 2 000 games; a preceding SPRT accepted H1 at +39.8).** The twelve tapered piece-square tables were replaced wholesale by values derived from [PeSTO's evaluation function](https://www.chessprogramming.org/PeSTO%27s_Evaluation_Function) by **Ronald Friederich** (first tested in his engine RofChade). Every other myChess evaluation term is unchanged, and so is material — the diff is exactly one file, `PieceSquareTables.java`, so this measurement is attributable to placement values alone. The tables were mirror-symmetrized (each square averaged with its file-mirrored counterpart) and scaled ×2 onto myChess's scale; the class JavaDoc carries the full attribution, the source links, and a worked example of the transformation. **Not our tuning output** — myChess's own full-joint Texel tune it replaces remains in the tree and usable.

**Why this looked impossible for a while, and what resolved it.** A ceiling test came first: a *pure* PeSTO evaluation — PeSTO tables plus PeSTO's tapered material, with every myChess term removed — measured **−3.1 ± 12.2**, i.e. indistinguishable from v4.3.4. That was read as "the tables are exhausted, the next lever is search" and recorded as such in [§ 12.7.1](roadmap.md#1271-tapered-evaluation--staged-rollout-strategy). **That conclusion was wrong.** The zero was two opposing effects cancelling: better tables minus the loss of myChess's own evaluation terms. Keeping both — the hybrid measured here — separates them:

| build | vs v4.3.4 |
|---|---|
| pure PeSTO (tables + PeSTO material, no other terms) | −3.1 ± 12.2 ≈ 0 |
| **hybrid (PeSTO tables + all myChess terms)** | **+32.6 ± 12.4** |

So the tables are worth about **+33** over the Texel-tuned ones, and myChess's non-table terms about **+36** on top of the PeSTO tables (`H − P`). The methodological lesson is the one worth keeping: **a null result from swapping two things at once says nothing about either.** Change one axis per measurement, even when the combined change is the one you eventually want to ship.

**Note on the point estimate.** The `-ratinginterval` trace over the final ~540 games wandered between +28.3 and +32.9; the closing sample happened to be the high end. Quote this as **≈ +30 Elo** rather than the last reading. Colors split unevenly (58.2 % as White vs 51.1 % as Black, about 2σ apart) — noted, not pursued.

## 12.8 Aspiration windows — **S, ≈ 20–40 Elo**

At each iterative-deepening iteration, search with a narrow window `[score − 50, score + 50]` around the previous iteration's score. Re-search with the wider window only on a fail-high or fail-low.

- One change in [`PositionSearch.calculateNextMove`](../src/main/java/org/michaelfl/mychess/engines/PositionSearch.java)'s deepening loop.
- Pairs with [§ 12.1 TT](roadmap-done.md#121-transposition-table--done-93-elo): without it, re-searches are expensive enough that the heuristic can be a net loss.

## 12.12 Real time management heuristics — **S → M, ≈ 30–60 Elo**

myChess currently reads `wtime`/`btime`/`winc`/`binc`/`movestogo` from the GUI and converts them into a flat per-move budget (see [§ 12.9.2](roadmap-backlog.md#1292-ucihandler--1-day) / [`TimeManagement.computeClockBudgetMillis`](../src/main/java/org/michaelfl/mychess/TimeManagement.java)). Since v4.9.0 the engine also receives the remaining clock of the side to move (`EngineConfig.getRemainingClockMillis`) and derives a hard limit from it; see the soft/hard limit paragraph below.

**First slice already in place: increment handling.** The budget is `ourClock / (movestogo + 1) + 80 % × ourIncrement`, capped by the remaining clock (the increment is credited only *after* the move, so spending it up front would flag) and floored at 50 ms. Deliberately partial: 80 % rather than the full increment, because `movestogo = 30` is a spending *rate* re-applied to the shrinking remainder each move, and paying out the whole increment would cancel that decay. Details and the tests that pin them in [lichess § 7](myChess-on-lichess.md#7-time-increment--implemented). Unmeasured so far, and the project's standard SPRT cannot fix that: at `tc=40/60` no `winc` is sent, so the increment branch never runs. Such a run would only pick up the accompanying change to the no-increment path — the budget went from `clock / (movestogo + 1) − 50 ms` to `clock / (movestogo + 1)`, ≈ +3.5 % thinking time, a couple of Elo at most and inside the noise. The increment itself needs a control that carries one (e.g. `tc=60+1`).

*Run at `tc=60+1`, 2026-08-28 (v4.6.0 vs v4.4.1, 50 games, `test-results/increment-forfeit-60plus1.pgn`).*
**No forfeit, and the risk the run was built to probe never materialized — but it also never came
under real pressure, so read the result narrowly.** 4.4.1 is the opponent on purpose: it ignores
`winc`/`binc` entirely, so both clock behaviors ran in the same match and a flag on either side
would have been informative. Zero `loses on time`, cross-checked three ways — the string `time`
appears **0 times** in the whole run log, every `[Termination]` tag reads `adjudication`, and the
filter demonstrably matches things (32 adjudication hits), so the zero is a real zero rather than a
broken grep.

The margin says more than the count does. Over 5 409 timed moves the mean was **1.45 s** and the
maximum **2.8 s**; nothing exceeded 3 s. Per game and per side, the **tightest remaining clock was
15.2 s** of the 60 s base plus increments — a quarter of the base still in hand at the worst point
in fifty games. The mechanism is self-limiting: the budget is a share of the *remaining* clock, so
a drawdown of ~0.45 s per move shrinks along with the clock instead of spiraling.

So the specific defect — crediting 80 % of an increment that is only paid after the move — does not
flag at this control. What that run did **not** show is behavior in an actual scramble: 37 of 50
games ended by adjudication, and no clock ever got near its last few seconds.

*Harsher control, `tc=10+0.1`, same day (50 games, `test-results/increment-forfeit-10plus01.pgn`).*
**This one did reach a scramble, and there is still no forfeit.** At a 10 s base the increment
dominates rather than tops up, so the suspect branch is under real pressure: the tightest clock
across the run fell to **2.45 s**, and the longest game ran 188 half-moves. Zero `loses on time`,
`time` again absent from the run log entirely, 44 of 50 adjudicated.

The split by engine is what makes it evidence rather than an absence:

| | tightest clock | mean remaining |
|---|---|---|
| mychess-4.6.0 (uses the increment) | **2.45 s** | 4.52 s |
| mychess-4.4.1 (ignores it) | 5.68 s | 6.94 s |

4.6.0 runs its clock consistently lower than the opponent that leaves the increment on the table —
which is precisely what increment handling is *for*, and it confirms the branch was exercised
rather than merely present. It spends the extra time and still never overdraws: the conservative
80 % credit is doing its job, with roughly 2.5 s of headroom left at the worst point in fifty
games. The increment path can be considered covered.

(4.6.0 also scored 0.620 here against 0.570 at `tc=60+1`. Not an SPRT and not a strength claim —
50 games with an adjudication-heavy setup — but consistent with spending the increment being worth
something rather than merely safe.)

*The command, recorded here because it is the only place it survives and because the standard
SPRT cannot replace it — at `tc=40/60` no `winc` is sent, so the increment branch never runs:*

```sh
caffeinate -is <cutechess-cli> \
    -engine name=mychess-4.6.0 cmd=./versions/4.6.0/mychess-uci.sh proto=uci \
    -engine name=mychess-4.4.1 cmd=./versions/4.4.1/mychess-uci.sh proto=uci \
    -each tc=10+0.1 \
    -rounds 25 -games 2 -repeat \
    -openings file=2moves_v2.pgn format=pgn order=random plies=8 \
    -concurrency 4 -ratinginterval 10 -recover \
    -draw movenumber=40 movecount=8 score=40 \
    -resign movecount=4 score=600 \
    -pgnout test-results/increment-forfeit-10plus01.pgn
```

Three choices in it are load-bearing rather than habit. **No `-sprt`:** a single forfeit is a
defect whatever the score, so there is no hypothesis to test. **4.4.1 as the opponent:** it ignores
`winc`/`binc` entirely, so both clock behaviors run inside one match and a flag on either side is
informative — which is also what makes the per-engine clock split above readable. **`tc=10+0.1`
rather than a longer control:** the increment has to *dominate* the base, or the branch under
suspicion is never under pressure. The `tc=60+1` run is the cautionary case — zero forfeits, but no
clock ever fell below 15.2 s, so it measured the easy half of the space. Swap the version pins and
re-run this whenever `TimeManagement.computeClockBudgetMillis` changes.

**Partial implementation already in place: skip-hopeless-iteration heuristic.** `PositionSearch` now tracks a per-depth moving average of past iteration times in [`IterationTimings`](../src/main/java/org/michaelfl/mychess/IterationTimings.java) and skips a deepening iteration whose estimated cost exceeds the remaining budget; recovered time stays on the clock and feeds later moves in clock-based TCs. A probing override with a remaining-time ratio gate prevents the SMA from freezing permanently. Tuning knobs live in [`EngineTuning`](../src/main/java/org/michaelfl/mychess/engines/EngineTuning.java). See [search § 6.5.1](search.md#651-skip-hopeless-iteration-heuristic) for the design details.

**Done in v4.9.0: soft and hard limit (+21.0 ± 8.9 Elo).** [`TimeManagement`](../src/main/java/org/michaelfl/mychess/TimeManagement.java) splits the budget in two. The *soft limit* is the old per-move budget and decides whether the next iteration starts. The *hard limit* aborts a running iteration: with a clock it is min(4 × soft, 20 % of the remaining clock), without a clock (`movetime`, `depth`, `infinite`) it equals the soft limit. Before, an iteration was aborted at the budget and its work thrown away; now a started iteration may finish. Measured in 4200 games at `tc=40/60` against the same build without the split (2026-10-14, `test-results/match-time-management-seg*`): **+21.0 ± 8.9**, interval [+12.1, +29.9], no time forfeits. Under UCI the effective cap is the soft limit plus one second, not the computed hard limit: `UciHandler` waits `budget + 1000 ms` for the search, then cancels it and plays the last completed iteration's move. The +21.0 was measured with exactly that cap. A detection of difficult positions (unstable best move, falling score) that would also *start* an iteration against the hard limit was built and measured as dormant; it is not in v4.9.0 and is the next step. **Anchor gauntlet at `tc=60+1`** (2026-10-16, 4200 games, three arms): 4.9.0 − 4.8.3 = +3.8 [−14.7, +22.3], placebo cost +2.5 [−9.1, +14.2], no time forfeits. So the split does not cost strength under a Fischer control against foreign engines; whether it gains there is not resolved at ±19. The next step, letting the watcher wait until the hard limit plus one second, is described below.

**Measured 2026-10-16/17: the watcher alone at the hard limit (−48.5 ± 21.0, not merged).** With the watcher waiting until hard limit + 1 s, the candidate was stopped by the owner after 786 games at `tc=60+1` (`test-results/match-watcher-hard-limit-seg01.*`). The cause is a hidden property of 4.9.0: an iteration canceled by the watcher throws `CancellationException` and leaves the loop before `iterationAborted`/`iterationDone`, so it never reaches `IterationTimings`. About 22 % of all moves end this way, and the per-depth estimates are therefore biased low, which makes 4.9.0 start deeper iterations more boldly. The longer watcher recorded the real costs: estimates rose 2–3×, skips went from 22,773 to 36,455, the clock was left unused (45 s against 20 s at game end) and the search ran 1–2 plies shallower from move 21.

**Done in v4.9.1: 4.9.0's limits made explicit.** The behavior that the watcher produced by accident now lives in `TimeManagement`: with a clock the hard limit is min(soft + 1 s, 4 × soft, 20 % of the remaining clock) (`SOFT_LIMIT_MAX_OVERRUN_MS`), and an abort at the soft + 1 s cap is deliberately *not* recorded in the estimate, while an abort at any other cap is, as before. The watcher waits until hard limit + 1 s and is only a safety net; it logs `[time] game=… watcher cancel` when it fires. Measured in 4200 games at `tc=60+1` against 4.9.0 (2026-10-17 to 10-19, `test-results/match-explicit-hard-limit-seg01.*`): **−5.6 ± 8.9** over 4190 counted games, interval [−14.5, +3.4], no time forfeits; five rounds damaged during a machine transport are excluded. This misses the pre-registered criterion (point estimate ≥ −5) by 0.6 Elo, and it was merged as a documented exception, because every behavioral measure is identical to 4.9.0 within noise: moves ending at budget + 1 s 22.9 % in both, skips 0.514 per move in both, 2051.3 against 2051.8 nodes/ms, last completed depth per move band within 0.04 plies, and in 100 % of moves the played move is the last completed iteration's. The watcher never fired. Next: honest estimates (aborts recorded) with an explicit risk setting k for starting a depth, and the fixed one-second overrun as a factor of the soft limit.

**Done in v4.9.2: honest estimates with a risk factor (+23.7 ± 8.9 Elo).** Every aborted iteration is now recorded in `IterationTimings`, also at the soft + 1 s cap, so the per-depth estimates are no longer biased low. An iteration starts when its estimate is at most k times the time left until the soft limit (`TimeManagement.DEFAULT_RISK_FACTOR`, UCI option `TimeRiskPercent`). k was found without Elo matches: the ratio of honest to biased estimates in the logs suggested about 2.2, and four 100-game calibration matches at k = 1.0, 1.6, 2.2 and 2.8 showed a monotone effect on the clock left; k = 1.5 matches 4.9.1's clock use (`test-results/match-hk*`). A planned SPRT series was dropped because near 0 Elo it cannot tell k values apart. Measured in a fixed 4200-game match at `tc=60+1` against 4.9.0, the last release with a measured gain, so that tolerated small losses cannot add up across chained tests (2026-10-20 to 10-22, `test-results/match-honest-k150-seg01.*`): **+23.7 ± 8.9**, interval [+14.8, +32.6], no time forfeits, the watcher never fired. The engine spends less time in the opening (median 2.7 s against 3.3 s per move in moves 1-10) and more from move 11 on, reaches about 0.1 ply more depth there at equal speed, and ends 17.7 % of its moves at budget + 1 s or later against 23.0 %. After move 80 it has less clock left (median 10.3 s against 12.6 s). Only `tc=60+1` was measured; a control without increment and the anchor gauntlet were skipped on the owner's decision. Still open: the fixed one-second overrun as a factor of the soft limit, and k per time control.

**Done in v4.11.0: the overrun as a share of the soft limit.** The fixed one-second cap on how far a started iteration may run past the soft limit fit only short controls. It is now 55 % of the soft limit (UCI option `TimeOverrunPercent`, 0 = the old second): the value that equals the second at the median move of 60+1. A behavior check that replays whole games with their clocks scaled by 1, 3 and 10 showed that the fixed second discards a growing share of the started iterations (21 %, 45 %, 57 %), while 55 % keeps it at 16-19 %. Two smoke tests against the fixed second found no harm and no time loss: +12.7 ± 23.1 Elo at 60+1 (600 games) and +12.4 ± 34.6 at 180+2 (280 games); neither is a measured gain.

That's protocol-compliant and good enough for tests and casual play, but in long real games against any Stockfish-grade opponent it still leaves Elo on the table because the budget is wrong on most moves:

- **No time hoarding.** Quick book-style early moves don't bank time for later critical positions. Every move gets the same `remaining/movesToGo` slice regardless of how long the previous one actually took. *(Partially mitigated by the skip heuristic above — saved iteration time stays on the clock, so the next move sees a higher `remaining`. But there is still no proactive banking decision per move.)*
- **No panic mode.** Below a low-clock threshold (say <10 s for 30 moves) the engine should drop quiescence-extension depth, skip non-PV info-line emission, and return *anything* legal rather than search out an iterative-deepening level. Currently it just gets a tiny budget and possibly times out on the active iteration.
- **No complexity scaling.** Tactical positions (in check, lots of captures, hanging pieces) deserve more time; quiet positions less. A simple "spend 1.5× budget if the previous iteration's score swung > 50 cp" heuristic alone is worth ~20 Elo on faster time controls.
- **No multi-phase awareness.** With a "40/90 + rest" classical control, the move just after the time-control switch suddenly has a much bigger clock — the engine doesn't know to use it for the typically-tactical move 41.
- ~~**No instant-move shortcut.**~~ **Done in v4.8.3.** With exactly one legal root move the iterative deepening stops at depth 4 (`EngineTuning.ONLY_MOVE_STOP_DEPTH`). The legal-move count is known after iteration 1, because illegal root moves are already filtered at depth 1. The search stops at depth 4 rather than 1 so the reported score stays usable: a forced move into a mate is still reported as a mate.

### What it takes to implement

The clean way: introduce a `TimeManager` class that lives on the `Game` (or `UciHandler`) and exposes `allocateBudget(GoArgs, gameState) → BudgetMs`. It internally tracks the rolling actual-vs-allocated-time deltas across recent moves and adjusts. Engine config gains optional fields `softLimitMs` (target) and `hardLimitMs` (absolute timeout — search must return immediately when crossed even mid-iteration). The search then uses the soft limit to decide whether to start a new iterative-deepening iteration, and the hard limit as a safety cutoff.

Realistic effort: ~1 day for the TimeManager skeleton + soft/hard limits in `PositionSearch`; another ~1 day for tuning the heuristics with `cutechess-cli` matches (which is itself why this entry depends on § 12.9 UCI being done first — without measurement, the tuning is guesswork).

### Why it's separate from the other Elo entries

Search optimizations (TT, LMR, null-move, …) make the engine *think faster*. Time management makes the engine *use the time it has smarter*. Both compound: a 2× faster search with bad time management still wastes the speedup; smart time management with a slow search hits its budget without going deep. Time management is the smaller of the two effects (rough estimate 30–60 Elo total) but it's load-bearing for any tournament work.

This entry intentionally comes *after* the search optimizations in the recommended order — without TT and friends the engine is too slow for the budget tuning to matter; with them, even modest time management improvements show up clearly.

## 12.20 Principal Variation Search (PVS / NegaScout) — **S, ≈ 10–25 Elo**

Search only the *first* move at each node — the PV move, ordered first by [§ 7.1 PV / TT ordering](search.md#71-best-known-move-pv-ordering) — with the full `(alpha, beta)` window. Search every *other* move with a null window `(alpha, alpha+1)`: a cheap proof that it is worse than the PV move. Only when a null-window search unexpectedly fails high (the move is actually better than alpha) re-search that one move with the full window.

- Prerequisites already in master: the TT ([§ 12.1](roadmap-done.md#121-transposition-table--done-93-elo)) and PV/TT-move-first ordering, which make the first move reliably the best often enough that the null-window tests on the remaining moves pay off.
- **Natural partner to [§ 12.3 LMR](roadmap.md#123-late-move-reductions-lmr--s--50100-elo).** LMR-reduced moves are searched with a null window anyway, so PVS and LMR are usually introduced together and share the re-search machinery. The null-window primitive already exists in the codebase — the [§ 12.2 NMP](roadmap-done.md#122-null-move-pruning--done-76-elo) reduced search uses `-β, -β+1`.
- The one subtlety is search instability: a node can be visited with different windows across re-searches, and TT bounds from one window feed the next. Standard and manageable, but worth watching in the node-count diagnostics ([§ 12.10](roadmap-backlog.md#1210-in-process-measurement-harness--sm-no-elo-but-adds-fast-per-change-diagnostics)).

*Aside — can a search run on null windows exclusively?* Yes: that is **MTD(f)** (Memory-enhanced Test Driver; `f` = first-guess). It replaces the single full-window root search with a *series* of null-window tests that bracket the true minimax value, driven by a first guess (typically the previous iteration's score). It requires a TT — the repeated root searches share work only through it — and was competitive with NegaScout in the mid-90s (Plaat, Schaeffer, Pijls, de Bruin), but it is sensitive to eval granularity and prone to search-instability oscillation. PVS — full window on the PV line, null window elsewhere — is the robust middle ground modern engines settled on, which is why this item targets PVS rather than MTD(f).

## 12.21 King safety — **M, ≈ 30–60 Elo**

> **The build plan for the next attempt lives in [`king-safety.md`](king-safety.md).** It carries the forensic state of the shelved branches (surveyed 2026-08-29), why STS is the wrong success metric despite its theme name, the dataset that has to be built first, and the abort conditions. This section stays the priority entry and the attempt log.

**First term shipped, 2026-09-23 — v4.8.0, king-attack units.** The "attacker count on the king ring" and "non-linear in the attacker count" bullets below are implemented and merged: weighted attackers on the 3x3 zone index a fitted, monotone nine-entry penalty table. It is the first king-safety term in this engine to survive a pre-registered gate, and it did so against foreign opposition rather than in self-play — net **−6.3 ± 19.8** against a ≥ −10 guard, with the placebo arm putting the price of merely computing it at **−18.0 ± 14.5**. Neither shield nor open-file bullet is done. See [`king-safety.md`](king-safety.md) § 4.17 and [version history](version-history.md).

**Second term shipped, 2026-11-26 — v4.12.0, pawn shield.** Own pawns in the own king zone lower the opponent's king-attack index. Zero, one, two and three or more pawns take off 0, 1, 3 and 6 units. `KING_ATTACK_BONUS` was refitted for that index: `0 9 24 24 45 55 55 100 100`, capped at 100 cp, half the material-only threshold. It is the first king-safety term that measured positive Elo. Self-play against 4.11.0: **+10.0 ± 8.8** [+1.2, +18.8] over 4197 games at 60+1, no time losses. The anchor gauntlet before it had +5.2 [−13.9, +24.2]. Its search endings per phase equal 4.11.0, so the shield costs no measurable search time. The earlier standalone shield (−57.5 ± 17.5, below) was a separate term. This one only changes the index of the attack term.

**Table raised, 2026-12-06 — v4.12.1.** Indices 6 to 8 of `KING_ATTACK_BONUS` go from the fitted `55 100 100` to `100 150 200`. The fit had few samples there. A per-index comparison of search score and game result over 4.12.0 and an aggressive test table showed the fit too low at the top. Self-play against 4.12.0: +12.2 ± 8.9 [+3.4, +21.1]. Index 8 now sits at the material-only threshold.

The single largest evaluation term myChess is still missing. Today the only king-safety signal in the eval is the king PST (which just encodes "stay back / castle in the midgame", see [§ 5.2](evaluation.md#52-piece-square-tables)); there is no notion of *how exposed* the king actually is. [§ 5's omissions list](evaluation.md#5-evaluation-function) explicitly flags "king safety beyond castling" as not implemented. For an engine with zero king-danger evaluation this is very likely the most valuable single eval addition — comfortably ahead of bishop-pair or passed-pawn terms, which is why it is tracked here rather than buried in the [§ 12.7](roadmap.md#127-evaluation-upgrades--m--4080-elo-combined) bundle (mirroring how [§ 12.19 hanging pieces](roadmap-done.md#1219-add-hanging-pieces-penalty-to-the-evaluation-function--done-28-elo) earned its own section as a standalone eval term).

**Priority — next evaluation theme (2026-08).** With the tapered piece-square-table / material series wrapping up (v4.3.0–v4.3.4), the offline Texel tuning infrastructure now exists (`TexelTuner` + the `*TexelData` adapters, the self-play → EPD pipeline, and the hybrid dataset) — precisely what the failed hand-crafted attempts below lacked, since all three were *untuned*. King safety (this section) together with the **mobility-weight retune** (§12.7) is therefore slated as the next evaluation work, **ahead of the remaining search items** (the largest being LMR, §12.3). Both are tuner-driven and build directly on the infrastructure from the tapered-PST work. This is now **step 3 of the [current plan](#current-plan-2026-08-12)**, which is the single place the ordering is decided — behind the re-anchor and the § 12.23 repetition fix, and ahead of the search cluster, with the depth-inversion evidence recorded there.

**What to build.** A king-danger score that grows with the pressure on the king's neighbourhood:

- **Attacker count on the king ring** — count enemy pieces attacking the 3×3 (or wider) square ring around the own king, weighted by attacker type (queen ≫ rook > bishop/knight). The per-piece pseudo-move scan in `WeightingFunction` already enumerates every attack relation (the same scan that feeds [§ 12.19 hanging pieces](roadmap-done.md#1219-add-hanging-pieces-penalty-to-the-evaluation-function--done-28-elo)); add a per-square attacker-count side table alongside the existing attack-mark bit.
- **Non-linear in the attacker count** — the classic king-safety insight: two attackers are far more than twice as dangerous as one. A small lookup table indexed by weighted attacker count (the "attack weight → danger" curve) captures this; linear scaling badly underrates real attacks.
- **Pawn shield** — bonus for own pawns on the two/three files in front of the king on its home rank; penalty for missing or advanced shield pawns.
- **Open / half-open files toward the king** — penalty when an enemy rook or queen bears on a file with no own pawn in front of the king.

**Why it's a section, not a bullet.** Unlike the other §12.7 terms (each a few lines), king safety is a small subsystem with several interacting parts and a non-linear response curve that *must* be tuned — untuned or linearly scaled, it can easily be net-negative (over- or under-valuing attacks). It pairs naturally with an automated eval-tuning setup (Texel/SPSA): the attacker-type weights and the danger curve are exactly the kind of parameters that hand-tuning gets wrong and a tuner gets right. Measure with a king-safety-heavy slice of the [STS suite](https://www.chessprogramming.org/Strategic_Test_Suite) once implemented; the STS "king safety" category gives a direct read on whether the term is pulling its weight.

**Tried — attacker-count term alone, shelved (−14.7 ± 11.5 Elo).** A first cut of the attacker-count idea was built on branch `4.3.0-attack-units`: pieces bearing on the enemy king's 3×3 zone accumulate weighted **attack units** (`ATTACK_UNIT_OF_PIECE`, each attacker counted once via an origin-square dedup) that index a progressive **`KING_ATTACK_BONUS`** curve, gated on ≥ 2 distinct attackers and scaled by `kingAttackFactor = 0.01`. Measured **without** the pawn shield, as a standalone eval term. **Result: −14.7 ± 11.5 Elo vs v4.2.1** (fixed-N, aborted at 2220 games, LOS 0.6 % — conclusively negative); the deficit is uniform across colors (≈ −0.021 per side once the first-move advantage is factored out), so not an asymmetry artifact. This is exactly the "untuned / linearly-scaled king safety can be net-negative" failure flagged above: the hand-picked unit weights and danger curve over-value speculative attacks (the engine over-commits pieces toward the enemy king and adds static noise to an already strong tactical search). Revisit only with a tuned danger curve + attacker weights (Texel/SPSA), not by hand. The **pawn-shield** component was evaluated separately as its own additive term (below) rather than coupled into this (proven-negative) attacker score.

**Tried — pawn shield alone, shelved (−57.5 ± 17.5 Elo).** The pawn-shield component was then built as its own eval term on branch `4.3.0-pawn-shield`: a per-file penalty for the three shield pawns in front of a king on its castling square, scored by how far each has advanced from its home rank (`0 / −5 / −15 / −30` for home / +1 / +2 / +3-or-missing), summed over the three files, gated to a king on its own rank 1–2 (`isKingNearOwnBackRank`) and scaled by `pawnShieldFactor = 0.01` (max −0.9 pawns for a fully exposed king). Measured standalone, with the attacker-count term above disabled. **Result: −57.5 ± 17.5 Elo vs v4.2.1** (fixed-N, aborted at 920 games, LOS 0.0 % — conclusively and heavily negative); the deficit is uniform across colors (≈ −0.082 per side once the first-move advantage is factored out) and match health was clean (0 time-losses, 0 crashes), so it is a genuine regression, not an artifact. That is roughly **four times worse** than the attacker-count term above. Suspected cause: at up to −0.9 pawns the penalty is far too strong and pushes the engine into passive play — shunning sound shield-pawn advances (kingside pawn storms, and the fianchetto g3/g6, which already costs −5 as "advanced"). Revisit only with a much smaller / capped factor (or via an eval tuner), and probably penalizing only the *missing* shield pawn rather than every advance. (The suspected passivity was investigated on the king-dependent-PST successor below and did **not** materialize.)

**Tried — king-dependent pawn PSTs, shelved (−18.1 ± 11.6 Elo).** Next, the pawn shield was encoded directly into the piece-square tables (branch `king-safety-pst`, commit `e84d0de`): the pawn PST is selected by the own king's zone — queenside / center / kingside / endgame (`FIELD_2_KING_POS`, four tables per color) — instead of a single fixed table, so `getPieceSquareWeight` takes the king field. The king PST itself is dropped once the king may become active (`GameStatus.kingMayBecomeActive`: opponent non-pawn material ≤ 700). **Result: −18.1 ± 11.6 Elo vs v4.2.1** (fixed-N, 2068 games, LOS 0.1 % — conclusively negative), uniform across colors, match health clean; same ballpark as the attacker-count term. (This section read −18.3 over 2050 games until 2026-08-30; `test-results/match-4.3.0-king-safety-pst-stdout.log` closes at 561–668–839 over 2068, a score of 0.474, which is −18.1. `king-safety.md` had it right.)

**Passivity check — negative.** Because the standalone shield was suspected of causing passivity, this successor was checked directly: 4.2.1 vs the king-PST build at equal search on thematic positions (Najdorf O-O-O kingside storm, KID own-flank f5-f4 storm, a quiet Ruy). Both play the *same* move in 3 of 4 — including the thematic pawn advances (`Bxf6`, `f5-f4`); the king-PST does **not** suppress aggressive pawn play. So the regression is not passivity — it is diffuse: the four hand-crafted king-zone buckets shift pawn evals by a few cp across many positions, netting slightly worse than the single baseline pawn table (itself validated at +5.6 Elo). Likely architectural culprit: making the *same* pawn structure's value depend on king **position** introduces eval discontinuities (a king move re-buckets and re-values every pawn without any pawn moving) — a search-consistency risk a plain static PST does not have.

**Net take-away from all three attempts.** Hand-crafted king-safety terms — attacker count (−14.7), standalone shield (−57.5), king-dependent PST (−18.1) — all measured net-negative. This confirms the "must be tuned" caveat above: the next serious attempt should run through an automated tuner (Texel/SPSA) rather than hand-picked tables/weights, and should keep the eval a pure function of the position (avoid king-position-dependent piece values).

**Forensic conditions for a tuned retry (`4ad1cd3` on branch `4.3.0-king-safety` — `4.3.0-attack-units` is the build name under `versions/`, not a branch; reviewed 2026-07).** Reading the shelved code alongside the match (`test-results/match-4.3.0-attack-units-stdout.log`: 662–753–819, [0.480] over 2235 games) surfaces *why* a plain Texel pass over the existing term would not be enough — three findings, each pointing at a fix beyond "just tune it":

- **No phase scaling.** The term fires with full magnitude in the endgame, where two pieces bearing on the enemy king's 3×3 zone are usually incidental (e.g. R + K vs K), not a real attack — pure noise. King safety must fade toward the endgame, which is cleanest built on top of the tapered evaluation ([§ 12.7.1](roadmap.md#1271-tapered-evaluation--staged-rollout-strategy)).
- **Fires on presence, not danger.** Any ≥ 2 distinct attackers on the 3×3 zone trigger the (attacker-side) bonus, so the engine over-commits pieces toward the enemy king on speculative attacks that the already-strong tactical search then refutes — the "static noise to a strong search" failure mode, concretely.
- **What Texel can and cannot tune here.** The progressive `KING_ATTACK_BONUS` curve is linear per bucket (each position lands in exactly one bucket → its bucket value is Texel-tunable), *but* the Zurichess `quiet-labeled` set under-samples the sharp, high-attack-unit positions the curve exists for, so tuning it on quiet data mostly *shrinks* the curve toward neutral rather than learning real attacking value. The attacker unit-weights (`ATTACK_UNIT_OF_PIECE`) set the table index and are therefore *non-linear* — not Texel-tunable; keep them fixed or SPSA them.

A serious retry therefore needs three things together, not a lone tuner run: (1) **phase-scale** the term (do it with tapered eval); (2) **tune the curve on a dataset that includes real attacks**, not only quiet positions; (3) keep the **weights fixed / SPSA**, with **modest Elo expectations** — for an engine whose search already resolves king attacks tactically, the ceiling of a static king-safety term is likely well below this section's headline estimate. Sequence it after [§ 12.7.1](roadmap.md#1271-tapered-evaluation--staged-rollout-strategy).

**Attempt four — shelved, −42.9 ± 33.9 Elo (2026-08-31).** SPRT accepted **H0** after
**304 games** at `tc=40/60`: llr −3.0 against a −2.94 bound, LOS **0.6 %**, score 0.439
(92–129–80). The interval runs −76.8 to −9.0 and excludes zero. Standard chess.

**How it lost matters more than that it lost, and it is not the failure the cap was built for.**
`MatchStyleAnalysis` over the finished PGN
([`sprt-attack-units.pgn`](../test-results/sprt-attack-units.pgn)):

| | attack-units | base |
|---|---:|---:|
| win rate | **30.6 %** | 42.9 % |
| checks per game | 4.9 | 4.0 |
| conviction games | 6 (2.0 %) | 1 (0.3 %) |
| deepest deficit held while confident | 800 cp | 400 cp |
| peak attack index per game, median | 8 | 7 |

The term did what it was built to do — sharper play, more checks, deeper material investments,
and it seeks the pressure the baseline only stumbles into. It also never paid: all six conviction
games were drawn, none won.

But **six games of 301 cannot explain a 12-point win-rate gap.** The damage is diffuse, not a
handful of spectacular sacrifices, so the § 4.4 trap — steering into a sacrifice the material-only
shortcut then hides — is *not* what happened here; the cap held and the loud failure it prevents
did not occur. What is left is the failure mode this section named years of attempts ago and
which has now been measured a fourth time: **static noise added to a search that already resolves
king attacks tactically.** Its own mean score fell from +10 to −5 cp, i.e. it rates its own
positions slightly worse and plays them a lot worse.

**A second cause, and the one that makes the approach look finished.** The term is not nearly
free: on the 53 realistic bench positions NPS falls **21.9 %** and the wall clock to reach depth 8
rises **31.5 %**, with the tree unchanged within 3 %. The cost is bookkeeping, not the term — 432
boolean writes and a second board traversal per evaluation — and it is repairable
([`king-safety.md`](king-safety.md) § 4.9). But the exchange rate is not: § 4.4's cap at 100 cp is
forced by `EVALUATE_MATERIAL_ONLY_THRESHOLD`, so **any** variant of this term has to buy a third
of a ply's worth of Elo with at most 100 cp of evaluation. That, rather than one match, is the
argument that attack units on a 3×3 zone are done.

**Do not read this as a verdict on king safety, and the reason is written down in advance.** The
three boundary cases below were recorded before the match, and none of them is touched by a
result of −42.9. The yardstick question is open on the same terms as before: the run was standard
chess, [`roadmap-backlog.md`](roadmap-backlog.md) calls 960 the decisive measurement for exactly
this parameter class, and the earlier text of this paragraph committed to treating a *neutral*
standard result as inconclusive. This one is not neutral — it is clearly negative, which by that
same rule settles it **for standard chess** without a second run. Whether it settles 960 is a
different question, and the fitted curve, the tooling and the prepared 960 command all survive to
answer it. What must not happen is quoting −42.9 as "king safety does not work".

**Attempt five — the same evaluation without the cost: +9.1 ± 14.5 Elo (2026-09-01), and it
overturns two readings above.** The § 4.9 repairs were applied (arithmetic zone test instead of the
432 boolean writes, single-`int` guard instead of the second traversal) and the identical curve was
re-measured against 4.6.0 over the full 1600-game budget: **602–560–438, score 0.513, +9.1 ± 14.5,
LOS 89.1 %, llr 1.02 against ±2.94 — neither hypothesis accepted.**

Nothing about the evaluation changed between the two runs, so the difference between −42.9 and
+9.1 — roughly **52 Elo** — is the 21.9 % NPS regression and nothing else. Two corrections follow,
both to text written above before this run existed:

- **The "diffuse evaluation error" reading is refuted.** The paragraph above concluded "static
  noise added to a search that already resolves king attacks tactically", having ruled out the
  § 4.4 trap. That conclusion was drawn from a run whose dominant defect was speed, and it does not
  survive: the same static noise, given its plies back, measures positive. The general failure mode
  is real and documented three times over in this section; it is not what happened in attempt four.
- **The conviction-rate table is a small-count statistic and should not be read.** 6 games against
  1 became **7 against 6** on the second run of the same baseline binary. Two counts near zero
  differ by chance; the row was evidence for nothing and is retained only so the mistake is
  visible.

A third caveat is owed to attempt four's own number: −42.9 came from an SPRT stopped at 304 games,
and [§ 12.23](roadmap.md#1223-repetition-draws-are-invisible-to-the-search--done-2026-08-15--15-elo)'s
winner's-curse correction applies to early stops in both directions. The true cost was less extreme
than −42.9; the 52-Elo swing is therefore an upper bound on what the optimization bought.

**Shelved anyway, and the wording matters.** +9.1 with an interval from −5.4 to +23.6 is not
"clearly positive", which was the rule agreed before the run, so the term does not ship. The
honest record is **"not shown to be worth ≥ 15 Elo at 1600 games"** — not "neutral" and not
"king safety does not work". Resolving +9 as distinct from zero needs the interval below 9, about
4 150 games or 47 hours, and that number would expire the moment a different king-safety term
ships. Branch `attack-units` keeps the work.

**The screen that replaces guessing about what to try next (2026-08-31/09-01).** Establishing what
attack units are worth took four attempts, a fitted curve, an NPS regression and two matches over
three weeks. The same question is now answerable in about an hour, before any production code
exists: regress `Stockfish static NNUE − myChess static` on a candidate feature over the 39,619
positions of the 960 self-play corpus and read how much of the gap it explains
([`tools/king-safety-screen.py`](../tools/king-safety-screen.py), full record in
[`test-results/king-safety-feature-screen.log`](../test-results/king-safety-feature-screen.log)).

| candidate | top cp | explained | control |
|---|---:|---:|---:|
| **file danger** (open / half-open files at the king) | 177 | **2.238 %** | **0.000 %** |
| attack units (this section) | 85 | 1.270 % | 0.061 % |
| virtual queen mobility | 245 | 0.813 % | 0.000 % |
| enemy pawn storm, dense encoding | 29 | 0.282 % | — |

Three results carry beyond the table. **File danger subsumes virtual queen mobility** — mobility
keeps 24 % of its solo figure once file danger is fitted first, so the two must never be added.
**File danger and attack units are complementary** — 63 % and 78 % respectively survive the other,
so this section's term is not superseded by the new candidate, merely outranked. And **both
controls return zero**: the identical computation four files from the king explains nothing, which
is what separates "this king is exposed" from "the position is open" and is the reason the 2.238 %
is worth acting on.

A flat screen result is a reliable stop signal. A strong one is not a promise — attack units
screened at 1.270 % and the two matches above are what came of it.

**Attempt six — file danger, built and under measurement (2026-09-02).** Shipped as
`4.6.0-king-line`, commit `4306161`: the three files at and beside the king classified 0–4 and
summed into the fitted table `0 21 42 42 77 91 95 134 138 223 223 223 223`, phase-scaled to nothing
in the endgame, wired as the ninth tunable factor. Build notes, the one deliberate divergence from
the fitted definition, and the pre-match evidence live in
[`king-safety.md § 4.11`](king-safety.md).

Two numbers separate this attempt from the five before it. **Cost: −5.55 % NPS** on a bit-identical
tree, against § 4.9's −21.9 % — and the depth-8 tree *shrinks* 56 %. **Neutrality: proven**, not
argued: with the factor at zero the bench signature comes back bit-identical to 4.6.0's
1,300,002,835, so the new code paths do not perturb the search
([bench-history](bench-history.md)).

The characterization suites, which pin *known-bad* play and therefore fail when play improves, split
three ways: five positions now play exactly the move their own text names as the one that holds
(`Rxf8`, `Be1`, `Nb4`, `Qe5+`, the `h4!` thrust), nine change to a move of unverified merit, and
**three regress previously-fixed cases — two of them king-safety**. A term whose regressions land in
its own domain is not what the screen's 2.238 % suggested, and 22 positions cannot settle it either
way. The SPRT can, and is running.

**Result: shelved. SPRT accepted H0 after 437 games** (2026-09-03, llr −2.97 against the −2.94
bound): **147–183–104, score 0.459, −28.9 ± 28.6 Elo, LOS 2.4 %.** The interval excludes zero.
Match health was clean — no time losses, no crashes. Early-stopped, so § 12.23's winner's-curse
correction applies and the true cost is less extreme than −28.9.

**Six attempts, six negatives, and this one had the best prerequisites of all of them.** The term
was measured before it was built (2.238 % of the residual gap, a control at exactly 0.000 %), cost
almost nothing (−5.55 % NPS against § 4.9's −21.9 %), was proven behaviourally neutral by a
bit-identical bench signature at factor 0, and demonstrably repaired positions of its own kind —
five characterizations flipped to the exact move their text names as the one that holds. It still
lost 29 Elo.

`MatchStyleAnalysis` over the finished PGN shows the same shape as attempt four:

| | king-line | base |
|---|---:|---:|
| win rate | **33.9 %** | 42.2 % |
| checks per game | 5.2 | 3.7 |
| conviction games | 10 (2.3 %) | 2 (0.5 %) |
| deepest deficit held while confident | 700 cp | 400 cp |

**But the sacrifices are not the explanation this time.** The 10 conviction games scored 40 % wins
against the engine's own 33.9 % overall — the material investments came back, unlike attempt four
where all six were drawn. And 10 of 434 games cannot move a win rate by 8.3 points either way. The
damage is diffuse again.

**What the follow-up should test, if there is one.** The table's top values are very loud: 223 cp
from index 9 up, on 2.4 % of samples. That is more than a pawn of static score, and a static term
that loud steers alpha-beta hard — consistent with the depth-8 tree shrinking 56 %. Capping the
table far lower (the same occupancy argument that already void-flagged indices 10–12) is the one
variant with a mechanism behind it rather than a hope. It would need its own SPRT.

**Do not read `meanScore` as pessimism.** The style table shows −25 cp for king-line against +32
for base, and attempt four's entry above quotes the same statistic as "it rates its own positions
slightly worse". That comparison is not sound across engines whose evaluations differ by a
penalty term: the term subtracts from every score by construction. The 27 re-baselined evaluation
windows moved by a systematic −0.21 pawns for the same mechanical reason.

*Previous text of this entry, kept because the reasoning it states is what the result has to be
read against:*

Built on branch `attack-units` as **v4.6.0-attack-units**, measured against v4.6.0 by SPRT at
`tc=40/60`, `elo0=-3 elo1=15`, cap 1600 games. This is the first attempt that does all three
things the forensic conditions above demanded, rather than one of them:

- **Phase-scaled.** `calcKingAttackBonus` blends against a zero endgame value, so the term
  fades out where finding F1 measured the effect *inverting* — about −34 cp per attacker in the
  midgame against +12 in the endgame. The branch had carried the term unscaled since 2026-08-08.
- **Curve fitted on real attacks, and not on a circular label.** `{ 0, 0, 0, 13, 16, 47, 47, 47,
  80 }`, fitted against Stockfish's *static* evaluation minus myChess's own rather than against
  game results — the Chess960 corpus is myChess self-play, so a game-result label carries exactly
  the blindness the term is meant to remove. Monotone as a constraint of the fit, and fitted with
  the two-attacker gate applied, because the gate suppresses 41.4 % of the term's mass and a
  curve fitted without it cannot be shipped with it. Derivation in
  [`king-safety.md`](king-safety.md) §§ 4.6–4.7.
- **Unit weights fixed**, as prescribed. They are non-linear in the index and were not tuned.

**How to read the result when it lands.** The six prior attempts across two projects measured
−14.7, −18.1 and −57.5 here and −46.5, −67.1 and −12.1 in the Audax fork, so **a zero is
progress** and this section's 30–60 Elo headline is not the number to plan for. The term explains
**1.3 %** of the residual variance between myChess's evaluation and Stockfish's — that is the
size of what is being added.

**And a neutral result would not be a verdict on king safety as such.** Three `BlunderTest` cases
mark boundaries this term provably does not reach, each measured rather than assumed:
`castling960_atMove5` (the king walks toward a pawn storm at a moment when the attacker has
*zero* attack units, so no attacker-indexed term can score it), `staticEval960_afterDxc6` (the
term contributes 20 cp against a 475 cp gap) and `qxd7_vsStudylovers` (the term ranks the blunder
*first of 36*, because the queen abandoning the defense counts as an attacker on the far side).
A term measuring zero has not been tested against any of them.

**The yardstick is an open question, and the running match may be the wrong one.**
[`roadmap-backlog.md`](roadmap-backlog.md) states the project's policy for exactly this class of
parameter — *tune on standard, measure on 960* — and its table marks king-safety weights as
**yes** under "measure on 960". Its argument is that the six prior results are themselves the
artifact: in standard chess the king is almost always castled safely on g1, so a king-safety term
has little to measure and reads net-negative, while 960 starts the king on a random file with no
book to steer it to safety. The variant the user actually plays is 960.

The match started on 2026-08-30 is **standard** `tc=40/60`, chosen for comparability with those
six results before that policy entry was re-read. Both readings are defensible and they answer
different questions — the standard run says whether the term hurts the variant master also has
to serve; the 960 run is the one the policy calls decisive. **Treat a neutral or mildly negative
standard result as inconclusive and run
`cutechess-cli -variant fischerandom` with `src/test/resources/bench/chess960-openings.epd`
before shelving anything.** A clearly negative standard result settles it without the second
run.

> **The rule in the paragraph above is withdrawn, 2026-09-04.** It rested on
> [§ 12.11.1](roadmap-backlog.md#12111-evaluation-tuning-for-chess960--what-transfers-what-to-re-measure)'s
> premise that the user plays predominantly 960, which the user has retracted: they play well
> below the engine's strength, and lichess 960 traffic is thin. **Standard-chess Elo is the
> target metric, so a standard result is the verdict — a neutral one included.** There is no
> longer an "inconclusive, run 960 next" branch for a king-safety term. This tightens the
> series rather than loosening it: the 2026-09-03 file-danger match measured ≈ 0 on standard at
> essentially no cost, which the old rule would have called inconclusive and the new one calls
> the answer. It also cuts the other way and in the useful direction — attempt five's
> **+9.1 ± 14.5 on standard** is now the only measurement in this section that a corrected
> yardstick leaves standing as an open positive lead, and resolving it needs games rather than
> a second variant. The 960 tooling and the fitted curve survive as an informational
> cross-check; neither decides anything.

**Attempt five's open lead is resolved, 2026-09-20 — and the answer is "not by this rule".** The
term with the corner fix, rebased onto v4.7.1 and rebuilt on that base, over **4200 games fixed-N**
at `tc=40/60`: **1544 – 1442 – 1214** `[0.512]`, **+8.4 ± 8.9 Elo**, LOS 96.9 %, interval
**[−0.4, +17.3]**. The point estimate reproduces +9.1 almost exactly across two releases, which is
the strongest thing about it, and the lower bound still lands 0.4 Elo short of the shortcut that
would have merged the branch on Elo alone.

Four acceptance criteria had been pinned as numbers before the behavioral data existed. Three pass:
no regression, wins tipping earlier by **+0.7 ± 0.5** phase at a two-pawn threshold, and **62.4 %
± 4.0** of king-side decisions falling in the king's own quadrant. **Criterion 3 fails** — the
share decided on the king's *half* moves only **+2.6 ± 4.1** points where 5 were required — so the
rule says do not merge, and it is recorded unamended. The behavioral picture underneath is sharper
than that verdict: the term does not attract more play to the king's half, it moves where *within*
the half the game is decided, toward the corner. Full numbers, method and the pre-registered table
in [`king-safety.md`](king-safety.md) § 4.16.

**And the term ships anyway, 2026-09-23 — on a different measurement, not on a re-reading of that one.** The self-play rule stood; what overturned the outcome is a second, separately pre-registered run against opponents that are not myChess: a three-arm anchor gauntlet (base, placebo, candidate) over five foreign engines, **4261 games** at `tc=40/60`, net **−6.3 ± 19.8** against a gate of ≥ −10. The guard did not fire, so the pre-commitment reads as a merge and the term is **v4.8.0**. At ±19.8 the run could never have confirmed +8.4 ± 8.9 and the pre-registration said so before it started — it rules out a large loss and nothing more, which leaves the term's worth unmeasured. **The placebo arm is the result worth carrying**: computing the term and discarding it costs **−18.0 ± 14.5**, an interval excluding zero, against an effect of +11.7 ± 18.1 — the same shape king-line-v2 showed (+10.9 effect, −10.9 cost). A cost ladder prices the term at 8.41 % of throughput, three quarters of it in the per-square query reached from inside the mobility walk. Gauntlet table, gate table and the three recorded regressions in [`king-safety.md`](king-safety.md) § 4.17.

---

## 12.23 ~~Repetition draws are invisible to the search~~ — **DONE 2026-08-15, ≈ +15 Elo**

> **Measured.** Corrected against uncorrected (4.4.1 vs 4.4.0), SPRT accepted H1 after only
> **321 games**: +42.4 ± 29.4, LOS 99.8 %, draw ratio 40.5 %. Quote it as **≈ +15**, not +42 —
> an early SPRT stop overestimates, as it did for 4.3.4 (+69 → +23.0) and 4.4.0 (+39.8 → +32.6).
>
> The event count is the stronger evidence and is what the prediction was made on. Games drawn
> by repetition, split by which engine believed it was ahead:
>
> | | 4.4.1 | 4.4.0 | p vs 50/50 |
> |---|---:|---:|---|
> | **threw** — ahead, settled for the repetition | **0** | **18** | 7.6 × 10⁻⁶ |
> | **rescued** — behind, saved half a point | 13 | 1 | 0.0018 |
>
> In 321 games the corrected build walked into a repetition from a won position **not once**,
> against eighteen times for the uncorrected one. The negative control is the 2026-08-11 hybrid
> match where both builds carry the bug: 95 to 85, p = 0.5. That asymmetry also gives an
> estimate free of the Elo number's stopping bias — 18 against a symmetric 9/9 is nine games,
> 4.5 points on 321, about **+10 Elo from that channel alone**, with the rescue channel
> overlapping and adding some. Hence ≈ +15 rather than +42.
>
> No fixed-N run was made. It would cost ~20 hours for a number that changes no decision: the
> fix stays regardless, and "does it work" is answered at p = 7.6 × 10⁻⁶.
> Match data: `test-results/sprt-repetition-fix.pgn`.

A correctness bug, not an evaluation gap: the search cannot see a threefold repetition coming, so myChess walks into draws from positions it itself considers winning. Full mechanism and the two lichess games that exposed it are in [known-issues.md](known-issues.md); the short version is that two independent facts combine.

`Board.isThreefoldRepetition()` fires on the **third** occurrence, as the game rule requires. Inside a search that is one ply too late: at the second occurrence the check correctly declines, and the position after it already carries a transposition-table entry stored *before* it was a repetition. The entry answers with its old, pre-repetition score and the continuation is cut off, so the third occurrence is never reached — at any depth. A position hash is path-independent; a repetition draw is not.

**Opportunity, measured on 2026-08-11.** The 2000-game hybrid-vs-v4.3.4 fixed-N match (`test-results/match-hybrid-pesto-tables-vs-4.3.4.pgn`) gives the first quantification, because cutechess records each engine's own evaluation per move:

| | count |
|---|---|
| draws, total | 687 of 2000 (34.4 %) |
| … by threefold repetition | 586 — **85 % of all draws**, 29 % of all games |
| … adjudicated as equal | 59 |
| natural draws (non-adjudicated) | 628 |
| **of those, one side reported ≥ +2.00 within the last 12 plies** | **203 (32.3 %)** |
| … at 2–3 pawns / 3–5 pawns / 5–8 pawns | 105 / 87 / 11 |

So one game in ten ended as a draw while an engine believed it was at least two pawns ahead, and 98 of those at three pawns or more.

**Read that with one caveat.** myChess's own evaluation is exactly what the [§ 12.21](roadmap.md#1221-king-safety--m--3060-elo) blunder series shows to be unreliable — in lichess game [1PSnMOBF](https://lichess.org/1PSnMOBF) it reported `+1.43` in a position Stockfish scored as mate against it. Some of these `+2.00` readings are therefore misevaluation rather than a discarded win. The 98 games at three pawns and above are much harder to explain that way.

**Where the cost actually falls.** Both engines in that match carry the bug, so it does not bias the measured Elo difference — a defect both sides share cancels out in the score and only inflates the draw rate. The price is paid against opponents that handle repetitions *correctly*, meaning those that deliberately steer into one when they are worse: they collect half a point myChess had already earned. On lichess, game [i1QxWK9L](https://lichess.org/i1QxWK9L) was drawn exactly that way, with myChess roughly eight pawns up.

**How to fix it.** Two routes, both making detection path-local instead of table-dependent:

- Treat the **second** occurrence along the current search path as a draw. Standard practice in engines, and it removes the dependence on the table entirely — the repetition is then a property of the path being searched, which is what it actually is.
- Or suppress table cutoffs whenever any position on the current path has occurred before. Narrower, but keeps the table honest in the rare case where the distinction matters.

**How to measure it.** The bug becomes visible only where the two sides **differ** in it, so the measurement is **corrected myChess against uncorrected** — an ordinary SPRT, with the fix on one side only. In a match where both builds carry the bug it stays invisible no matter how many games are played, which is why it never surfaced anywhere in the evaluation series. The [anchor bracket](roadmap-backlog.md#12103-self-play-tournament--m-1-day) against external engines is the second place it should show. Expect the gain to appear as draws converting into wins rather than as stronger play per move.

**The fix, as implemented (2026-08-14).** The first of the two routes above. `PositionSearch.alphaBetaSearchPre` now asks `Board.isTwofoldRepetition()` instead of `isThreefoldRepetition()`, so a position that has occurred **twice** along the current search path scores as a draw. Two lines of production change, because the existing structure already carried what the fix needed: the status stack holds the game prefix *and* the search path (one board, mutated by `makeMove`), and the draw check already sat above both the table lookup and the only `tt.put` — so the repetition is decided before any entry can answer, and the path-local draw is never itself stored. The game rule is untouched at three occurrences.

**Pinned by four tests**, now all green. `ThreefoldRepetitionTest.secondOccurrenceIsNotYetADraw` guards the game rule so the fix cannot have been achieved by loosening it. `repetition_withWarmTable_findsTheBlockDespiteTheTable` in `BlunderTest` was the characterization that went red on the fix and is now its regression test; `repetition_withColdTable_blocksTheCheckAndAvoidsTheDraw` is the control that always passed. `engineNeitherStalematesNorRepeatsWhenWinning` asserts the principal variation contains no repetition, paired with `withRepetitionDetectionDisabledTheShuffleReturns`, which brings the shuffle back with the check off — without that pair the no-repetition assertion could pass for an unrelated reason.

**A correction the fix surfaced.** The second case in [known-issues.md](known-issues.md) recorded that myChess declined a free rook six times running. It is not free: every one of those captures is **stalemate** (bare black king, boxed by `Qf8` and `Rg4`). Declining was correct, and the engine gets there correctly — depth 1 picks the capture at +20, depth 2 finds the stalemate. The defect was only ever the repetition. Because the old test asserted the refusal, which held both before and after the fix, a real improvement in that position produced no signal in the suite at all.

---

## 12.24 Endgame scaling — material advantages that cannot be converted — **S, ≈ 5–20 Elo**

myChess prices every extra piece at face value, including in endgames where it is provably worth nothing. Rook and knight against rook is a **draw** with correct defence; myChess reads it as **+3.6 pawns** and plays on.

**Measured against a proof, not an estimate.** Four positions of that material, all confirmed drawn by the Syzygy tablebase (five pieces, exhaustively solved), scored on v4.4.2:

| position | tablebase | depth 8 | depth 12 |
|---|---|---:|---:|
| [OcR3sqSx](https://lichess.org/OcR3sqSx) after ply 134 (R+N vs R) | draw | −3.62 | −3.63 |
| R+N vs R, defender centralized | draw | +3.53 | +3.67 |
| R+N vs R, defending king cornered | draw | +3.66 | +3.69 |
| R+B vs R, defending king on the edge | draw | +3.71 | +3.61 |

Four extra plies move the score by at most 0.15, so **this is not a horizon problem** — no amount of search fixes it. Pinned by `DrawnEndgameEvalTest`, family `drawn-endgame-overvaluation`.

**What it costs.** Rated rapid game [OcR3sqSx](https://lichess.org/OcR3sqSx) (rust-in-pieces 2118 vs myChessJava 2114, ½-½). The last capture fell on ply 134; the tablebase says draw at every point after it, verified at twelve sample plies. myChess then spent the **entire fifty-move budget — 100 plies** — trying to win a proven draw, and the game ended by the fifty-move rule on move 118. The same pattern accounts for a good share of the drawn games in the anchor bracket: 18 of 58 draws against Zeta Dva ended by the fifty-move rule, 7 of 34 against TSCP.

**A flat "drawn material" table would be wrong.** The obvious fix — return 0.00 for known-drawn signatures — throws away real wins. Sampling 70 random legal positions per material against the tablebase:

- **R+N vs R: 36 % are wins** (mate in 4–14, median 9)
- **R+B vs R: 43 % are wins**
- and R vs N / R vs B are not automatically drawn either — two hand-built probes for the test above came back as wins

Those wins are overwhelmingly positions where the defence has already collapsed, but they are wins, and a search that scores the material at zero will not steer into them.

**The right shape is a scaling factor**, applied to the final score, that pulls it toward zero for material configurations known to be hard to convert — the standard approach in strong engines. The advantage survives as a preference (so the engine still tries, and still finds the third of positions that are winnable) without masquerading as decisive. Candidates for the first table: R+N vs R, R+B vs R, R vs R, plus the classic single-piece cases.

**Where it belongs in the code.** [`WeightingFunction`](../src/main/java/org/michaelfl/mychess/WeightingFunction.java) already computes the game phase for the tapered PSTs, and [`GameStatus`](../src/main/java/org/michaelfl/mychess/GameStatus.java) carries incremental per-side non-pawn material from § 12.2 — both inputs a scaling factor needs, so no new bookkeeping is required. Note the interaction with the material-only shortcut ([search § 7.3](search.md#73-material-only-evaluation-shortcut)): in the positions above material is *static*, so `materialDelta` stays near zero and the positional terms do run. The scaling therefore has to sit in the final score, not in the positional part alone, or the shortcut path would bypass it.

**Why the Elo estimate is modest.** It converts nothing into wins — those games are drawn either way. What it buys is time not wasted on unwinnable positions (which on a clock is real), fewer fifty-move shuffles, and an evaluation that stops lying to the search about how good its position is. The last of those is the one that could show up as Elo, and it is also why this is worth doing rather than reaching for tablebases, which the closing note of the [suggested implementation order](#suggested-implementation-order) puts explicitly out of scope.

---

## 12.25 Tried — repairing the root's move choice after the PV re-search, reverted twice (**−44.4 and −166 Elo**)

The v4.5.0 complete-PV work repairs a truncated principal variation by re-searching the
winning move with the child marked as a PV node. That re-search reuses **the beta the move
was originally searched with**. Three follow-up defects were found by code review on top of
it, and one of them — the child can fail high against that recorded beta, returning a
refutation instead of a variation — has an obvious-looking fix: give the re-search a **full
window**, so it can fail neither high nor low and its result is exact wherever it lands.

It cost **−44.4 ± 17.2 Elo** over 1180 games (LLR −2.74 against a −2.94 bound, `tc=40/60`,
4.5.0-complete-pv vs 4.4.2). The branch *without* it had measured **−2.6 ± 13.4** over 1880
games — neutral. Reverted; the narrow window is back.

**Why it costs that much.** Without a null-window scout every root move is already searched
full-width on the beta side, so a re-search costs about as much as the original search — and
with a full window it costs *more*, because it forgoes the transposition-table cutoffs inside
the subtree it re-visits. How often that happens depends on the table: with a warm one the
truncation this repairs is the common case (1094 truncations over 400 searches at depth 7),
with a cold one it is rare.

**Why `bench` could not see it, and this is the transferable lesson.** `bench` clears the
table before every position and searches to a **fixed depth**. Both work against exactly this
cost: cold means the re-search branch rarely fires, and fixed depth means extra work per node
shows up in wall-clock time, which this project deliberately never asserts on. It measured
**+93 nodes on 336 million, +0.00003 %** — and was accepted as evidence that the change was
free. In a game the conditions are inverted: the table is warm, so the branch fires often, and
the time is fixed, so every extra node costs search depth.

The rule that follows: **an unchanged `bench` signature proves logical neutrality, never
affordability.** For any change that adds work to a path whose frequency depends on the table
being warm, `bench` is the wrong instrument by construction, and only a time-controlled match
answers the question. Same lesson as
[§ 12.7.2](#1272-tried--rook-file--battery-bonus-shelved-neutral), one level deeper: there the
number was right and the conclusion wrong; here the number was right and the *question* wrong.

### The second attempt, and why the defect is not cheaply fixable

The first review finding is real: the re-search may lower the winner's score, and the argmax
that selected it is not re-run, so the root can return a move it now rates below another one in
the same array. That is a move-selection regression, not a display bug.

The fix walked the remaining moves in descending recorded score and verified each one that could
still beat the best verified value. Together with the full window that is **correct**, and it is
what the −44.4 Elo bought. Reverting the window while keeping the descent looked like the cheap
combination. It measured **−166.0 ± 50.0 Elo over 180 games** (LLR −1.49), and it is not a cost
but a bug:

A candidate in the descent is re-searched against **the beta it was originally searched with**.
That candidate failed low at the time — otherwise it would be the winner — so re-searching it
against the same beta fails *high*, essentially by construction. A fail-high child returns a
lower bound on its own value, which negates into an **upper bound** on the root value of that
move. The descent then compares the winner's honest score against a candidate's over-estimate,
and switches to the worse move. Not occasionally: in every position where it runs.

So the two known fixes are **correct and unaffordable**, or **cheap and wrong**. There is no
third option, and the reason is structural: any fallback needs a trustworthy value for the
alternative, and the only way to get one is a re-search that cannot fail high — a full window,
hence the cost. The descent is therefore reverted as well, and finding 1 stays **open**.

`bench` was blind to this too, and for the same structural reason as the affordability question:
with a table cleared before every position the descent almost never runs, so a bug that corrupts
move choice on nearly every real move showed up as **−320 nodes on 336 million**. The release
measurement made it sharper still: the depth-8 signature is **336,412,842 both with the descent
and without it** — byte-identical, so on these 55 positions the broken code never executed a
single time. An unchanged signature does not establish correctness either, only that the paths
`bench` exercises are unchanged.

**What survives.** A node re-derives its `Bound` from the corrected weight (finding 2), which is
free, and the re-search is skipped when the line legitimately ends in mate, stalemate or a draw
(finding 3), which saves work. Both stay.

**What stays open.** Finding 1 above, and the fail-high residual documented at
`researchWinnerAsPvNode`. Measured frequency: 9 of 358 root re-searches over the 1188
Strategic Test Suite positions at depth 6, and in none of them was the returned line actually
short — so the symptom the full window was meant to remove did not occur even once. Whether it
is worth anything at all should be settled before the next attempt. The affordable home for
both is **[§ 12.20 PVS](#1220-principal-variation-search-pvs--negascout--s--1025-elo)**: with a
null-window scout the re-search becomes the cheap operation it is in other engines, a
full-window verification becomes affordable, and the whole construction — deferred repair,
recorded betas, no re-selection — can be reconsidered from a position where the correct answer
is also the cheap one.

**Do not attempt either fix again before PVS exists.** Both have now been measured, one at
−44.4 and one at −166, and both measurements cost a day.

### What shipped, and what it measured

**v4.5.0** carries the complete principal variation plus the two cheap findings, and nothing
else from this section: the re-search keeps the recorded beta, a node re-derives its `Bound`
from the corrected weight, and the repair is skipped when the line legitimately ends in mate,
stalemate or a draw. Measured against 4.4.2 at `tc=40/60`: **+1.8 ± 11.6 over 2463 games**,
which excludes a cost worse than about 10 Elo. The SPRT gave no verdict and could not — at a
true value on the `elo1 = 0` boundary its LLR is a random walk, so the interval is the
measurement and stopping to read it was the plan, not a concession.

Two runs now say the same thing from different code: the repair alone measured −2.6 ± 13.4 over
1880 games, the shipped state +1.8 ± 11.6 over 2463. Both intervals straddle zero and overlap
heavily. Read it as **neutral**, and specifically not as the +4.4 the two midpoints suggest.

The release is therefore justified on correctness, not on strength — the reported score and line
are what the blunder scanner, the score-pinning tests and the UCI output all read — and it is
the first entry in [version history](version-history.md) whose case rests on that alone.

---

## 12.26 Material-only shortcut only for quiet root moves — DONE (+14.8 Elo, v4.6.0)

`QuiescenceSearch#calculatePositionWeight` returns raw material instead of the full evaluation
once the running `materialDelta` passes ±200 cp. That fires systematically in capture subtrees
and rarely in quiet ones. v4.6.0 keeps the shortcut in the subtrees of **quiet** root moves and
disables it in the subtrees of **capturing** ones — one test per root move, governing that
move's whole subtree.

**Measured +14.8 ± 10.5 Elo over 3000 games** at `tc=40/60` against 4.5.0, LOS 99.7 %, run to
completion with no early stop.

### Three experiments, and the quantity that predicts Elo

| Variant | Shortcut disabled in | Nodes @ d8 | Plies lost under the clock | Elo |
|---|---|---:|---:|---:|
| 4.5.0 | — | 336,412,842 (1.00×) | — | 0 |
| threshold 8 | iterations 1–7 | 716,906,044 (2.13×) | — | −2.6 ± 21.9 |
| **quiet (shipped)** | capture-root subtrees | 1,300,002,835 (**3.86×**) | **−0.13** | **+14.8 ± 10.5** |
| threshold 10 | iterations 1–9 | 1,385,683,727 (4.12×) | −0.29 | −47.6 ± 30.7 |

**The tree size does not order the Elo; the depth lost under the clock does.** The shipped
variant and the −47.6 one differ by 6 % in nodes at fixed depth and by 62 Elo in play, while
their depth loss differs by a factor of two.

The reason is a property `bench` cannot see: the shipped variant concentrates its extra work in
capture subtrees, and alpha-beta prunes those away once they prove worse. At a fixed depth you
are charged for them; under a clock you frequently are not. `threshold 10` makes every branch
more expensive, including the one that gets played.

**Third distinct way the node signature misleads**, after "proves neither affordability" and
"proves neither correctness" in [bench history § 6](bench-history.md#6-policy-for-future-releases):
**it overstates the cost of any change whose extra work sits in prunable branches.** All three
were learned within a week and all three cost a measurement to learn.

### What it closed, and what it did not

Three of the five `material-only-shortcut` characterizations flipped — see
[testing § 11.3](testing.md). The split falls exactly along "was the chosen root move a capture",
including the one case that did not change, whose four root moves are the only quiet ones in the
class. That is the mechanism confirmed on five independent positions.

**One case refutes its own explanation.** `qxb5AtMove36` argued the blunder came from the
shortcut discarding the positional value of an exchange sacrifice. The shortcut is gone from that
subtree now and myChess still plays `36.Qxb5` rather than the piece-winning `36.Rxf6`. Why an
accurate evaluation still rejects it is open, and it is the more interesting question of the two.

### Open follow-up — and it now has a measured motivation

**Sibling root moves are scored under different rules and then compared.** A capturing root move
gets the full evaluation; a quiet one keeps the shortcut wherever it fires. The root argmax puts
those two numbers side by side as if they were commensurable, which biases the choice between
capturing and not capturing.

That was a suspicion when this shipped. It now has an instance: `EngineTest.testPosition12` plays
`bxa3` (Stockfish **+2.29**) instead of `Ne6` (**+4.47**, Stockfish's own best move) — **2.2 pawns
given away** in a position that stays won. `bxa3` is a capture and therefore scored accurately;
`Ne6` is quiet and is not. Accepted and documented at that test, because the +14.8 Elo was
measured over 3000 games with this bias already inside it, but the trade is worse than the
precedent it follows: `testPosition11` cost 0.6 pawns against +32.6 Elo.

**The per-node variant was the planned follow-up — and it is now withdrawn, unmeasured.** The idea
was to set the flag from the move just made rather than once per root move, so all subtrees obey
the same rule and the root comparison becomes commensurable again. Three arguments killed it, and
none of them needed a match.

1. **Where the flag is read makes it nearly a no-op-in-reverse.** The flag is consulted only in
   `QuiescenceSearch.calculatePositionWeight`, and the quiescence generator is capture-only. So
   inside quiescence "the move just made" is *always* a capture, and a strict per-node rule would
   switch the shortcut **off almost everywhere it currently applies**. That configuration is not
   novel — it is what removing the shortcut does, already measured at **−34 Elo**.
   The milder reading — update per main-search ply, freeze inside quiescence — is at least
   well-defined, but it inherits the objection: the flag is read at leaves, so binding it to any
   single move on the path is arbitrary. Why the last move and not the one before it?
2. **Commensurability is empirically the wrong goal.** Before 4.6.0 the rule was uniform — shortcut
   on everywhere — and that is precisely the configuration this section's +14.8 Elo *beat*. The
   gain came from making the rules non-uniform. Restoring uniformity walks back toward the weaker
   build, which makes "its sign is genuinely open" too generous a description; there is a measured
   argument against it.
3. **It treats the symptom.** The [gate-quantity measurement](#the-gate-decides-on-the-wrong-quantity--measured-2026-08-27)
   shows the gate decides on something unrelated to the error it introduces. Making an irrelevant
   criterion *consistent* does not make it relevant — it trades an unevenly wrong rule for a
   uniformly wrong one.

Credit where due: the objection came from the author, twice — first as "the flag only takes effect
at the quiescence leaves", then as "deciding four nodes up and re-deciding three nodes later looks
arbitrary". Both readings were right, and the second is the general form.

**The `testPosition12` defect above stands as a characterized defect** — 2.2 pawns given away, and
worth re-checking after the search cluster lands. What is withdrawn is this particular fix for it.
Had it been measured anyway, the rule would still have applied: **against 4.6.0, not against
4.5.0**, since against 4.5.0 it would bundle two changes — see the PeSTO ceiling result, whose ≈ 0
was two effects cancelling and said nothing about either.

### What it also closed, unexpectedly

`EngineTest.captureOnF6` was the nineteenth open case of the **king-safety** family
([§ 12.21](#1221-king-safety--m--3060-elo)), pinning that myChess recaptures with the g-pawn and
opens its own king's file (−3.90 against −0.29 for the bishop recapture). It now plays the bishop
recapture. No king-safety term was written: both moves are captures, so the choice is decided by
the full evaluation rather than a piece count.

Two consequences. The family reads **18 open, not 19**, and quoting the old number would overstate
the case for § 12.21. And more usefully: part of what looked like missing *king-safety knowledge*
was missing *evaluation accuracy in capture subtrees* — worth re-checking the remaining eighteen
against that possibility before writing a king-safety term for them.

### The gate decides on the wrong quantity — measured 2026-08-27

`QuiescenceSearch.calculatePositionWeight` uses **two different quantities**, and it is worth
keeping them apart, because the project's prose has repeatedly blurred them into "material":

- **`materialDelta`** — the material *swing* accumulated since the root. It is used **only as the
  gate**: `|materialDelta| > EVALUATE_MATERIAL_ONLY_THRESHOLD`.
- **`materialWeight`** — the material *balance on the board*, side-to-move relative. It is the
  **value returned** when the gate opens.

`materialDelta` is a difference and `materialWeight` a position score; only the latter is
commensurable with alpha and beta. **The gate therefore decides on a property of how the node was
reached, not on a property of the position.** Two nodes with the identical board and the identical
`materialWeight` are evaluated by different rules depending on whether the path there ran through a
queen trade or through quiet moves. That is the same incommensurability § 12.26 fixed at the root,
one level deeper, and it also explains the cross-rule-set table poisoning characterized elsewhere
without needing a separate mechanism.

**What the shortcut discards, measured.** The error the shortcut introduces when it fires is
exactly the positional component,
`diff = (evaluation(board) − materialWeight(board)) × weightFactor`. Measured over 200 000
positions per corpus with
[`MaterialShortcutMarginAnalysis`](../src/test/java/org/michaelfl/mychess/MaterialShortcutMarginAnalysis.java):

| | `hybrid.epd` | `quiet-labeled.epd` |
|---|---:|---:|
| mean | −11.7 cp | −11.5 cp |
| standard deviation | 70.2 cp | 69.9 cp |
| median | −10 cp | −10 cp |
| p1 / p99.9 | −196 / +241 cp | −194 / +240 cp |
| min / max | −507 / +466 cp | −520 / +432 cp |
| eval below material by > 100 cp | 9.45 % | 9.45 % |
| eval below material by > 200 cp | 0.88 % | 0.83 % |

**The distribution is a property of the evaluation function, not of the data.** Two unrelated
corpora agree to within rounding on every statistic. That is the strongest thing this measurement
says, because it means the numbers can be reused instead of re-measured.

Three readings, in decreasing comfort:

1. **The typical loss is small.** Median 10 cp, and about three quarters of positions sit within
   ±50 cp. So the shortcut usually discards very little, which supports the standing interpretation
   that the **−34 Elo** measured for removing it was mostly the depth its cheapness buys rather than
   evaluation accuracy.
2. **The tail is fat.** 9.45 % of positions lose more than a pawn and 0.88 % more than two, with a
   maximum near five. A single such node on the principal variation is enough to change a move
   choice, which is what `EngineTest.testPosition12` shows at the root.
3. **Gate and error are unrelated.** The gate fires on `|materialDelta| > 200` while the error has
   a standard deviation of 70 cp and a range of ±500 cp — no part of that spread is predicted by the
   swing the gate measures. This is the finding that motivates restructuring rather than retuning,
   and it is why the threshold sweep is expected to find a shallow optimum: it is tuning a knob on
   the wrong axis.

**A first pass concluded that sound lazy evaluation is not viable here. That conclusion was wrong,
and the correction is below** — it came from testing lazy evaluation against the wrong cheap
baseline. The original reasoning and its numbers are kept, because the margin table for
material-only is still the right table for *today's* mechanism.

A lazy cutoff `materialWeight − MARGIN ≥ beta` is only correct if `materialWeight − MARGIN` is a
genuine lower bound on the evaluation, so `MARGIN` must cover the negative tail:

| coverage | MARGIN, `hybrid` | MARGIN, `quiet-labeled` |
|---|---:|---:|
| 99 % | 196 cp | 194 cp |
| 99.9 % | 285 cp | 279 cp |
| 99.99 % | 367 cp | 363 cp |
| every position | **507 cp** | **520 cp** |

The quantiles agree across corpora, but the "every position" row does not and cannot: it is a
maximum over a finite sample, so it grows with the sample rather than converging. Any margin
claiming full soundness would have to be derived from the evaluation's term bounds, not measured —
which is a further argument that the sound variant is not the interesting one.

At 507 cp a sound cutoff fires only when material already exceeds beta by five pawns — almost never,
so it would save essentially nothing.

### Correction — lazy evaluation was tested against the wrong cheap baseline

The paragraph above compared the full evaluation against **material alone**. Textbook lazy
evaluation does not do that: its cheap part is material **plus the piece-square tables**, which are
a table sum inside a piece loop that runs anyway. Measuring the wrong baseline made the technique
look unusable. Re-measured with the decomposition, on the same two corpora of 200 000 positions
each (`hybrid` / `quiet-labeled`):

| cheap part | std. dev. | range | MARGIN, 99.9 % | MARGIN, all |
|---|---:|---:|---:|---:|
| **A** material only — *today's gate* | 70.2 / 69.9 cp | −507…+466 / −520…+432 | 285 / 279 cp | 507 / 520 cp |
| **B** material + tapered PST | 40.3 / 40.3 cp | −220…+207 / −230…+200 | 162 / 161 cp | **220 / 230 cp** |
| **C** every cheap term | 23.6 / 23.6 cp | −129…+111 / −140…+103 | 90 / 90 cp | **129 / 140 cp** |

Row C's cheap part is material, tapered PST, castling state, doubled pawns and the bishop pair —
everything the evaluation gets from counters it already maintains. What remains expensive is
mobility, threats, the check count and the undefended-pieces count, which need per-piece move
generation or attack detection.

**Adding the PST halves the spread; adding the remaining cheap terms halves it again.** At row C a
*fully sound* margin is about 140 cp, and 90 cp covers 99.9 %. In quiescence, where material swings
by whole pieces, a cutoff at `cheapEval − 140 ≥ beta` fires constantly. **Sound lazy evaluation is
viable here after all**, and the fail-low direction works too: row C's positive tail is +66 cp at
p99.9 and +111 cp at maximum.

**Method note.** The decomposition comes from `WeightingFunction.analyzeFactors`, because the
evaluation is linear in its factors — so every term's contribution is computed by production code
rather than by a formula re-implemented in the analysis. It is cross-checked per position: the
evaluation minus every factored term must equal `calculateMaterialWeight`, and the driver aborts if
that fails. It held on all 400 000 positions.

**The open risk is cost, not accuracy, and it is the harder half.** Today mobility and threats are
accumulated inside the same piece loop that sums the PST, so "skip the expensive terms" is not yet
a code path that exists — `WeightingFunction.calculate` would have to be split into a cheap pass
and a completion. Whether that split saves enough wall clock to pay for the extra pass is
unmeasured, and it is where this idea can still die: the current mechanism is *cheaper still*,
since it skips the PST sum as well.

So the shape of the experiment is now clear, and it is what the author proposed: remove the
material-delta gate, split the evaluation, and gate on `cheapEval ± MARGIN` against the window.
Order of work — split the evaluation and **measure the timing first**, because that is the part
that can refute the whole idea; only then an SPRT.

For the record, the weaker fallback still stands if the split proves too expensive: lazy evaluation
as an **approximation** at `MARGIN ≈ 200` over material alone, wrong in roughly 1 % of firings. Not
obviously worse than a status quo that is wrong by *some* amount on essentially every firing, the
difference being that it errs only near the cutoff boundary where being wrong can change an answer.

**What is deliberately not claimed.** The corpora are root-like positions, whereas the gate fires at
quiescence leaves reached after a capture sequence and therefore often materially lopsided; the
faithful version instruments the search and samples where the gate actually opens. And `diff` is an
error in a *score*, not in Elo — a large error at a node whose value never propagates costs nothing.
Both caveats are recorded in the analysis class's JavaDoc.

### How much work the cheap pass would skip — counted, 2026-08-27

The accuracy question above said lazy evaluation is *possible*. This one asks whether it is *worth
it*, and it is deliberately answered as a **count** rather than a wall-clock time: a count is
reproducible, machine-independent and immune to CPU contention, so it could be taken while a
time-controlled SPRT was running. The same reasoning [bench-history](bench-history.md) rests on —
count nodes, never compare times.

Per evaluation, over 200 000 positions from each corpus:

| | `hybrid` | `quiet-labeled` |
|---|---:|---:|
| pieces walked — *a cheap pass still pays this* | 17.54 | 17.34 |
| **square probes** | **117.71** | **116.57** |
| `tempBoard` copies (144 bytes, undefended machinery only) | 1.00 | 1.00 |
| undefended-scan fields | 92.00 | 92.00 |
| doubled-pawn scan fields | 44.35 | 43.74 |
| **skippable** | **255.06** | **253.31** |
| **still paid** | **17.54** | **17.34** |

**A cheap pass does roughly 6–7 % of the counted work.** The units are not equal in cost — a square
probe reads the array and branches, a scan field reads and bit-tests, a piece walk includes a PST
lookup and a dispatch — so this is emphatically **not** a 14× time ratio. But the direction is
unambiguous, and that changes the role of the timing measurement from *discovering* whether there
is anything to save to *confirming* how much of it converts to wall clock.

**Two structural findings came out of placing the counters.**

1. **The four expensive terms are one switch, not four.** Mobility, threats, the check count and
   undefended pieces all come from a single shared per-piece walk: `move(...)` accumulates mobility,
   `capture(...)` accumulates threats and the check count and sets the attack mark, `defend(...)`
   clears `tempBoard`, and `calculateUndefendedPiecesCount()` reads it afterwards. There is no
   partial variant to tune.
2. **Two cheap terms are trapped inside the expensive routines.** `doublePawnCount` is accumulated
   in the pawn routine and `bishopCount` in the bishop routine, so a pass that skips the walk loses
   them too. Row C of the table above is therefore **not achievable today**. The achievable cheap
   part is material + PST + castling — measured as a new row **B2: sd 31.2 cp, sound margin
   172 / 164 cp**, which is still comfortably usable. Row C's 129 / 140 cp is what a small refactor
   moving those two counters into the main piece loop would unlock, and it is optional rather than a
   prerequisite.

**Side finding, unrelated to lazy evaluation.** The undefended scan iterates **92 fields to examine
64 real squares**, because it walks the two-file border between ranks of the 12×12 board. About 30 %
of that loop is wasted on every evaluation, and fixing it needs no design decision.

**Where the instrumentation lives.** Branch `eval-work-counters`, commit `9d03593` — `EvalWorkCounters`
plus eleven guarded sites in `WeightingFunction` and the row-B2 extension of the analysis driver.
Not on master, because it is production code in the hot path whose merge depends on the outcome.
Master's driver reports rows A, B and C only.

It is gated by `WeightingFunction.COUNT_EVAL_WORK`, a compile-time constant mirroring
`Assert.ENABLED`, so javac removes every increment when it is off. That is **proved rather than
assumed**: with the gate false, `javap -c -p WeightingFunction` contains zero references to
`EvalWorkCounters`, not even in the constant pool; with it true, 24. Behaviour neutrality is shown
the same way — the accuracy rows are byte-identical with counting on and off.

Eleven sites rather than one, because square probes have **two entry paths**: non-pawn pieces funnel
through the five-argument `move(...)`, while pawns inspect the board directly for the single step,
the double step, en passant and the doubled-pawn walk. Pawns are about half the pieces, so
instrumenting only `move(...)` would have understated the saving by roughly a factor of two.

### The economics, finished — measured 2026-08-28

The counting above is superseded by timing and by a firing rate. Both were cheap, both came in worse
than the count predicted, and together they settle whether lazy evaluation is ever worth an SPRT.
Work on branch `eval-cheap-pass`.

| question | answer | how |
|---|---|---|
| does the cheap/expensive split cost anything? | **no** — 1109.6 vs 1116.1 ns/eval, inside a 1.5–2.4 % spread, identical checksums | warm in-process throughput loop, 200 000 positions |
| what does the cheap pass cost? | **391.1 ns** against the full evaluation's 1098.4 | same |
| so a firing cutoff saves | **64.4 %** of the evaluation at that node, plus the capture generation it skips | derived |
| how often does a *sound* cutoff fire? | **23.0 %** at MARGIN 172, 30.1 % at 129 — against today's margin-less test at 46.3 % | compile-time-gated counters over 149 M quiescence nodes |
| **total saving** | **14.8 % of evaluation time** (19.4 % at MARGIN 129) | product of the two |

**The counted-work estimate was optimistic by a factor of 1.5.** Counting said 93 % of the work was
skippable; timing says 64 %. The units are not equally expensive — the cheap half is PST lookups,
phase arithmetic and interpolation, each dearer than the expensive half's array-read-and-branch. The
caveat was recorded when the counting was done and turned out to matter.

**A second self-correction, caught while reading the output.** The firing-rate instrument also
counted a fail-low rate of 28.7 % and folded it into the saving, which would have reported 33.3 %.
That number is unusable: in quiescence the stand-pat is a *lower* bound on the node's value, since a
side can always decline to capture. So `standPat >= beta` is a sound cutoff while `standPat <= alpha`
says nothing — a capture may still lift the value above alpha, and cutting there would prune exactly
the captures quiescence exists to resolve. Today's code has no fail-low exit for that reason. Only
the fail-high column is actionable.

**The design must change from replacement to addition.** Framed as *replacing* the material gate,
lazy evaluation forces full evaluations at nodes that today return raw material — the same direction
that measured H0-accepted as threshold 300. Framed as an *addition* — keep the gate, add the lazy
cutoff as an earlier exit — there is no accuracy change at all, only one more way out. The cheapest
test must run first, or the 391 ns cheap pass gets paid at nodes the material gate would have
answered immediately.

**Verdict: not now.** 14.8 % of evaluation time is perhaps 5–7 % of search time, on the order of a
tenth of a ply, which this project's own calibration puts in the single-digit Elo range at best —
inside the noise of any affordable run. The idea is not dead: as an addition it carries no strength
risk, and the machine is idle at night. But it belongs **behind the search cluster**, because LMR and
PVS change the node mix and the firing rate is a property of that mix.

**Also open, and cheap: an asymmetric gate.** The condition is symmetric today, but the two sides
are not. With material *gained*, the raw count has the right sign and positional detail rarely flips
the decision; with material *lost*, positional resources are exactly what the search is looking for.
One condition, and a hypothesis the symmetric sweep cannot reach.

**Test gap.** No test covers the gate's boundary. All five cases in
`MaterialOnlyShortcutEvalTest` turn on piece captures worth 300 to 1000 cp, so they behave
identically at 100 and at 200 — which is why the fast suite stayed green at 1145 tests under a
halved threshold. A case in the 100–200 cp band belongs here, written once the sweep says where the
boundary should sit.

### The threshold sweep — 100 measured at −0.7 ± 14.4, a clean null

Halving `EVALUATE_MATERIAL_ONLY_THRESHOLD` from 200 to 100 makes the shortcut fire more often: one
pawn of swing during the search is enough instead of two. Measured against released 4.6.0, branch
`material-threshold-100`, commit `1406342`, jar in `versions/4.6.0-material-threshold-100/`.

| | |
|---|---|
| result | **−0.7 ± 14.4** over the full **1600 games** |
| score | 568 − 571 − 461, draw rate 28.8 %, LOS 46.5 % |
| verdict | **none** — LLR ended at −2.23 against bounds ±2.94 |
| control | tc=40/60, `2moves_v2.pgn`, concurrency 4, `elo0=-3 elo1=15`, alpha=beta=0.05 |
| run | 2026-08-27 15:45 → 2026-08-28 10:13, 18.5 h, 0 time forfeits, 0 illegal moves, 0 disconnects |
| raw | [`sprt-material-threshold-100.pgn`](../test-results/sprt-material-threshold-100.pgn), [stdout](../test-results/sprt-material-threshold-100-stdout.log) |

**No verdict is the expected outcome here, not a failed run.** An SPRT tests between two point
hypotheses, −3 and +15 Elo; a truth near zero sits between them and leaves the LLR a random walk, so
it runs to the game cap. The same thing happened to 4.5.0. The compensation is better than a
verdict: a fixed-N estimate with an interval, and at 1600 games that interval is ±14.4.

**This is the prediction from the gate-quantity measurement, confirmed.** That measurement said the
gate decides on `materialDelta` while the error it introduces is unrelated to it, and concluded the
sweep would find a shallow optimum because it tunes a knob on the wrong axis. A change that moves
the knob by half and measures −0.7 ± 14.4 is what "wrong axis" looks like in a match.

**The interim readings were misleading for a long time, and that is worth recording.** At 420 games
the run read **−19.9 ± 28.2** with the LLR 77 % of the way to the H0 bound, and it was described to
the author as heading for a decision against the candidate. It was noise:

| games | reading |
|---|---|
| 420 | −19.9 ± 28.2 |
| 560 | −16.2 ± 27.4 |
| ~900 | +0.5 ± 21.2 |
| ~1200 | 0.0 ± 17.9 |
| 1473 | 0.0 ± 15.0 |
| **1600** | **−0.7 ± 14.4** |

Two lessons, both already project policy and both violated in the reading rather than the method:
never read an interim SPRT standing without its interval, and never read a sequence of them as a
trend — the LLR retreated from −2.26 to −1.62 and back twice.

**What this does not say.** It does not say the shortcut is worthless — removing it entirely still
costs **−34 Elo**. It says the *threshold* is not where the value sits, which is consistent with
everything else in this section.

### The other bracket — 300 is worse, and the bracket is not symmetric

Raising the same constant to 300 makes the shortcut fire *less* often, so the full evaluation runs
more, leaves get more accurate and the tree grows. Branch `material-threshold-300`, commit
`0cb4d13`, jar in `versions/4.6.0-material-threshold-300/`, same control as the 100 side.

| | |
|---|---|
| result | **−18.3 ± 23.7** at **611 games** |
| score | 207 − 239 − 162, draw rate 26.6 %, LOS 6.5 % |
| verdict | **H0 accepted** — LLR −3.01 against a lower bound of −2.94 |
| run | 2026-08-28 10:20 → 17:23, 7 h, 0 time forfeits, 0 illegal moves, 0 disconnects |
| raw | [`sprt-material-threshold-300.pgn`](../test-results/sprt-material-threshold-300.pgn), [stdout](../test-results/sprt-material-threshold-300-stdout.log) |

**H0 accepted bounds the change; it does not measure it.** The statement is "consistent with −3 Elo
or worse", i.e. not worth shipping. It is *not* "this costs 18 Elo": the interval runs from −42.0 to
+5.4 and still contains zero, and an early stop biases the magnitude by construction — the LLR
crossed because the data happened to run unusually far in that direction. Every precedent in this
project is an H1 read down (4.4.1 +42.4 → ≈ +15, 4.4.0 +39.8 → +32.6, 4.6.0 +18.4 → +14.8) and the
same arithmetic applies here. The honest reading is **"worse, by an amount smaller than 18 and not
established"**.

**The shape of the sweep, and it was not predicted.** Both sides were expected to measure null,
because the gate decides on a quantity unrelated to the error it introduces. One side did:

| threshold | direction | measured |
|---|---|---|
| 100 | cheaper, blinder | −0.7 ± 14.4 over 1600 games — flat |
| **200** | shipped | baseline |
| 300 | more accurate, slower | H0 accepted, worse |

**Going cheaper is free; going more expensive costs.** So 200 is not a peak with slopes on both
sides — the curve is flat from 100 to 200 and falls after it. The gate-quantity finding explains
half of that (accuracy bought through this gate is poorly targeted, so it buys little) and the cost
asymmetry explains the other half: accuracy is paid in evaluation time, and evaluation time converts
into plies lost under the clock, which is the quantity that tracks Elo in this project.

#### This is a partial pre-measurement of lazy evaluation, and it is bad news for it

The 300 side is not merely the second bracket. **It measures one half of what a lazy-evaluation
replacement would do**, and the half it measures came back negative.

Replacing the delta gate means that at nodes where the cheap estimate does *not* settle the window,
the full evaluation runs — nodes that today return raw material. That is exactly the direction of
raising the threshold. And there is a second, subtler push the same way: today's stand-pat cutoff
tests `material >= beta` with **no margin at all**, which is unsound as a bound but fires often. A
sound lazy cutoff tests `cheap − 172 >= beta` and is therefore strictly *more conservative* — it
fires **less** often than what is there now, so more nodes go on to generate captures.

So lazy evaluation pushes twice in the direction that just measured H0-accepted, and its saving has
to more than pay for both. That does not kill it — the saving is real and counted at roughly 93 % of
the evaluation work where it fires — but it moves the risk from "will the split pay for its extra
pass" to "will it pay for the accuracy it forces". **Weight the timing measurement (§ 12.26 task
list) accordingly, and treat a marginal timing result as a stop rather than a go.**

#### The evaluation's `containsIllegalMove` sentinel is not redundant — keep it

Raised while reading the cheap-pass split: the evaluation carries its own illegal-position
detector, and the search appears to catch the same condition twice more, so the sentinel looked
like a candidate for removal.

**Within the search it is indeed redundant, and all three detectors agree on the sign.** The
sentinel fires when the side to move attacks the enemy king, i.e. the previous move left a king en
prise. The evaluation returns an absolute, white-positive score, so it must encode that as
`turn == 0 ? ILLEGAL_WEIGHT_POS : ILLEGAL_WEIGHT_NEG`; `QuiescenceSearch` then multiplies by
`weightFactor`, which is `+1` exactly when white is to move at that node. Both branches therefore
arrive at **`+ILLEGAL_WEIGHT_POS` from the node's own perspective** — the same value
`Moves.ILLEGAL` and the `canCaptureOpposingKing()` probe return directly. There is no sign
disagreement; the two-branch form is the negamax conversion, not a second convention.

The three detectors also cover the search's paths exhaustively. Interior nodes never evaluate:
`PositionSearch.alphaBetaSearchMain` dispatches to quiescence at `remainingDepth() == 0` before it
generates moves, and above that line illegality is caught by `moves.isIllegal()`. At a quiescence
entry the stand-pat is computed *before* move generation, so an illegal position does reach the
evaluation — but whichever way it leaves, the answer is the same: the early-return paths are
covered by the `canCaptureOpposingKing()` probe, and the fall-through path by `Moves.ILLEGAL` from
the capture generator.

**What settles it is a consumer outside the search.** Every Texel corpus builder —
`CombinedTexelData`, `AllPstTexelData`, `FactorTexelData`, `PawnPstTexelData`,
`MaterialPstTexelData`, `KingPstTaperedTexelData`, `PawnPstTaperedTexelData`,
`JointMgEgPstTaperedTexelData` — calls `WeightingFunction.analyzeFactors` directly on a corpus
position and drops it when `isIllegalWeight(breakdown.eval())`. There is no move generator and no
quiescence around that call, so **neither of the other two detectors exists on that path**.
Removing the sentinel would not fail a test or move the bench signature; it would silently admit
illegal positions into every tuning corpus, with ±1 000 000 replaced by an ordinary-looking score.
That is the worst available failure mode: invisible, and it corrupts the input of the one procedure
whose output is a shipped evaluation change. The REPL's `weight`/`w` command loses its "illegal"
display for the same reason.

So the sentinel stays. Note the general lesson, which is why this is recorded rather than dropped:
**a bit-identical bench signature would have "proved" the removal safe.** The bench only exercises
the search, and the search is exactly where the sentinel *is* redundant. An equivalence oracle is
only as wide as the paths it runs — see rule 6 in `docs/bench-history.md`.

One optimization the analysis does surface, worth a measurement rather than an assumption: at a
quiescence entry the illegal case currently pays a **full evaluation** before the sentinel is read,
where hoisting `canCaptureOpposingKing()` above the stand-pat would settle it earlier.

**The firing count, depth-6 bench, 2026-08-29:** 135 977 710 evaluation calls, of which
**8 334 918 fire the sentinel — 6.13 %**, split near-evenly by side to move (3.90 M white,
4.43 M black). So roughly one evaluation in sixteen is spent on a position that is thrown away, and
the sentinel is emphatically not dead code. That also retires the methodological worry the task was
opened with: a bit-identical bench signature after removal *would* have been measured over a path
that executes eight million times, so it would have been a real statement about the search — and
still the wrong conclusion, for the Texel reason above.

**6.13 % is not 6.13 % saved, and the hoist does not pay.** The probe would run on 100 % of leaves
to save work on 6.13 % of them, so it has to be **16.3× cheaper** than the evaluation to break even.
Measured on the 50 000-position `hybrid.epd` corpus, warm loop, best of nine
(`ProbeVsEvalBenchmark`, 2026-08-29):

| | ns/call | vs. evaluation | verdict |
|---|---|---|---|
| evaluation | 1 077.8 | — | |
| `canCaptureOpposingKing()` as it is | 269.3 | 4.0× cheaper | **loss, −18.9 %** of evaluation time |
| attack test alone (king square free) | 173.3 | 6.2× cheaper | **loss, −10.0 %** |
| break-even | 66.1 | 16.3× cheaper | |

The reason is the one the code suggests: `canCaptureOpposingKing` calls `findKingField`, a linear
scan over the 64 squares, before `isFieldAttackedBy` — and the evaluation also walks the board
exactly once, so the two are within one order of magnitude by construction.

**The second row kills the obvious rescue.** Tracking the king square incrementally in `GameStatus`
(which already carries incremental non-pawn material) would remove the scan — the row measures that
idea at its theoretical limit, charging *nothing* for the lookup a real implementation still needs.
It reaches 6.2×, still less than half of break-even. So the hoist is not worth doing, not worth
doing after an incremental-king refactor, and the refactor is not worth doing for this reason. The
spreads (4.8 / 10.6 / 32.7 %) are nowhere near large enough to reopen it.

Two notes on why the measurement is trustworthy in the pessimistic direction. The corpus contains
**no** illegal positions (probe checksum 0), so every probe call runs its full negative path — which
is exactly the case that dominates at a real leaf, where 93.9 % of positions are legal. And the
change would have been provably behavior-neutral, returning `+ILLEGAL_WEIGHT_POS` either way with an
unchanged bench signature — a reminder that "safe to ship" and "worth shipping" are independent
questions, and that only the second one needed a measurement here.

Task closed unmeasured-to-measured; the sentinel stays exactly where it is.

---

## 12.27 Reverse futility pruning (static null-move pruning) — **S, ≈ 10–40 Elo, sign not obvious**

Skip a whole subtree at an *interior* node when a cheap static evaluation is already far enough
above beta that searching cannot plausibly change the answer:

```
alphaBetaSearchPre(board, alpha, beta, remainingDepth):
    ... 50-move / repetition check, transposition-table probe ...

    cheap = material + tapered PST + castling state
    if cheap - margin(remainingDepth) >= beta:
        return cheap                        // whole subtree skipped

    ... null-move pruning, then the normal move loop ...
```

**Where it would go, and why that is a change in kind.** Today the evaluation is invoked at
exactly one place — `QuiescenceSearch.java:140` — plus one `calculateMaterialWeight` at the root.
Interior nodes of `alphaBetaSearchMain` **never evaluate**; they recurse. So this does not move an
existing computation, it introduces one where none exists. That is the opposite of
[lazy evaluation](#correction--lazy-evaluation-was-tested-against-the-wrong-cheap-baseline), which
*removes* work at quiescence leaves:

| | lazy evaluation | reverse futility pruning |
|---|---|---|
| where | quiescence leaves | interior nodes |
| effect on work | **saves** an expensive evaluation | **adds** an evaluation that did not exist |
| what is saved | evaluation time at one node | **an entire subtree** |
| correctness | sound, with a measured bound | **a heuristic — it can be wrong** |
| margin | fixed, 172 cp | must grow with remaining depth |

The payoff is potentially much larger — a skipped subtree outweighs a skipped evaluation by orders
of magnitude — which is why it is worth its own entry rather than a footnote.

**The prerequisite is the cheap-evaluation split**, § 12.26's task list. Without it the cheap part
is not a code path, and using the *full* evaluation at every interior node would almost certainly
cost more than the pruning saves. So this shares an enabler with lazy evaluation, and that is the
main reason to sequence the two together.

**The margin cannot come from the measurement that gave lazy evaluation its 172 cp.** That number
bounds the *static* difference between the cheap part and the full evaluation. Here the question is
different: how much can a *search* of `remainingDepth` plies move the score away from the static
estimate? That grows with depth, so the margin has to as well — typically on the order of a pawn per
ply — and it has to be tuned rather than derived.

### It overlaps with the null-move pruning myChess already has

The alternative name, *static* null-move pruning, is the clue. Null-move pruning proves the position
is good enough by doing a reduced **search** (`NMP_REDUCTION_R = 2`, child depth at least
`NMP_MIN_CHILD_DEPTH = 2`); this would *guess* the same thing from a static number with no search at
all. They catch overlapping sets of nodes.

Two consequences, both worth predicting before measuring. The gain will come in **below** published
figures, because those usually describe engines gaining both techniques rather than adding this one
to an engine that already prunes with null moves. And where it does fire it is *cheaper* than the
null-move search it replaces, so part of the payoff is not new cutoffs but the same cutoffs bought
at a lower price — which is a real gain that the node count will show and the Elo may barely register.

### The project-specific risk, and it is the serious one

**This is the search technique most exposed to evaluation error, and myChess has measured
evaluation error of the exact kind that hurts it.** The pruning decision trusts a static estimate to
say a subtree need not be examined. Where that estimate is wrong, the subtree is skipped on a false
belief and, unlike deeper search, nothing can recover it.

The [current plan](#current-plan-2026-08-12) already puts evaluation before search on measured
grounds: `9.Qe5` stays wrong through depth 13 and 640 million nodes at +0.78 where Stockfish has
−2.72, and `33.f3` discards Stockfish's own best move at depth 9. The depth-stability check found
**7 depth-stable evaluation defects**, two of them reading −0.45 where the truth is −8.10 and
exactly 0.00 where it is −3.00. A margin of one pawn per ply does not cover an eight-pawn
misjudgement.

That argues for a **conservative margin and the tactical suite as a hard gate**, and it argues
against measuring this before the king-safety work in step 3 of the current plan.

### Recommended order

**Inside the search cluster, immediately before LMR — and behind the evaluation work.**

| | step | why here |
|---|---|---|
| 0 | cheap-evaluation split (§ 12.26) | hard prerequisite for both this and lazy evaluation |
| 1 | lazy evaluation SPRT | the **sound** use of the same split; if the split does not pay for itself there, this inherits a worse starting point and a heuristic on top of it is the wrong next bet |
| 2 | king safety (step 3 of the current plan) | reduces the evaluation error this technique prunes on |
| 3 | history, then PVS | orthogonal to this; keep the existing cluster order, neither is a prerequisite |
| 4 | **reverse futility pruning** | the simpler of the two pruning changes — one condition at the top of a node against LMR's reduction formula with its exclusion list. Do the cheap experiment first |
| 5 | LMR | tune it on the tree this has already thinned; the reverse order would credit LMR with gains this then takes back |

**Why before LMR rather than after.** Both prune, so whichever is measured first is credited with
the overlap. Measuring the simple one first keeps the attribution honest and leaves LMR's high-variance
tuning to happen once, on the tree it will actually run on.

**Why not bundled with lazy evaluation**, even though they share the split: two changes in one SPRT
and the result says nothing about either. This project has paid for that twice — the PeSTO ceiling
result measured ≈ 0 from two effects cancelling and said nothing about either of them.

**Effort** is small — one condition, one tuned margin, and the guard. The uncertainty is not in the
implementation but in whether a heuristic that trusts this evaluation is affordable yet.

---

## Search cluster plan — History → PVS → LMR

The three remaining low-effort search items — [§ 12.5 history](roadmap.md#125-history-heuristic--s--3050-elo), [§ 12.20 PVS](roadmap.md#1220-principal-variation-search-pvs--negascout--s--1025-elo), and [§ 12.3 LMR](roadmap.md#123-late-move-reductions-lmr--s--50100-elo) — are the highest-leverage work once the tapered evaluation ([§ 12.7](roadmap.md#127-evaluation-upgrades--m--4080-elo-combined)) has landed. They reinforce each other, so the order and the measurement baselines matter more than the raw Elo estimates. This expands step 4 of the [suggested implementation order](roadmap.md#suggested-implementation-order) below into a concrete build-and-measure plan.

**Baseline.** The tuned tapered build, `V_tapered`, once validated. Every step below builds on it.

**Step 1 — History heuristic, alone.** Standalone, low-risk, and the *ordering foundation* LMR depends on: LMR's "reduce late quiet moves" gamble only pays off when the best move is already searched early, which good quiet-move ordering (TT + killers + history) provides. Doing history first de-risks LMR. Measure by SPRT against `V_tapered`; keep if positive → `V_hist`.

**Step 2 — PVS (NegaScout), alone.** A low-risk search reformulation: search non-first moves on a null window and re-search on a fail-high. Small direct gain, but it provides the null-window / re-search scaffold that LMR plugs into. It must be *result-equivalent* to plain alpha-beta — the same best move and score at a fixed depth, only fewer nodes — so add a regression test; any divergence is a bug. Measure against `V_hist`; the gate is "no regression" plus a hopefully small gain → `V_pvs`.

**Step 2b — reverse futility pruning, before LMR.** Added 2026-08-28 as
[§ 12.27](#1227-reverse-futility-pruning-static-null-move-pruning--s--1040-elo-sign-not-obvious), which
carries the full reasoning. It belongs here rather than at the end because both it and LMR prune, so
whichever is measured first is credited with the overlap — and this is by far the simpler of the two,
one condition at the top of a node against LMR's reduction formula and exclusion list. It has a hard
prerequisite the rest of this cluster does not: the cheap-evaluation split from § 12.26, since
interior nodes currently do not evaluate at all. It is also the technique most exposed to evaluation
error, which is why it sits behind the king-safety work. → `V_rfp`

**Step 3 — LMR, on top of PVS.** The large but high-variance payoff. It needs *both* good ordering (history) and the null-window scaffold (PVS); built on plain alpha-beta it would be less efficient and would rework the same move loop twice. Get the reduction formula and the exclusions right — do not reduce captures, promotions, check-givers, killers, or the TT move — and re-search at full depth on a fail-high, reusing the PVS re-search. Measure against `V_pvs`; this is the payoff measurement — if it comes back flat or negative, retune the reduction rather than discarding it. Guard with the tactical suite (WAC / behavior tests): too-aggressive LMR misses tactics. → `V_cluster`.

**Baselines — decide incrementally, track cumulatively.**

| Step | Change | Decision SPRT against |
|---|---|---|
| 1 | History | `V_tapered` |
| 2 | PVS | `V_hist` |
| 2b | Reverse futility pruning ([§ 12.27](#1227-reverse-futility-pruning-static-null-move-pruning--s--1040-elo-sign-not-obvious)) | `V_pvs` |
| 3 | LMR | `V_rfp` |
| — | whole cluster (for the record) | `V_tapered`; plus the fixed anchor (4.2.2 / Pulse) for the common Elo scale |

The keep/discard **decision** is always the incremental SPRT against the immediate predecessor — clean attribution, as with the tapered null test against 4.2.2. The cumulative gain is additionally tracked against the fixed anchor so every version stays on one scale.

**What to bundle.** History always stands alone (low-risk, its own value, and an LMR precondition). PVS and LMR *may* be bundled into one build if saving a measurement round matters — they share the re-search loop — at the cost of slightly muddier attribution; since PVS rarely hurts, a bundle result is almost entirely LMR. The default is to keep them separate: a PVS "no-regression" gate, then the LMR payoff.

**Two constraints.**

- All three are **variant-agnostic** (they help standard chess and Chess960 equally), so measure on the standard harness; an optional single 960 cross-check of the finished cluster is enough.
- **Toggle only one feature per step**, with identical TC and openings, or LMR gets confounded with null-move pruning ([§ 12.2](roadmap-done.md#122-null-move-pruning--done-76-elo)) and evaluation interactions.

---

## Current plan (2026-08-12)

**This section, not the historical table below, is the current priority.** The
[suggested implementation order](#suggested-implementation-order) that follows was the
plan drawn up at the start of the project; most of it is done (UCI, harness, TT, NMP,
quiescence), and its remaining ordering — search cluster before evaluation — has been
overtaken by measurement. It is kept for the reasoning, not as a to-do list.

| Step | Item | Why here | Elo |
|---|---|---|---|
| 1 | ~~**Absolute re-anchor** — [`tools/run-anchor-bracket.sh 4.4.0`](../tools/run-anchor-bracket.sh), recipe in [myChess-ELO-measurement.md](myChess-ELO-measurement.md)~~ — **done 2026-08-17**: v4.4.1 measures **1928 ± 21** at `tc=40/120` | Every strength number since 4.0.0 is a propagated relative delta; [version-history](version-history.md) puts the accumulated uncertainty at **±40 Elo**. The last six releases added ~+130 Elo with no external measurement. | none — it *calibrates* the rest |
| 2 | ~~[**§ 12.23 Repetition draws**](roadmap.md#1223-repetition-draws-are-invisible-to-the-search--done-2026-08-15--15-elo)~~ — **done 2026-08-15** | A correctness fix, small, with the opportunity quantified beforehand: 203 of 2000 games drawn while one side saw itself ≥ +2.00. Best effort-to-payoff ratio of anything open, and it delivered. | **≈ +15** (SPRT H1 at 321 games; event count 0 : 18) |
| 3 | [**§ 12.21 King safety**](roadmap.md#1221-king-safety--m--3060-elo) (with the § 12.7 mobility-weight retune) — **first term shipped 2026-09-23 as v4.8.0**, the attack-unit term | The largest missing evaluation term, and now the only theme with *isolated* test cases: `qe5_atMove9` and `f3_atMove33` in `BlunderTest`. Prerequisites for a tuned attempt are finally in place. **Remaining, in this order (agreed 2026-09-24):** ~~cut the term's cost on `attack-units-chebyshev`~~; ~~match that branch against the same branch plus the phase ramp~~ — **done 2026-09-27: −3.4 ± 8.8 Elo over 4200 games, not merged**; ~~match the branch against itself *without* the phase blend (`attack-units-chebyshev-no-blend`)~~ — **stopped by the owner 2026-09-28 at 1784 games: −29.7 ± 13.7 Elo, the blend stays**; the endgame part of the term is where more weight hurts, consistent with the sign inversion of king-safety § 4.2; ~~match the branch against a curve well *below* the linear blend (`attack-units-chebyshev-aggressive-blend`, full at phase 24, off at 16 and below; replaces the blend only if its lower bound is ≥ −10 and its point estimate ≥ +3 Elo)~~ — **done 2026-09-30: −13.5 ± 8.9 Elo over 4201 games, [−22.3, −4.6], both criteria failed, not merged**; its suite run had already shown the cost: five of v4.8.0's repairs undone, all at phase 15–20. Both directions away from the linear blend lose, so the curve shape is settled; ~~Texel-tune `kingAttackFactor` on the winner; match the tuned factor against the winner~~ — **done 2026-10-02: the corpora disagree (Zurichess 0.61×, human masters 0.94×, myChess vs engines 1.88×); 0.019 against 0.01 measured −4.1 ± 8.9 over 4200 games, both criteria failed, 0.01 stays.** The attack-unit term is closed at its linear blend and 0.01 ([king-safety.md § 4.18](king-safety.md#418-the-factor-tuned-and-matched-and-the-topic-closed-2026-09-30-to-2026-10-02)); king safety itself is not. | M, ≈ 30–60 |
| 3a | **Profiling** — JFR over bench v2, then the hottest methods against the JIT's inlining log — **done 2026-10-09 on 4.8.2, [profiling.md](profiling.md)**: the doubled-pawn file scan alone is 7.2 % of the run (signature-neutral fix possible), SEE in quiescence ordering 16 %, no method just over the 325-byte limit; candidates ranked for the owner | Added 2026-09-24. Never done in this project: the attack-unit term is 6 % of the run time and the other 94 % has never been measured. The second cost ladder found a hot method pushed two bytes over HotSpot's 325-byte inlining limit; there may be more. Goes after king safety so it profiles code that stays, and before the search items so their measurements start from a baseline whose costs are known. | none directly — a 10 % speedup is worth about 7 to 10 Elo at the usual 50–70 Elo per doubling |
| 4 | [**§ 12.4 Check extensions**](roadmap.md#124-check-extensions--s--1530-elo) | The only search item with no dependency on the cluster, and it must be measured *before* it: extensions deepen forced lines while LMR and § 12.27 prune them, so whichever runs first is credited with the overlap — the same attribution rule that puts reverse futility pruning ahead of LMR. Also the prerequisite for the documented `chessFactor` re-test ([§ 12.17](roadmap-done.md#1217-remove-chessfactor-term-from-the-evaluation-function--investigated-term-confirmed-productive), +5–15 on top). Added 2026-09-03; see the note below. | S, ≈ 15–30 |
| 5 | [**Search cluster**](#search-cluster-plan--history--pvs--lmr) — § 12.5 history → § 12.20 PVS → § 12.3 LMR | Largest raw estimate, but see the caveat below. Has its own build-and-measure plan. | S, ≈ 80–175 combined |

**Why evaluation before search, against the older table's order.** Two independent games
show that more depth makes a mis-evaluated move *more* likely, not less:

- `9.Qe5` ([1PSnMOBF](https://lichess.org/1PSnMOBF)): correct at depths 1–3, wrong from
  depth 4 through **depth 13 and 640 million nodes**, scored +0.78 where Stockfish has
  −2.72.
- `33.f3` ([NMc7sp8h](https://lichess.org/NMc7sp8h)): **depth 8 finds Stockfish's own
  best move `Rd1`**; depth 9 discards it for `f3` and gives away a +1.89 advantage.

Search improvements multiply whatever the evaluation believes. Where the belief is wrong
by two to five pawns, deeper search converges faster on the wrong move — which is why
the search cluster sits behind step 3 rather than in front of it, reversing the original
plan. This does not devalue the search work; it sequences it. Note the argument is about
*mis-evaluated* moves and therefore does not cover a pure horizon defect, which is the
case step 4 was inserted for — see the next note.

**Measured 2026-08-18, and the ordering survives.** All thirteen king-safety cases that pin
a move were re-searched at depths 8-12 (`test-results/kingsafety-depth-stability-4.4.2.jsonl`,
details in [`testing.md`](testing.md)). The result was expected to weaken this argument and
does the opposite:

- **7 are depth-stable evaluation defects** — `qd2`, `hxg4`, `captureOnF6`, `qb4`, `bxd4`
  and the two already documented, `keBKOXd1` and `21...Qa3`. Two of them are the strongest
  evidence the family has: at depth 12 myChess still reads −0.45 where the truth is
  **−8.10** (`qb4`), and exactly 0.00 where it is **−3.00** (`bxd4`), without converging
  over five depths.
- **5 oscillate** — right at one depth, wrong at the next, right again. `33.f3` is one of
  them: this section already cites its 8→9 regression, and the check supplies the 9→10
  recovery. `20.h3` is right at depth 11 and wrong again at 12.
- **6 converge** — wrong to some depth, then right and staying right. These six are what the
  search cluster would fix as a side effect.
- **1 has a questionable premise** — `strippedKing` reads +1.7 to +1.9 against material of
  +2.20 where Stockfish reads +1.55, so the underweighting is ~0.3 pawns rather than the
  "shelter worth ~0 cp" its JavaDoc claimed. Corrected in place.

Oscillation is the load-bearing observation. A sound evaluation converges with depth instead
of flip-flopping; flip-flopping means two moves sit within noise of each other and the winner
depends on which depth the clock happened to allow. Deeper search does not repair that — it
reaches the coin-flip sooner. So the count that matters for step 3 is not nineteen and not
two: **twelve of nineteen are cases better search would not fix**, one of those twelve is thin,
and the five oscillating ones are cases deeper search could make *worse*.

**One caveat that cuts the other way.** This is measured against *today's* search. Once
LMR/PVS/history land and game depth reaches 11 or 12, the six converging cases stop being
defects and a fresh set may appear at the new horizon — king danger matures beyond whatever
horizon exists. Re-run the same probe after the search cluster rather than assuming these
numbers still hold. Note also that the STS suite cannot serve as the measuring instrument for
any of this: it has no king-safety theme (see [`sts-history.md`](sts-history.md) § 5), so a
king-safety term has to be judged by SPRT.

**Step 4 (check extensions) inserted 2026-09-03.** § 12.4 had been listed among the active
items since the roadmap was written but appeared in no plan: not in the four steps above, not
in the search-cluster plan, and terminated only in the *superseded* implementation order below
(step 6, bundled with § 12.8 aspiration windows). That was an omission of sequencing rather
than of judgment — the cluster was assembled around four items that condition each other,
and check extensions condition nothing, so they fell out. Three reasons they belong here:

- **Attribution.** Extensions deepen forced lines; LMR ([§ 12.3](roadmap.md#123-late-move-reductions-lmr--s--50100-elo))
  and reverse futility pruning ([§ 12.27](#1227-reverse-futility-pruning-static-null-move-pruning--s--1040-elo-sign-not-obvious))
  prune them, and LMR's exclusion list names check-givers explicitly. Whichever is measured
  first is credited with the overlap — the identical argument this file already uses to put
  § 12.27 ahead of LMR, and check extensions are simpler than either.
- **It unblocks a second measurement.** `chessFactor = 0.25` is recorded in
  [§ 12.17](roadmap-done.md#1217-remove-chessfactor-term-from-the-evaluation-function--investigated-term-confirmed-productive)
  as *"a cheap proxy for the missing check-extension"*, with the removal re-test explicitly
  deferred until § 12.4 exists. Before the cluster that is a clean follow-up; after it, it is
  buried under four overlapping changes.
- **The "evaluation before search" argument does not apply.** That note rests on two
  *mis-evaluated* moves (`9.Qe5`, `33.f3`) and on the 2026-08-18 depth sweep, whose
  load-bearing finding is oscillation. A pure horizon defect is the other kind, and
  `29...Rac8` ([VujgmHwG](https://lichess.org/VujgmHwG), myChess Black, 2026-09-03) is the
  first isolated instance measured: Stockfish rates `Rac8` +4.54 against `Rae8` +0.72, yet
  myChess's evaluation of *every* position along its own principal variation agrees with
  Stockfish — including the PV's end, which both read as good for Black. The single error is
  White's 7th half-move, where the engine assumes `33.bxa7` (genuinely 0.00) instead of
  `33.Qd7+` (+5.22). That node is reached at remaining depth 5, and searched standalone at
  depth 5 it returns exactly `bxa7` with exactly the PV tail reported at the root; at depth 6
  it returns `Qd7+` at **+236 against +14**. The refutation is a chain of checks with 5, 3, 3
  and 1 legal replies against 34–38 in the quiet positions between them — the cheapest
  possible ply to buy, and one ply is all that is missing. Confirmed by prediction: depths 13
  and 14 both discard `Rac8`.

**Expect a smaller number here than after LMR, and measure it anyway.** Extensions spend
nodes where LMR frees them, and myChess is time-bound at game depth 10–12 (depth 13 on this
position cost 113 s under load), so a larger tree can lose more root depth than it gains in
accuracy. Pre-cluster is therefore the harsher test and the sign is not guaranteed. That is a
reason to expect less, not to reorder: a small standalone number is worth more than a bundled
one, and a negative standalone number is itself the argument for re-measuring after LMR —
which bundling would never surface.

**Two implementation hazards, because § 12.4's "hard to get wrong" understates it.** The PV
table is sized to the *root* horizon: `pvMaxLength = maxDepth + 1` (`PositionSearch.java:243`),
the table is `int[pvMaxLength * pvMaxLength]`, and `pvMaxLength` is passed down unchanged, so a
child carrying `maxDepth + 1` reaches `depth = maxDepth + 1` and indexes past the array —
`SearchNodeContext.copyUpPV` additionally computes a negative `arraycopy` length. The root must
be sized `maxDepth + maxExtensions + 1`. And `Board.isKingChecked()` is an attack scan
(`isFieldAttackedBy`), not a move generation — cheap, but paid per node, so the bench signature
moves by construction and NPS drops slightly. Both mean this is branch-first with an SPRT, not
a drop-in.

**Step 1 is a measurement, not a feature**, and it is deliberately first: without it,
the later steps would each be judged against a baseline that is itself uncertain by ±40 Elo,
and the § 12.23 fix in particular is expected to show up *only* against external
opponents.

---

## Suggested implementation order

| Step | Item | Combined effort | Cumulative Elo (rough) |
|---|---|---|---|
| 1 | [§ 12.9 UCI minimal](roadmap-backlog.md#129-uci-protocol--m-12-days-no-elo-directly-but-unblocks-gui--measurement) — FEN importer + `UciHandler` + HIARCS/Stockfish baseline gauntlet | M (1–2 days) | — (GUI + baseline measurement) |
| 2 | [§ 12.10 In-process harness](roadmap-backlog.md#1210-in-process-measurement-harness--sm-no-elo-but-adds-fast-per-change-diagnostics) — node-count bench + WAC EPD runner (self-play loop optional, covered by cutechess-cli from step 1) | S | — (per-change diagnostics) |
| 3 | [§ 12.1 Transposition table](roadmap-done.md#121-transposition-table--done-93-elo) (fail-soft alpha-beta is already in place, see [§ 12.13](roadmap-done.md#1213-switch-alpha-beta-from-fail-hard-to-fail-soft--done)) | M | +150 – +300 |
| 4 | [§ 12.3 LMR](roadmap.md#123-late-move-reductions-lmr--s--50100-elo) + [§ 12.20 PVS](roadmap.md#1220-principal-variation-search-pvs--negascout--s--1025-elo) + [§ 12.5 history](roadmap.md#125-history-heuristic--s--3050-elo) | S | +260 – +475 |
| 5 | [§ 12.2 Null-move pruning](roadmap-done.md#122-null-move-pruning--done-76-elo) — **DONE** | S | measured **+76.0 ± 10.1** for NMP itself |
| 6 | [§ 12.4 Check extensions](roadmap.md#124-check-extensions--s--1530-elo) + [§ 12.8 aspiration](roadmap.md#128-aspiration-windows--s--2040-elo) | S | +340 – +620 |
| 7 | [§ 12.6 Quiescence search upgrade](roadmap.md#126-quiescence-search-upgrade) — all-captures + MVV-LVA + SEE pruning + delta pruning + optional TT integration | M | +380 – +700 |
| 8 | [§ 12.7 Eval upgrades](roadmap.md#127-evaluation-upgrades--m--4080-elo-combined) + [§ 12.21 King safety](roadmap.md#1221-king-safety--m--3060-elo) | M | +420 – +770 |
| 9 | [§ 12.12 Real time management](roadmap.md#1212-real-time-management-heuristics--s--m--3060-elo) | S–M | +450 – +830 |
| 10 | [§ 12.11 Chess960](roadmap-backlog.md#1211-chess960-fischer-random-support--done) (optional, opens a new variant) | M | — (on standard chess) |

> **Historical.** Steps 1–3, 5 and 7 are done. The remaining ordering — search cluster
> (step 4) before evaluation and king safety (step 8) — has been **superseded by the
> [current plan](#current-plan-2026-08-12)**, which reverses it on measured grounds. Read
> the reasoning below for why the original sequence made sense; do not read it as the
> to-do list.

The order is deliberate: **UCI first**, because (a) it yields an immediately visible GUI, (b) `cutechess-cli` becomes available as the measurement workhorse, and (c) a baseline gauntlet against fixed-depth Stockfish anchors every later improvement against a stable external reference. The in-process harness then adds fast per-change diagnostics. TT is the next biggest single jump, and LMR / null-move / aspiration all assume it exists. The eval upgrades come last because their interactions with the search are the easiest to misjudge without measurement. Chess960 is last of all because it gives zero Elo on standard chess and is best tackled once the core engine is strong.

What is *not* on this list — neural-network evaluation (NNUE), parallel search ("Lazy SMP"), and endgame tablebases — would each be a much larger project than anything above, and would shift the character of the engine away from "hand-written, single-threaded, study-friendly". They are out of scope for the foreseeable future.
