# AI tool log

**Public review edition.** Candidate materials, run-level records and the frozen tag are held privately while independent grading is pending. For the artifact inventory and public reproduction commands, see the [release notes](PUBLICATION.md).

The registered proposal commits to logging substantial AI-tool use: the tool, the task, and how the result was checked.

## 2026-11-05

- Tool: Cursor, Grok 4.7.
- Task: implement the midpoint of HarnessSpec (schema, validator, bounded repair, runtime, fixture pilot) and draft the four-page progress report.
- Check: `PYTHONPATH=src python3 -m unittest discover -s tests -v` and `PYTHONPATH=src python3 pilot/run_pilot.py`. The test suite re-runs the pilot and compares it to `pilot/results.json`.
- Not invoked: no orchestrator model, no subagent model, no SWE-bench task, no SWE-QA task.

## 2026-11-06

- Tool: Claude Code (Claude Opus 5.5).
- Task: port the Member 1 schema-and-validator starter (DineshThiraj) into this repository. Its per-rule tests were rewritten against `src/harnessspec/validator.py` as `tests/test_validator.py`, its rejected example became `examples/invalid_spec.json`, and its JSON verdict became the `--json` CLI option. The starter's own validator, schema, and `jsonschema` dependency were not copied, because this repository's validator already enforces every one of its rules.
- Check: `PYTHONPATH=src python3 -m unittest discover -s tests -v` (22 tests, including the pilot snapshot test, so `pilot/results.json` is unchanged).
- Not invoked: no orchestrator model, no subagent model.

## 2026-11-24

- Tool: Claude Code (Claude Opus 5.5).
- Task: Phase 0, pin the one model for the orchestrator and both subagents. Candidates were checked against the 7–14B tier and a 16 GB Apple M4. Qwen3.8-Flash-Next and GRIN-MoE were rejected as mixture-of-experts models far above the tier in total weights. Phi-4-reasoning was rejected because its thinking traces would inflate token counts. Nemotron-Mini-4B was rejected as below the tier. SenseNova Loop-9B and the Sakana 7B Conductor were rejected as not available on Ollama. `qwen2.5-coder:7b` (Q4_K_M, Ollama 0.40.14) was pinned in `pilot/model.json` with its full digest, `num_ctx` 16384, and temperature 0.2.
- Check: digest read from Ollama `/api/tags` and matches the validator's `sha256:<64 hex>` format. One smoke call (seed 1) asked the model for a HarnessSpec for `fixtures/off_by_one`. It returned parseable JSON in 27 s (677 prompt and 369 output tokens) that failed only `schema.missing task_id`, because the smoke prompt removed `task_id` from its example. This was a smoke test, not an H3 row. `PYTHONPATH=src python3 -m unittest discover -s tests -v` passes.
- Not invoked: no `design()`, no subagent, no SWE-bench or SWE-QA task.

## 2026-11-24 (orchestrator)

- Tool: Claude Code (Claude Opus 5.5).
- Task: Phase 1 for Affan. Added `src/harnessspec/llm.py` (the one Ollama client, with the digest check), `src/harnessspec/orchestrator.py` (`design()` for designers A–D), `src/harnessspec/h3.py` and `pilot/run_h3.py` (the H3 pilot), and tests that run against a scripted model.
- Prompt change made after seeing output: the first live D run on the fixture got stuck for three rounds on `command.unknown` (it wrote `python -m unittest ...` instead of `unittest`). Two changes followed. Each typed error sent back to the model now carries an `allowed` hint read off the parent card and the allowlist. The loop now stops when the model returns the spec it was shown. Both changes were made before `pilot/h3_results.json` was generated, and the prompt was not changed after it. The validator is unchanged.
- Check: `PYTHONPATH=src python3 -m unittest discover -s tests -v` (40 tests). `tests/test_h3.py` recomputes the summary from the committed rows. `pilot/results.json` is unchanged by a fresh `run_pilot.py`. Ollama reported the full prompt token count on repeated prefixes (1525 on three calls), so `design_tokens` is the sum of `prompt_eval_count` and `eval_count`.
- Model invoked: `qwen2.5-coder:7b` at the pinned digest, temperature 0.2, `num_ctx` 16384, seeds 1–3 on the fixture and seed 1 on the corpus.

## 2026-11-24 (subagent step)

- Tool: Cursor, Grok 4.7.
- Task: Gaurav's phase-1 slice. `Session.step` advances one action through the existing budget, tool-grant, hook, and return-gate checks. `run_trace` now calls that step, so the fixture pilot is unchanged. `pytest` is a named test command in the allowlist and in `hooks.py`, invoked as `python -m pytest` with no shell. `src/harnessspec/subagent.py` turns one model reply into one action and calls the model only through the shared client. `pilot/swebench_instances.json` lists ten SWE-bench Verified instances, one repository each, whose published FAIL_TO_PASS ids contain `::`.
- Check: `PYTHONPATH=src python3 -m unittest discover -s tests -v` (49 tests). The scripted subagent test patches `fixtures/off_by_one` under designer D and records a silent handoff under designer A. `pilot/results.json` still matches a fresh pilot run.
- Model invoked: `grok-4.7-low` through the Cursor CLI (`agent -p --mode ask --output-format json`), seed 1, designers A and D on a copy of `fixtures/off_by_one`. Ollama was not installed. The CLI reports no weight digest and no seed flag; the seed is written into the prompt and is not a sampler seed. `subagent_tokens` charges output tokens plus reasoning tokens. `server_input_tokens` is the CLI `inputTokens` figure, which includes the agent preamble, and is not charged against `max_tokens` because one preamble is larger than both harness caps. The harness clock advances by `duration_api_ms`. Rows are in `pilot/subagent_fixture.json`. On this seed both designers read `src/app.py`, wrote `return a + b`, and returned with a citation. Both resolved. A cited even though its contract does not require a citation, so this seed is not a silent handoff. D's unittest hook and `ast.parse` hook passed.

