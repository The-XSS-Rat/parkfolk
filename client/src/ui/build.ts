import type { CatalogItem, ItemKind } from '../api';
import { setTool } from '../game/tools';
import { canEdit, on, state, type Tool } from '../game/state';
import { clear, h, money } from './dom';
import { toast } from './toast';

// Build palette: Paths / Rides / Shops / Scenery (grouped by theme). Only ParkState.available is
// buildable; everything else shows dimmed with a lock and its unlock cost.

type Tab = 'paths' | 'rides' | 'shops' | 'scenery';
const TABS: { key: Tab; label: string; icon: string }[] = [
  { key: 'paths', label: 'Paths', icon: '🟫' },
  { key: 'rides', label: 'Rides', icon: '🎡' },
  { key: 'shops', label: 'Shops', icon: '🍔' },
  { key: 'scenery', label: 'Scenery', icon: '🌳' },
];
const KIND_OF: Record<Exclude<Tab, 'paths'>, ItemKind> = { rides: 'ride', shops: 'shop', scenery: 'scenery' };
const THEMES = ['Garden', 'Jungle', 'Haunted'];

export function themeOf(it: CatalogItem): string {
  if (!it.theme) return 'Garden';
  return it.theme[0].toUpperCase() + it.theme.slice(1);
}

/** The unlock offer (from my profile) that contains this item, if any. */
export function unlockFor(key: string): { name: string; cost: number; key: string } | null {
  const offer = state.profile?.unlock_shop.find((o) => o.items.includes(key) || o.key === key);
  return offer ? { name: offer.name, cost: offer.cost, key: offer.key } : null;
}

export function isAvailable(key: string): boolean {
  const avail = state.park?.available;
  return !avail || avail.includes(key);
}

function toolEq(a: Tool, b: Tool): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

export function mountBuild(host: HTMLElement, thumb: (frameKey: string) => Promise<string>): () => void {
  let tab: Tab = 'paths';
  const tabs = h('div', { class: 'build-tabs', role: 'tablist' });
  const items = h('div', { class: 'build-items', testid: 'build-items' });
  const panel = h('div', { class: 'panel build', testid: 'build-palette' }, tabs, items);
  host.append(panel);

  function toolButton(tool: Tool, id: string, label: string, sub: string, icon: Node | string, disabled = false, title = '') {
    const active = toolEq(state.tool, tool);
    return h(
      'button',
      {
        class: `build-item ${active ? 'active' : ''}`,
        testid: `build-item-${id}`,
        disabled,
        title,
        'aria-pressed': active ? 'true' : 'false',
        onclick: () => setTool(active ? { kind: 'select' } : tool),
      },
      h('span', { class: 'thumb' }, icon),
      h('span', { class: 'name' }, label),
      h('span', { class: 'cost' }, sub),
    );
  }

  function img(frameKey: string): HTMLElement {
    const el = h('img', { alt: '', draggable: 'false' });
    void thumb(frameKey).then((src) => {
      if (src) el.setAttribute('src', src);
    });
    return el;
  }

  function itemButton(it: CatalogItem): HTMLElement {
    const available = isAvailable(it.key);
    if (available) {
      const size = it.w > 1 || it.h > 1 ? ` · ${it.w}×${it.h}` : '';
      return toolButton({ kind: 'place', key: it.key }, it.key, it.name, `${money(it.cost)}${size}`, img(`${it.kind}/${it.key}/0`), !editable(), it.name);
    }
    const offer = unlockFor(it.key);
    return h(
      'button',
      {
        class: 'build-item locked',
        testid: `build-item-${it.key}`,
        'data-locked': 'true',
        title: offer ? `Unlock "${offer.name}" for ${offer.cost} points` : 'Locked',
        onclick: () => {
          if (offer) {
            toast(`${it.name} is locked. Unlock "${offer.name}" for ★ ${offer.cost} points on your Profile.`, 'info', 6000);
          } else toast(`${it.name} is locked.`, 'info');
        },
      },
      h('span', { class: 'thumb' }, img(`${it.kind}/${it.key}/0`), h('span', { class: 'lock' }, '🔒')),
      h('span', { class: 'name' }, it.name),
      h('span', { class: 'cost teaser', testid: `build-item-${it.key}-unlock` }, offer ? `★ ${offer.cost} pts` : 'Locked'),
    );
  }

  function editable(): boolean {
    return canEdit();
  }

  function render() {
    clear(tabs);
    for (const t of TABS) {
      tabs.append(
        h(
          'button',
          {
            class: `tab ${tab === t.key ? 'active' : ''}`,
            role: 'tab',
            testid: `build-tab-${t.key}`,
            'aria-selected': tab === t.key ? 'true' : 'false',
            onclick: () => {
              tab = t.key;
              render();
            },
          },
          h('span', {}, t.icon),
          ` ${t.label}`,
        ),
      );
    }
    clear(items);
    const cat = state.catalog;
    const ed = editable();
    panel.classList.toggle('readonly', !ed);
    if (!ed) {
      const why = state.rival
        ? 'Viewing a rival park'
        : state.replayActive
          ? 'Replay running'
          : state.game?.processing
            ? 'Simulating month…'
            : state.game?.status === 'finished'
              ? 'Game over'
              : state.game?.status === 'running'
                ? 'You ended this month — waiting for others'
                : '';
      if (why) items.append(h('div', { class: 'build-note', testid: 'build-readonly' }, why));
    }
    if (tab === 'paths') {
      const pc = cat?.path_cost ?? 10;
      const qc = cat?.queue_cost ?? 15;
      items.append(
        h(
          'div',
          { class: 'group' },
          toolButton({ kind: 'path', path: 'path' }, 'path', 'Footpath', `${money(pc)}/tile`, img('path/path/10'), !ed, 'Drag to lay a straight path'),
          toolButton({ kind: 'path', path: 'queue' }, 'queue', 'Queue line', `${money(qc)}/tile`, img('path/queue/10'), !ed, 'Drag to lay a queue line'),
          toolButton({ kind: 'bulldoze' }, 'bulldoze', 'Bulldozer', '50% refund', '🚜', !ed, 'Click an object or drag over paths to remove'),
        ),
        h('p', { class: 'hint' }, 'Drag in a straight line. Right-drag to pan, wheel to zoom, Esc to cancel.'),
      );
      return;
    }
    const kind = KIND_OF[tab];
    const list = (cat?.items ?? []).filter((i) => i.kind === kind);
    const sortFn = (a: CatalogItem, b: CatalogItem) => Number(!isAvailable(a.key)) - Number(!isAvailable(b.key)) || a.cost - b.cost;
    if (tab === 'scenery') {
      const themes = [...new Set([...THEMES, ...list.map(themeOf)])];
      for (const th of themes) {
        const group = list.filter((i) => themeOf(i) === th).sort(sortFn);
        if (!group.length) continue;
        items.append(h('div', { class: 'group-title', testid: `build-theme-${th.toLowerCase()}` }, th), h('div', { class: 'group' }, ...group.map(itemButton)));
      }
    } else {
      items.append(h('div', { class: 'group' }, ...list.sort(sortFn).map(itemButton)));
    }
  }

  render();
  const offs = [on('tool', render), on('park', render), on('game', render), on('catalog', render), on('profile', render), on('rival', render), on('replay', render)];
  return () => {
    offs.forEach((o) => o());
    panel.remove();
  };
}
