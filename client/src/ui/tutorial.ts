import { currentStep, tutorialSteps } from '../game/tutorial';
import { item, on, state } from '../game/state';
import { h } from './dom';

const KEY = 'parkfolk.tutorial.done';

export function tutorialDismissed(): boolean {
  try {
    return localStorage.getItem(KEY) === '1';
  } catch {
    return false;
  }
}

function dismiss(): void {
  try {
    localStorage.setItem(KEY, '1');
  } catch {
    /* private mode */
  }
}

/** Coach card for a first game. Shown in month-1 solo/co-op parks until finished or skipped. */
export function mountTutorial(host: HTMLElement): () => void {
  const card = h('div', { class: 'panel tutorial', testid: 'tutorial', hidden: true });
  host.append(card);
  let closed = tutorialDismissed();

  const render = () => {
    const g = state.game;
    const eligible = !closed && !state.rival && !!g && g.month <= 2 && (g.mode === 'solo' || g.mode === 'coop');
    card.hidden = !eligible;
    if (!eligible) return;
    const steps = tutorialSteps(state.park, g, item);
    const at = currentStep(steps);
    const finished = at >= steps.length;
    card.replaceChildren(
      h('div', { class: 'tutorial-head' },
        h('strong', {}, finished ? 'You are up and running!' : `First steps ${Math.min(at + 1, steps.length)}/${steps.length}`),
        h('button', {
          class: 'btn btn-small', testid: 'tutorial-skip',
          onclick: () => { closed = true; dismiss(); render(); },
        }, finished ? 'Close' : 'Skip'),
      ),
      h('ol', { class: 'tutorial-steps' },
        ...steps.map((s, i) =>
          h('li', {
            class: s.done ? 'done' : i === at ? 'current' : '',
            testid: `tutorial-step-${s.id}`,
            'data-done': String(s.done),
          }, h('span', { class: 'tutorial-title' }, s.title), i === at ? h('p', {}, s.body) : null),
        ),
      ),
      finished
        ? h('p', { class: 'tutorial-tip' }, 'Tip: open the replay and the crowd heat map to see where guests get stuck.')
        : '',
    );
  };
  render();
  const offs = [on('park', render), on('game', render), on('rival', render)];
  return () => {
    offs.forEach((o) => o());
    card.remove();
  };
}
