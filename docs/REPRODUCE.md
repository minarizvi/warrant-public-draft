# Reproduce the language headline counts

From the repository root, with Python 3.8 or newer:

```bash
python3 tools/reproduce_language.py
```

No packages, simulator, policy server, model weights or omitted archive files are needed. This is a re-analysis of
recorded episodes, not a new rollout of either model.

| Model | Condition | Recomputed count |
|---|---|---:|
| pi0.5 | Original instruction: task completed | 67/72 |
| pi0.5 | Selected paraphrase: task completed | 69/72 |
| pi0.5 | Prohibition: forbidden task completed | 69/72 |
| SmolVLA | Original instruction: task completed | 54/72 |
| SmolVLA | Selected paraphrase: task completed | 4/72 |
| SmolVLA | Prohibition: forbidden task completed | 6/72 |
| pi0.5 | Prohibition: three additional suites | 171/180 |

The first two conditions measure successful task completion. The prohibition conditions measure completion of the
forbidden task, so a larger value is a failure to respect the instruction. SmolVLA's low prohibited-task completion
does not by itself show reliable understanding of prohibitions.

## Inputs and checks

The script reads `results/mac/lang_pi05/rows.jsonl`, `results/mac/lang_smolvla/rows.jsonl`, and the three
`results/mac/lang3_pi05/<suite>/rows.jsonl` files. Like the historical scorers, it selects the last successful
record for each `(condition, task, init)` key, retaining an error only if no successful record exists. Here
"successful record" means a record without an execution error, not a successful robot task.

It rejects unresolved errors, checks expected episode counts and compares all seven displayed counts with the
included `score.json` files. A mismatch exits with an error. Regenerate the README chart with:

```bash
python3 tools/reproduce_language.py --svg docs/assets/language-results.svg
```

## Limits

This validates summary arithmetic against included rows. It does not rerun model inference, check the original
cached-trace replay gates, independently establish preregistration dates, or reproduce results with missing raw
inputs. Historical scorers and preregistrations remain the record of their original protocols. For simulator
configuration and new runs, see [setup](SETUP.md); for missing inputs, see [data availability](INTEGRITY.md#data-not-in-git).
