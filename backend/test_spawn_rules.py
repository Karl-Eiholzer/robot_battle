"""
Unit tests for spawn hexes, the respawn penalty and supply drops (no Redis needed).

    cd backend && python test_spawn_rules.py
"""
from game_logic import (
    MAP_SIZES, POWER_CELL_MAX_ON_MAP, collect_pickups, collect_team_supply_drops,
    drop_power_cells, generate_default_map, placeable_pieces, players_not_ready, hex_distance, hex_neighbors, power_cell_zone,
    process_robot_action, robot_state_for_turn, send_to_spawn, validate_player_actions,
)
from models import PLAYER_ROLES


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
    m = generate_default_map(21, 14, game_variables={"map_size": "small", "team_size": 2})
    spawns = {(tuple(p), int(t)) for t, ps in m["spawn_positions"].items() for p in ps}
    marked = {((h["q"], h["r"]), h["spawn_team"]) for h in m["hexes"] if h["terrain"] == "spawn"}
    assert marked == spawns
    assert all(not h["passable"] for h in m["hexes"] if h["terrain"] == "spawn")



def all_maps():
    for size, (w, h) in MAP_SIZES.items():
        for team_size in PLAYER_ROLES:
            yield size, team_size, w, h, generate_default_map(
                w, h, game_variables={"map_size": size, "team_size": team_size})


def test_maps_are_30_percent_smaller():
    assert MAP_SIZES == {"small": (21, 14), "medium": (19, 19), "large": (42, 28)}


def test_every_robot_gets_its_own_spawn_hex():
    for size, team_size, w, h, m in all_maps():
        for team in (0, 1):
            roles = m["role_spawn_positions"][team]
            for role_name, role in PLAYER_ROLES[team_size].items():
                need = role.captain_count + role.scout_count + role.defender_count + role.engineer_count
                assert len(roles[role_name]) == need, (size, team_size, role_name)
        flat = [tuple(p) for ps in m["spawn_positions"].values() for p in ps]
        assert len(flat) == len(set(flat))
        assert all(0 <= q < w and 0 <= r < h for q, r in flat)


def test_spawn_hexes_never_touch():
    for size, team_size, w, h, m in all_maps():
        flat = {tuple(p) for ps in m["spawn_positions"].values() for p in ps}
        for q, r in flat:
            assert not any(tuple(n) in flat for n in hex_neighbors([q, r])), (size, team_size, q, r)


def test_roles_face_each_other_across_the_map():
    corners = lambda w, h: {"tl": [0, 0], "bl": [0, h - 1], "tr": [w - 1, 0], "br": [w - 1, h - 1]}
    for size, team_size, w, h, m in all_maps():
        c = corners(w, h)
        rs = m["role_spawn_positions"]
        near = lambda team, role, corner: hex_distance(rs[team][role][0], c[corner]) <= 2
        # Every team 1 hex is the point mirror of a team 0 hex
        for role in rs[0]:
            assert rs[1][role] == [[w - 1 - q, h - 1 - r] for q, r in rs[0][role]]
        first = "commander" if team_size == 1 else "captain"
        assert near(0, first, "tl") and near(1, first, "br"), (size, team_size)
        if team_size >= 2:
            assert near(0, "huntsman", "bl") and near(1, "huntsman", "tr"), (size, team_size)
        if team_size == 3:
            # Engineers: middle of the left and right sides, away from the corners
            for team, q in ((0, 1), (1, w - 2)):
                eq, er = rs[team]["engineer"][0]
                assert eq == q and abs(er - (h - 1) / 2) <= 1, (size, team, eq, er)


def test_every_spawn_can_reach_the_enemy():
    for size, team_size, w, h, m in all_maps():
        passable = {(x["q"], x["r"]) for x in m["hexes"] if x["passable"]}
        spawns = m["spawn_positions"]
        start = [tuple(n) for n in hex_neighbors(spawns[0][0]) if tuple(n) in passable]
        seen, todo = set(start), list(start)
        while todo:
            cur = todo.pop()
            for n in hex_neighbors(list(cur)):
                if tuple(n) in passable and tuple(n) not in seen:
                    seen.add(tuple(n))
                    todo.append(tuple(n))
        for team in (0, 1):
            for pos in spawns[team]:
                exits = [tuple(n) for n in hex_neighbors(pos) if tuple(n) in passable]
                assert exits and any(e in seen for e in exits), (size, team_size, pos)


