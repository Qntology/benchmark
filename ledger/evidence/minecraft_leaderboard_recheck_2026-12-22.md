# 2026-12-22 Minecraft leaderboard recheck (computer-use browser)

`web_search` returned HTTP 401 again (same failure as 2026-12-21), so the live
leaderboard was read with computer-use browser (Brave → Google → vals.ai).

## How

1. Opened `https://www.vals.ai/benchmarks/cua_bench` in a Brave window.
2. Page header: **CUA-bench Game — UPDATED 10/13/2026**.
3. Default **TASK: OVERALL** view: #1 GPT-6 Astra 19.17% → #2 Claude Opus 5.5
   14.00% → #3 Claude Fable 5.1 13.17%. The page says the overall score is the
   mean of the six games.
4. Opened the **TASK** selector → **MINECRAFT** (URL now
   `https://www.vals.ai/benchmarks/cua_bench?task=minecraft_nether`), 9 systems.

## TASK: MINECRAFT accuracy (the real Minecraft leaderboard)

| rank | model | accuracy |
| ---: | :--- | ---: |
| 1 | Claude Opus 5.5 | 30.00% |
| 2 | Claude Opus 5 | 30.00% |
| 3 | GPT-6 Astra | 30.00% |
| 4 | Claude Fable 5.1 | 25.00% |
| 5 | GPT-5.6 Sol | 20.00% |
| 6 | Wonder | 15.00% |
| 7 | Muse Spark 1.3 Max | 15.00% |
| 8 | Gemini 4 Argon | 15.00% |
| 9 | Gemini 3.8 Flash | 5.00% |

- The top three are tied at **30.00%**; the table lists Claude Opus 5.5 first.
- Accuracy details popover for Claude Opus 5.5: Correct 30.00%, Refusal 0.00%.
- Ladder text on the page: “Minecraft — 13 rungs: log, crafting table, wooden
  pickaxe, cobblestone, stone pickaxe, furnace, iron ore, iron ingot, kill a
  hostile mob, flint and steel, obsidian, portal, enter the Nether”.
- “Milestones are credited in order: a later rung never pays before the rungs
  under it.”

## Correction

The 2026-12-21 snapshot recorded **19.17% (GPT-6 Astra)** as the Minecraft
target. That number is the CUA-bench Game **OVERALL** accuracy (mean of six
games), not the Minecraft task tab. The Minecraft task #1 is **30.00%**
(three-way tie: Claude Opus 5.5, Claude Opus 5, GPT-6 Astra).

`contracts/leaderboard_targets_v1.json`, `contracts/local_scoring_v1.json`,
`contracts/difficulty_profile_v1.json` and the live docs were corrected on
2026-12-22. The ledger record is in `ledger/leaderboard_rechecks.jsonl`.