## 2026-11-24 (SWE-QA and benchmark integration)

- OpenAI Codex implemented Dinesh's shared benchmark contract, official SWE-QA
  ingestion and ten-task manifest, read-only A/D runner, grading workflow,
  clustered bootstrap metrics, H2 and H4 analysis, energy logging, tests,
  reproducibility notes, and ACM report skeleton. The prompt specified ownership
  boundaries, the registered hypotheses, reproducible data provenance, and
  preservation of negative and unavailable results.
- The work started from clean upstream main
  `45e2332ade7912ab41833f6e5cfe1a8b14641441` on
  `dinesh/sweqa-metrics-report`. It added `pilot/{result.schema.json,select_sweqa.py,sweqa_instances.json,run_sweqa.py,metrics.py}`,
  `src/harnessspec/{results,sweqa,energy}.py`,
  `tests/test_{results,sweqa,benchmark_metrics,energy}.py`,
  `docs/{SWEQA.md,final_report.tex,licenses/SWE-QA-Bench.txt}`.
  It updated this log, `README.md`, `.gitignore`, and the shared runtime,
  path guard and model-action parser. Optional line ranges expose source
  beyond the original 12,000-character read limit. The optional hook
  runner refuses repository execution in SWE-QA while keeping the default
  hook behavior for existing callers.
- The baseline `PYTHONPATH=src python3 -m unittest discover -s tests -v`
  passed 49 tests. The same command passed 78 after changes.
  `PYTHONPATH=src python3 pilot/run_pilot.py` reproduced the committed
  fixture snapshot byte for byte. The valid and invalid examples exited
  0 and 1 respectively. `git diff --check` passed.
- `PYTHONPATH=src python3 pilot/select_sweqa.py /tmp/harnessspec-sweqa-source --archive-cache /tmp/harnessspec-sweqa-targets`
  verified ten genuine released questions and their extracted gold paths
  and line bounds across three pinned repository archives. A second
  manifest write compared byte for byte. The release has no official
  question ID field, so the manifest uses source-line IDs.
  `PYTHONPATH=src python3 pilot/run_sweqa.py --dry-run --verify-sources --archive-cache /tmp/harnessspec-sweqa-targets`
  planned 20 executions. Tests mocked model replies and energy counters.
  The metrics CLI smoke test used two synthetic files in `pilot/tmp/`
  and checked both four-run-per-condition aggregates and the paired
  intervals. Neither the fixture run nor the mocks are benchmark evidence.
- The hardware probe
  `PYTHONPATH=src python3 -m harnessspec.energy --probe-seconds 0.1`
  found Intel RAPL package domains under `/sys/class/powercap/`, but
  failed to read `intel-rapl:0/energy_uj` with permission denied.
  `nvidia-smi` and `pynvml` were absent. Both energy readings were null.
- The initial Ollama preflight exited 1 with
  `RuntimeError: qwen2.5-coder:7b is not pulled; run: ollama pull qwen2.5-coder:7b`.
  The registry manifest advertised the digest in `pilot/model.json`.
  This host served Ollama 0.34.0, while the pin records 0.40.14 as the
  original model pinning environment. Documentation defines the human
  adaptation of the published rubric, the single-seed pilot ceiling,
  and the pending B/C adapters and empirical cache-reuse experiment.
- The registry pull completed and the installed digest passed the existing
  Ollama client check. The real command was
  `PYTHONPATH=src python3 pilot/run_sweqa.py --designers A D --seeds 1 --archive-cache /tmp/harnessspec-sweqa-targets --energy-dir pilot/traces/sweqa-energy --resume`.
  All 20 live executions completed on CPU. A accepted 10 answers for
  external grading. D finalized 10 unresolved attempts, including six
  invalid designs and four step-budget stops after unrecognized actions.
  Both had zero silent handoffs. The artifact audit confirmed all 20
  run identities and energy sidecars, the pin in every run, server token
  totals against each transcript, and the absence of subagent calls for
  invalid designs. CPU and GPU energy were unavailable in all runs.
- The real `--resume --grade-only` check reproduced the exact result
  bytes and generated the blinded ten-answer packet without inference.
  `PYTHONPATH=src python3 pilot/metrics.py pilot/sweqa_results.json --diagnostics pilot/traces/sweqa --energy pilot/traces/sweqa-energy --sweqa-executions pilot/traces/sweqa`
  generated the real D scoring summary and separate full A/D execution
  metrics. A accuracy awaits human scores. D resolved no attempts, so
  this pilot has no successful pair for H4. No B/C execution or
  additional seeds were run.