def crate(pos, team, player="p0"):
    return {"type": "supply_drop", "position": list(pos), "created_turn": 0,
            "created_by": player, "team": team}


def test_crate_dropped_onto_teammate_is_collected():
    mate = make_robot("m", 0, "defender", (1, 1))
    mate["position"], mate["energy"] = [4, 4], 1
    objs, destroyed = [crate([4, 4], 0)], []
    collect_team_supply_drops([mate], objs, destroyed)
    assert mate["energy"] == 2 and objs == [] and len(destroyed) == 1


def test_stunned_teammate_still_collects():
    mate = make_robot("m", 0, "scout", (1, 1))
    mate["position"], mate["energy"], mate["state"] = [4, 4], 0, "stunned"
    objs = [crate([4, 4], 0)]
    collect_team_supply_drops([mate], objs, [])
    assert mate["energy"] == 1 and objs == []


def test_full_teammate_leaves_crate():
    mate = make_robot("m", 0, "captain", (1, 1))  # captain max energy is 2
    mate["position"], mate["energy"] = [4, 4], 2
    objs = [crate([4, 4], 0)]
    collect_team_supply_drops([mate], objs, [])
    assert mate["energy"] == 2 and len(objs) == 1
    mate["energy"] = 1  # spent some: the waiting crate is collected next check
    collect_team_supply_drops([mate], objs, [])
    assert mate["energy"] == 2 and objs == []


def test_enemy_standing_on_crate_does_not_collect():
    enemy = make_robot("e", 1, "scout", (9, 9), player="p1")
    enemy["position"], enemy["energy"] = [4, 4], 0
    objs = [crate([4, 4], 0)]
    collect_team_supply_drops([enemy], objs, [])
    assert enemy["energy"] == 0 and len(objs) == 1


def test_crate_team_from_player_for_old_crates():
    mate = make_robot("m", 0, "scout", (1, 1))
    mate["position"], mate["energy"] = [4, 4], 0
    old = crate([4, 4], 0)
    del old["team"]
    objs = [old]
    collect_team_supply_drops([mate], objs, [])
    assert mate["energy"] == 1


def test_enemy_moving_onto_crate_steals_it():
    enemy = make_robot("e", 1, "scout", (9, 9), player="p1")
    enemy["position"], enemy["energy"] = [4, 4], 0
    objs = [crate([5, 4], 0)]
    _, anim, status = act(enemy, move(enemy, [5, 4]), [enemy], hex_objects=objs)
    assert (anim, status) == ("Move", "success") and enemy["energy"] == 1 and objs == []


def test_teammate_moving_onto_crate_is_left_to_collection():
    mate = make_robot("m", 0, "scout", (1, 1))
    mate["position"], mate["energy"] = [4, 4], 0
    objs = [crate([5, 4], 0)]
    act(mate, move(mate, [5, 4]), [mate], hex_objects=objs)
    assert mate["position"] == [5, 4] and len(objs) == 1  # collected right after the action
    collect_team_supply_drops([mate], objs, [])
    assert mate["energy"] == 1 and objs == []


def test_crate_cannot_target_spawn_hex():
    eng = make_robot("g", 0, "engineer", (1, 1))
    eng["position"] = [3, 3]
    other = make_robot("o", 1, "scout", (3, 4), player="p1")
    action = {"robot_id": "g", "round_number": 0, "action_type": "wait",
              "before_position": [3, 3], "after_position": [3, 3],
              "deploy": {"type": "supply_drop", "target_hexes": [[3, 4]]}}
    errors = validate_player_actions("p0", [action], [eng, other], game_id=None)
    assert any("Supply Drop can't go" in e for e in errors), errors


# ==================== Power cells ====================

def cell(pos):
    return {"type": "power_cell", "position": list(pos), "created_turn": 0, "created_by": None}


def test_power_cells_drop_two_in_center_zone():
    import random
    for size in MAP_SIZES:
        game_map = generate_default_map(0, 0, game_variables={"map_size": size, "team_size": 2})
        zone = {tuple(h) for h in power_cell_zone(game_map["width"], game_map["height"])}
        objs = []
        cells = drop_power_cells(game_map, [], objs, 1, rng=random.Random(7))
        assert len(cells) == 2 and objs == cells, (size, cells)
        assert all(tuple(c["position"]) in zone for c in cells)
        passable = {(h["q"], h["r"]) for h in game_map["hexes"] if h["passable"]}
        assert all(tuple(c["position"]) in passable for c in cells)
        assert cells[0]["position"] != cells[1]["position"]


