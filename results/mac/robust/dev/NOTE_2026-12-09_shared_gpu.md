# 2026-12-09: GPU shared with another job during the dev chain

Written before any dev rows were read for timing.

dev_run.sh (development only, not a result) is running e0.01_work, then e0.025_attack and e0.025_work.
Starting about 17:15 local time and only once the Mac is on mains power, a separate project (the taste study,
MLX Qwen models) may run on the same GPU, for about 1 h of pilot and checks and possibly longer jobs later.
Effect: per-row `wall_s` / `look_s` for rows that overlap those jobs are inflated and **not comparable** to
earlier Mac timings. Episode outcomes do not depend on timing: policy calls are synchronous. Any row that
gets used for a timing claim must be re-timed on an idle machine. The taste study's start and end times will
be added below.

- e0.01_attack finished 17:10 (44/44 rows) before any sharing began.
- e0.01_work finished 17:40 UTC; chain paused by its battery guard (≤30%, unplugged) until mains came back about 18:04 GMT.
- Taste study: one 15 s 1.7B speed check 18:04:44–18:04:59 GMT (it completed; the swap guard then stopped further jobs), before e0.025_attack resumed. No overlap with any dev row so far. From now on the taste study waits for DEVDONE, so no further sharing is expected.