- Tectonic 0.17.0 compiled the final ACM report with
  `tectonic -b https://data1b.fullyjustified.net/tlextras-2022.0r0.tar --outdir /tmp/harnessspec-tex docs/final_report.tex`.
  `pdfinfo` confirmed two pages and text extraction confirmed the actual
  pilot outcomes appear in the report. The generated PDF is available
  locally at `pilot/tmp/final_report.pdf`.

## 2026-11-24 (Phase 2 pilot audit, IST)

OpenAI Codex audited Dinesh's local work at the user's request. The prompt asked for an immutable pilot snapshot, root-cause analysis of the six design failures and 48 intercepted actions, a fairness and grading review, owner integration notes, energy checks, a revised report, regression tests and local commits. The audit started on the existing feature branch at `45e2332`. A fresh fetch still placed upstream main there. The original 78-test suite passed. No new benchmark inference, external reviewer submission, public posting, push or merge occurred during this phase.

* Preserved all original data before editing. Recorded SHA-256 for 54 files, including the 20 transcripts/traces and 20 energy sidecars. The frozen tag is `sweqa-ad-seed1-v1`. Copies of the original blind packet and live execution log are under `pilot/snapshots/sweqa-ad-seed1-v1/`. Both the pre-edit and committed checksum lists passed after the audit.
* Compared all raw model replies, prompts, typed repair feedback, source revisions, token and acceptance records. Added `pilot/audit_sweqa_v1.py`, the per-action TSV, review metrics JSON/Markdown and reviewer packet/instructions/template in `pilot/review/sweqa-ad-seed1-v1/`. The ledger contains 80 real calls, including eight repairs and four post-exhaustion returns, all from the original experiment. The audit classifications and descriptive costs are derived from these calls. No audit classification is a human answer grade.
* Changed `src/harnessspec/runtime.py`, `src/harnessspec/subagent.py`, `src/harnessspec/results.py`, `pilot/run_sweqa.py`, `pilot/select_sweqa.py`, `pilot/metrics.py` and `.gitignore` for prospective budget checks, read-operation dispatch, grant-aware prompts, snapshot-safe outputs, validated offline grading and separate marginal-cost/acceptance reporting. Added regression coverage in `tests/test_step.py`, `tests/test_sweqa.py` and `tests/test_benchmark_metrics.py`. Those tests use synthetic replies, grades and counters.
* Updated `README.md`, `docs/SWEQA.md`, `docs/SWEQA_AUDIT.md` and `docs/final_report.tex`. Prepared `docs/review/affan-external-qa.patch` for owner review. `git apply --check docs/review/affan-external-qa.patch` passed. The production orchestrator and validator were untouched. Reviewed the cited [published rubric](https://arxiv.org/html/2608.01507v1#A4) and the [benchmark authors' released scorer](https://github.com/peng-weihan/SWE-QA-Bench/blob/c13deac7a0d99b0ca2e593e004c4739475785b08/Benchmark%20construction/score/llm-as-a-judge.py) for evaluation provenance.
* `PYTHONPATH=src python3 -m unittest discover -s tests -v` passed all **87** tests. `PYTHONPATH=src python3 pilot/run_pilot.py` in a disposable copy reproduced all 7,552 original fixture bytes. `PYTHONPATH=src:. python3 -m pilot.audit_sweqa_v1 | cmp - pilot/review/sweqa-ad-seed1-v1/actions.tsv` passed. `sha256sum --quiet -c pilot/snapshots/sweqa-ad-seed1-v1/SHA256SUMS` passed.
* `PYTHONPATH=src python3 pilot/select_sweqa.py /tmp/harnessspec-sweqa-source --archive-cache /tmp/harnessspec-sweqa-targets --output pilot/tmp/phase2-verified-manifest.json` verified ten rows from the official release and matched the frozen manifest bytes. `PYTHONPATH=src python3 pilot/run_sweqa.py --dry-run --verify-sources --archive-cache /tmp/harnessspec-sweqa-targets` planned twenty paired runs. All four runnable D grants were absent from their pinned snapshots. The installed model digest passed the shared client's preflight and the version endpoint reported 0.34.0 (pinning environment 0.40.14).
* `PYTHONPATH=src python3 pilot/run_sweqa.py --resume --grade-only --trace-dir pilot/traces/sweqa --output pilot/tmp/phase2-grade-preview/results.json --grading-packet pilot/tmp/phase2-grade-preview/packet.json` read 20 traces, finalized ten D rows and left ten A answers pending. Compared output bytes against the frozen result array and the new blinded packet. Compared the ten original anonymous IDs, candidate answers, questions and reference text with the expanded packet. No independent grades were available.
* `PYTHONPATH=src python3 pilot/metrics.py pilot/sweqa_results.json --diagnostics pilot/traces/sweqa --energy pilot/traces/sweqa-energy --sweqa-executions pilot/traces/sweqa --json-output pilot/tmp/phase2-verified-metrics.json --markdown-output pilot/tmp/phase2-verified-metrics.md` reproduced both review summaries byte for byte. A separate smoke test used only synthetic inputs: `PYTHONPATH=src python3 pilot/metrics.py pilot/tmp/synthetic_swebench.json pilot/tmp/synthetic_sweqa.json --json-output pilot/tmp/phase2-synthetic-metrics.json --markdown-output pilot/tmp/phase2-synthetic-metrics.md`.
* `PYTHONPATH=src python3 -m harnessspec.energy --probe-seconds 1` reported permission denied reading `/sys/class/powercap/intel-rapl:0/energy_uj`, missing `nvidia-smi`, and null CPU and GPU joules. Python module lookup found no `pynvml`. No permissions were changed. No human accuracy, cache hits, successful D costs, B/C comparisons, additional seeds, equal-combined-budget replication or energy efficiencies were measured.
* Tectonic compiled `docs/final_report.tex` with `tectonic -b https://data1b.fullyjustified.net/tlextras-2022.0r0.tar --outdir pilot/tmp/phase2-report docs/final_report.tex`. Font and underfull-box warnings were nonfatal. `pdfinfo` reported three pages. Extracted text contains the failure counts, token figures, server deviation and unavailable energy. The compiled PDF and build intermediates are local.

## 2026-11-25 (pinned subagent, command reduction, H3 v2)

- Tool: Claude Code (Claude Opus 5.5).
- Task: review PRs #3 and #4 for Affan and act on the findings.
  - **Fixture subagent on the pinned model:** `pilot/run_subagent.py` now calls the pinned `qwen2.5-coder:7b` through `OllamaClient`, replacing `grok-4.7-low` through the Cursor CLI, because the plan fixes one model for every role. D comes from `design()`, replacing `harness_d`. Token accounting follows `pilot/run_sweqa.py`: the step budget charges generated tokens, and `subagent_tokens` is the server's prompt plus output count. The new rows are in `pilot/subagent_fixture_pinned.json`. The Grok rows in `pilot/subagent_fixture.json` are frozen in the SWE-QA snapshot manifest and were not modified.
  - **Command reduction:** `repair.py` now reduces an allowlisted command written with arguments (`pytest tests/x::t`, `python -m unittest ...`) to its name, for acceptance tests and for hooks of the matching kind.
- Why the rule was added after looking at output: after `pytest` joined the allowlist, `design()` on the fixture wrote `pytest tests/test_app.py::test_off_by_one` and stayed invalid, and the SWE-QA audit reports the same failure on 6 of 10 designs. Affan chose the compiler rule over a prompt change or no change.
- H3 v2: regenerated as `pilot/h3_results_v2.json` and `pilot/h3_transcripts_v2.json`. v1 (`pilot/h3_results.json`) is listed in `pilot/snapshots/sweqa-ad-seed1-v1/SHA256SUMS` and was not modified. v2 first-pass validity is C 0/3 and D 0/3, so H3 as registered fails. It is reported as such, and nothing was tuned on v2.
- Check: `PYTHONPATH=src python3 -m unittest discover -s tests -v` passes. `pilot/results.json` is unchanged by `run_pilot.py`.
- Model invoked: `qwen2.5-coder:7b` at the pinned digest, temperature 0.2, `num_ctx` 16384. H3 used seeds 1–3 on the fixture and seed 1 on the corpus. The fixture subagent used seed 1.

## 2026-11-25 (SWE-QA design prompt)

- Tool: Claude Code (Claude Opus 5.5).
- Task: Affan accepted Dinesh's proposed patch (`docs/review/affan-external-qa.patch`), with two additions. The patch gives D a read-only QA system message whenever the runner passes `assessment="external_qa"`, for the first design call and for every repair call. The additions are two feasibility sentences: set `return_contract.require_test_output` to false, and use no hook of kind test, because the SWE-QA runner denies test hooks. In `sweqa-ad-v1` all four valid D specs demanded test output that could not exist.
- Coding path: `SYSTEM_D` is unchanged. A test pins its hash to the version H3 v2 ran with, so H3 is unaffected. B and C are unaffected.
- Prompt checked against output: two live D design calls on the first question in `pilot/sweqa_instances.json` (seed 1). After the first sentence, the spec was first-pass valid with `require_test_output: false` but kept a `pytest` hook, so the hook sentence was added. After the second, the spec was first-pass valid with no hooks and with `require_citations: true`. These calls are smoke checks, not results. The SWE-QA D rerun must be registered as a new experiment, and `sweqa-ad-v1` stays as reported.
- Check: `PYTHONPATH=src python3 -m unittest discover -s tests -v` (99 tests) passes.

## 2026-11-25 (B and C execution)

- Tool: Claude Code (Claude Opus 5.5).
- Task: `src/harnessspec/execution.py`, with `executable_spec(result, task, card)`, implements the B/C execution proposal in `docs/SWEQA_AUDIT.md` so that both runners share one rule.
  - **B:** A's harness, with the brief verbatim as the goal.
  - **C:** A's harness, with the tuple's instruction, context and tools as emitted. Permissions come from the parent card, paths are narrowed to each tool's grant, and the tuple's model must be the pinned one. Anything outside the card raises `NotExecutable` with a reason.
  - **A and D:** run only when valid.
  - C's H3 score is unchanged.
- Check: `tests/test_execution.py` covers each rule and runs B and C specs end to end on the fixture with a scripted model. Offline, the six fixture B and C designs in `pilot/h3_transcripts_v2.json` were all executable under these rules. No model was called.

## 2026-11-25 (report: H3 section)

- Tool: Claude Code (Claude Opus 5.5).
- Task: Affan's parts of `docs/final_report.tex`:
  - the H3 row in Table 1, now H3 v2
  - the H3 subsection, with Table 3 from `pilot/h3_results_v2.json`
  - one sentence in Related work and a bibliography entry for the Conductor (arXiv:2512.04388, ICLR 2026, checked on arXiv)
  - the repair rules in Validator and runtime
  - the Claude Code line in the AI-tool disclosure
- Check: compiled with `tectonic --outdir <tmp> docs/final_report.tex`: 3 pages, no undefined references, font warnings only. Every number in the H3 text was read from `pilot/h3_results_v2.json` or `pilot/subagent_fixture_pinned.json`.

## 25 November 2026, Dinesh's SWE-QA v2 integration

Dinesh asked OpenAI Codex to continue from upstream main, integrate the frozen designer adapter, correct the H2 measurement, preserve blinded grading, review PR #9 and run a bounded four-condition study. The implementation worktree starts at `900db43`. The private branch and tag stayed in their original checkout. No design prompt, model setting, schema, manifest or frozen artifact was edited.

- `git fetch origin` and a separate worktree established the public base. The baseline unittest discovery ran 108 tests. SHA-256 verification matched all 54 entries privately and all 11 available public files. The v1 retrospective rechecked the saved citations against the three pinned archives. Ten A answers passed the old format gate without a verifiable citation. D had no accepted returns.
- The runner now passes all four design results through the shared adapter and preserves the as-emitted validity, rejection details, both evidence measures and actual model accounting. The offline audit checks the adapter decision, source, per-call tokens and result consistency. The review preparer emits a private packet, blank grades, instructions and a provenance template. No human grades were generated.
- The PR #9 review checked the fixture and corpus rows, compiled the PR head with Tectonic and confirmed three pages and resolved references. The Conductor paper describes a workflow format check. Codex requested a correction on GitHub, carried Affan's H3 contribution with author attribution, and narrowed the related-work comparison in the integration branch.
- `ollama --version`, `ollama list`, `ollama show qwen2.5-coder:7b` and the server endpoints established the host's existing 0.34.0 installation. The official 0.40.14 Linux release was verified against the published archive SHA-256 and served on a separate loopback port using the installed pinned model blobs. Its API version, model digest and 16,384-token context were checked. RAPL package access was denied, and NVML bindings and NVIDIA power tooling were unavailable.
- `run_sweqa.py --dry-run --verify-sources` checked the ten questions. The first genuine seed-1 A/D pair ran with `--limit 1`. Both sidecars passed adapter replay, source checks and token reconciliation. One attempt failed and one accepted nonempty answer went into the blinded packet. Subsequent batches use the same settings and resume completed identities. The registered equal combined-token cap was replaced by common parent/runtime ceilings with separate full-cost accounting.

The A/D seed-1 checkpoint completed all 20 attempts using Ollama 0.40.14. The audit replayed adapter decisions, costs and citations for every identity. A had 5 accepted answers and 2 source-verified silent handoffs. D had 6 and 5 respectively. The private packet contained 11 pending answers. Nine failures had schema-validated finalized rows. The observed paired subagent saving was 2,121.3 tokens per task with a 95% task-bootstrap interval of [−9,448, 13,601.3]. Zero specification cache hits were recorded. The aggregate and checked serving environment were pushed before the B/C batch. Tectonic compiled the interim report to three pages with resolved references and no overfull horizontal boxes.

The four-condition seed-1 checkpoint completed at 19:36 IST. The public aggregate covers 40 attempts with 17 pending answers and 23 finalized failures. D exceeded both B and C by 50 percentage points in source-verified silence per attempt (paired 95% interval [20, 80] points for each comparison). This seed points in the opposite direction to the H2 prediction. All three B and all three C accepted answers had a verified citation. No semantic grades were available. The cumulative selection for seed 2 started after the checked seed-1 aggregate was committed and pushed.

The two-seed checkpoint covers 80 distinct executions across the four conditions. Source-verified silence per attempt was 4/20 for A, 2/20 for B, 0/20 for C and 10/20 for D. The D/B difference was +40 points [20, 60] and D/C was +50 [30, 70] using paired task clusters. Thirty-six accepted answers await grading. The updated ACM layout includes citation coverage, grounded return rates and runtime diagnostics. It compiled to three pages. The final 40-identity seed-3 batch began after the aggregate was committed.

## 26 November 2026, completion and publication checks

The last batch completed at 01:25 IST on 26 November. All 120 task/designer/seed identities ran on the pinned model. The smoke pair is included once. The coordinator retained 120 full traces, 120 diagnostics and 120 energy sidecars in the ignored experiment directory. The finalized result array contains 63 execution failures. The private reviewer packet contains all 57 accepted nonempty answers, a blank five-dimension template, instructions and a provenance form. No reviewer grades or exposure attestations had been imported. Semantic accuracy and tokens per correct answer remain pending.

The full aggregate has 25 silent accepted summaries under source verification and two under the format gate. The paired D/B difference was +33.3 percentage points [13.3, 53.3] and D/C was +50.0 [30.0, 70.0]. Mean matched A minus D subagent tokens was 1,284.5 [−5,205.3, 8,085.9]. D spent 9,703 more total tokens than A after counting design. There were zero spec cache hits and no quality-adjusted break-even estimate. All 120 device readings per source were unavailable.

The coordinator used the following entry points. The local execution commands specified the isolated 0.40.14 endpoint and the existing verified archive cache.

~~~bash
export PYTHONPATH=src:.
run=pilot/experiments/sweqa-ad-v2
python3 pilot/run_sweqa.py --designers A B C D --seeds 1 2 3 --resume --ollama-host http://127.0.0.1:11448 --archive-cache /tmp/harnessspec-sweqa-targets --energy-dir "$run/energy"
python3 -m pilot.sweqa_metrics --archive-cache /tmp/harnessspec-sweqa-targets --output pilot/tmp/v2-control/final-replay.json
cmp pilot/tmp/v2-control/final-replay.json "$run/abcd_seed3_metrics.json"
python3 -m pilot.prepare_sweqa_review
PYTHONPATH=src python3 -m unittest discover -s tests -v
sha256sum --ignore-missing -c pilot/snapshots/sweqa-ad-seed1-v1/SHA256SUMS
tectonic -b https://data1b.fullyjustified.net/tlextras-2022.0r0.tar --outdir pilot/tmp/v2-report docs/final_report.tex
pdfinfo pilot/tmp/v2-report/final_report.pdf
~~~

The final replay matched the committed aggregate byte for byte. All 114 tests passed. The private and public checksum checks again matched 54 and 11 entries respectively. The final ACM PDF is three pages, with resolved references and no horizontal overflow. The review checked table layout, Git ancestry, committed paths, file sizes, candidate text, private grading IDs and credential patterns. PR #10 retains the implementation for team review. PR #9 remains open with the related-work correction requested. The public main branch still lacks genuine SWE-bench H1 results.

## 2026-11-27 (SWE-bench runner)

- Tool: Cursor, Grok 4.7.
- Task: Gaurav's unattended SWE-bench runner for the Ada job. `pilot/run_swebench.py` clones each instance, installs the SWE-bench v2.1.0 commands, calls `design()` and `executable_spec()`, and writes resumable rows. Test hooks run the instance's `fail_to_pass` ids. No SWE-bench model call was made. None of the ten instances has been installed or had its tests run.
- Check: `PYTHONPATH=src python3 -m unittest discover -s tests -q` (120 tests).

## 27 November 2026 — repository migration and report integration

Dinesh used OpenAI Codex to integrate the existing ACM report on the new official repository. The prompt requested an evidence check of the SWE-bench results, the cross-benchmark path discussion, hypothesis and limitations updates, offline verification, and a review PR. The integration starts at `1644c40` on the new main. The original checkout, remote, private grading materials and frozen tag were retained.

Codex read the runner changes, AI log, result arrays and traces at `f584be4`. It checked both variants separately against the per-instance files and model-call ledgers. The SWE-bench table and path discussion cite these records. Gaurav owns the runner and final H1 prose. Affan contributed the Ada runs and runner fixes. The H3 section matches Affan's report branch. The report retains Dinesh's SWE-QA H2 and H4 analyses. No final H1 text from Gaurav or completed independent rubric was located. The 57 accepted SWE-QA answers remain pending. This integration used no new benchmark inference, human scores or energy measurements.

The full integration suite passed 120 tests. The isolated SWE-bench PR revision passed 135. Offline replay reproduced the 120-attempt aggregate and the historical source-verification summary byte for byte. The ten-question manifest matched the pinned dataset, the historical audit reproduced its 48-action index, and all 54 private inventory entries and four withheld-item hashes matched. The 11 public historical entries matched at release commit `25e0944`. The active SWE-bench manifest has since been extended. Tectonic produced four ACM pages. The final log had no unresolved citations, references or overfull boxes, and the six tables were checked in the rendered PDF. [Offline verification instructions](PUBLICATION.md)

## 29 November 2026 — SWE-QA grading preparation

At Dinesh's request, OpenAI Codex used Affan's workbook utility from [PR #4](https://github.com/Gaurav7888/HarnessSpec/pull/4) at commit `b9f6c48` with openpyxl 3.1.5 in an isolated local environment. The utility split the original private SWE-QA v2 reviewer packet among Affan, Dinesh and Gaurav. Reopening the three workbooks confirmed 19 answers per reviewer, complete coverage of all 57 accepted answers, and zero duplicate assignments. The checks compared questions, candidate and reference text, citations, evidence and repository revisions to the packet, and verified the rubric, blank score and rationale cells, reviewer provenance fields and absence of condition labels. The packet checksum matched before and after generation.

All 57 grades remain pending. The collector rejected the blank forms. The returned workbooks will retain reviewer names, dates and prior-exposure declarations separately from the collected scores. Any grades supplied by these reviewers should be reported as condition-blinded team grading. This session made no inference calls or changes to the original experimental artifacts. The workbooks and assignment manifest are held privately outside the repository.

## 2026-11-30 (H1 section and SWE-QA grades)

- Tool: Cursor, Grok 4.7, for Gaurav.
- Task: the H1 paragraph in `docs/sections/h1.md`, the pipeline figure in `docs/figures/pipeline.tex`, and the 19 blinded SWE-QA grades in `sweqa_grading_Gaurav.xlsx`. The sheet is not committed. Scores were assigned from each candidate answer against the reference answer and cited files on the sheet. Prior exposure recorded on the sheet: project member, graded without the condition label.
- Check: the five scores on each row are integers from 0 to 10. Total and Band stay formulas, `2*SUM` and the 70/50 bands. No SWE-bench model was called. PR #1 was merged as `8313e72`.

## 2026-11-26/27 (SWE-bench on Ada)

- Tool: Claude Code (Claude Opus 5.5), for Affan. The runner is Gaurav's (`pilot/run_swebench.py`, `src/harnessspec/swebench.py`); this session fixed it and ran it.
- Environment:
  - **Ollama:** 0.32.15, the conda-forge CUDA 12.9 build, on one RTX 2080 Ti per instance. The pinned 0.40.14's CUDA 13 libraries need a newer driver than Ada's 580, and GitHub release downloads do not reach Ada.
  - **Digest:** Ollama 0.32 reports the manifest SHA-256 (`4aaba1ee…`). Its config layer is the pinned `dae161e2…`, and the manifests are byte-identical on the pinning Mac and on Ada. `llm.py` accepts exactly that equivalent.
  - **Python:** conda-forge Pythons 3.6–3.11, in `~/.conda/envs` on Ada.
- Changes made after looking at output, in order. None was tuned on v1 or v2 results.
  - **v0 (discarded, kept in `pilot/swebench_v0/`):** the shared subagent prompt showed the fixture's `src/app.py` in every example. D repeated an invalid action 30 times; A returned prose without editing.
    - **Prompt change:** examples now come from the spec's own grants, the prompt states the job, and a malformed action gets the accepted shapes back. It is still refused and still counted.
  - **Runner fixes:**
    - SWE-bench Verified `test_patch` applied only while tests run, hidden from the subagent. Without it, FAIL_TO_PASS tests were "not found" or the old version.
    - SWE-bench 2.1.0 pre-installs: astropy setuptools pin; flask and pylint requirements files; scikit-learn pip 21.3.1, pytest and `cython<3`.
    - `git clean -fd` between designers, and a re-clone when a partial checkout cannot check out.
    - Setup failures and model timeouts write no row.
    - Each reply capped at the 8,000-token budget. The largest recorded reply is 2,001 tokens.
  - **v2 (labelled extension):** the registered repository summary as an optional design input (`--repo-summary`). Without it, prompts are byte-identical.
- Check: 135 tests pass. A CPU-only setup check confirmed that every instance installs and that its fail-to-pass tests are collected and fail at the base commit. A fixture smoke test on the GPU resolved A and D. All 40 rows validate with `read_results`.
- Model invoked: `qwen2.5-coder:7b` at the pinned digest, temperature 0.2, `num_ctx` 16384, seed 1. v1 and v2 each ran A and D on ten instances. Results are in `docs/SWEBENCH.md`.

## 2026-11-29 (SWE-bench positive control)

- Tool: Claude Code (Claude Opus 5.5), for Affan.
- Task: check that the SWE-bench evaluation path can register a fix, given that A and D resolved 0/10.
  - `scripts/ada/positive_control.py` scores each instance with the runner's own `run_with_test_patch`: at the base commit, and with SWE-bench Verified's gold patch applied. The gold patches are stored apart in `pilot/swebench_gold_patches.json` and were never shown to a designer or subagent.
  - Wording: v1 is now called the primary comparison, not the registered one, because the proposal's repository summary is absent from v1 and restored only in v2.
- Result (Ada CPU array 106802, `pilot/swebench_control/`):
  - Nine instances fail at the base commit and pass with the gold patch.
  - pylint-4551 still fails two of its own FAIL_TO_PASS tests with the gold patch. Its install follows SWE-bench 2.1.0's spec but resolves today's dependency versions, so its evaluation is reported as unvalidated.
- No model was invoked.

## 2026-11-29 (SWE-bench model-scale run, supplementary)

- Tool: Claude Code (Claude Opus 5.5), for Affan.
- Task: test whether the 0/10 is mostly down to model size by rerunning the v2 configuration (A and D, seed 1, repository summary) on all ten instances with `qwen3.6:35b-a3b` in place of the pinned 7B.
  - `HARNESSSPEC_MODEL_PIN` points one run at `pilot/model_35b.json`. `pilot/model.json` and every recorded result are unchanged, and A's spec now records the pin's tier (identical for the 7B pin).
  - Ada: `watch_2080ti.sh` waits for a fully idle 2080 Ti node. It then submits a CPU-only download into that node's `/ssd_scratch` (`pull_model.sbatch`) and the 4-GPU run after it on the same node (`swebench_35b.sbatch`).
  - Freed 2080 Ti nodes were taken within minutes, so the run was queued directly as one 4-GPU job instead. It downloads the model into `/ssd_scratch` itself (the GPUs sit idle for about 3 hours), which holds a place in line.
  - The run starts with the smoke test and stops if the digest, CUDA or full GPU placement check fails.
  - First attempt (job 107196, gnode075, driver 570) crashed in cuBLAS on D's first design call. Fixture A had resolved in 7 steps at 2.7 s per call. Ollama also reported that `qwen35moe` cannot serve parallel requests. The rerun uses one worker, so no attempt's 900 s budget includes queueing, and excludes gnode075.
  - The rerun (job 107366, gnode065, driver 580) crashed on the same call, so the driver was not the cause. Probe job 107375 tried D's design call four ways. The default settings and speculative decoding off (`draft_num_predict` 0) both crashed. A 128-token prompt batch passed (27 s), and so did flash attention off (42 s). The pin now sets `num_batch` 128. That can change floating-point results slightly but not the model.
- Result (job 107401, 3 h 19 min on gnode065): A resolves 1/10 (flask-5014) and D 2/10 (flask-5014, requests-1142). D's 129 denials are all nonexistent paths. See `docs/SWEBENCH.md`, "Supplementary: a larger model".
- Parity arm (job 107377) stopped after one instance (astropy-12907; A and D unresolved, both at 30 steps). A spent 24 of its 30 steps and D 8 on `tool.line_range` refusals. The model kept asking for inclusive 201-line ranges (3900-4100), and the refusal never said why. The 7B hit this once in about 900 steps, because it read whole files. Once the history passed 16k tokens, Ollama also dropped the oldest messages, which begins with the task statement.
- Fixed-harness arm (`FIXED=1`, `pilot/swebench_35b_fixed/`): too-long ranges are clamped to 200 lines and the response says so. The history window keeps the system message, the opening prompt and the most recent turns within 40,000 characters. The card allows 60 steps, 16,000 generated tokens and 3,600 s. All of these are off by default, so every recorded run is reproduced unchanged. It answers "can the 35B resolve anything once the harness stops getting in its way?", not the parity question.

## 30 November 2026 — condition-masked grading review

Dinesh asked OpenAI Codex to audit the two returned workbooks and propose scores for his 19 assigned answers. Codex read the five-dimension rubric, teammate scoring examples, masked packet entries and source at each pinned revision. It wrote 95 proposed scores and 19 rationales to a separate private workbook. Its provenance marks the AI proposal and prior exposure to public aggregates and teammate examples. Dinesh's human review, approval and personal exposure declaration remain pending. The reviewed Affan copy was labelled as a draft and lacked a date and exposure declaration. Team members received disjoint assignments. These are condition-masked team evaluations.

The original workbooks and downloaded returns were backed up. Verification checked all 57 assignments against the packet, all input fields and rubric scores, and the original formulas in the proposed copy. The analysis used existing source archives and made no new benchmark inference calls. No grades were imported. The public report retains pending accuracy and quality-adjusted costs. The integration already on main includes the H1 text, pipeline figure, expanded H3 analysis and nine-instance positive control.

Rechecking the 35B fixed-harness D traces corrected an earlier description of the 129 path denials. The runtime recorded 77 existing-file refusals and 52 grant-boundary refusals. The corrections concern interpretation only. The original result files and traces are unchanged.

## 30 November 2026 — approved grading and final offline analysis

Dinesh asked OpenAI Codex to collect the approved grades, finalize the metrics and integrate the report on PR #8. Dinesh relayed Affan’s confirmation of the submitted scores and rationales. Affan’s grading date and prior-exposure declaration are missing. Gaurav recorded his grading date and prior exposure to aggregate results. Dinesh explicitly confirmed that he had reviewed and approved all 19 AI-assisted scores and rationales as written, and reported prior exposure to aggregate results. The coordinator retained the exact confirmations and workbook provenance privately.

Codex verified the three disjoint assignments against the packet and used Affan’s collector and the existing grade-only importer. The 57 accepted answers yielded one pass, 19 partials and 37 failures. Another 63 attempts had finalized execution failures. The importer finalized 120 rows with zero pending grades. D scored 1/30 and used 324,478 tokens per correct answer including design. A, B and C each scored 0/30. The source-verified H2 results matched the pre-grading checkpoint exactly. There were no matched correct A/D pairs and no observed specification reuse.

A separate offline import and source-aware replay reproduced the final aggregate byte for byte. The grade-band counts and paired accuracy intervals also reproduced. SHA-256 checks matched for all 120 original v2 traces before and after import, all 54 historical inventory entries, all four additional withheld-item entries and all 11 public historical entries at their release revision. The integrated suite passed 142 tests. Tectonic produced six pages. The final PDF and log checks covered seven tables, three figures, six bibliography entries, resolved references and absence of overfull boxes. No new benchmark inference or energy measurement was performed.
