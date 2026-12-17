import { inflightRequests, type Action, type GameDetail, type ParkState } from './api';
import { pendingCommands, run } from './game/commands';
import { sessionBusy } from './game/session';
import { state } from './game/state';
import { activeParkView, parkViewReady } from './ui/parkview';

// window.__game — a stable hook for automated tests (dev builds, or VITE_TEST_API=1).

export interface TestApi {
  state(): { game: GameDetail | null; park: ParkState | null };
  run(action: Action): Promise<ParkState>;
  /** Centre of tile (x, y) in page (viewport) pixels — ready for page.mouse. */
  tileToScreen(x: number, y: number): { x: number; y: number };
  /** Tile under a page (viewport) pixel. */
  screenToTile(px: number, py: number): { x: number; y: number };
  /** Resolves when no requests/commands are in flight and the world has drawn a fresh frame. */
  waitIdle(): Promise<void>;
  /** Extra introspection (not part of the minimal contract). */
  debug(): Record<string, unknown>;
}

declare global {
  interface Window {
    __game?: TestApi;
  }
}

const nextFrame = () => new Promise<void>((r) => requestAnimationFrame(() => r()));
const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

function busy(): boolean {
  return inflightRequests() > 0 || pendingCommands() > 0 || sessionBusy();
}

export function testApiEnabled(): boolean {
  return import.meta.env.MODE !== 'production' || import.meta.env.VITE_TEST_API === '1';
}

export function installTestApi(): void {
  if (!testApiEnabled()) return;
  const world = () => {
    const v = activeParkView();
    if (!v) throw new Error('No park view is open');
    return v.world;
  };
  window.__game = {
    state: () => ({ game: state.game, park: state.park }),
    run: (action) => run(action),
    tileToScreen: (x, y) => world().tileToPage(x, y),
    screenToTile: (px, py) => world().pageToTile(px, py),
    async waitIdle() {
      const deadline = Date.now() + 15_000;
      let quiet = 0;
      while (Date.now() < deadline) {
        if (busy()) quiet = 0;
        else if (++quiet >= 3) break;
        await sleep(30);
      }
      await parkViewReady();
      await nextFrame();
      await nextFrame();
    },
    debug: () => {
      const v = activeParkView();
      return {
        tool: state.tool,
        selected: state.selected,
        rival: state.rival?.parkId ?? null,
        replayActive: state.replayActive,
        replay: v?.replay.active ? v.replay.state : null,
        atlas: v?.world.art.atlasLoaded ?? false,
        heat: state.heat,
        resultMonth: state.result?.month ?? null,
      };
    },
  };
}
