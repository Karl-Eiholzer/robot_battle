"""
Unit tests for spawn hexes and the respawn penalty (no Redis needed).

    cd backend && python test_spawn_rules.py
"""
from game_logic import (
    generate_default_map, process_robot_action, robot_state_for_turn,
    send_to_spawn, validate_player_actions,
)


def make_robot(rid, team, rtype, pos, player="p0"):
    return {"robot_id": rid, "player_id": player, "team": team, "type": rtype,
            "position": list(pos), "energy": 2, "state": "active",
            "spawn_position": list(pos), "deaths": 0, "respawn_until_turn": 0}


def open_map(width=10, height=10):
    return {"width": width, "height": height,
            "hexes": [{"q": q, "r": r, "passable": True} for q in range(width) for r in range(height)]}


def move(robot, to):
    return {"robot_id": robot["robot_id"], "action_type": "move",
            "before_position": robot["position"][:], "after_position": list(to)}


def act(robot, action, robots, hex_objects=None, turn=1):
    return process_robot_action(robot, action, robots, hex_objects if hex_objects is not None else [],
                                open_map(), turn, [], [])


def test_penalty_grows_with_deaths():
    r = make_robot("a", 0, "scout", (1, 1))
    r["position"] = [5, 5]
    send_to_spawn(r, current_turn=3)
    assert r["position"] == [1, 1] and r["state"] == "stunned" and r["deaths"] == 1
    # 1st death in turn 3: sits out turn 4, back in turn 5
    assert robot_state_for_turn(r, 4) == "stunned"
    assert robot_state_for_turn(r, 5) == "active"

    send_to_spawn(r, current_turn=7)
    assert r["deaths"] == 2
    # 2nd death in turn 7: sits out turns 8 and 9
    assert [robot_state_for_turn(r, t) for t in (8, 9, 10)] == ["stunned", "stunned", "active"]


def test_old_robot_without_fields_recovers():
    r = make_robot("a", 0, "scout", (1, 1))
    del r["deaths"], r["respawn_until_turn"]
    assert robot_state_for_turn(r, 2) == "active"
    send_to_spawn(r, 1)
    assert r["deaths"] == 1


def test_power_move_counts_a_death():
    defender = make_robot("d", 0, "defender", (1, 1))
    defender["position"] = [4, 4]
    scout = make_robot("s", 1, "scout", (8, 1), player="p1")
    scout["position"] = [5, 4]
    robots = [defender, scout]
    _, anim, status = act(defender, move(defender, [5, 4]), robots, turn=2)
    assert (anim, status) == ("PowerMove", "success")
    assert scout["position"] == [8, 1] and scout["deaths"] == 1 and scout["respawn_until_turn"] == 3


def test_firewall_counts_a_death():
    r = make_robot("a", 0, "scout", (1, 1))
    r["position"] = [4, 4]
    fw = [{"type": "firewall", "position": [5, 4], "created_turn": 0}]
    _, anim, _ = act(r, move(r, [5, 4]), [r], hex_objects=fw)
    assert anim == "Stunned" and r["deaths"] == 1 and r["position"] == [1, 1]


def test_emp_stun_is_not_a_death():
    r = make_robot("a", 0, "scout", (1, 1))
    r["position"] = [4, 4]
    emp = [{"type": "emp", "position": [4, 4], "created_turn": 0}]
    _, anim, _ = act(r, {"robot_id": "a", "action_type": "wait", "before_position": [4, 4]}, [r], emp)
    assert anim == "Stunned" and r["deaths"] == 0 and robot_state_for_turn(r, 2) == "active"


def test_nobody_enters_a_spawn_hex():
    home = make_robot("h", 1, "scout", (5, 5), player="p1")
    home["position"] = [7, 7]  # away from its spawn
    enemy = make_robot("e", 0, "defender", (1, 1))
    enemy["position"] = [4, 5]
    robots = [home, enemy]
    assert act(enemy, move(enemy, [5, 5]), robots)[1:] == ("Bump", "error")
    assert enemy["position"] == [4, 5]

    # Not even the owner walks back onto it
    home["position"] = [5, 6]
    assert act(home, move(home, [5, 5]), robots)[1:] == ("Bump", "error")


def test_captain_on_spawn_cannot_be_captured():
    captain = make_robot("c", 1, "captain", (5, 5), player="p1")
    scout = make_robot("s", 0, "scout", (1, 1))
    scout["position"] = [4, 5]
    assert act(scout, move(scout, [5, 5]), [captain, scout])[2] == "error"


def test_validation_rejects_moves_onto_spawn_hexes():
    mine = make_robot("m", 0, "scout", (1, 1))
    other = make_robot("o", 0, "defender", (1, 2), player="p1")
    errors = validate_player_actions("p0", [dict(move(mine, [1, 2]), round_number=0)],
                                     [mine, other], game_id=None)
    assert any("spawn hex" in e for e in errors), errors
    ok = validate_player_actions("p0", [dict(move(mine, [2, 1]), round_number=0)],
                                 [mine, other], game_id=None)
    assert ok == [], ok


def test_map_marks_spawn_hexes():
    m = generate_default_map(30, 20, game_variables={"map_size": "small", "team_size": 2})
    spawns = {(tuple(p), int(t)) for t, ps in m["spawn_positions"].items() for p in ps}
    marked = {((h["q"], h["r"]), h["spawn_team"]) for h in m["hexes"] if h["terrain"] == "spawn"}
    assert marked == spawns
    assert all(not h["passable"] for h in m["hexes"] if h["terrain"] == "spawn")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(f"{len(tests)} passed")
