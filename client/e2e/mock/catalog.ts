// Mirror of server/parkgame/catalog.py public_catalog(), for the mocked-API UI tests.

type Ride = [string, string, number, number, number, [number, number], number, number, number, number, number, number, boolean?, string?];
const rides: Ride[] = [
  ['carousel', 'Gilded Carousel', 3, 3, 100000, [1, 3], 0.3, 0.1, 16, 4, 6000, 2],
  ['spin_cups', 'Spinning Teacups', 3, 3, 120000, [1, 3], 0.4, 0.35, 12, 3, 7200, 2],
  ['sky_wheel', 'Sky Wheel', 4, 4, 200000, [2, 4], 0.45, 0.15, 24, 8, 12000, 3],
  ['drop_tower', 'Plummet Tower', 2, 2, 260000, [1, 2], 0.75, 0.85, 8, 2, 15600, 4],
  ['log_splash', 'Log Splash', 6, 4, 360000, [2, 4], 0.65, 0.45, 12, 5, 21600, 4, false, 'jungle'],
  ['timber_twister', 'Timber Twister', 8, 6, 640000, [3, 6], 0.9, 0.75, 20, 4, 38400, 5],
  ['ghost_manor', 'Ghost Manor', 4, 4, 280000, [2, 4], 0.55, 0.4, 10, 4, 16800, 3, true, 'haunted'],
];
const shops: [string, string, number, string, number, number, boolean?][] = [
  ['burger_stall', 'Burger Hut', 8000, 'food', 3, 1800],
  ['drink_stall', 'Fizz Stand', 6000, 'drink', 2, 1200],
  ['ice_cream', 'Scoops', 7000, 'drink', 2, 1350],
  ['souvenir', 'Trinket Cart', 9000, 'souvenir', 4, 1500],
  ['toilets', 'Restrooms', 10000, 'toilet', 0, 2400, true],
  ['info_kiosk', 'Info Kiosk', 6000, 'map', 1, 900],
];
const scenery: [string, string, number, string | null][] = [
  ['palm_tree', 'Palm Tree', 400, 'jungle'],
  ['fern', 'Fern Cluster', 150, 'jungle'],
  ['tiki_torch', 'Tiki Torch', 250, 'jungle'],
  ['jungle_rock', 'Mossy Rock', 300, 'jungle'],
  ['dead_tree', 'Gnarled Tree', 350, 'haunted'],
  ['gravestone', 'Gravestone', 200, 'haunted'],
  ['spooky_lantern', 'Ghost Lantern', 250, 'haunted'],
  ['iron_fence', 'Iron Fence', 150, 'haunted'],
  ['flower_bed', 'Flower Bed', 200, null],
  ['oak_tree', 'Oak Tree', 300, null],
  ['lamp_post', 'Lamp Post', 250, null],
  ['bench', 'Bench', 400, null],
];

const base = { default_price: 0, theme: null, indoor: false, excitement: 0, intensity: 0, capacity: 0, cycle_min: 0, upkeep: 0, sells: null };

export const ITEMS = [
  ...rides.map(([key, name, w, h, cost, entrance, excitement, intensity, capacity, cycle_min, upkeep, default_price, indoor, theme]) => ({
    ...base, key, kind: 'ride', name, w, h, cost, entrance, excitement, intensity, capacity, cycle_min, upkeep, default_price, indoor: !!indoor, theme: theme ?? null,
  })),
  ...shops.map(([key, name, cost, sells, default_price, upkeep, indoor]) => ({ ...base, key, kind: 'shop', name, w: 1, h: 1, cost, entrance: [0, 1], sells, default_price, upkeep, indoor: !!indoor })),
  ...scenery.map(([key, name, cost, theme]) => ({ ...base, key, kind: 'scenery', name, w: 1, h: 1, cost, entrance: null, theme })),
];

export const CATALOG = {
  items: ITEMS,
  staff: [
    { role: 'handyman', name: 'Handyman', wage: 3000 },
    { role: 'mechanic', name: 'Mechanic', wage: 4200 },
    { role: 'entertainer', name: 'Entertainer', wage: 3600 },
  ],
  path_cost: 100,
  queue_cost: 150,
  map: { w: 40, h: 40, entrance: [20, 39] },
};

export const STARTER = ['carousel', 'spin_cups', 'sky_wheel', ...shops.map((s) => s[0]), 'flower_bed', 'oak_tree', 'lamp_post', 'bench'];
export const UNLOCKS = [
  { key: 'drop_tower', name: 'Plummet Tower', cost: 40, items: ['drop_tower'] },
  { key: 'ghost_manor', name: 'Ghost Manor', cost: 60, items: ['ghost_manor'] },
  { key: 'log_splash', name: 'Log Splash', cost: 80, items: ['log_splash'] },
  { key: 'timber_twister', name: 'Timber Twister', cost: 150, items: ['timber_twister'] },
  { key: 'jungle_set', name: 'Jungle scenery set', cost: 30, items: ['palm_tree', 'fern', 'tiki_torch', 'jungle_rock'] },
  { key: 'haunted_set', name: 'Haunted scenery set', cost: 30, items: ['dead_tree', 'gravestone', 'spooky_lantern', 'iron_fence'] },
];
