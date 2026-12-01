# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## How to work in this repo
- State assumptions explicitly; if uncertain, ask rather than guess.
- Minimum code that solves the problem — nothing speculative, no unrequested flexibility.
- Touch only what the task requires; match existing style; don't "improve" unrelated code.
- Follow the coding and testing standards in `Docs/standards/CODING_STANDARDS.md` and
  `Docs/standards/TESTING_STANDARDS.md` (local, private, draft) for all new and changed code and
  tests; `/code-review` reads them from the local working tree.
- If you discover a defect or improvement beyond the current task's explicit
  scope while executing it -- even a clear one, even a security fix -- STOP,
  report what you found and how you'd fix it, and wait for instruction before
  implementing or committing it. Finish or roll back the in-scope work first;
  don't fold the new fix into the same commit either, even once approved --
  unless completing the in-scope work would itself re-trigger the newly-found
  issue (e.g. re-running a test that would leak a secret again), in which
  case report both and ask which to fix first.
- Turn every task into a verifiable goal (write a test, then make it pass) rather than "make it work."
- patches/ is gitignored: local patch files are scratch copies of changes already applied. There is no "commit review-evidence patches" routine in this repo -- CI now provides that evidence.

## Git and test hygiene
Standing rules from the owner (see HANDOVER.md).
- Explain the exact git commands first, then wait for explicit approval
  before every commit and every push. Don't infer permission from adjacent
  context.
- Stage files by name. Never `git add .`.
- Never commit anything under `Docs/Test/` (NDA papers; the repo is public).
- Locally, never run bare `pytest`: `.env` and the `Docs/Test/` fixtures are
  present, so it runs the four live reasoning tests (in `test_rvos_poc.py`) and
  spends API credit. Run the offline-safe set with `pytest -m "not live"` — the
  `live` marker (applied to `test_rvos_poc.py` in `conftest.py`, registered in
  `pyproject.toml`) is the single source of truth, so a new test file is covered
  with nothing to add here. CI runs bare `pytest -v`; the live tests skip there
  (no `.env`, no fixtures).
- Git hooks are tracked in `.githooks/` (not `.git/hooks/`). Enable them once
  per clone: `git config core.hooksPath .githooks`. `pre-commit` runs `ruff`;
  `pre-push` runs `ruff` + `pytest -m "not live"` before code leaves the
  machine. Both use the repo `venv` interpreter (plain `python` is not reliably
  the venv). Bypass with `--no-verify` only deliberately.
- Keep NDA fixture file names, paper titles and author names out of tracked
  files, commit messages and tracker/handover docs. The fixture paths
  (`RVOS_FIXTURE_OVERLAP`, `RVOS_FIXTURE_NOVEL`) and the terms to keep out
  (`RVOS_FORBIDDEN_TERMS`) live only in the gitignored `.env`;
  `test_repo_hygiene.py` checks tracked files for them (it skips in CI, where
  `.env` is absent).
- Do not add a `Claude-Session:` trailer to commit messages (public repo); the
  `Co-Authored-By:` line is fine. Never commit `Docs/handoff/` (local only, gitignored).
- Never print a secret. The OpenAlex key is sent as a header, not a URL
  parameter, so a failing request can't put it in a traceback.

## Current state
POC4 began as POC3 plus a new UI; Sprint 1 then hardened it with a separate
Scorecard classifier (`scorecard.py`, ADR-002), a dedicated Report module
(`report.py`), tracked git hooks (`.githooks/`) and three retro guardrails, and
the reasoning core is now **frozen** (see Git and test hygiene). `main` is at
`cf2e4ed` (POC4 Sprint 2 determinism merged). POC3 (the reasoning pipeline, PDF/DOCX/TXT
loading, CI, the demo web UI, and three code-review hand-overs) is the
baseline (the first commit): rvos-poc3 `main` at `d51193d` (tag `poc3-complete`)
with the NDA fixture names redacted (`test_rvos_poc.py` reads its fixture paths
from `.env`; new `test_repo_hygiene.py`). POC4 changes `static/index.html`,
plus one test in `test_app.py`. Open issues are tracked in
Docs/review/POC4_backlog.md. See also README.md, CONTEXT.md, HANDOVER.md
(POC4 handover; the POC3 history is Docs/review/POC3_handover.md), and
Docs/review/ (findings register and fix plan).

## Completed increments
- POC1/POC2: the two-agent reasoning pipeline, orchestrated with
  LangGraph. Validated on both known directions (overlap, novel).
- POC3: PDF/DOCX/TXT input (load_paper_text, three format loaders) and
  GitHub Actions CI.
- POC3 UI and review hardening: the demo web UI (app.py, static/index.html);
  three code-review hand-overs (CI pinned to ubuntu-24.04 and Node 24
  actions, upper-bound dependency pins, corrupt-PDF and DOCX-table handling,
  extract_claim response validation, test_pipeline_offline.py); an OpenAlex
  API key sent as a header, with retry on 429/500/503/504. Findings F1-F17
  and their fixes are in Docs/review/.
- POC4 UI: the new demo UI + "Show details" toggle (shipped; detailed below).
- POC4 Sprint 1 (hardening): the provisional research Scorecard
  (`scorecard.py`, ADR-002; Haiku 5.5, thinking disabled), the Report module
  (`report.py`, `build_report`), tracked git hooks + three retro guardrails, and
  a recorded sample pinned by a parity test. Reasoning core frozen; merged to
  `main` (`a685715`). Open findings are tracked in Jira (project RT).
