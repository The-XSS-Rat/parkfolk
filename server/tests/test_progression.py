from parkgame.progression import (
    SCENARIOS, difficulty_unlocked, items_for_unlocks, monthly_points, scenario_unlocked,
)


def test_first_scenario_open_others_locked():
    assert scenario_unlocked(SCENARIOS["meadow"], [], None)
    assert not scenario_unlocked(SCENARIOS["riverside"], [], None)
    done = [{"scenario": "meadow", "difficulty": "easy"}]
    assert not scenario_unlocked(SCENARIOS["riverside"], done, None)
    done = [{"scenario": "meadow", "difficulty": "hard"}]
    assert scenario_unlocked(SCENARIOS["riverside"], done, None)


def test_difficulty_ladder():
    m = SCENARIOS["meadow"]
    assert difficulty_unlocked(m, "easy", [], None)
    assert not difficulty_unlocked(m, "normal", [], None)
    assert difficulty_unlocked(m, "normal", [{"scenario": "meadow", "difficulty": "easy"}], None)
    assert not difficulty_unlocked(m, "expert", [{"scenario": "meadow", "difficulty": "normal"}], None)


def test_clan_only_needs_clan_points():
    f = SCENARIOS["festival_grounds"]
    assert not scenario_unlocked(f, [], None)
    assert not scenario_unlocked(f, [], 50)
    assert scenario_unlocked(f, [], 100)


def test_goal_scales_with_difficulty():
    m = SCENARIOS["meadow"]
    assert m.goal_target("easy") < m.goal_target("normal") < m.goal_target("expert")
    assert SCENARIOS["misty_hollow"].goal_target("expert") <= 950


def test_unlock_items_and_points():
    base = items_for_unlocks(set())
    assert "drop_tower" not in base and "carousel" in base
    assert "palm_tree" in items_for_unlocks({"jungle_set"})
    assert monthly_points(30000, 640) == 6 + 6


def test_terrain_keeps_entrance_dry():
    for s in SCENARIOS.values():
        t = s.terrain()
        assert t[39 * 40 + 20] == 0 and t[36 * 40 + 20] == 0
    assert sum(SCENARIOS["riverside"].terrain()) > 50
