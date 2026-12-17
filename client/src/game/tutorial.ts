import type { CatalogItem, GameDetail, ParkState } from '../api';

// Guided first game: each step is checked against the live park, so the
// coach advances on its own as the player builds.

export interface TutorialStep {
  id: string;
  title: string;
  body: string;
  done: boolean;
}

const FIXED_PATH_TILES = 4; // the entrance walkway every park starts with

export function tutorialSteps(
  park: ParkState | null,
  game: GameDetail | null,
  item: (key: string) => CatalogItem | undefined,
): TutorialStep[] {
  const paths = park ? park.paths.filter((t) => t > 0).length : 0;
  const kinds = (k: string) => (park?.objects ?? []).filter((o) => item(o.key)?.kind === k).length;
  const handymen = park?.staff.handyman ?? 0;
  const played = (game?.last_result_month ?? 0) > 0;
  return [
    {
      id: 'path',
      title: 'Lay a path',
      body: 'Pick Path in the build bar and drag from the entrance at the bottom. Guests only walk on paths.',
      done: paths > FIXED_PATH_TILES + 4,
    },
    {
      id: 'ride',
      title: 'Place a ride',
      body: 'Choose a ride and put it so its entrance (the marked tile) touches your path.',
      done: kinds('ride') >= 1,
    },
    {
      id: 'shop',
      title: 'Feed your guests',
      body: 'Hungry guests leave early. Add a food or drink stall next to the path.',
      done: kinds('shop') >= 1,
    },
    {
      id: 'staff',
      title: 'Hire a handyman',
      body: 'Open Manage on the right and hire a handyman, or litter piles up and ratings drop.',
      done: handymen >= 1,
    },
    {
      id: 'end',
      title: 'End your turn',
      body: 'Press End turn. The server plays a whole month of visitors, then shows you how it went.',
      done: played,
    },
  ];
}

export function currentStep(steps: TutorialStep[]): number {
  const i = steps.findIndex((s) => !s.done);
  return i === -1 ? steps.length : i;
}
