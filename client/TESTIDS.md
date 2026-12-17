# Parkfolk client: test hooks

Every interactive element has a stable `data-testid`. `{x}` is a placeholder: an item or unlock key,
a mode, a scenario, a difficulty, or an id. ★ marks the ids the plan requires.

## Test API (dev builds, or any build made with `VITE_TEST_API=1`)

```ts
window.__game = {
  state(): { game: GameDetail | null; park: ParkState | null };
  run(action: Action): Promise<ParkState>;      // the same command layer the UI uses; rejects on 4xx
  tileToScreen(x, y): { x, y };                  // tile centre in page (viewport) pixels, ready for page.mouse
  screenToTile(px, py): { x, y };
  waitIdle(): Promise<void>;                     // nothing in flight and a fresh frame drawn
  debug(): Record<string, unknown>;              // extra introspection, not part of the contract
}
```

## Screens
`screen-loading`, `screen-auth`, `screen-lobby`, `screen-gamelobby`, `screen-park`, `screen-profile`, `screen-clan`

## Auth
`auth-form`, `auth-mode-login`, `auth-mode-register`, ★`auth-username`, `auth-email` (shown in register mode),
`auth-password`, `auth-submit`, `auth-login`, ★`auth-register`, `auth-error`, `auth-notice`

## Nav bar (lobby, profile, clan)
`nav-home`, `nav-profile`, `nav-clan`, `nav-username`, `nav-points`, `nav-logout`

## Lobby
- Host form: `lobby-host-form`, ★`lobby-host-name`, `lobby-mode-{solo|coop|vs|clan_vs}` (★`lobby-mode-coop`),
  `lobby-scenarios`, `lobby-scenario-{key}` (disabled while locked), `lobby-scenario-{key}-requirement`,
  `lobby-difficulty-{easy|normal|hard|expert}`, `lobby-host-months`, `lobby-host-hours`, ★`lobby-host-submit`, `lobby-host-error`.
  Mode, scenario and difficulty buttons carry `aria-pressed="true"` when selected.
- Join: `lobby-join-form`, ★`lobby-join-code`, ★`lobby-join-submit`, `lobby-join-error`
- My games: `lobby-games`, `lobby-game-{gameId}`, `game-host-{gameId}` (host username)

## Game lobby
`gamelobby-name`, `gamelobby-mode`, `gamelobby-scenario`, `gamelobby-invite-code`, `gamelobby-invite-link`,
`gamelobby-copy`, `gamelobby-players`, `gamelobby-player-{playerId}`, ★`game-start` (host only), `gamelobby-waiting`, `gamelobby-back`

## Park view
- World: `world` (host div), `world-canvas`, `world-hint` (placement feedback)
- HUD: `hud`, `hud-back`, `hud-game-name`, `hud-mode`, `hud-month`, `hud-money`, `hud-rating`, `hud-deadline`,
  `hud-results`, ★`hud-end-month`, `hud-goal`, `hud-goal-progress`, `hud-goal-bar` (`data-pct`), `hud-points`,
  `hud-players`, `hud-player-{playerId}`, `hud-rivals`, `hud-rival-{parkId}`
- Rival view: `rival-banner`, `rival-name`, `rival-exit`
- First-game tutorial: `tutorial`, `tutorial-skip`, `tutorial-step-{path|ride|shop|staff|end}` (each has `data-done="true|false"`). Skipping stores `parkfolk.tutorial.done=1` in localStorage; set that key before the page loads to keep the coach out of a test.
- Build palette: `build-palette`, `build-tab-{paths|rides|shops|scenery}`, `build-items`, `build-readonly`,
  `build-item-path`, `build-item-queue`, `build-item-bulldoze`, `build-theme-{garden|jungle|haunted}`,
  `build-item-{itemKey}` (locked items carry `data-locked="true"` and are disabled), `build-item-{itemKey}-unlock` (lock and cost label)
- Manage: `manage-toggle`, `manage-panel`, `manage-money`, `manage-entry-price`, `manage-entry-price-save`,
  `manage-staff-{role}`, `manage-staff-{role}-count`, `manage-staff-{role}-minus`, `manage-staff-{role}-plus`,
  `manage-loan`, `manage-loan-amount`, `manage-loan-borrow`, `manage-loan-repay`
- Selected object: `object-panel`, `object-name`, `object-price`, `object-price-save`, `object-last-month`, `object-remove`, `object-close`
- Heat maps: `heatbar`, `heat-off`, `heat-crowd`, `heat-litter`, `heat-mood`, `heat-hour`, `heat-hour-label`
- Replay: `replay-panel`, ★`replay-play` (`data-playing`), ★`replay-day` (range), `replay-day-label`, `replay-time` (range),
  `replay-clock`, `replay-speed-1`, `replay-speed-4`, `replay-speed-16`, `replay-guests`, `replay-weather`, `replay-close`

## Results modal
★`results-modal`, `results-backdrop`, `results-close`, `results-prev`, `results-next`, ★`results-guests`, `results-income`,
`results-expenses`, `results-profit`, `results-rating`, `results-park-value`, `results-share`, `results-points`,
`results-goal`, `results-outcome`, `results-points-awarded`, `results-finance`, `results-weather`, `results-event`,
`results-thoughts`, `results-rides`, `results-leaderboard`, `results-leaderboard-clan-{parkId}`, `results-heatmap`,
`results-replay`, `results-continue`

## Profile
`profile-points`, `profile-clan`, `profile-unlocks`, `profile-unlock-{key}` (`data-owned`), `profile-unlock-{key}-buy`, `profile-completed`

## Clan
- No clan: `clan-create-form`, `clan-create-name`, `clan-create-tag`, `clan-create-submit`, `clan-join-form`, `clan-join-code`, `clan-join-submit`
- In a clan: `clan-tag`, `clan-name`, `clan-points`, `clan-invite-code`, `clan-copy-code`, `clan-members`, `clan-member-{userId}`,
  `clan-unlocks`, `clan-unlock-{key}` (`data-owned`), `clan-unlock-{key}-buy` (leader only), `clan-completed`,
  `clan-leave`, `clan-leave-confirm`, `clan-leave-cancel`

## Toasts
`toasts` (container), `toast-{info|good|warn|error}`
