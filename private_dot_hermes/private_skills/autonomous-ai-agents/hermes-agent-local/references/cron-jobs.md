# Hermes cron jobs

Local overlay for the bundled hub's cron material. Load with `hermes-agent`.

## Pick the cheapest mode that still does the job

| Mode | What runs each tick | Inference |
|---|---|---|
| agent (default) | prompt (+ optional `--script` stdout injected as context) | every fire |
| monitor (`--monitor-script` / `--monitor-url`) | cheap check, hash-compared to last tick | only when the output changed |
| `--no-agent --script` | the script alone; stdout delivered verbatim | **never** (`cron/scheduler.py`: "no_agent jobs never reach a model, so provider errors are structurally impossible for them") |

For "tell me when X changes" the answer is `--no-agent`, not monitor mode: monitor
still spends a model turn on exactly the event the user wants to be told about.
Monitor mode is worth its cost only when the user wants the change *interpreted*
("summarise the new issues"), not reported.

## Watch job recipe (change-detection, zero inference)

1. Script goes in `~/.hermes/scripts/` — the scheduler confines the path there
   (traversal and symlink escapes are refused). The CLI `--script` accepts
   relative, absolute and `~` forms that resolve inside, but the **`cronjob_manage`
   tool takes a bare filename only**: it refuses an absolute path with
   `Script path must be relative to ~/.hermes/scripts/`. Copy the script in first,
   then pass `<name>.py`. `.sh`/`.bash` run under bash, anything else
   under Hermes's own Python, so a script needing third-party modules takes
   `--interpreter ~/venvs/<name>/bin/python` (absolute or `~`-prefixed, Python
   only, user-managed — Hermes never installs into it). Shebangs are ignored.
2. Honour the stdout contract: **empty stdout = silent tick**, non-empty = sent
   verbatim, **non-zero exit = error alert**. A watchdog that prints nothing on a
   quiet tick costs nothing.
3. Keep state beside the script (`~/.hermes/scripts/.state/<job>.last`), and make
   the **first run silent**: store a baseline and exit 0, so installing the job
   never sends a spurious "changed" message. Adopt the new value only after
   printing it.
4. Bail out with a non-zero exit when the wrapped command itself fails, so a
   broken check alerts instead of looking like "no change".
5. Reference `hermes` by absolute path (`$HOME/.hermes/hermes-agent/.hermes/bin/hermes`):
   the gateway's systemd PATH does not include it under a bare `hermes`.

```bash
hermes cron create "0 9 * * 1,4" --no-agent --script <name>.sh \
  --deliver telegram --name <name> --timezone Europe/Madrid
hermes cron run <job_id>        # fire once now
```

**Watching a filtered listing?** The comparison is only as good as the subset. Anything
that leaves the filter — price crosses the cap, the buybox moves to a marketplace
seller, stock ends — disappears from the comparison, and a rise inside the filter never
surfaces at all. Read the change-detection rules in `retail-listing-extraction` §4
before wiring the trigger, and track the specific items on their own pages.

**Report content: full previous and full current output, not a diff.** The user
asked for the two complete outputs (labelled `PREVIOUS` / `CURRENT`) so a change
is readable in the chat without a second command; a unified diff makes them
re-run the command to see the state. Long output is split across consecutive
messages by the gateway, not truncated, so do not add your own caps.

## Cadence changes: put the calendar inside the script

Cron expressions have no start or end date, and `repeat` counts runs, not dates. So
"hourly during Black Friday week, daily otherwise" is **one job on an hourly schedule
whose script decides whether to do any work**:

```python
def should_run(now_dt) -> bool:
    d = now_dt.date()
    if d.replace(month=11, day=23) <= d <= d.replace(month=11, day=30):
        return True
    return now_dt.hour == 9          # any other day: one tick at 09:00
```

- Put the gate **first in `main()`, before any fetch**, so a skipped tick costs one
  interpreter start and nothing else — measured ~50 ms, no network, no browser. That is
  cheap enough to leave a job ticking hourly all year instead of editing schedules by
  hand on the day.
- **Change the existing job's schedule; do not add a second job over the same script.**
  Two jobs share one state file: they race, and one change can be reported twice.
- **Re-check `repeat` whenever you change cadence.** A job created as "daily at 9am,
  repeat 21" that is switched to hourly burns all 21 runs inside a day and then stops
  silently. Size the count for the new cadence (~600 hourly ticks ≈ 25 days).
