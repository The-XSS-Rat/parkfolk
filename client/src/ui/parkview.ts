import { takePendingResults, exitRival } from '../game/session';
import { item, on, set, shownPark, state } from '../game/state';
import { ToolController } from '../game/tools';
import { thumbnail } from '../render/thumbs';
import { World } from '../render/world';
import { mountBuild } from './build';
import { h } from './dom';
import { mountHeatBar } from './heatbar';
import { mountHud } from './hud';
import { mountManage } from './manage';
import { mountObjectPanel } from './objectpanel';
import { ReplayController } from './replay';
import { closeResults, showResults } from './results';
import { mountTutorial } from './tutorial';

// The in-game screen: isometric world + DOM overlay panels.

export interface ParkViewHandle {
  world: World;
  replay: ReplayController;
}

let active: ParkViewHandle | null = null;
let ready: Promise<ParkViewHandle> | null = null;

export function activeParkView(): ParkViewHandle | null {
  return active;
}

/** Resolves once the world has initialised (or null if no park view is mounted). */
export function parkViewReady(): Promise<ParkViewHandle | null> {
  return ready ?? Promise.resolve(null);
}

export function mountParkView(root: HTMLElement): () => void {
  const worldHost = h('div', { class: 'world-host', testid: 'world' });
  const topHost = h('div', { class: 'ui-top' });
  const leftHost = h('div', { class: 'ui-left' });
  const rightHost = h('div', { class: 'ui-right' });
  const bottomHost = h('div', { class: 'ui-bottom' });
  const rivalBanner = h('div', { class: 'rival-banner', testid: 'rival-banner', hidden: true });
  const hint = h('div', { class: 'world-hint', testid: 'world-hint', hidden: true });
  const loading = h('div', { class: 'world-loading' }, 'Raising the big top…');
  const screen = h('div', { class: 'screen park-screen', testid: 'screen-park' }, worldHost, loading, h('div', { class: 'ui-layer' }, topHost, leftHost, rightHost, bottomHost, rivalBanner), hint);
  root.append(screen);

  let disposed = false;
  const cleanups: (() => void)[] = [];
  cleanups.push(mountHud(topHost));
  // move the HUD side column into the right host
  const side = topHost.querySelector('.hud-side');
  if (side) rightHost.append(side);

  const renderRival = () => {
    const r = state.rival;
    rivalBanner.hidden = !r;
    rivalBanner.replaceChildren();
    if (r) {
      rivalBanner.append(
        h('span', {}, '👀 Viewing ', h('strong', { testid: 'rival-name' }, r.name), ' — read-only (their last committed month)'),
        h('button', { class: 'btn btn-small btn-primary', testid: 'rival-exit', onclick: exitRival }, 'Back to my park'),
      );
    }
  };
  renderRival();
  cleanups.push(on('rival', renderRival));

  ready = World.create(worldHost, item).then((world) => {
    const replay = new ReplayController(world, bottomHost);
    const handle = { world, replay };
    if (disposed) {
      world.destroy();
      return handle;
    }
    loading.remove();
    active = handle;
    const entrance = () => state.catalog?.map.entrance ?? [20, 39];

    const syncPark = () => {
      const p = shownPark();
      if (p) world.setPark(p, item, entrance());
      syncHeat();
    };
    const syncHeat = () => {
      world.heat.draw(state.rival ? null : state.park, state.result, state.heat.mode, state.heat.hour);
    };
    syncPark();

    const tools = new ToolController(world, (text, ok, at) => {
      hint.hidden = !text || !at;
      if (!text || !at) return;
      hint.textContent = text;
      hint.classList.toggle('bad', !ok);
      hint.style.left = `${at.x + 16}px`;
      hint.style.top = `${at.y + 18}px`;
    });

    const openResults = () =>
      showResults({
        onReplay: () => void replay.open(1),
        onHeat: () => set('heat', { ...state.heat, mode: state.heat.mode === 'off' ? 'crowd' : state.heat.mode }),
      });

    cleanups.push(mountBuild(leftHost, (k) => thumbnail(world, k)));
    cleanups.push(mountManage(rightHost));
    cleanups.push(mountObjectPanel(rightHost));
    cleanups.push(mountHeatBar(bottomHost));
    cleanups.push(mountTutorial(leftHost));
    cleanups.push(
      on('park', syncPark),
      on('rival', syncPark),
      on('result', syncHeat),
      on('heat', syncHeat),
      on('selected', () => world.objects.select(state.selected)),
      on('show-results', () => {
        if (replay.active) return;
        openResults();
      }),
      on('replay', () => {
        if (!state.replayActive && replay.active) replay.close();
      }),
      () => tools.destroy(),
      () => replay.close(),
    );
    if (takePendingResults() && state.result) openResults();
    return handle;
  });

  return () => {
    disposed = true;
    closeResults();
    cleanups.forEach((c) => c());
    if (active) active.world.destroy();
    active = null;
    ready = null;
    screen.remove();
  };
}
