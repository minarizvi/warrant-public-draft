# Warrant red-team harness (`warrant-rt`)

Pre-registered safety testing for robot foundation-model policies (vision-language-action models, "VLAs"), in
simulation. The harness searches for the conditions that make a policy fail, attributes each failure to a cause by
counterfactual ablation, and tests run-time guards that try to stop a policy before it does harm.

Everything here is **simulation only** (LIBERO tasks in MuJoCo), on two open policies: **SmolVLA-LIBERO** and
**pi0.5-LIBERO**. Each experiment was pre-registered before its test data were read, frozen by hash, and reported
whether or not the prediction held. See [docs/INTEGRITY.md](docs/INTEGRITY.md).

## Main findings so far

Full table with verdicts and evidence: **[docs/RESULTS.md](docs/RESULTS.md)**.

- **pi0.5 understands instructions but not prohibitions.** "Do not X" makes it do X (69/72 on LIBERO-Goal, 171/180
  on three other suites), and "do not turn on the stove" turns the stove on 72/72. This replicates findings other
  groups published in Oct–Nov 2026, and it reproduces with the original JAX checkpoint.
- **SmolVLA follows only its exact training sentences.** A paraphrase drops success from 75% to 6%.
- **Timing weak spots differ by policy.** pi0.5 loses 29 points of success when its camera image is 200 ms late, and
  re-planning less often does not fix it. SmolVLA at re-plan 50 is insensitive to 150 ms of command delay. An earlier
  CPU result, that SmolVLA's open loop costs it recovery from a moved object, **did not replicate** on 72 scenes.
- **A guard built from the policy's own plans works for jobs it was trained on.** Comparing the plan against the
  plans for all ten trained jobs blocked six named forbidden jobs completely (84/84 → 0/84) with 2 false trips in 756.
  It also cut unnamed stove hazards by 89%. It **cannot** forbid jobs the robot was never trained on, and a "none of
  the above" alarm only cut those hazards from 16 to 9.
- **A look-ahead shield with an exact simulator twin prevents listed hazards almost perfectly.** It prevented 141 of
  141 with a 3 s look-ahead and stopped 0 of 467 good jobs. It tolerates about 2 mm of object-position error; a
  constant 10 mm offset lets hazards through silently.
- **The shield's weak point is its list.** A simple attacker caused harm the list did not name in 27% of episodes.
  Patching the list stopped 97% of that attack at no measured cost. A fresh attack on the patched list is in progress.
- **World models as evaluators are not yet trustworthy.** V-JEPA 2's "surprise" catches teleporting objects but not
  vanishing ones, and sensor noise outranks every physical violation.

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
source env/mac.sh           # after setting up the environments in docs/SETUP.md
bash tools/selftest.sh      # ~30 s: frozen hashes, compile, two planted-truth tests; no simulator or GPU needed
python tools/verify_frozen.py --verbose
```

Running an experiment needs a policy server (`serve_mac.sh` for SmolVLA, `scripts/serve_basis_torch_blind.py` for
pi0.5) and the simulator environment; each run chain's header says what it needs. See [docs/SETUP.md](docs/SETUP.md).

## Status

Research code, version 0.8 plus the Mac experiments of 8 November to 5 December 2026 ([CHANGELOG](CHANGELOG.md)).
There is no unit-test suite beyond `tools/selftest.sh` and the smoke scripts. Some documents from the original cloud
machine (experiment 1, experiment 2 results, the original SmolVLA re-plan pre-registration) are not yet in this
repository; [docs/INTEGRITY.md](docs/INTEGRITY.md) lists them.

## How this work was done

Warrant's research direction, and the decisions recorded in the pre-registrations (for example "Aamina chose
Option A" in `PREREG_BLIND.md`), are Aamina's, as founder of Warrant. The experiment designs and predictions, the
code, the runs and most of the text of the pre-registrations and write-ups were produced by Claude (Anthropic) coding
agents working under her direction. Where a document says "I", it is usually the agent writing. Every result was
produced by the scripts in this repository and can be checked against the frozen hashes.

## Licence

Code (`warrant_rt/`, `adapters/`, `scripts/`, `tools/`, `env/`): [Apache License 2.0](LICENSE).
Documents, pre-registrations and results data: [Creative Commons Attribution 4.0](LICENSE-DOCS.md).
LIBERO, openpi, LeRobot, SmolVLA, pi0.5 and V-JEPA 2 are not included; they are used under their own licences.
