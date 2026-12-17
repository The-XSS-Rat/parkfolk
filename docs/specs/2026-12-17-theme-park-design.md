# Theme Park Tycoon (working title) — Design

Date: 2026-12-17
Status: draft for approval

## 1. Intent

An original theme-park building game in the spirit of the classic tycoon games,
played asynchronously with friends. Each turn is one in-game month. Players get
up to 24 real hours to build and manage their park; then a Python server
simulates the whole month — thousands of guests moving through the park,
reacting to path layout, theming, rides, prices and weather — and players come
back to see how their month went.

The fun is the daily check-in: "what happened in my park this month, and how do
I fix it?" Layout has to matter. A park with well-connected, well-themed paths
must clearly beat a park with the same rides and a bad layout.

The game is original: its own name, art, ride names and look. It does not copy
any existing game's assets, characters or presentation.

## 2. Goals

- **Large crowds:** a month can involve on the order of 100,000 guest visits per
  park, with up to ~5,000 guests in the park at peak.
- **Asynchronous, turn-based multiplayer:** anyone can host a game and invite
  friends with a link.
- **Turn rules:** a turn closes when every player has pressed "End month" or
  when 24 real hours have passed, whichever comes first. Then the month is
  simulated, however long that takes.
- **Layout, theming and weather drive the result:** guests route over the
  path network; theming raises mood; dead ends, long walks and dull stretches
  lower it; weather shifts demand between indoor and outdoor rides.
- **It looks good:** isometric, themed scenery sets, animated rides and
  guests. Never "programmer art" in a release build.
- **Engaging loop:** clear goals, rivalry with friends, monthly events and
  readable feedback on why the month went the way it did.
- **Testable by design:** server and client are separate systems with a
  written contract between them, so each can be tested with its own tools
  (pytest for the Python side, Playwright for the browser). This matters
  because a later, separate project will be a test-script recorder that walks
  the app and generates tests per layer.

## 3. Non-goals (for the first version)

- Real-time multiplayer or live co-op editing.
- A free-form roller coaster track editor (v1 uses prebuilt ride footprints;
  coasters come in a few fixed layouts). A track editor is a later feature.
- Native mobile apps. The browser client should work on desktop first.
- Payments, monetization, chat.
- Building the test-script recorder itself (separate later project).

## 4. Anti-goals (a failure even if it technically works)

- Guests that behave randomly, so path layout and theming don't visibly matter.
- A month simulation that takes so long that players wait hours after the
  turn closes. Target: a month for one park finishes in under ~2 minutes on one
  server core.
- A park that feels empty because the client only shows totals and charts.
- Missing a turn ruining a player's game. A missed turn means the park runs
  unchanged for that month, nothing worse.

## 5. Game design

### 5.1 Structure of a game

- A **host** creates a game, picks a scenario (map size, starting money, goal,
  number of months), and gets an invite link. Friends join with the link.
  The host starts the game when ready (2–8 players).
- **Each player runs their own park.** All parks sit in the same region: they
  share the weather and compete for the same pool of visitors each month.
- Everyone starts with the same empty plot and budget.

### 5.1a Game modes, progression, difficulty and clans (owner requests, 2026-12-17)

**One rule underneath everything: every park belongs to a team.** Players
join a team; a team has exactly one park; the server applies a team's
actions in arrival order, so team members never conflict.

| Mode | Teams | Players per team | Goal |
|---|---|---|---|
| **Solo** | 1 | 1 | reach the scenario goal |
| **Co-op** | 1 | 2–8 | reach the scenario goal together |
| **VS** | 2–8 | 1 | beat the others (best goal metric); everyone who reaches the goal also completes the scenario |
| **Clan VS** | 2–4 clans | 1–4 clan members | best clan park wins |

**Scenarios** are maps plus a challenge (goal metric, target, months,
weather modifier, terrain such as rivers and lakes). Each has four
**difficulties**: Easy, Normal, Hard, Expert. Difficulty changes start money,
visitor numbers, guest price tolerance, breakdown rates and the goal target.

**Unlocking challenges:** finishing a scenario at a difficulty unlocks the
next difficulty of that scenario; finishing it on Normal or harder unlocks
the next scenario. You can always replay anything you've unlocked, e.g. the
first map on Easy. Some scenarios are **clan challenges** — playable only by
clans (in Co-op with clan members or Clan VS) and unlocked by clan progress.