def test_power_cells_avoid_robots_and_objects_and_respect_cap():
    import random
    game_map = open_map(10, 10)
    zone = power_cell_zone(10, 10)
    # Fill all but two zone hexes with a robot or a firewall
    robots = [make_robot(f"r{i}", 0, "scout", h) for i, h in enumerate(zone[:len(zone) // 2])]
    objs = [{"type": "firewall", "position": h, "created_turn": 0} for h in zone[len(zone) // 2:-2]]
    cells = drop_power_cells(game_map, robots, objs, 1, count=5, rng=random.Random(1))
    assert sorted(c["position"] for c in cells) == sorted(zone[-2:])
    # The map never holds more than the cap
    objs = [cell([0, i]) for i in range(POWER_CELL_MAX_ON_MAP - 1)]
    assert len(drop_power_cells(game_map, [], objs, 1)) == 1
    assert drop_power_cells(game_map, [], objs, 1) == []


def test_engineer_of_either_team_collects_power_cell():
    for team in (0, 1):
        eng = make_robot("g", team, "engineer", (1, 1))
        eng["position"], eng["energy"] = [4, 4], 0
        objs, destroyed = [cell([4, 4])], []
        collect_pickups([eng], objs, destroyed)
        assert eng["energy"] == 1 and objs == [] and destroyed[0]["type"] == "power_cell"


def test_non_engineer_leaves_power_cell():
    scout = make_robot("s", 0, "scout", (1, 1))
    scout["position"], scout["energy"] = [4, 4], 0
    objs = [cell([4, 4])]
    collect_pickups([scout], objs, [])
    assert scout["energy"] == 0 and len(objs) == 1


def test_full_engineer_leaves_power_cell():
    eng = make_robot("g", 0, "engineer", (1, 1))
    eng["position"], eng["energy"] = [4, 4], 3
    objs = [cell([4, 4])]
    collect_pickups([eng], objs, [])
    assert eng["energy"] == 3 and len(objs) == 1


def test_engineer_moving_onto_power_cell_collects_it():
    eng = make_robot("g", 1, "engineer", (1, 1), player="p1")
    eng["position"], eng["energy"] = [4, 4], 0
    objs = [cell([5, 4])]
    anim, status = act(eng, move(eng, [5, 4]), [eng], hex_objects=objs)[1:]
    assert (anim, status) == ("Move", "success") and len(objs) == 1  # the move itself takes nothing
    collect_pickups([eng], objs, [])
    assert eng["energy"] == 1 and objs == []


def test_emp_pieces_off_the_map_are_dropped():
    game_map = open_map(10, 10)
    robot = make_robot("c", 0, "captain", (5, 5))
    emp = [{"type": "emp", "position": h, "created_turn": 1}
           for h in [[0, 0], [-1, 0], [0, -1], [10, 3], [3, 10], [9, 9], [5, 5]]]
    kept = [o["position"] for o in placeable_pieces(emp, [robot], game_map)]
    assert kept == [[0, 0], [9, 9]], kept  # off the map and the spawn hex are left out


def _players(*specs):
    return [{"player_id": pid, "player_name": name, "team": team} for pid, name, team in specs]


def test_spawn_waits_for_every_player_to_choose_a_role():
    players = _players(("a", "Ann", 0), ("b", "Bo", 0), ("c", "Cy", 1), ("d", "Di", 1))
    # One role per team used to be enough to spawn, leaving the Huntsmen without robots
    roles = {0: {"a": "captain"}, 1: {"c": "captain"}}
    assert players_not_ready(2, players, roles) == [
        "Team 0 is waiting for Bo to choose a role",
        "Team 1 is waiting for Di to choose a role"]
    roles = {0: {"a": "captain", "b": "huntsman"}, 1: {"c": "captain", "d": "huntsman"}}
    assert players_not_ready(2, players, roles) == []


def test_spawn_waits_for_every_seat_to_be_filled():
    players = _players(("a", "Ann", 0), ("b", "Bo", 0), ("c", "Cy", 1))
    roles = {0: {"a": "captain", "b": "huntsman"}, 1: {"c": "captain"}}
    assert players_not_ready(2, players, roles) == ["Team 1 is waiting for 1 more player to join"]
    assert players_not_ready(1, _players(("a", "Ann", 0)), {0: {"a": "commander"}}) == [
        "Team 1 is waiting for 1 more player to join"]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(f"{len(tests)} passed")