- POC4 Sprint 2 (determinism & replayability, RT-51): each provisional score
  now carries a card-level `provenance` block (model, scorer_version,
  prompt_sha256, evidence_ids), with identical keys on the available and the
  unavailable card; an offline version-hash guard fails if the scoring prompt
  changes without a version bump; and run-to-run variance is measured by
  replaying fixed scorer inputs (record/replay, never a sampling parameter --
  first measurement: zero variance over N=10). Reasoning core still frozen;
  only `scorecard.py`, tests, and the recorded sample changed (new `variance.py`
  is not deployed). Merged to `main` (`cf2e4ed`). Policy note published to the
  private Confluence space. Open findings are tracked in Jira (project RT).

## POC4 UI increment (shipped)
Front-end only, a demo for a PhD-researcher persona, not a production
interface.
1. `static/index.html` only: plain HTML/CSS/vanilla JS, no framework, no
   build tooling, no external assets (system fonts, no CDN). No MCP.
2. Dark-first theme with a light variant (prefers-color-scheme); colours are
   custom properties on :root.
3. After a run the page shows the Verdict card only, with the related works
   the Verdict cites by number ("[2]") listed under it. A "Show details" button
   (aria-expanded, aria-controls) reveals Claim, Method, Stated result and the
   numbered Related work; the details collapse again at the start of each run.
4. The Verdict is shown as written. It is free text, so it is not parsed into
   a badge. A long Verdict is clamped to about six lines with a "Read more" /
   "Show less" button; the judge itself still writes the validated 150-250
   words (a 60-100 word prompt changed the judgment, see P4-02 and P4-17).
5. Not modified by the UI work: requirements.txt and the CI workflow.
   (test_rvos_poc.py differs from POC3 only by the fixture-name redaction in
   the baseline commit.) Inc 3-4 touched rvos_poc.py and app.py in small,
   tested ways: verdict-length constants at the validated 150-250,
   MAX_PAPER_CHARS, a shared numbered_related() helper, and one additive
   field `truncated` in the /analyse response (the other fields are unchanged).
6. Security properties kept: model- and paper-derived text is rendered with
   textContent, and only https:// URLs are linked, with
   rel="noopener noreferrer".
7. The added tests are in test_app.py: the served page has the details toggle
   and container, the cited-works block, an inline favicon, and no stale wait
   text. Behaviour is checked in a real browser against a stubbed pipeline
   (there is no JS test runner, by design).

## Non-goals of the POC4 UI increment (historical)
- No production concerns: no auth, no multi-user handling, no
  deployment pipeline, no scalability work. This is a demo, not a
  release.
- (At the time) no fix for the untested "insufficient evidence" verdict path
  (F12) -- since **CLOSED**: that path is now tested.
- No new agents, no batch/multi-paper processing.
- No change to extract_claim, search_openalex, judge_novelty, or
  load_paper_text's existing behaviour.
- Findings status (updated 2026-11-25). **CLOSED:** F6 temperature (frozen
  policy, not implementable -- sampling params return HTTP 400; determinism
  comes from record/replay, never a setting), F12 insufficient-evidence (now
  tested), F15 citation numbering (shared `numbered_related`). **OPEN:** F7
  verdict length (Jira RT-7), D1 12,000-char truncation (RT-3), D2 retrieval
  relevance (RT-4) -- the last two fold into the RAG epic (RT-1). See
  Docs/review/. Each gets its own increment and commit, with the owner's
  approval first.

## Known constraint CI must respect
Docs/Test/* is gitignored (NDA fixtures in any format), not present in CI.
test_rvos_poc.py already skips cleanly (not crashes) when they're missing
(see its second skipif). CI will therefore show those four reasoning tests
SKIPPED, not PASSED — that's expected, not a bug. test_loading.py uses
synthetic files generated in tmp_path, test_pipeline_offline.py mocks the
model and OpenAlex, and test_app.py fakes the graph, so all three PASS in CI.
At POC4 Sprint 2 CI should show 157 passed, 6 skipped -- the six skips are the
five live tests (the four reasoning tests plus the RT-58 variance measurement in
test_variance_live.py) plus the forbidden-terms scan in test_repo_hygiene.py
(all need `.env`; that file's other test runs in CI). Locally
`pytest -m "not live"` shows 158 passed (the five live tests deselected). CI verifies the code
imports, lints cleanly, loads PDF/DOCX/txt correctly, and that the web
routes behave; it does not verify reasoning correctness. No
ANTHROPIC_API_KEY secret is set: the workflow still passes
`secrets.ANTHROPIC_API_KEY`, which therefore arrives empty, and the
reasoning tests would skip without the NDA fixtures anyway. A public repo
has no use for an idle credential.

## Agent skills
This repo uses Matt Pocock's engineering skills (editable, in `.claude/skills/`, local-only). Their
configuration, triage labels, domain-doc layout and the operating model are kept **private** in
`Docs/agents/`, `Docs/Govern/` and `Docs/ADR/` (mirrored to the private Drive folder), per the
startup-privacy policy. Read those locally before using the skills.
