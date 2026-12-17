# JMeter performance plans

Load and soak plans for the Parkfolk server API, for Apache JMeter 5.6 or newer. They have not been run by
anyone yet: treat the default numbers as starting points and tune them for your machine.

## Before you start

- **Run against your own server only.** Some plans call the test-mode helpers, so the server must run with
  `PARKGAME_TEST_MODE=1`. Never turn that on for a server other people can reach.
- Start the server the same way every time and write the settings down with your results. The cost of a month
  depends heavily on `PARKGAME_SIM_DAYS` and `PARKGAME_VISITOR_SCALE`:

  ```bash
  cd server && PARKGAME_TEST_MODE=1 .venv/bin/python run.py
  ```

- Use a fresh database for comparable runs (delete `server/data/parkgame.db` with the server stopped).
- Plans that build a full park (04, 05, 07) need the `easy` or `normal` difficulty for the start money.

## Step 1: seed users (once per database)

The server allows only 30 sign-ups and 10 logins per minute from one IP. So the plans never log in: `00-seed-users.jmx`
registers users slowly, one every 2.5 s, and writes their session tokens to `data/sessions.csv`. All other plans
read that file. Sessions don't expire, so the file stays good until you reset the database.

```bash
jmeter -n -t 00-seed-users.jmx -Jusers=60
```

60 users take about 2.5 minutes. Seed at least as many users as the largest thread count you plan to use.
`data/sessions.csv` holds live session tokens. It is git-ignored: keep it that way.

## Step 2: run a plan

```bash
jmeter -n -t 01-read-mix.jmx -l results/01.jtl -e -o results/01-report
```

`-e -o` writes an HTML dashboard; the output folder must not exist yet. `results/` is git-ignored.

| Plan | What it loads | Main numbers to watch |
|---|---|---|
| `00-seed-users.jmx` | Sign-ups (setup, not a test) | — |
| `01-read-mix.jmx` | Health, catalog, scenarios, profile, games list, one game, its park | Baseline read latency and throughput |
| `02-lobby-growth.jmx` | Users keep creating games and reading their games list | `GET /api/games` latency over time |
| `03-park-editing.jmx` | Reset, build, scenery, prices, staff, remove, one invalid edit (expects 422) | Write latency; the `Edit session` transaction |
| `04-month-simulation.jmx` | New solo game, full park, play several months | `Month: end turn until results are ready` |
| `05-results-replay.jmx` | Results and day replays of months already played | Results and replay latency |
| `06-multiplayer-turns.jmx` | Host creates a VS or co-op game, guest joins, both play months | Join/start and the month transaction with two parks |
| `07-soak-history.jmx` | One hour of players adding months while others browse the lobby | Lobby latency in the first vs the last ten minutes |
| `08-auth-limits.jmx` | Login and sign-up bursts; every answer must be 200 or 429 | Errors (there should be none). Locks logins from your IP for a minute: run it alone |

## Settings

Every plan reads JMeter properties, so you change them on the command line with `-Jname=value`:

| Property | Default | Used by |
|---|---|---|
| `host` / `port` / `protocol` | `127.0.0.1` / `8000` / `http` | all |
| `threads`, `rampup` (s), `duration` (s) | differ per plan | 01–06, 08 |
| `players`, `watchers` | `6`, `20` | 07 |
| `sessions_csv` | `data/sessions.csv` | all but 00 |
| `users`, `user_prefix`, `user_password`, `register_gap_ms`, `append`, `points` | `60`, `perf`, `perf-pass-123`, `2500`, `false`, `0` | 00 (`points` > 0 grants unlock points through the test helper) |
| `months` | 3 (04), 2 (06), 24 (07), 12 elsewhere | how many months a game is played / allowed |
| `history_months` | `3` (minimum 1) | 05 |
| `scenario`, `difficulty` | `meadow`, `easy` | games the plans create |
| `mp_mode` | `vs` (or `coop`) | 06 |
| `sim_days` | `30`; set it to the server's `PARKGAME_SIM_DAYS` | replay days in 04–06 |
| `poll_ms`, `max_polls` | `500`, `600` | waiting for a month's results |
| `max_games_per_user`, `list_reads` | `400`, `5` | 02 |
| `think_ms`, `think_range_ms` | `300`, `700` | think time between requests |
| `sla_read_ms`, `sla_write_ms` | `500`, `1500` | duration assertions, which mark slow requests as failures |
| `timeout_ms` | `120000` | response timeout |

Example: a heavier simulation run that also saves the game count in plan 02:

```bash
jmeter -n -t 04-month-simulation.jmx -Jthreads=8 -Jmonths=6 -Jduration=1800 -l results/04.jtl
jmeter -n -t 02-lobby-growth.jmx -Jsample_variables=games_count -l results/02.jtl
```

## How the plans work

- **Users.** Each thread takes a row from `data/sessions.csv` and sends `Cookie: session=<token>`. Plans that keep
  state per thread (a game, a growing list of games) pin the user they got on the first iteration.
- **Months run in the background.** End-turn queues the month and returns at once, and the worker simulates it.
  So the plans poll `GET /api/games/{id}` until `last_result_month` catches up. The month transaction includes the
  polling pauses, so it measures wall-clock time to results, accurate to about `poll_ms`.
- **Multiplayer pairs.** Plan 06 reads two rows per iteration from the same file, one for the host and one for
  the guest.
- **Expected failures.** Plan 03 sends one invalid edit and asserts the 422. Plan 08 accepts 429. Anything else
  counted as an error is worth a look.

## Changing the plans

The `.jmx` files are generated by [tools/build_plans.py](tools/build_plans.py) (Python standard library only).
The full park layout comes from [tools/big_build.json](tools/big_build.json). Edit the script and regenerate:

```bash
python3 perf/jmeter/tools/build_plans.py
```

You can also edit a plan in the JMeter GUI. Running the script again overwrites GUI edits.
