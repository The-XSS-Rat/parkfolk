import { run } from '../game/commands';
import { canEdit, on, state } from '../game/state';
import { clear, h, money } from './dom';

// Park management: entry price, staff, loan.

// The loan cap is enforced by the server (the contract says 50,000; the server may scale it) — 422s become toasts.
const STAFF_ICON: Record<string, string> = { handyman: '🧹', mechanic: '🔧', entertainer: '🤡' };

export function mountManage(host: HTMLElement): () => void {
  let open = false;
  const body = h('div', { class: 'manage-body' });
  const toggle = h('button', { class: 'panel-toggle', testid: 'manage-toggle', onclick: () => setOpen(!open) }, '💼 Manage park');
  const panel = h('div', { class: 'panel manage collapsed', testid: 'manage-panel' }, toggle, body);
  host.append(panel);

  function setOpen(v: boolean) {
    open = v;
    panel.classList.toggle('collapsed', !open);
    render();
  }

  function render() {
    clear(body);
    if (!open) return;
    const park = state.park;
    if (!park) return;
    const ed = canEdit();
    const price = h('input', { type: 'number', min: 0, max: 100, step: 1, value: park.entry_price, testid: 'manage-entry-price', disabled: !ed });
    const savePrice = () => {
      const v = Math.max(0, Math.round(Number(price.value)));
      if (Number.isFinite(v) && v !== park.entry_price) void run({ type: 'set_price', target: 'park', price: v }).catch(() => undefined);
    };
    price.addEventListener('change', savePrice);
    const staff = state.catalog?.staff ?? [
      { role: 'handyman', name: 'Handyman', wage: 500 },
      { role: 'mechanic', name: 'Mechanic', wage: 700 },
      { role: 'entertainer', name: 'Entertainer', wage: 600 },
    ];
    const loanAmount = h('input', { type: 'number', min: 0, step: 10000, value: 100000, testid: 'manage-loan-amount', disabled: !ed });
    const amt = () => Math.max(0, Math.round(Number(loanAmount.value) || 0));
    body.append(
      h('div', { class: 'row' }, h('span', {}, 'Cash'), h('strong', { testid: 'manage-money' }, money(park.money))),
      h(
        'label',
        { class: 'row' },
        h('span', {}, '🎟️ Entry price'),
        h('span', { class: 'input-money' }, '$', price, h('button', { class: 'btn btn-small', testid: 'manage-entry-price-save', disabled: !ed, onclick: savePrice }, 'Set')),
      ),
      h('div', { class: 'section-title' }, 'Staff'),
      ...staff.map((s) => {
        const count = park.staff[s.role] ?? 0;
        const setCount = (n: number) => void run({ type: 'set_staff', role: s.role, count: Math.max(0, n) }).catch(() => undefined);
        return h(
          'div',
          { class: 'row staff', testid: `manage-staff-${s.role}` },
          h('span', {}, `${STAFF_ICON[s.role] ?? '👷'} ${s.name}`, h('small', { class: 'muted' }, ` ${money(s.wage)}/mo`)),
          h(
            'span',
            { class: 'stepper' },
            h('button', { class: 'btn btn-small', testid: `manage-staff-${s.role}-minus`, disabled: !ed || count <= 0, onclick: () => setCount(count - 1) }, '−'),
            h('strong', { testid: `manage-staff-${s.role}-count` }, String(count)),
            h('button', { class: 'btn btn-small', testid: `manage-staff-${s.role}-plus`, disabled: !ed, onclick: () => setCount(count + 1) }, '+'),
          ),
        );
      }),
      h('div', { class: 'section-title' }, 'Bank loan'),
      h('div', { class: 'row' }, h('span', {}, 'Owed'), h('strong', { testid: 'manage-loan' }, money(park.loan))),
      h('div', { class: 'muted small' }, '1% interest per month.'),
      h(
        'div',
        { class: 'row loan' },
        loanAmount,
        h('button', { class: 'btn btn-small', testid: 'manage-loan-borrow', disabled: !ed, onclick: () => amt() && void run({ type: 'loan', amount: amt() }).catch(() => undefined) }, 'Borrow'),
        h('button', { class: 'btn btn-small', testid: 'manage-loan-repay', disabled: !ed || park.loan <= 0, onclick: () => amt() && void run({ type: 'loan', amount: -Math.min(amt(), park.loan) }).catch(() => undefined) }, 'Repay'),
      ),
    );
  }

  render();
  const offs = [on('park', render), on('game', render), on('catalog', render), on('rival', render), on('replay', render)];
  return () => {
    offs.forEach((o) => o());
    panel.remove();
  };
}
