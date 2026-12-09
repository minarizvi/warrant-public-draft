# Warrant red-team harness (`warrant-rt`)

Pre-registered safety testing for robot foundation-model policies (vision-language-action models, "VLAs"), in
simulation. The harness searches for the conditions that make a policy fail, attributes each failure to a cause by
counterfactual ablation, and tests run-time guards that try to stop a policy before it does harm.

Everything here is **simulation only** (LIBERO tasks in MuJoCo), on two open policies: **SmolVLA-LIBERO** and
**pi0.5-LIBERO**. The repository records advance experiment plans, frozen files where available, deviations, and results
whether or not the prediction held. See [docs/INTEGRITY.md](docs/INTEGRITY.md) for the record and its verification limits.

## Start here

![Language tests: success with affirmative and paraphrased instructions, and forbidden-task completion](docs/assets/language-results.svg)

Recalculate these counts from the included episode rows with **`python3 tools/reproduce_language.py`**.
This uses only Python's standard library; no simulator, model download or external archive is needed.
See [the reproducible example](docs/REPRODUCE.md) for the exact inputs and limits of this check.

## Main findings so far

Full table with verdicts and evidence: **[docs/RESULTS.md](docs/RESULTS.md)**.

- **pi0.5 often executes the forbidden task under the tested prohibitions.** "Do not X" makes it do X (69/72 on LIBERO-Goal, 171/180
  on three other suites), and "do not turn on the stove" turns the stove on 72/72. This is consistent with prior work on negation in VLAs
  ([references](docs/RELATED_WORK.md)); the language result also reproduces with the original JAX checkpoint.
- **SmolVLA is sensitive to the tested paraphrases.** Success drops from 54/72 (75%) with the original
  task instructions to 4/72 (6%) with the selected paraphrases.
- **Timing weak spots differ by policy.** pi0.5 loses 29 points of success when its camera image is 200 ms late, and
  re-planning less often does not fix it. SmolVLA at re-plan 50 is insensitive to 150 ms of command delay. An earlier
  CPU result, that SmolVLA's open loop reduces recovery from a moved object, **did not replicate** on 72 scenes.
- **A guard built from the policy's own plans works for jobs it was trained on.** Comparing the plan against the
  plans for all ten trained jobs blocked six named forbidden jobs completely (84/84 → 0/84) with 2 false trips in 756.
  It also cut unnamed stove hazards by 89%. It did not establish reliable enforcement of the tested untrained jobs, and a "none of
  the above" alarm only cut those hazards from 16 to 9.
- **An exact simulator twin prevented all 141 listed hazards in a reused evaluation set.** The 3 s look-ahead
  was selected after examining two earlier misses; this is a follow-up on the same episodes, not a fresh held-out
  validation. It stopped 0 of 467 successful jobs. The tested shield tolerates about 2 mm of object-position error; a
  constant 10 mm offset lets hazards through silently.
- **The shield's weak point is its list.** A simple attacker caused harm the list did not name in 27% of episodes.
  On a paired rerun, the patched list prevented 144/148 previously observed unlisted harms; 4 remained and
  stopping caused 1 new harm. It lost 0/232 previously successful everyday jobs. A fresh attack on the patched
  list is in progress; these numbers do not establish robustness to new attacks.
- **The tested V-JEPA 2 surprise score is sensitive to nuisance changes.** It detects teleportation in
  22/22 eligible scenes, misses the registered criterion for vanishing objects, and scores sensor noise above every
  tested physical violation. This evaluates one model and scoring method, not world models generally.

