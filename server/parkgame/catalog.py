"""Everything a player can build or hire. All names are original."""
from __future__ import annotations

from dataclasses import asdict, dataclass

MAP_W = 40
MAP_H = 40
ENTRANCE = (20, 39)
FIXED_PATHS = [(20, y) for y in range(36, 40)]

START_MONEY = 600_000
MAX_LOAN = 1_000_000
LOAN_INTEREST = 0.01  # per month
DEFAULT_ENTRY_PRICE = 10
PATH_COST = 100
QUEUE_COST = 150
REFUND_RATE = 0.5
GUEST_RUNNING_COST = 13     # per guest per visit
SHOP_STOCK_SHARE = 0.4      # share of shop takings spent on stock


@dataclass(frozen=True)
class Item:
    key: str
    kind: str  # ride | shop | scenery
    name: str
    w: int
    h: int
    cost: int
    entrance: tuple[int, int] | None
    default_price: int = 0
    theme: str | None = None
    indoor: bool = False
    excitement: float = 0.0
    intensity: float = 0.0
    capacity: int = 0
    cycle_min: int = 0
    upkeep: int = 0
    sells: str | None = None
    appeal: float = 0.0  # scenery appeal for theming

    def public(self) -> dict:
        d = asdict(self)
        d.pop("appeal")
        d["entrance"] = list(self.entrance) if self.entrance else None
        return d


def _ride(key, name, w, h, cost, ent, exc, inten, cap, cycle, upkeep, price, indoor=False, theme=None):
    return Item(key, "ride", name, w, h, cost, ent, price, theme, indoor, exc, inten, cap, cycle, upkeep)


def _shop(key, name, cost, sells, price, upkeep, indoor=False):
    return Item(key, "shop", name, 1, 1, cost, (0, 1), price, None, indoor, 0, 0, 0, 0, upkeep, sells)


def _scenery(key, name, cost, theme, appeal):
    return Item(key, "scenery", name, 1, 1, cost, None, 0, theme, appeal=appeal)


ITEMS: list[Item] = [
    _ride("carousel", "Gilded Carousel", 3, 3, 100000, (1, 3), 0.30, 0.10, 16, 4, 6000, 2),
    _ride("spin_cups", "Spinning Teacups", 3, 3, 120000, (1, 3), 0.40, 0.35, 12, 3, 7200, 2),
    _ride("sky_wheel", "Sky Wheel", 4, 4, 200000, (2, 4), 0.45, 0.15, 24, 8, 12000, 3),
    _ride("drop_tower", "Plummet Tower", 2, 2, 260000, (1, 2), 0.75, 0.85, 8, 2, 15600, 4),
    _ride("log_splash", "Log Splash", 6, 4, 360000, (2, 4), 0.65, 0.45, 12, 5, 21600, 4, theme="jungle"),
    _ride("timber_twister", "Timber Twister", 8, 6, 640000, (3, 6), 0.90, 0.75, 20, 4, 38400, 5),
    _ride("ghost_manor", "Ghost Manor", 4, 4, 280000, (2, 4), 0.55, 0.40, 10, 4, 16800, 3, indoor=True, theme="haunted"),
    _shop("burger_stall", "Burger Hut", 8000, "food", 3, 1800),
    _shop("drink_stall", "Fizz Stand", 6000, "drink", 2, 1200),
    _shop("ice_cream", "Scoops", 7000, "drink", 2, 1350),
    _shop("souvenir", "Trinket Cart", 9000, "souvenir", 4, 1500),
    _shop("toilets", "Restrooms", 10000, "toilet", 0, 2400, indoor=True),
    _shop("info_kiosk", "Info Kiosk", 6000, "map", 1, 900),
    _scenery("palm_tree", "Palm Tree", 400, "jungle", 1.2),
    _scenery("fern", "Fern Cluster", 150, "jungle", 0.6),
    _scenery("tiki_torch", "Tiki Torch", 250, "jungle", 0.9),
    _scenery("jungle_rock", "Mossy Rock", 300, "jungle", 0.9),
    _scenery("dead_tree", "Gnarled Tree", 350, "haunted", 1.1),
    _scenery("gravestone", "Gravestone", 200, "haunted", 0.7),
    _scenery("spooky_lantern", "Ghost Lantern", 250, "haunted", 0.9),
    _scenery("iron_fence", "Iron Fence", 150, "haunted", 0.5),
    _scenery("flower_bed", "Flower Bed", 200, None, 0.8),
    _scenery("oak_tree", "Oak Tree", 300, None, 1.0),
    _scenery("lamp_post", "Lamp Post", 250, None, 0.6),
    _scenery("bench", "Bench", 400, None, 0.5),
]

CATALOG: dict[str, Item] = {i.key: i for i in ITEMS}

STAFF = [
    {"role": "handyman", "name": "Handyman", "wage": 3000},
    {"role": "mechanic", "name": "Mechanic", "wage": 4200},
    {"role": "entertainer", "name": "Entertainer", "wage": 3600},
]
STAFF_WAGES = {s["role"]: s["wage"] for s in STAFF}
MAX_STAFF = 50


def public_catalog() -> dict:
    return {
        "items": [i.public() for i in ITEMS],
        "staff": STAFF,
        "path_cost": PATH_COST,
        "queue_cost": QUEUE_COST,
        "map": {"w": MAP_W, "h": MAP_H, "entrance": list(ENTRANCE)},
    }