- Verify the gate itself by importing the script and calling `should_run()` across
  boundary timestamps (the day before the window, 00:00 on the first day, inside,
  23:00 on the last day, the day after) rather than waiting for a tick.
- **Describe the cadence in three layers, never one.** A gated job has a cron
  expression, a per-tick behaviour, and an effective cadence, and they differ: `0 * * * *`
  while the gate allows only 09:00 fires 24 times a day and does real work once. Saying
  "the job runs hourly" for that is false in the way the user will immediately catch
  ("aren't they already hourly?"). Name all three — "fires hourly; outside the window it
  exits in ~50 ms without a fetch; so it is effectively daily until <date>" — and when the
  user asks for a start date, say plainly that the schedule is hourly from now and the
  *state* is pinned by the gate, so the effective start is the gate's first day.
- **A gated job reports nothing on a same-day price move outside its window,** which is
  usually the reason the user is asking. If they are watching a market that is already
  moving, open the window from today instead of waiting for the announced date, and say
  which ticks were previously no-ops.

## Verifying a fire is genuinely delivered

`Ran now: succeeded.` is the CLI's claim, not evidence. Check two places:

```bash
sqlite3 -line ~/.hermes/cron/executions.db \
  "select id,status,delivery_outcome,error from executions order by rowid desc limit 1;"
tail -400 ~/.hermes/logs/agent.log | grep 'cron.scheduler'   # -> Job '<id>': delivered to telegram:<chat_id>
```

`delivery_outcome: delivered` plus that log line is the whole chain. Job
state lives in `~/.hermes/cron/jobs.json`; `executions.db` holds runs
(`hermes cron runs <id>` prints them), `deliveries.db` only tracks queued
worker deliveries and is usually empty for `source=direct` CLI runs — do not
read its emptiness as a failed send. `hermes cron runs` has no `--json`.

## `delivery_failed`: the target thread no longer exists

Symptom in `hermes cron list` / `jobs.json`: `last_status: delivery_failed`,
`last_delivery_error: configured thread_id <n> for <platform>:<chat>:<n> was not
found; delivered without thread_id`. The report **did** reach the chat, unthreaded,
so nothing looks broken to the user — but the red status persists and masks real
delivery failures on later runs. Treat it as a defect, not cosmetic noise.

Cause: `origin` stored the `thread_id` of the topic the job was created from
(Telegram DM topics and forum topics both). Deleting that topic in the client
leaves the job aimed at a dead id. Topic ids are per-topic message ids, so they
churn every time topics are created and cleaned up.

Diagnose in this order:

1. Read the snapshot: `origin.thread_id` in `~/.hermes/cron/jobs.json`.
2. Ask Telegram directly, never `sendChatAction` (see the pitfall):
   `python3 scripts/probe_telegram_thread.py <chat_id> <thread_id>`.
3. See which threads the gateway still knows, and whether the chat is even in
   topic mode — afterwards, not `origin`:

```bash
sqlite3 -readonly ~/.hermes/state.db \
  "select thread_id, updated_at from telegram_dm_topic_bindings
    where chat_id='<chat_id>' order by updated_at desc;"
sqlite3 -readonly ~/.hermes/state.db \
  "select chat_id, has_topics_enabled from telegram_dm_topic_mode;"
```

Fixes, cheapest first — then say which one you applied:

- `cronjob_manage(action='update', deliver='<platform>:<chat_id>')`: the main
  chat, no thread segment. Stable, and the tool warns that it lands in the main
  chat rather than a topic — which is exactly the intent here.
- `deliver='<platform>:<chat_id>:<live_thread_id>'` when the output belongs in a
topic. Pick an id from the bindings table, or create a dedicated long-lived
  topic for cron notices instead of reusing a throwaway conversation.
- `deliver='local'` when the run should not be posted at all.

`last_status` keeps the stale error until the next successful fire, and updating
`deliver` does **not** rewrite `origin` (harmless — an explicit target wins). So
report the fix as applied and name the next run that will confirm it, or fire the
job, rather than implying it is already proven end to end.

## Admin surface (no GUI needed)

`hermes cron list` (per-job last run + delivery, inline) · `hermes cron status`
(gateway/ticker alive, next run) · `hermes cron runs [job_id]` (durable attempts with
status, delivery, error text) · `hermes cron incidents [ack <id>]` (durable failures,
dedupe by error signature) · `hermes cron doctor` (health checks) · `hermes cron run
<id>` (retry on the next tick) · `hermes cron cancel <id>` (kill a live run, schedule
kept). `hermes dashboard` adds a browser view of the same, and `hermes desktop` a cron
tab. The per-run artifact — the only place a script job's stdout survives — is
`~/.hermes/cron/output/<job_id>/<timestamp>.md`.