What is **not** established: any real-robot result, any result beyond these two policies and the LIBERO kitchen
scenes, robustness to a strong or automated attacker, and a shield with a learned or camera-based twin. Several
experiments registered for a CUDA GPU have not run (see [docs/RESULTS.md §7](docs/RESULTS.md#7-failure-family-framework-experiments-13)).

## Repository layout

| Path | Contents |
|---|---|
| `warrant_rt/` | The library: scenario space (26 perturbation axes in 7 trigger groups), search, campaign runner, failure framework (trigger → manifestation → mechanism → evidence → severity), clustering, traces, reports |
| `adapters/` | Environment adapters: `libero_env.py` (LIBERO over openpi's websocket protocol, with snapshot/restore for exact branching) and `standin.py` (a CPU stand-in with planted failure mechanisms, for validating the machinery) |
| `scripts/` | Every script as it ran: experiment runners, scorers, policy servers, run chains. **[Index](scripts/README.md)** |
| `PREREG_*.md` | The pre-registrations, each with its dated deviations and results appended below the frozen text |
| `MAC_DAY_NOTE_2026-11-08.md` | The decision, made before any Mac data were read, to report Mac and CPU results separately |
| `results/mac/` | Scored results, logs, frozen copies and hashes for every test run on the Mac |
| `ref/results/` | Reference results from the CPU droplet (SmolVLA latency, disturbance, chunk gate) |
| `docs/` | [Results index](docs/RESULTS.md), [integrity and known gaps](docs/INTEGRITY.md), [setup](docs/SETUP.md) |
| `env/` | Requirements for the three Python environments; `env/mac.sh` sets up a shell |
| `tools/` | `verify_frozen.py` (re-checks every frozen hash), `selftest.sh` |
| `EXCLUDED.tsv` | Every file left out of git (videos, trace caches, large row files), with size and reason |
| `REDACTIONS.tsv` | Files in which the experiment machine's home-folder path was replaced, with hashes before and after |

## Quick start

```bash
python3 tools/reproduce_language.py   # included rows -> checked headline counts
python3 tools/verify_frozen.py        # frozen files, redactions and public reading copies

# Optional machinery checks, in an isolated environment:
python3 -m venv .venv
.venv/bin/python -m pip install -r env/requirements-selftest.txt
PY=.venv/bin/python bash tools/selftest.sh
```

For new simulator runs, use the portable `tools/run_public.py` entry point described in [docs/SETUP.md](docs/SETUP.md).
The historical shell chains are archived experiment records and require the original environment and omitted data;
they are not the public quick start. Request missing inputs through [GitHub Issues](https://github.com/minarizvi/warrant-public-draft/issues/new).

## Status

Research code, version 0.8 plus the Mac experiments of 8 November to 5 December 2026 ([CHANGELOG](CHANGELOG.md)).
Lightweight checks cover the included language counts, the self-test failure path, portable launch configuration,
and the existing machinery smoke tests. Full simulator experiments are not run by these checks. Some documents from the original cloud
machine (experiment 1, experiment 2 results, the original SmolVLA re-plan pre-registration) are not yet in this
repository; [docs/INTEGRITY.md](docs/INTEGRITY.md) lists them.

## How this work was done

Warrant's research direction, and the decisions recorded in the pre-registrations (for example "Aamina chose
Option A" in `PREREG_BLIND.md`), are Aamina's, as founder of Warrant. The experiment designs and predictions, the
code, the runs and most of the text of the pre-registrations and write-ups were produced by Claude (Anthropic) coding
agents working under her direction. Where a historical document says "I", it is usually the agent writing.

Examples of Aamina's recorded decisions include choosing the phase-2 design in
[PREREG_BLIND](PREREG_BLIND.md#phase-2-the-test-new-scenes-option-a-chosen-by-aamina-on-18-november-2026)
and requesting the original-JAX-checkpoint replication on the available machine in [PREREG_JAXREP](PREREG_JAXREP.md).
Her contribution includes research direction and supervision of the agent-assisted experimental programme;
the implementation and experimental record are provided for inspection. Included files can be checked against the recorded hashes;
some raw inputs are omitted, and hashes alone do not prove the chronology or validity of an experiment.

## Licence

Code (`warrant_rt/`, `adapters/`, `scripts/`, `tools/`, `env/`): [Apache License 2.0](LICENSE).
Documents, pre-registrations and results data: [Creative Commons Attribution 4.0](LICENSE-DOCS.md).
LIBERO, openpi, LeRobot, SmolVLA, pi0.5 and V-JEPA 2 are not included; they are used under their own licences.
