import { run } from '../game/commands';
import { canEdit, item, on, set, state } from '../game/state';
import { append, clear, h, money, num } from './dom';

// Info + price panel for a selected ride or shop.

export function mountObjectPanel(host: HTMLElement): () => void {
  const panel = h('div', { class: 'panel object-panel', testid: 'object-panel', hidden: true });
  host.append(panel);

  function render() {
    clear(panel);
    const park = state.rival?.park ?? state.park;
    const o = park?.objects.find((x) => x.id === state.selected);
    const it = o ? item(o.key) : undefined;
    if (!o || !it) {
      panel.hidden = true;
      return;
    }
    panel.hidden = false;
    const ed = canEdit() && !state.rival;
    const stats = state.result?.rides.find((r) => r.id === o.id);
    const price = h('input', { type: 'number', min: 0, max: 100, step: 1, value: o.price, testid: 'object-price', disabled: !ed });
    const save = () => {
      const v = Math.max(1, Math.round(Number(price.value)));
      if (Number.isFinite(v) && v !== o.price) void run({ type: 'set_price', target: o.id, price: v }).catch(() => undefined);
    };
    price.addEventListener('change', save);
    append(panel, [
      h('div', { class: 'panel-title' }, h('strong', { testid: 'object-name' }, it.name), h('button', { class: 'btn btn-icon btn-small', testid: 'object-close', onclick: () => set('selected', null) }, '✕')),
      it.kind === 'ride'
        ? h('div', { class: 'stats' }, `Excitement ${it.excitement} · Intensity ${it.intensity} · ${it.capacity} riders / ${it.cycle_min} min`)
        : h('div', { class: 'stats' }, it.sells ? `Sells ${it.sells}` : ''),
      h('div', { class: 'stats muted' }, `Upkeep ${money(it.upkeep)}/mo${it.indoor ? ' · indoor' : ''}`),
      stats ? h('div', { class: 'stats', testid: 'object-last-month' }, `Last month: ${num(stats.riders)} ${it.kind === 'ride' ? 'riders' : 'customers'} · ${money(stats.income)}${stats.breakdowns ? ` · ${stats.breakdowns} breakdowns` : ''}`) : null,
      h('label', { class: 'row' }, h('span', {}, it.kind === 'ride' ? 'Ticket price' : 'Price'), h('span', { class: 'input-money' }, '$', price, h('button', { class: 'btn btn-small', testid: 'object-price-save', disabled: !ed, onclick: save }, 'Set'))),
      ed
        ? h(
            'button',
            {
              class: 'btn btn-danger btn-small',
              testid: 'object-remove',
              onclick: () => {
                void run({ type: 'remove', id: o.id })
                  .then(() => set('selected', null))
                  .catch(() => undefined);
              },
            },
            `Demolish (refund ${money(it.cost / 2)})`,
          )
        : null,
    ]);
  }

  render();
  const offs = [on('selected', render), on('park', render), on('rival', render), on('result', render), on('game', render)];
  return () => {
    offs.forEach((o) => o());
    panel.remove();
  };
}
