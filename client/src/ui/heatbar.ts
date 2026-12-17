import type { HeatMode } from '../game/state';
import { on, set, state } from '../game/state';
import { clear, h } from './dom';

// Heat-map toggles (crowd by hour / litter / mood).

const MODES: { key: HeatMode; label: string }[] = [
  { key: 'off', label: 'Off' },
  { key: 'crowd', label: '👥 Crowd' },
  { key: 'litter', label: '🗑️ Litter' },
  { key: 'mood', label: '😊 Mood' },
];

export function mountHeatBar(host: HTMLElement): () => void {
  const panel = h('div', { class: 'panel heatbar', testid: 'heatbar' });
  host.append(panel);

  let sig = '';
  function render() {
    const next = `${state.heat.mode}:${state.result?.month ?? 0}`;
    if (next === sig) {
      const label = panel.querySelector('[data-testid="heat-hour-label"]');
      if (label) label.textContent = `${String(9 + state.heat.hour).padStart(2, '0')}:00`;
      const slider = panel.querySelector<HTMLInputElement>('[data-testid="heat-hour"]');
      if (slider && slider.value !== String(state.heat.hour)) slider.value = String(state.heat.hour);
      return;
    }
    sig = next;
    clear(panel);
    panel.hidden = !state.result;
    if (!state.result) return;
    panel.append(
      h('span', { class: 'panel-title' }, `Heat map · M${state.result.month}`),
      ...MODES.map((m) =>
        h(
          'button',
          {
            class: `btn btn-small ${state.heat.mode === m.key ? 'active' : ''}`,
            testid: `heat-${m.key}`,
            'aria-pressed': state.heat.mode === m.key ? 'true' : 'false',
            onclick: () => set('heat', { ...state.heat, mode: m.key }),
          },
          m.label,
        ),
      ),
    );
    if (state.heat.mode === 'crowd') {
      const hours = state.result.heat.crowd.length || 12;
      const slider = h('input', { type: 'range', min: 0, max: hours - 1, step: 1, value: state.heat.hour, testid: 'heat-hour' });
      slider.addEventListener('input', () => set('heat', { ...state.heat, hour: Number(slider.value) }));
      panel.append(slider, h('span', { class: 'clock', testid: 'heat-hour-label' }, `${String(9 + state.heat.hour).padStart(2, '0')}:00`));
    }
  }

  render();
  const offs = [on('heat', render), on('result', render)];
  return () => {
    offs.forEach((o) => o());
    panel.remove();
  };
}
