"""Guest thoughts shown in the month report."""

THOUGHTS = {
    "queue_too_long": "The queue for this ride is way too long.",
    "queue_full": "No room left to queue there. It needs a longer queue line!",
    "cant_reach": "I want to go on that ride, but I can't find a way there.",
    "lost": "I'm lost! Which way was it again?",
    "too_expensive": "I'm not paying that much for this!",
    "scenery_great": "The scenery here is wonderful.",
    "crowded": "It's so crowded here, I can barely move.",
    "dirty": "This path is disgusting — litter everywhere.",
    "hungry_no_food": "I'm starving and there's no food anywhere.",
    "thirsty_no_drink": "I'm so thirsty, I can't find a drink.",
    "need_toilet": "I really need a toilet!",
    "great_ride": "That ride was amazing!",
    "rain": "Ugh, it's raining and there's nowhere to shelter.",
    "nothing_to_do": "There's nothing to do in this park.",
    "ride_broken": "The ride I wanted has broken down.",
    "entry_expensive": "That entry ticket was pricey.",
}
KEYS = list(THOUGHTS)
BIT = {k: 1 << i for i, k in enumerate(KEYS)}
