# Parkfolk (working title)

An original, asynchronous multiplayer theme-park building game.

- **Turns:** each turn is one in-game month. Players get up to 24 real hours to build, then the Python server simulates the whole month of guest traffic. The turn ends sooner if every player presses **End month**.
- **What decides the result:** where you put rides, how your paths connect, theming, prices and the weather.
- **Modes:** solo, co-op (several players share one park), VS (one park each) and clan VS (clans compete).
- **Progression:** playing earns points. Points unlock new rides and scenery sets. Finishing a map unlocks its next difficulty and then the next map.
- **First game:** a short coach card in solo and co-op walks new players through paths, a ride, a shop, a handyman and the first month. It can be skipped.

> **Testing practice target.** This repository deliberately contains a few seeded bugs and real performance problems that only show at scale. The bundled tests pass; the bugs sit where they don't look. Write your own server tests and Playwright specs to find them. They are not listed here.

The design is in [docs/specs/2026-12-17-theme-park-design.md](docs/specs/2026-12-17-theme-park-design.md). The build plan and the client/server contract are in [docs/superpowers/plans/2026-12-17-milestone-1.md](docs/superpowers/plans/2026-12-17-milestone-1.md).

## Screenshots

| Building the park | Watching the month replay |
|---|---|
| ![Park](docs/screenshots/park.png) | ![Replay](docs/screenshots/replay.png) |
| **Month results** | **Lobby** |
| ![Results](docs/screenshots/results.png) | ![Lobby](docs/screenshots/lobby.png) |

The screenshots come from `client/shots/screenshots.spec.ts`. To take them again, build the client with `VITE_TEST_API=1`, start the server in test mode, then run
`cd client && E2E_BASE_URL=http://127.0.0.1:8000 npx playwright test -c shots/shots.config.ts`.

## Layout

| Folder | What it is |
|---|---|
| `server/` | Python 3.12+ (FastAPI, SQLAlchemy, numpy). Holds game state and turns, runs the guest simulation, and serves the REST and WebSocket API under `/api`. |
| `client/` | Browser client: TypeScript, Vite and PixiJS 8. Isometric park view, lobby, results, replays, profile and clans. |
| `contracts/openapi.json` | The API contract, exported from the server. |
| `assets/tools/` | The generator for the placeholder art. It writes the atlas to `client/public/assets/`. |
| `docs/` | Design and plan. |
| `perf/jmeter/` | JMeter load and soak plans for the API. |

## Run it locally

**Server:**

```bash
cd server && python3 -m venv .venv && .venv/bin/pip install -e '.[test]'
```

```bash
cd server && .venv/bin/python run.py
```

The server listens on `http://127.0.0.1:8000` and stores its data in `server/data/parkgame.db`. If `client/dist` exists, it serves the built client too, so the whole game is at that one address.

**Client:**

```bash
cd client && npm install && npm run build
```

For development with hot reload, run `npm run dev` in `client/` and open `http://127.0.0.1:5173`. Vite passes `/api` and the WebSocket through to the server on port 8000.

**Settings.** The server reads these environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `PARKGAME_DATABASE_URL` | SQLite file in `server/data/` | Any SQLAlchemy URL. Use PostgreSQL in production. |
| `PARKGAME_TURN_HOURS` | `24` | Default turn length for new games. |
| `PARKGAME_SIM_DAYS` | `30` | Days simulated per month. Lower it for quick local testing. |
| `PARKGAME_VISITOR_SCALE` | `1.0` | Scales crowd sizes. |
| `PARKGAME_EMBEDDED_WORKER` | on | Runs the month simulation in a thread inside the web process. Turn it off and run `python -m parkgame.worker` to use separate workers. |
| `PARKGAME_TEST_MODE` | off | Turns on the `/api/test/*` helpers: force a turn closed, grant points, read sent mail. **Never enable this on a public server.** |
| `PARKGAME_SECURE_COOKIES` | off | Turn on when serving over HTTPS. |
| `PARKGAME_HOST` / `PARKGAME_PORT` | `127.0.0.1` / `8000` | Where `run.py` listens. |

## Tests

Each layer is tested with its own tools, so a later test recorder can target each one separately.

**Server unit and API tests (pytest):**

```bash
cd server && .venv/bin/python -m pytest -q
```

**Crowd benchmark** (90,000 guests over 30 days, on a sample park):

```bash
cd server && .venv/bin/python bench_sim.py 3000
```

**Client type check and unit tests:**

```bash
cd client && npx tsc --noEmit && npx vitest run
```

**Browser tests against a mocked API** (start `npm run dev` first):

```bash
cd client && npx playwright test --project=mock
```

**Browser tests against the real server.** Build the client with the browser test hooks turned on, then start the server in test mode with short months:

```bash
cd client && VITE_TEST_API=1 npm run build
```

```bash
cd server && PARKGAME_TEST_MODE=1 PARKGAME_SIM_DAYS=2 .venv/bin/python run.py
```

```bash
cd client && E2E_BASE_URL=http://127.0.0.1:8000 npx playwright test --project=server
```

**Test hooks in the browser:**

- `window.__game` runs actions through the same command layer as the UI. It can also read state, convert between tiles and screen pixels, and wait until the game is idle.
- Every control has a `data-testid`. They are listed in [client/TESTIDS.md](client/TESTIDS.md).

**Performance (JMeter):** load and soak plans for the server API are in [perf/jmeter/](perf/jmeter/README.md). Seed users first, and run them only against your own server.

## Art

The sprites in `client/public/assets/` are generated placeholders. To regenerate them, run `assets/tools/make_art.py`.

To use your own sprites, replace `park.png` and `park.json` (a standard PixiJS/TexturePacker atlas) and keep the frame names in `manifest.json`. A frame missing from the atlas is drawn as a placeholder, so you can swap sprites in a few at a time.

## Balance

`cd server && PYTHONPATH=. .venv/bin/python -m parkgame.balance --difficulty normal` plays a scripted bot through a scenario and prints each month's money, guests and rating, so you can check how a change to the numbers plays out.

## License

MIT. See [LICENSE](LICENSE).