**Points and attraction unlocks:** playing earns **points** every month
(from guests and rating) and a bonus on completing a scenario (bigger on
harder difficulties). Points are spent on unlocking new attractions and
scenery sets. A starter set is always available. In a shared park,
everything unlocked by any team member (and by the team's clan) is
available.

**Clans:** a player can create a clan (name + short tag) or join one with a
clan invite code; one clan per player. Clans earn their own points from clan
games (co-op games where all players are in the same clan, and Clan VS) and
spend them on clan unlocks; clan progress unlocks clan challenges.

In-game research (section 5.6) is replaced by this account-level unlock
system for milestone 1.

### 5.2 A turn (one month)

During the 24-hour window a player can:

- Lay **paths** tile by tile (normal paths, queue lines, and later: bridges,
  tunnels, stairs on sloped land).
- Place **rides** (flat rides, a few fixed-layout coasters, water rides, dark
  rides), **shops and stalls** (food, drink, souvenirs, toilets, info kiosks),
  and **scenery** from themed sets (e.g. Jungle, Haunted, Sci-fi, Old Town).
- Set **prices** (park entry, each ride, each shop).
- Hire **staff** (handymen keep paths clean, mechanics prevent breakdowns,
  entertainers raise mood) and assign them to areas.
- Take **loans**, start **marketing campaigns**, and fund **research** that
  unlocks new rides and scenery.
- View rivals' parks as they were at the end of last month (read-only).

All changes are a draft until the player presses **End month**. They can undo
freely before that.

### 5.3 What the month result shows

- Visitors, income, expenses, profit, park rating, and position among rivals.
- **Heat maps** of crowding, litter and guest mood across the park.
- **Guest thoughts**, aggregated ("The queue for Jungle Drop is too long",
  "I'm lost", "This area looks amazing", "Too expensive").
- **Weather** for the month, day by day.
- **Events** that happened (ride breakdowns, a heatwave, a local festival).
- A **replay**: the park animated through the month with real sampled guest
  trips, which the player can scrub through by day and hour.

### 5.4 Why layout and theming matter (simulation rules)

- Guests pick their next goal (a ride, food, drink, toilet, a bench, leaving)
  from their needs and preferences, and walk there over the path network.
- **Walking distance** costs energy and mood. Dead ends and long loops hurt.
- **Crowding** on narrow paths and long queues lowers mood.
- **Theming**: each path tile gets a scenery score from nearby scenery. A
  consistent theme (one set within an area) scores higher than a mix. Walking
  through high-scoring areas raises mood; queues in themed areas feel shorter.
- **Signage**: without info kiosks or signs, guests sometimes take wrong turns
  in large parks ("I'm lost").
- **Weather**: rain drives guests to covered rides and shops, lowers outdoor
  ride demand, and sells umbrellas. Heat sells drinks and boosts water rides.
- **Cleanliness and breakdowns** depend on staff.
- **Park rating** (0–1000) combines mood, cleanliness, ride variety,
  excitement and value for money. It drives next month's share of visitors.

### 5.5 Competition between parks

- Each month the region generates a visitor pool from season and weather.
- The pool is split between parks by attractiveness: rating, ride variety,
  prices, marketing and reputation (a moving average of past ratings).
- So a rival's great month takes some of your visitors. That is the
  multiplayer tension.

### 5.6 Goals and progression

- Each scenario has a win goal, e.g. "highest park value after 12 months" or
  "first to reach 1,500 guests and rating 700".
- A leaderboard is visible all game.
- Research unlocks new rides and scenery sets over time, so each month has
  something new to try.
- Random monthly events (festival, heatwave, inspection) give each turn a
  fresh problem to react to.

## 6. Architecture

Two separate systems, plus a shared contract.

```
/server     Python: API, game rules, simulation, background worker
/client     TypeScript + HTML5: renderer, build tools, UI
/contracts  OpenAPI schema; client types are generated from it
/assets     sprite sheets (placeholder set first, the owner's art later)
```

### 6.1 Server (Python)

- **Python 3.12, FastAPI** for the HTTP API; **WebSocket** channel to tell
  clients when a month result is ready.
- **Database:** PostgreSQL in production, SQLite for local development, via
  SQLAlchemy. Stores users, games, players, park states, turn submissions and
  month results.
- **Worker:** a separate process that runs month simulations. It picks up jobs
  from a database-backed job table (no Redis needed at first). Jobs for
  different parks run in parallel processes.
- **Deadline scheduler:** checks open turns and closes any whose 24 hours have
  passed.
- **Accounts:** simple username + password sign-in, sessions in a cookie.
  Invite links carry a single-use-per-player token.

### 6.2 Turn lifecycle

1. Turn opens. Each player has a draft park state.
2. Player sends build/manage actions; the server validates each one (money,
   placement rules) and updates the draft.
3. Player presses End month → their draft is locked.
4. When all players have locked, or the deadline passes, the turn closes.
   Players who didn't lock keep their park unchanged from last month (their
   unlocked draft changes are discarded — **builder's call whether to keep
   them instead**).