## A script job's exit code IS its failure record

For `--no-agent --script`, nothing else reports failure. `exit 0` + a printed warning
is delivered as an ordinary report: `executions.status=completed`,
`delivery_outcome=delivered`, no row in `cron_incidents`, and `hermes cron doctor`
silent — the 403/parse failure exists only in the run's output doc, so the next
"why did nothing change for a week" question has no admin answer. A watchdog that
wants to be debuggable must exit non-zero.

Verified chain for `exit 1` (`cron/scheduler_script.py:529-535` →
`cron/scheduler.py:1538-1545`): `status=failed`, `error` carries
`Script exited with code 1
stdout:
<the script's own message>`, a durable incident lands in `cron_incidents`, and the
message is STILL delivered — wrapped as `⚠ Cron watchdog '<name>' script failed`,
with the raw stdout underneath. So non-zero costs nothing in reachability and buys
incident tracking; never keep `sys.exit(0)` "so the user still hears about it".

Bash pitfall: inside `if ! out=$(cmd); then`, `$?` is the status of the NEGATED list
(always 0) — report failures from the `else` branch, where `$?` is `cmd`'s real
status.

Test a failure path without touching the job's state file: put a `sitecustomize.py`
that replaces `urllib.request.urlopen` (and `subprocess.run`, for chromium-based
scrapers) with a raiser in a scratch dir, run the script with
`PYTHONPATH=<dir> python3 <script>`, and require exit 1 plus the warning on stdout.
Run the success path afterwards too — both must be silent with exit 0 on an
unchanged market.

Probe jobs: removing a probe job leaves its `cron_incidents` row behind (pointing at
a deleted output doc) and it shows up in `hermes cron incidents` forever — delete the
rows for that job id from `~/.hermes/cron/executions.db` after `hermes cron remove`.
Removing a job also needs `hermes cron resume <id>` first if it was created
`--paused`, or `hermes cron run` refuses to fire it.

## Pitfalls

- **Keep exactly one copy of the script.** The scheduler runs `~/.hermes/scripts/<name>`;
  a second copy kept elsewhere (for example beside the state files) silently drifts and
  you end up debugging, or trusting, the copy that never runs. Keep scripts in
  `~/.hermes/scripts/` and leave only state and contracts in the data directory.
- **Never run the watchdog script by hand between a change and the test fire.**
  A manual run adopts the new output as baseline, so the following `hermes cron
  run` honestly reports "no change" and the delivery path stays untested. Test
  through the job, or plant a deliberately stale state file first.
- **`sendChatAction` does not validate `message_thread_id`.** It returns
  `ok: true` for a thread id that does not exist, so a typing-indicator probe
  "proves" a dead topic is alive. Only a message-returning call errors with
  `Bad Request: message thread not found`; probe with `sendMessage` +
  `disable_notification` + immediate `deleteMessage` so a live thread is not
  left with test residue in the user's chat.
- Cron ticks are served by the gateway process: a stopped gateway means missed
  ticks (`cron.catch_up_missed` decides whether one fires on return, default on
  for recurring jobs). Say that instead of implying jobs fire from a system
  crontab.
- `--deliver` targets: `origin` (the chat that created it), `local`, a platform
  name (its home channel), `platform:chat_id`, or `platform:chat_id:thread_id`;
  `--failure-deliver local` silences failure notices only. `origin` snapshots the
  creating chat's thread id, so it breaks when that topic is deleted — see
  §`delivery_failed` above, and prefer an explicit target for topic chats.
- A job pinned to a provider via `--model/--provider` can fail with `[blocked_config]
  provider credential missing` while interactive turns on the same provider work:
  cron runs are the path to suspect first, and the fix is `hermes cron edit <id>
  --provider <p>` or `--pin` off, not a `/proc` hunt for the key.
- `cronjob(action='run')` fires in the background and reports back as its own
  message. For a `no_agent` watchdog the **passing** outcome is `silent (empty
  output)` — an empty result is the success case, not a failed fire. To exercise
  the alert path instead, plant a stale value in the state file before firing, then
  delete the state and let one run re-baseline so the bogus entry leaves no history.
