import { api, ApiError, type Action, type ParkState } from '../api';
import { toast } from '../ui/toast';
import { emit, set, state } from './state';

// The ONE command layer: every park edit (UI panels, mouse tools, test API) goes through run().

let queue: Promise<unknown> = Promise.resolve();
let pending = 0;

export function pendingCommands(): number {
  return pending;
}

async function send(action: Action): Promise<ParkState> {
  const g = state.game;
  if (!g || !state.park) throw new ApiError(0, 'no_game', 'No park is open');
  try {
    const park = await api.actions(g.id, [action]);
    set('park', park);
    return park;
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.status === 409) {
        toast('This month has closed — reloading your park…', 'warn');
        emit('reload');
      } else if (e.status === 422) {
        toast(e.message, 'error');
      } else {
        toast(e.message, 'error');
      }
    }
    throw e;
  }
}

/** Apply one action to my draft park. Actions are sent strictly in order. */
export function run(action: Action): Promise<ParkState> {
  pending++;
  const p = queue.then(() => send(action));
  queue = p.catch(() => undefined).finally(() => pending--);
  return p;
}