5. Region step: weather and visitor pool for the month; visitors split
   between parks.
6. One simulation job per park runs in parallel.
7. When all jobs finish, results are stored, the next turn opens, and clients
   are notified.

### 6.3 Simulation

- **Deterministic:** each month uses a seed derived from game id + month
  number. Same inputs → same outputs. Needed for fairness, debugging, replays
  and tests.
- **Time step:** park open 09:00–21:00 in-game; one tick = one in-game minute;
  30 days ≈ 21,600 ticks.
- **Guests as arrays (numpy),** not Python objects: position, goal, needs,
  mood, money, energy, theme preference, etc.
- **Routing via shared flow fields:** for each destination (each ride
  entrance, shop, exit) the server precomputes a distance map over the path
  graph once per month. Each guest just steps toward lower distance. This is
  what makes thousands of guests affordable.
- **Queues** are modeled per ride as counters with capacity and cycle time.
- **Output per park:** totals and finances; hourly heat maps (crowding,
  litter, mood); aggregated guest thoughts; events; and a **sample of guest
  trajectories** (~200 guests per day, positions per tick) for the replay.
- **Performance target:** under ~2 minutes per park per month on one core, at
  ~5,000 peak guests. If the full tick loop can't hit that, the builder may
  reduce tick resolution off-peak or simulate non-sampled guests more
  coarsely, as long as layout effects stay visible.

### 6.4 Client (TypeScript + HTML5)

- **Vite + TypeScript + PixiJS** (WebGL) isometric renderer.
- **Isometric 2:1 tiles, 64×32 px base**, with height levels for sloped
  terrain. Four camera rotations are a later feature (they multiply art work).
- **Screens:** sign in; lobby (my games, host, join); park view (build mode,
  manage panels, month result, replay); rivals view.
- **Replay player:** animates sampled guest trajectories over the park, plus
  extra "filler" guests drawn from the heat maps so busy areas look busy.
- Talks to the server only through the OpenAPI contract and the WebSocket.

### 6.5 Art pipeline

- One sprite-sheet format: **texture atlas PNG + JSON** in the format PixiJS
  loads directly (TexturePacker-compatible), with a naming convention like
  `ride/jungle_drop/idle_0`, `scenery/haunted/tree_02`, `guest/walk_se_3`.
- Each object has a small definition file: footprint in tiles, entrance and
  exit tiles, theme set, anchor point, animation frames.
- **Placeholder art first:** a clean, shaded isometric set made for the game
  so everything is playable and reasonably good-looking. The owner's own
  sprites replace it by dropping in atlases that follow the same convention.
- The owner's sprites don't exist yet / their format is unknown. If they turn
  out not to be 2:1 isometric at 64×32, the base tile size is the one thing to
  revisit early.

### 6.6 Testability (for the later test-recorder project)

- Server and client are separate deployables with a versioned API contract.
- Every interactive client element gets a stable `data-testid`.
- **Canvas actions are semantic commands.** Everything a player does on the
  WebGL canvas goes through one command layer ("place ride jungle_drop at tile
  12,7", "lay path from 3,4 to 3,9"), never raw click handling scattered
  through the code. In test builds, a `window.__game` test API exposes those
  commands, the current game state, and tile↔screen position conversion, so
  Playwright (and the later recorder) can act on and record meaningful game
  actions instead of pixel coordinates. The test API is stripped from
  production builds. *(My call.)*
- Server has pytest unit tests for rules and simulation, and API tests.
- Client has Playwright end-to-end tests for the main flows (sign in, host,
  join by invite, place a path and ride, end month, view result).
- A **test-only** server switch to close a turn immediately and run the
  simulation with small guest counts, so end-to-end tests finish in seconds.
  Disabled in production.

## 7. Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| **Separate parks in a shared region** (each player has their own park; shared weather and visitor pool) | No edit conflicts; built-in rivalry; async turns are simple | **Chosen** |
| One shared park, co-owned | Cooperative, but players can make conflicting edits in one turn; needs land ownership rules | Rejected for v1 |
| Per-guest Python objects with individual pathfinding | Simplest to write; far too slow for 100k visits a month | Rejected |
| **numpy arrays + shared flow fields** | Fast enough in Python; more careful code | **Chosen** |
| Purely statistical simulation (no individual guests) | Very fast; but layout effects get fuzzy and the replay has nothing real to show | Rejected |
| Stream every guest position to the client | Huge payloads | Rejected; send results + sampled trips instead |

## 8. Decided by the owner

- Python server; TypeScript/JavaScript/HTML5 browser clients; separate parts.
- Anyone can host and invite friends.
- Asynchronous turns: 24 real hours per turn = one in-game month; the turn
  ends early if everyone is done; the full month is simulated in between.
- Large crowds; layout, path connections, theming and weather all matter.
- Good-looking graphics using the owner's own sprites.
- Gameplay must be engaging.
- Separate parks per player (agreed to the proposed design).

## 9. My calls (owner can override)

- FastAPI, PostgreSQL/SQLite, SQLAlchemy, DB-backed job queue.
- Vite + PixiJS client; 64×32 isometric tiles; one camera angle at first.
- Username/password accounts; invite links.
- Fixed-layout coasters in v1, no track editor.
- Missed turn = park runs unchanged.
- 2–8 players per game.
- Placeholder art set until the owner's sprites exist.

### Decided after the builder check (owner asked to proceed without questions; these are my recommended picks and can be revisited)

- **Scope:** Section 10 is milestone 1, a technical vertical slice. A playable
  release for friends (goals, events, release-quality art) is milestone 2.
  Milestone 1 still includes scenario goal + leaderboard + basic monthly
  events where cheap, because they make the loop testable.
- **Notifications:** email. Sign-up asks for an email address. Milestone 1
  ships a notification interface with a dev backend that writes emails to the
  server log / an outbox table; a real email provider is plugged in later.
- **Audience:** private server for the owner and friends to start; designed so
  workers can scale out later. Basic rate limiting on auth endpoints only.

### Balance calls made while building the simulation (2026-12-17, owner to review)

These came from running the simulation, not from the owner. All numbers live
in `server/parkgame/catalog.py`, `progression.py` and `region.py`.

- **Visitors per park are capped by park size and quality:**
  `(120 + 180 × rides) × (0.5 + rating/1000)` a day, rides counted up to 15.
  Without this, a solo three-ride park drew the whole region (~1,500 a day).
  More parks in a region also grow the region's pool (× 0.75 per park, at
  least × 1), so VS players compete without starving each other.
- **Money scale:** a guest is worth roughly $15 net. Rides cost $100k
  (carousel) to $640k (timber coaster). Monthly upkeep is 6% of a ride's
  price. Each guest costs $6 in running costs, and shops spend 40% of their
  takings on stock. Start money is $600k (normal) and the maximum loan is $1M.
  Pacing target: after the first few months, one new ride a month.
- **Scenario goals** come from a simple greedy player over 12 months
  (normal difficulty). It finished at about $5.7M with starter rides and $8M
  with everything unlocked, and its best single month had about 46k guests.
  Goals: meadow $5M park value, riverside 45k guests in one month, festival
  (clan) $10M. Points per month are now `guests/5000 + rating/100` (about 16
  a month), so one 12-month game earns about 200 points plus the completion
  bonus. That is enough for two or three unlocks. Difficulty scales these targets as before.
  Real play-testing should retune them.
- **Guest behaviour tuning:** guests walk two tiles a minute. A ride's queue
  holds `capacity + 10 + 6 × queue tiles` guests. "Nothing to do" means a guest
  left after fewer than two rides. Thoughts about lasting conditions
  (crowded, dirty, scenery, rain) build up with exposure, so they are not
  triggered by a single tile.
- **Performance:** one park-month at 3,000 guests a day (90,000 guests)
  simulates in about 9 s on this machine; the target was under 120 s.

## 10. First version (vertical slice)

Two or more players can: sign up, host, invite, join; lay paths and queues;
place ~5 rides, ~5 shop/stall types and 2 scenery sets; set prices; hire
handymen and mechanics; end the month; see results, heat maps, guest thoughts,
weather and a replay; see the leaderboard. Weather, regional visitor split,
and deterministic simulation all work end to end, with pytest and Playwright
coverage of the main flows.

## 11. Left to the builder

- Exact formulas and balance numbers (mood, rating, prices, visitor pool).
- Database schema details and API endpoint shapes (within the contract).
- UI layout and styling details.
- How the placeholder art is produced.
- Deployment target and hosting.
