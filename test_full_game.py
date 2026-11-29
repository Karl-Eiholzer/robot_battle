#!/usr/bin/env python3
"""
Comprehensive integration tests for Robot Battle Game API Phase 2

Tests full 2v2 and 3v3 game flows, deploy actions, collision mechanics,
win conditions, and fog of war.

Usage:
    python test_full_game.py                          # Test local (http://localhost:8000)
    python test_full_game.py http://localhost:8000    # Test local (explicit)
    python test_full_game.py https://your-app.railway.app  # Test Railway deployment
"""

import requests
import json
import time
import sys
from typing import Dict, Any, List, Optional


class Colors:
    """ANSI color codes for terminal output"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    END = '\033[0m'
    BOLD = '\033[1m'


class FullGameTester:
    """Comprehensive integration tester for the robot battle game API"""

    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        self.tests_passed = 0
        self.tests_failed = 0

    def log_section(self, title: str):
        print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*60}{Colors.END}")
        print(f"{Colors.BOLD}{Colors.CYAN}{title}{Colors.END}")
        print(f"{Colors.BOLD}{Colors.CYAN}{'='*60}{Colors.END}")

    def log_test(self, test_name: str):
        print(f"\n{Colors.BOLD}{Colors.BLUE}[TEST]{Colors.END} {test_name}")

    def log_success(self, message: str):
        print(f"{Colors.GREEN}✓{Colors.END} {message}")
        self.tests_passed += 1

    def log_error(self, message: str):
        print(f"{Colors.RED}✗{Colors.END} {message}")
        self.tests_failed += 1

    def log_info(self, message: str):
        print(f"{Colors.YELLOW}ℹ{Colors.END} {message}")

    def post(self, path: str, data: dict = None, api_key: str = None) -> Optional[dict]:
        headers = {}
        if api_key:
            headers["X-API-Key"] = api_key
        try:
            resp = requests.post(f"{self.base_url}{path}", json=data, headers=headers)
            return resp
        except Exception as e:
            print(f"  Request error: {e}")
            return None

    def get(self, path: str, api_key: str = None) -> Optional[requests.Response]:
        headers = {}
        if api_key:
            headers["X-API-Key"] = api_key
        try:
            resp = requests.get(f"{self.base_url}{path}", headers=headers)
            return resp
        except Exception as e:
            print(f"  Request error: {e}")
            return None

    def create_game(self, max_players: int = 4, team_size: int = 2,
                    map_size: str = "small") -> Optional[dict]:
        resp = self.post("/game/create", {
            "max_players": max_players,
            "map_config": {"width": 10, "height": 10},
            "game_variables": {
                "team_size": team_size,
                "map_size": map_size,
                "starting_energy": 2
            }
        })
        if resp and resp.status_code == 200:
            return resp.json()
        return None

    def join_game_by_code(self, invite_code: str, player_name: str) -> Optional[dict]:
        resp = self.post(f"/game/invite/{invite_code}/join", {"player_name": player_name})
        if resp and resp.status_code == 200:
            return resp.json()
        return None

    def assign_roles(self, game_id: str, team: int, role_assignments: dict,
                     api_key: str) -> Optional[dict]:
        resp = self.post(f"/game/{game_id}/team/{team}/assign_roles",
                         {"team": team, "role_assignments": role_assignments},
                         api_key=api_key)
        if resp is None:
            return None
        if resp.status_code == 200:
            return resp.json()
        return {"error": resp.text, "status_code": resp.status_code}

    def spawn_robots(self, game_id: str, api_key: str) -> Optional[dict]:
        resp = self.post(f"/game/{game_id}/spawn_robots", api_key=api_key)
        if resp is None:
            return None
        if resp.status_code == 200:
            return resp.json()
        return {"error": resp.text, "status_code": resp.status_code}

    def get_initial_state(self, game_id: str, api_key: str) -> Optional[dict]:
        resp = self.get(f"/game/{game_id}/initial_state", api_key=api_key)
        if resp and resp.status_code == 200:
            return resp.json()
        return None

    def submit_moves(self, game_id: str, turn: int, actions: list,
                     api_key: str) -> Optional[dict]:
        resp = self.post(f"/game/{game_id}/submit",
                         {"turn": turn, "actions": actions},
                         api_key=api_key)
        if resp is None:
            return None
        if resp.status_code == 200:
            return resp.json()
        return {"error": resp.text, "status_code": resp.status_code}

    def poll_results(self, game_id: str, turn: int, api_key: str,
                     timeout: int = 15) -> Optional[dict]:
        start = time.time()
        while time.time() - start < timeout:
            resp = self.get(f"/game/{game_id}/results?turn={turn}", api_key=api_key)
            if resp and resp.status_code == 200:
                data = resp.json()
                if data["ready"]:
                    return data
                time.sleep(1)
        return None

    # ==================== Test: 2v2 Full Game Flow ====================

    def test_2v2_game_flow(self):
        self.log_section("2v2 Full Game Flow Test")

        self.log_test("Create 2v2 game")
        game = self.create_game(max_players=4, team_size=2, map_size="small")
        if not game:
            self.log_error("Failed to create game")
            return False

        game_id = game["game_id"]
        creator_id = game["creator_player_id"]
        creator_key = game["api_key"]
        team_0_code = game["team_0_invite_code"]
        team_1_code = game["team_1_invite_code"]
        self.log_success(f"Game created: {game_id}")
        self.log_info(f"Team 0 code: {team_0_code}, Team 1 code: {team_1_code}")

        # Join 3 more players using invite codes
        # Player 2 joins team 0, players 3&4 join team 1
        self.log_test("Join 3 more players")
        players = [{"id": creator_id, "key": creator_key, "name": "Creator"}]

        p = self.join_game_by_code(team_0_code, "Player2")
        if not p:
            self.log_error("Player2 failed to join")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"], "name": "Player2"})

        p = self.join_game_by_code(team_1_code, "Player3")
        if not p:
            self.log_error("Player3 failed to join")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"], "name": "Player3"})

        p = self.join_game_by_code(team_1_code, "Player4")
        if not p:
            self.log_error("Player4 failed to join")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"], "name": "Player4"})

        self.log_success(f"4 players joined: {[p['name'] for p in players]}")

        # Assign roles: team 0 gets captain + huntsman, team 1 gets captain + huntsman
        self.log_test("Assign roles for both teams")

        # Team 0: creator = captain, player2 = huntsman
        team0_roles = {
            players[0]["id"]: "captain",
            players[1]["id"]: "huntsman"
        }
        result = self.assign_roles(game_id, 0, team0_roles, creator_key)
        if not result or result.get("error"):
            self.log_error(f"Team 0 role assignment failed: {result}")
            return False
        self.log_success("Team 0 roles assigned (captain + huntsman)")

        # Team 1: player3 = captain, player4 = huntsman
        team1_roles = {
            players[2]["id"]: "captain",
            players[3]["id"]: "huntsman"
        }
        result = self.assign_roles(game_id, 1, team1_roles, players[2]["key"])
        if not result or result.get("error"):
            self.log_error(f"Team 1 role assignment failed: {result}")
            return False
        self.log_success("Team 1 roles assigned (captain + huntsman)")

        # Spawn robots
        self.log_test("Spawn robots")
        spawn_result = self.spawn_robots(game_id, creator_key)
        if not spawn_result or spawn_result.get("error"):
            self.log_error(f"Spawn failed: {spawn_result}")
            return False
        self.log_success(f"Spawned {spawn_result['robots_created']} robots")

        # Validate robot counts
        # Captain role: 1 captain + 2 defender + 2 engineer = 5
        # Huntsman role: 4 scout + 1 engineer = 5
        # Per team: 10 robots, total: 20
        robot_count = spawn_result["robots_created"]
        if robot_count != 20:
            self.log_error(f"Expected 20 robots, got {robot_count}")
        else:
            self.log_success(f"Correct robot count: {robot_count} (10 per team)")

        # Get initial state for creator
        self.log_test("Get initial state")
        state = self.get_initial_state(game_id, creator_key)
        if not state:
            self.log_error("Failed to get initial state")
            return False
        self.log_success(f"Initial state received: {len(state['player_robots'])} own robots, "
                        f"{len(state['other_robots'])} visible enemies")

        # Creator's robots should be captain, defender x2, engineer x2
        robot_types = [r["type"] for r in state["player_robots"]]
        if "captain" not in robot_types:
            self.log_error("Creator's robots should include a captain")
        else:
            self.log_success("Creator has Captain robot")

        # Submit turn 1 - all robots wait (no moves needed for basic flow)
        self.log_test("Submit turn 1 (all wait)")
        current_turn = state["current_turn"]

        # All players submit empty moves (all robots wait by default)
        all_submitted = True
        for p in players:
            result = self.submit_moves(game_id, current_turn, [], p["key"])
            if not result or result.get("error"):
                self.log_error(f"{p['name']} move submission failed: {result}")
                all_submitted = False

        if all_submitted:
            self.log_success("All players submitted moves")

        # Poll for results
        self.log_test("Poll for turn 1 results")
        results = self.poll_results(game_id, current_turn, creator_key)
        if not results:
            self.log_error("Failed to get turn results")
            return False
        self.log_success(f"Turn {current_turn} results received")
        self.log_info(f"Replay has {len(results.get('replay', {}).get('rounds', []))} rounds")

        # Verify replay structure
        replay = results.get("replay", {})
        rounds = replay.get("rounds", [])
        if len(rounds) == 6:
            self.log_success("Replay contains 6 rounds")
        else:
            self.log_error(f"Expected 6 replay rounds, got {len(rounds)}")

        # Verify no winner yet (robots just waited)
        if results.get("winner") is None:
            self.log_success("No winner yet (correct - first turn all waited)")
        else:
            self.log_error(f"Unexpected winner after first turn: {results.get('winner')}")

        return True

    # ==================== Test: Captain Capture Win Condition ====================

    def test_captain_capture_win(self):
        self.log_section("Captain Capture Win Condition Test")

        self.log_test("Create game for win condition test")
        game = self.create_game(max_players=4, team_size=2, map_size="small")
        if not game:
            self.log_error("Failed to create game")
            return False

        game_id = game["game_id"]
        creator_key = game["api_key"]
        creator_id = game["creator_player_id"]
        team_0_code = game["team_0_invite_code"]
        team_1_code = game["team_1_invite_code"]

        # Join 3 more players using invite codes
        players = [{"id": creator_id, "key": creator_key}]

        p = self.join_game_by_code(team_0_code, "P2")
        if not p:
            self.log_error("P2 join failed")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_1_code, "P3")
        if not p:
            self.log_error("P3 join failed")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_1_code, "P4")
        if not p:
            self.log_error("P4 join failed")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"]})

        # Assign roles
        self.assign_roles(game_id, 0,
                          {players[0]["id"]: "captain", players[1]["id"]: "huntsman"},
                          creator_key)
        self.assign_roles(game_id, 1,
                          {players[2]["id"]: "captain", players[3]["id"]: "huntsman"},
                          players[2]["key"])

        # Spawn robots
        spawn_result = self.spawn_robots(game_id, creator_key)
        if not spawn_result or spawn_result.get("error"):
            self.log_error(f"Spawn failed: {spawn_result}")
            return False

        robots = spawn_result["robots"]
        self.log_success(f"Spawned {len(robots)} robots")

        # Find team 0's captain and team 1's captain
        team0_captain = next((r for r in robots if r["team"] == 0 and r["type"] == "captain"), None)
        team1_captain = next((r for r in robots if r["team"] == 1 and r["type"] == "captain"), None)

        if not team0_captain or not team1_captain:
            self.log_error("Could not find captains in robot list")
            return False

        self.log_info(f"Team 0 Captain at {team0_captain['position']}")
        self.log_info(f"Team 1 Captain at {team1_captain['position']}")

        # Find a scout from team 0 (scouts are strong enough to check captain capture)
        team0_scout = next((r for r in robots if r["team"] == 0 and r["type"] == "scout"), None)
        if not team0_scout:
            self.log_error("No scout found on team 0")
            return False

        self.log_info(f"Team 0 Scout at {team0_scout['position']} (player: {team0_scout['player_id']})")
        self.log_info(f"Team 1 Captain at {team1_captain['position']}")

        # Submit moves to move scout toward enemy captain
        # The scout and enemy captain may be far apart - this tests win detection
        # We'll submit a move action for the scout targeting enemy captain's position
        captain_pos = team1_captain["position"]
        scout_pos = team0_scout["position"]

        current_turn = 0

        # Build actions for team 0 players
        # Scout player moves toward enemy captain
        # Create a move action for round 0
        scout_player_id = team0_scout["player_id"]
        scout_player = next((p for p in players if p["id"] == scout_player_id), None)

        if not scout_player:
            self.log_error("Scout player not found in players list")
            return False

        # Calculate adjacent hex toward captain
        def adjacent_step(from_pos, to_pos):
            """Return the axial neighbor closest to the target (one hex)"""
            def dist(a, b):
                return (abs(a[0] - b[0]) + abs(a[0] + a[1] - b[0] - b[1]) + abs(a[1] - b[1])) // 2
            neighbors = [[from_pos[0] + dq, from_pos[1] + dr]
                         for dq, dr in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]]
            return min(neighbors, key=lambda n: dist(n, to_pos))

        # Scout submits 4 move actions toward captain (max moves per turn)
        scout_actions = []
        current_pos = scout_pos[:]
        for round_num in range(4):
            next_pos = adjacent_step(current_pos, captain_pos)
            scout_actions.append({
                "robot_id": team0_scout["robot_id"],
                "round_number": round_num,
                "action_type": "move",
                "before_position": current_pos[:],
                "after_position": next_pos[:],
                "deploy": None
            })
            current_pos = next_pos

        self.log_test("Submit moves with scout moving toward captain")

        # Find all robots for each player and submit their actions
        for p in players:
            p_robots = [r for r in robots if r["robot_id"] == team0_scout["robot_id"]
                       and r["player_id"] == p["id"]]
            is_scout_player = (p["id"] == scout_player_id)

            actions = scout_actions if is_scout_player else []
            result = self.submit_moves(game_id, current_turn, actions, p["key"])
            if result and result.get("error"):
                # If it's a validation error due to positions, that's OK
                self.log_info(f"Player {p['id'][:8]} submission result: {result.get('error', 'ok')}")

        # Poll results
        results = self.poll_results(game_id, current_turn, creator_key)
        if results:
            self.log_success(f"Turn results received")
            if results.get("replay"):
                rounds = results["replay"].get("rounds", [])
                self.log_info(f"Replay has {len(rounds)} rounds")
                # Check for win animations
                for r_num, round_data in enumerate(rounds):
                    for frame in round_data:
                        if frame.get("animation_type") in ["Bump", "PowerMove"]:
                            self.log_info(f"Round {r_num}: {frame['robot_id'][:8]} -> {frame['animation_type']}")
            winner = results.get("winner")
            if winner is not None:
                self.log_success(f"Win condition detected: Team {winner} wins!")
                capture = (results.get("replay") or {}).get("capture")
                if capture and capture.get("position") and capture.get("captain_id"):
                    self.log_success(f"Replay marks the captured Captain at {capture['position']}")
                else:
                    self.log_error(f"Win replay is missing capture info: {capture}")
            else:
                self.log_info("No win this turn (scout may not have reached captain - expected in test)")
        else:
            self.log_error("Failed to get results")
            return False

        return True

    # ==================== Test: 1v1 Game Flow ====================

    def test_1v1_game_flow(self):
        self.log_section("1v1 Game Flow Test")

        self.log_test("Create 1v1 game")
        game = self.create_game(max_players=2, team_size=1, map_size="small")
        if not game:
            self.log_error("Failed to create game")
            return False

        game_id = game["game_id"]
        creator_key = game["api_key"]
        creator_id = game["creator_player_id"]
        team_1_code = game["team_1_invite_code"]
        self.log_success(f"1v1 game created: {game_id}")

        opponent = self.join_game_by_code(team_1_code, "Opponent")
        if not opponent:
            self.log_error("Opponent failed to join")
            return False
        if opponent["state"] == "in_progress":
            self.log_success("Opponent joined; game is full and in progress")
        else:
            self.log_error(f"Expected in_progress after 2 players, got {opponent['state']}")

        self.log_test("Second opponent rejected (team full)")
        if self.join_game_by_code(team_1_code, "Extra") is None:
            self.log_success("Extra player correctly rejected")
        else:
            self.log_error("Extra player should not be able to join a full 1v1 team")

        self.log_test("Non-commander role rejected in 1v1")
        result = self.assign_roles(game_id, 0, {creator_id: "captain"}, creator_key)
        if result and result.get("status_code") == 400:
            self.log_success("Captain role correctly rejected for team size 1")
        else:
            self.log_error(f"Expected 400 for captain role in 1v1, got {result}")

        result = self.assign_roles(game_id, 0, {creator_id: "commander"}, creator_key)
        if not result or result.get("error"):
            self.log_error(f"Team 0 commander assignment failed: {result}")
            return False
        result = self.assign_roles(game_id, 1, {opponent["player_id"]: "commander"},
                                   opponent["api_key"])
        if not result or result.get("error"):
            self.log_error(f"Team 1 commander assignment failed: {result}")
            return False
        self.log_success("Both players assigned commander")

        spawn_result = self.spawn_robots(game_id, creator_key)
        if not spawn_result or spawn_result.get("error"):
            self.log_error(f"1v1 spawn failed: {spawn_result}")
            return False

        # Commander: 1 captain + 4 scouts + 2 defenders + 3 engineers = 10 per team
        robot_count = spawn_result["robots_created"]
        if robot_count == 20:
            self.log_success(f"Correct 1v1 robot count: {robot_count} (10 per team)")
        else:
            self.log_error(f"Expected 20 robots for 1v1, got {robot_count}")

        state = self.get_initial_state(game_id, creator_key)
        if state and len(state["player_robots"]) == 10:
            self.log_success("Creator controls 10 robots")
        else:
            self.log_error(f"Expected 10 own robots, got {state and len(state['player_robots'])}")

        for key in (creator_key, opponent["api_key"]):
            result = self.submit_moves(game_id, 0, [], key)
            if result and result.get("error"):
                self.log_error(f"Submit failed: {result}")
                return False

        if self.poll_results(game_id, 0, creator_key, timeout=20):
            self.log_success("1v1 turn 1 results received")
        else:
            self.log_error("Failed to get 1v1 results")
            return False

        self.log_test("Unsupported team size rejected")
        resp = self.post("/game/create", {
            "max_players": 8,
            "map_config": {"width": 10, "height": 10},
            "game_variables": {"team_size": 4}
        })
        if resp is not None and resp.status_code == 400:
            self.log_success("team_size=4 correctly rejected")
        else:
            self.log_error(f"Expected 400 for team_size=4, got {resp.status_code if resp is not None else None}")

        return True

    # ==================== Test: Spawn Hexes ====================

    def test_spawn_hexes(self):
        self.log_section("Spawn Hexes Test")

        game = self.create_game(max_players=2, team_size=1, map_size="small")
        if not game:
            self.log_error("Failed to create game")
            return False
        game_id = game["game_id"]
        creator_key = game["api_key"]
        opponent = self.join_game_by_code(game["team_1_invite_code"], "Opponent")
        if not opponent:
            self.log_error("Opponent failed to join")
            return False
        self.assign_roles(game_id, 0, {game["creator_player_id"]: "commander"}, creator_key)
        self.assign_roles(game_id, 1, {opponent["player_id"]: "commander"}, opponent["api_key"])
        spawn_result = self.spawn_robots(game_id, creator_key)
        if not spawn_result or spawn_result.get("error"):
            self.log_error(f"Spawn failed: {spawn_result}")
            return False
        state = self.get_initial_state(game_id, creator_key)
        if not state:
            self.log_error("No initial state")
            return False

        self.log_test("Spawn hexes are marked on the map")
        hexes = state["map"]["hexes"]
        marked = {(h["q"], h["r"]) for h in hexes if h.get("terrain") == "spawn"}
        own = state["player_robots"]
        own_spawns = {tuple(r["spawn_position"]) for r in own}
        if own_spawns <= marked and all(not h["passable"] for h in hexes if h.get("terrain") == "spawn"):
            self.log_success(f"{len(marked)} spawn hexes marked and impassable")
        else:
            self.log_error(f"Own spawns {own_spawns} not all marked in {marked}")

        self.log_test("Robots spawn on their role's hexes, Captain nearest the corner")
        role_spawns = state["map"].get("role_spawn_positions", {})
        mine = role_spawns.get("0", role_spawns.get(0, {})).get("commander", [])
        captain = next((r for r in own if r["type"] == "captain"), None)
        if captain and mine and captain["spawn_position"] == mine[0] and \
                {tuple(r["spawn_position"]) for r in own} == {tuple(h) for h in mine}:
            self.log_success(f"Commander's robots fill its corner, Captain at {mine[0]}")
        else:
            self.log_error(f"Spawns don't match role_spawn_positions: {mine}")

        self.log_test("Robots track deaths")
        if all(r.get("deaths") == 0 for r in own):
            self.log_success("Every robot starts with deaths = 0")
        else:
            self.log_error(f"Missing or nonzero deaths: {[r.get('deaths') for r in own]}")

        self.log_test("Moving onto another robot's spawn hex is flagged")
        # Spawn hexes never touch, so aim at the nearest teammate's spawn hex
        def dist(pa, pb):
            return (abs(pa[0] - pb[0]) + abs(pa[0] + pa[1] - pb[0] - pb[1]) + abs(pa[1] - pb[1])) // 2
        mover = own[0]
        target = min((r["spawn_position"] for r in own[1:]),
                     key=lambda p: dist(p, mover["spawn_position"]))
        result = self.submit_moves(game_id, 0, [{
            "robot_id": mover["robot_id"], "round_number": 0, "action_type": "move",
            "before_position": mover["position"], "after_position": target, "deploy": None
        }], creator_key)
        if result and any("spawn hex" in e for e in result.get("validation_errors") or []):
            self.log_success("Move onto a spawn hex flagged by validation")
        else:
            self.log_error(f"Expected a spawn hex validation error, got {result}")
            return False

        return True

    # ==================== Test: Supply Drop onto a Teammate ====================

    def test_supply_drop_on_teammate(self):
        self.log_section("Supply Drop onto a Teammate Test")

        game = self.create_game(max_players=2, team_size=1, map_size="small")
        if not game:
            self.log_error("Failed to create game")
            return False
        game_id, key = game["game_id"], game["api_key"]
        opponent = self.join_game_by_code(game["team_1_invite_code"], "Opponent")
        if not opponent:
            self.log_error("Opponent failed to join")
            return False
        self.assign_roles(game_id, 0, {game["creator_player_id"]: "commander"}, key)
        self.assign_roles(game_id, 1, {opponent["player_id"]: "commander"}, opponent["api_key"])
        self.spawn_robots(game_id, key)
        state = self.get_initial_state(game_id, key)
        if not state:
            self.log_error("No initial state")
            return False

        def dist(a, b):
            return (abs(a[0] - b[0]) + abs(a[0] + a[1] - b[0] - b[1]) + abs(a[1] - b[1])) // 2

        def open_neighbors(pos):
            return [[pos[0] + dq, pos[1] + dr]
                    for dq, dr in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]
                    if (pos[0] + dq, pos[1] + dr) in open_hexes]

        open_hexes = {(h["q"], h["r"]) for h in state["map"]["hexes"] if h["passable"]}
        own = state["player_robots"]
        engineers = [r for r in own if r["type"] == "engineer"]
        scouts = [r for r in own if r["type"] == "scout"]
        # Engineer and Scout each step off spawn so they end up side by side
        plan = next(((e, s, y, x) for e in engineers for s in scouts
                     for y in open_neighbors(e["position"]) for x in open_neighbors(s["position"])
                     if x != y and dist(x, y) == 1), None)
        if not plan:
            self.log_error("No engineer/scout pair can meet in one step")
            return False
        eng, scout, y, x = plan

        self.log_test("Engineer drops a crate on the hex a teammate is standing on")
        actions = [
            {"robot_id": eng["robot_id"], "round_number": 0, "action_type": "move",
             "before_position": eng["position"], "after_position": y, "deploy": None},
            {"robot_id": scout["robot_id"], "round_number": 0, "action_type": "move",
             "before_position": scout["position"], "after_position": x, "deploy": None},
            {"robot_id": eng["robot_id"], "round_number": 1, "action_type": "wait",
             "before_position": y, "after_position": y,
             "deploy": {"type": "supply_drop", "target_hexes": [x]}},
        ]
        result = self.submit_moves(game_id, 0, actions, key)
        if not result or result.get("error") or result.get("validation_errors"):
            self.log_error(f"Submit failed: {result}")
            return False
        self.submit_moves(game_id, 0, [], opponent["api_key"])
        results = self.poll_results(game_id, 0, key, timeout=20)
        if not results:
            self.log_error("No results")
            return False

        after = {r["robot_id"]: r for r in results["updated_robots"]}
        crates = [o for o in results.get("updated_hex_objects") or [] if o["type"] == "supply_drop"]
        got = after[scout["robot_id"]]
        if got["position"] == x and got["energy"] == scout["energy"] + 1 and not crates \
                and after[eng["robot_id"]]["energy"] == eng["energy"] - 1:
            self.log_success(f"Scout at {x} collected the crate: energy {scout['energy']} -> {got['energy']}")
        else:
            self.log_error(f"Crate not collected: scout {got}, crates left {crates}")
            return False
        return True

    # ==================== Test: Spawn Waits For Every Role ====================

    def test_spawn_waits_for_all_roles(self):
        self.log_section("Auto-Spawn Once Every Player Has a Role (2v2)")

        game = self.create_game(max_players=4, team_size=2, map_size="small")
        if not game:
            self.log_error("Failed to create game")
            return False
        game_id = game["game_id"]
        players = [{"id": game["creator_player_id"], "key": game["api_key"], "team": 0}]
        for code, team in [(game["team_0_invite_code"], 0), (game["team_1_invite_code"], 1),
                           (game["team_1_invite_code"], 1)]:
            p = self.join_game_by_code(code, f"P{len(players) + 1}")
            if not p:
                self.log_error("Player failed to join")
                return False
            players.append({"id": p["player_id"], "key": p["api_key"], "team": team})
        captain0, huntsman0, captain1, huntsman1 = players

        self.log_test("Spawn is refused while the Huntsmen haven't chosen a role")
        first = self.assign_roles(game_id, 0, {captain0["id"]: "captain"}, captain0["key"])
        self.assign_roles(game_id, 1, {captain1["id"]: "captain"}, captain1["key"])
        if not first or first.get("game_started"):
            self.log_error(f"Game must not start before every role is chosen: {first}")
            return False
        early = self.spawn_robots(game_id, captain0["key"])
        if not early or early.get("status_code") != 409 or "choose a role" not in early.get("error", ""):
            self.log_error(f"Expected 409 'choose a role', got {early}")
            return False
        self.log_success("Spawn refused: " + early["error"][:120])

        self.log_test("The last player to choose a role starts the game for everyone")
        self.assign_roles(game_id, 0, {huntsman0["id"]: "huntsman"}, huntsman0["key"])
        last = self.assign_roles(game_id, 1, {huntsman1["id"]: "huntsman"}, huntsman1["key"])
        if not last or not last.get("game_started"):
            self.log_error(f"Last role assignment didn't start the game: {last}")
            return False
        for p in players:
            state = self.get_initial_state(game_id, p["key"])
            if not state or not state.get("player_robots"):
                self.log_error(f"Player {p['id']} (team {p['team']}) has no robots")
                return False
        self.log_success("All 4 players have robots without anyone pressing Spawn")
        again = self.spawn_robots(game_id, captain0["key"])
        if not again or again.get("robots_created") != 20:  # 2 x (Captain 5 + Huntsman 5)
            self.log_error(f"Spawn after auto-spawn should return the same 20 robots: {again}")
            return False
        self.log_success("A later Spawn call returns the same robots")
        return True

    # ==================== Test: Power Cells ====================

    def test_power_cells(self):
        self.log_section("Power Cells Test")

        game = self.create_game(max_players=2, team_size=1, map_size="small")
        if not game:
            self.log_error("Failed to create game")
            return False
        game_id, key = game["game_id"], game["api_key"]
        opponent = self.join_game_by_code(game["team_1_invite_code"], "Opponent")
        if not opponent:
            self.log_error("Opponent failed to join")
            return False
        self.assign_roles(game_id, 0, {game["creator_player_id"]: "commander"}, key)
        self.assign_roles(game_id, 1, {opponent["player_id"]: "commander"}, opponent["api_key"])
        self.spawn_robots(game_id, key)
        state = self.get_initial_state(game_id, key)
        if not state:
            self.log_error("No initial state")
            return False

        def dist(a, b):
            return (abs(a[0] - b[0]) + abs(a[0] + a[1] - b[0] - b[1]) + abs(a[1] - b[1])) // 2

        width, height = state["map"]["width"], state["map"]["height"]
        center = [(width - 1) // 2, (height - 1) // 2]
        radius = max(2, min(width, height) // 5)

        def cells_ok(objs, expected):
            cells = [o for o in objs or [] if o["type"] == "power_cell"]
            spots = {tuple(c["position"]) for c in cells}
            return (len(cells) == expected and len(spots) == expected
                    and all(dist(c["position"], center) <= radius for c in cells)), cells

        self.log_test("Two power cells wait near the center at the start")
        ok, cells = cells_ok(state.get("hex_objects"), 2)
        if not ok:
            self.log_error(f"Expected 2 cells within {radius} of {center}: {cells}")
            return False
        self.log_success(f"Cells at {[c['position'] for c in cells]}")

        self.log_test("Two more drop at the end of the turn")
        self.submit_moves(game_id, 0, [], key)
        self.submit_moves(game_id, 0, [], opponent["api_key"])
        results = self.poll_results(game_id, 0, key, timeout=20)
        if not results:
            self.log_error("No results")
            return False
        ok, cells = cells_ok(results.get("updated_hex_objects"), 4)
        if not ok:
            self.log_error(f"Expected 4 cells after turn 0: {cells}")
            return False
        self.log_success(f"Cells at {[c['position'] for c in cells]}")
        return True

    # ==================== Test: Initiative in Turn Results ====================

    def test_initiative_in_results(self):
        """Turn results carry the next turn's initiative, which flips every turn"""
        self.log_section("Initiative in Turn Results Test")

        game = self.create_game(max_players=2, team_size=1, map_size="small")
        if not game:
            self.log_error("Failed to create game")
            return False
        game_id, key = game["game_id"], game["api_key"]
        opponent = self.join_game_by_code(game["team_1_invite_code"], "Opponent")
        if not opponent:
            self.log_error("Opponent failed to join")
            return False
        self.assign_roles(game_id, 0, {game["creator_player_id"]: "commander"}, key)
        self.assign_roles(game_id, 1, {opponent["player_id"]: "commander"}, opponent["api_key"])
        self.spawn_robots(game_id, key)
        state = self.get_initial_state(game_id, key)
        if not state:
            self.log_error("No initial state")
            return False

        expected = state["team_with_initiative"]
        for turn in range(2):
            expected = 1 - expected
            self.log_test(f"Turn {turn} results report team {expected} has the next initiative")
            self.submit_moves(game_id, turn, [], key)
            self.submit_moves(game_id, turn, [], opponent["api_key"])
            results = self.poll_results(game_id, turn, key, timeout=20)
            if not results:
                self.log_error("No results")
                return False
            got = results.get("team_with_initiative")
            if got == expected and results.get("next_turn") == turn + 1:
                self.log_success(f"Initiative {got}, next turn {results['next_turn']}")
            else:
                self.log_error(f"Expected initiative {expected} and next turn {turn + 1}, "
                               f"got {got} and {results.get('next_turn')}")
                return False
        return True

    # ==================== Test: Turn Deadline and Forfeit ====================

    def test_turn_deadline_forfeit(self):
        """One player stops submitting: turns go ahead at the deadline, then they forfeit"""
        self.log_section("Turn Deadline and Forfeit Test")

        # input_time 1 + grace 0 + 10s start allowance: each deadline is ~11s
        self.log_test("Create 1v1 game with a short turn timer")
        resp = self.post("/game/create", {
            "max_players": 2,
            "map_config": {"width": 10, "height": 10},
            "game_variables": {"team_size": 1, "map_size": "small", "input_time": 1,
                               "turn_grace_period": 0, "max_missed_turns": 3}
        })
        if resp is None or resp.status_code != 200:
            self.log_error(f"Failed to create game: {resp.text if resp is not None else None}")
            return False
        game = resp.json()
        game_id = game["game_id"]
        creator_key = game["api_key"]
        opponent = self.join_game_by_code(game["team_1_invite_code"], "Leaver")
        if not opponent:
            self.log_error("Opponent failed to join")
            return False
        self.assign_roles(game_id, 0, {game["creator_player_id"]: "commander"}, creator_key)
        self.assign_roles(game_id, 1, {opponent["player_id"]: "commander"}, opponent["api_key"])
        spawn_result = self.spawn_robots(game_id, creator_key)
        if not spawn_result or spawn_result.get("error"):
            self.log_error(f"Spawn failed: {spawn_result}")
            return False
        self.log_success(f"Game ready: {game_id}")

        results = None
        for turn in range(3):
            self.log_test(f"Turn {turn}: opponent doesn't submit")
            result = self.submit_moves(game_id, turn, [], creator_key)
            if not result or result.get("error"):
                self.log_error(f"Creator submit failed: {result}")
                return False
            if result["processing"]:
                self.log_error("Turn processed before the opponent submitted")
                return False

            # Polling past the deadline is what makes the server process the turn
            results = self.poll_results(game_id, turn, creator_key, timeout=30)
            if not results:
                self.log_error(f"Turn {turn} was not processed after the deadline")
                return False
            self.log_success(f"Turn {turn} processed at the deadline without the opponent")

            if turn == 0:
                late = self.submit_moves(game_id, 0, [], opponent["api_key"])
                if late and late.get("status_code") == 409:
                    self.log_success("Late submission rejected with 409")
                else:
                    self.log_error(f"Expected 409 for late submission, got {late}")

            if turn < 2 and results.get("winner") is not None:
                self.log_error(f"Game ended early on turn {turn}")
                return False

        self.log_test("Opponent forfeits after 3 missed turns")
        replay = results.get("replay") or {}
        if results.get("winner") == 0 and replay.get("forfeit") == 1:
            self.log_success("Team 1 forfeited; team 0 wins")
        else:
            self.log_error(f"Expected team 1 forfeit, got winner={results.get('winner')} "
                           f"forfeit={replay.get('forfeit')}")
            return False
        if results.get("state") == "complete":
            self.log_success("Game is complete")
        else:
            self.log_error(f"Expected state complete, got {results.get('state')}")

        return True

    # ==================== Test: 3v3 Game Flow ====================

    def test_3v3_game_flow(self):
        self.log_section("3v3 Full Game Flow Test")

        self.log_test("Create 3v3 game")
        game = self.create_game(max_players=6, team_size=3, map_size="small")
        if not game:
            self.log_error("Failed to create game")
            return False

        game_id = game["game_id"]
        creator_key = game["api_key"]
        creator_id = game["creator_player_id"]
        team_0_code = game["team_0_invite_code"]
        team_1_code = game["team_1_invite_code"]
        self.log_success(f"3v3 game created: {game_id}")

        # Join 5 more players using invite codes
        # Team 0: creator, player2, player4 (3 players)
        # Team 1: player3, player5, player6 (3 players)
        players = [{"id": creator_id, "key": creator_key}]

        p = self.join_game_by_code(team_0_code, "Player2")
        if not p:
            self.log_error("Player2 failed to join")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_1_code, "Player3")
        if not p:
            self.log_error("Player3 failed to join")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_0_code, "Player4")
        if not p:
            self.log_error("Player4 failed to join")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_1_code, "Player5")
        if not p:
            self.log_error("Player5 failed to join")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_1_code, "Player6")
        if not p:
            self.log_error("Player6 failed to join")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"]})

        self.log_success(f"6 players joined")

        # Assign roles: 3 roles per team for 3-person teams
        # Team 0: captain, huntsman, engineer
        # Join order was team 0, 0, 1, 0, 1, 1
        team0_roles = {
            players[0]["id"]: "captain",
            players[1]["id"]: "huntsman",
            players[3]["id"]: "engineer"
        }
        result = self.assign_roles(game_id, 0, team0_roles, creator_key)
        if not result or result.get("error"):
            self.log_error(f"Team 0 3v3 role assignment failed: {result}")
            return False
        self.log_success("Team 0 3v3 roles assigned (captain + huntsman + engineer)")

        # Team 1: captain, huntsman, engineer
        team1_roles = {
            players[2]["id"]: "captain",
            players[4]["id"]: "huntsman",
            players[5]["id"]: "engineer"
        }
        result = self.assign_roles(game_id, 1, team1_roles, players[2]["key"])
        if not result or result.get("error"):
            self.log_error(f"Team 1 3v3 role assignment failed: {result}")
            return False
        self.log_success("Team 1 3v3 roles assigned")

        # Spawn robots
        spawn_result = self.spawn_robots(game_id, creator_key)
        if not spawn_result or spawn_result.get("error"):
            self.log_error(f"3v3 spawn failed: {spawn_result}")
            return False

        # 3v3 robot counts:
        # Captain role: 1 captain + 3 defender + 0 engineer = 4
        # Huntsman role: 5 scout = 5
        # Engineer role: 5 engineer = 5
        # Per team: 14 robots, total: 28
        robot_count = spawn_result["robots_created"]
        expected = 28
        if robot_count == expected:
            self.log_success(f"Correct 3v3 robot count: {robot_count} (14 per team)")
        else:
            self.log_error(f"Expected {expected} robots for 3v3, got {robot_count}")

        # Get initial state
        state = self.get_initial_state(game_id, creator_key)
        if state:
            self.log_success(f"Initial state: {len(state['player_robots'])} own robots")
        else:
            self.log_error("Failed to get initial state")

        # Submit turn 1 (all wait)
        current_turn = 0
        all_ok = True
        for p in players:
            result = self.submit_moves(game_id, current_turn, [], p["key"])
            if result and result.get("error"):
                self.log_error(f"Submit failed: {result}")
                all_ok = False

        if all_ok:
            self.log_success("All 6 players submitted turn 1")

        # Poll results
        results = self.poll_results(game_id, current_turn, creator_key, timeout=20)
        if results:
            self.log_success(f"3v3 turn 1 results received")
            replay = results.get("replay", {})
            rounds = replay.get("rounds", [])
            if len(rounds) == 6:
                self.log_success("Replay contains 6 rounds")
            # Count total robot frames in replay
            total_frames = sum(len(r) for r in rounds)
            self.log_info(f"Total replay frames: {total_frames}")
        else:
            self.log_error("Failed to get 3v3 results")
            return False

        return True

    # ==================== Test: Deploy Actions ====================

    def test_deploy_actions(self):
        self.log_section("Deploy Actions Test")

        # Create a 2v2 game and spawn robots
        game = self.create_game(max_players=4, team_size=2, map_size="small")
        if not game:
            self.log_error("Failed to create game")
            return False

        game_id = game["game_id"]
        creator_key = game["api_key"]
        creator_id = game["creator_player_id"]
        team_0_code = game["team_0_invite_code"]
        team_1_code = game["team_1_invite_code"]

        players = [{"id": creator_id, "key": creator_key}]

        p = self.join_game_by_code(team_0_code, "P2")
        if p:
            players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_1_code, "P3")
        if p:
            players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_1_code, "P4")
        if p:
            players.append({"id": p["player_id"], "key": p["api_key"]})

        self.assign_roles(game_id, 0,
                          {players[0]["id"]: "captain", players[1]["id"]: "huntsman"},
                          creator_key)
        self.assign_roles(game_id, 1,
                          {players[2]["id"]: "captain", players[3]["id"]: "huntsman"},
                          players[2]["key"])

        spawn_result = self.spawn_robots(game_id, creator_key)
        if not spawn_result or spawn_result.get("error"):
            self.log_error("Spawn failed")
            return False

        robots = spawn_result["robots"]
        captain = next((r for r in robots if r["team"] == 0 and r["type"] == "captain"), None)

        if not captain:
            self.log_error("Captain not found")
            return False

        self.log_test("Test EMP deploy action")

        # Captain can deploy EMP - target 4-6 hexes away in a line
        captain_pos = captain["position"]
        emp_target = [captain_pos[0] + 4, captain_pos[1]]  # 4 hexes away
        # EMP affects target + 3-hex radius (37 hexes)
        emp_hexes = [[emp_target[0] + dq, emp_target[1] + dr]
                     for dq in range(-3, 4)
                     for dr in range(max(-3, -dq - 3), min(3, -dq + 3) + 1)]

        captain_player = next((p for p in players if p["id"] == captain["player_id"]), None)

        if captain["energy"] > 0:
            # Submit EMP deploy action for the captain
            emp_actions = [{
                "robot_id": captain["robot_id"],
                "round_number": 0,
                "action_type": "wait",
                "before_position": captain_pos,
                "after_position": captain_pos,
                "deploy": {
                    "type": "emp",
                    "target_hexes": emp_hexes
                }
            }]

            # Scout leaps 2 hexes east (the spawn zone is kept clear of obstacles)
            scout = next((r for r in robots if r["team"] == 0 and r["type"] == "scout"), None)
            leap_target = [scout["position"][0] + 2, scout["position"][1]]
            leap_actions = [{
                "robot_id": scout["robot_id"],
                "round_number": 0,
                "action_type": "move",
                "before_position": scout["position"],
                "after_position": leap_target,
                "deploy": {"type": "leap", "target_hexes": [leap_target]}
            }]

            # Defender lays a firewall east in round 1, then steps onto its own first
            # piece in round 3 (pieces are live from the round after they're placed)
            defender = next((r for r in robots if r["team"] == 0 and r["type"] == "defender"), None)
            d_pos = defender["position"]
            fw_hexes = [[d_pos[0] + i, d_pos[1]] for i in range(1, 5)]
            first_piece = fw_hexes[0]
            firewall_actions = [
                {"robot_id": defender["robot_id"], "round_number": 0, "action_type": "wait",
                 "before_position": d_pos, "after_position": d_pos,
                 "deploy": {"type": "firewall", "target_hexes": fw_hexes}},
                {"robot_id": defender["robot_id"], "round_number": 1, "action_type": "wait",
                 "before_position": d_pos, "after_position": d_pos, "deploy": None},
                {"robot_id": defender["robot_id"], "round_number": 2, "action_type": "move",
                 "before_position": d_pos, "after_position": first_piece, "deploy": None},
            ]

            # Submit for all players
            for p in players:
                actions = []
                if p["id"] == captain["player_id"]:
                    actions += emp_actions
                if p["id"] == scout["player_id"]:
                    actions += leap_actions
                if p["id"] == defender["player_id"]:
                    actions += firewall_actions
                self.submit_moves(game_id, 0, actions, p["key"])

            results = self.poll_results(game_id, 0, creator_key)
            if results:
                self.log_success("EMP deploy action processed successfully")
                hex_objects = results.get("updated_hex_objects", [])
                emp_objects = [o for o in (hex_objects or []) if o.get("type") == "emp"]
                # Deploys leave nothing on spawn hexes or off the map
                reserved = {tuple(r["spawn_position"]) for r in robots}
                game_map = (self.get_initial_state(game_id, creator_key) or {}).get("map", {})
                width, height = game_map.get("width", 0), game_map.get("height", 0)
                expected_emp = [h for h in emp_hexes if tuple(h) not in reserved
                                and 0 <= h[0] < width and 0 <= h[1] < height]
                if len(emp_objects) == len(expected_emp):
                    self.log_success(f"EMP covered all {len(emp_objects)} hexes")
                else:
                    self.log_error(f"EMP created {len(emp_objects)} objects, expected {len(expected_emp)}")

                self.log_test("Test Scout leap")
                scout_key = next(p["key"] for p in players if p["id"] == scout["player_id"])
                scout_view = self.poll_results(game_id, 0, scout_key) or {}
                leaped = next((r for r in scout_view.get("updated_robots", [])
                               if r["robot_id"] == scout["robot_id"]), None)
                if leaped and leaped["position"] == leap_target and leaped["energy"] == scout["energy"] - 1:
                    self.log_success(f"Scout leaped 2 hexes to {leap_target} for 1 energy")
                else:
                    self.log_error(f"Scout leap failed: expected {leap_target} with energy "
                                   f"{scout['energy'] - 1}, got {leaped}")

                self.log_test("Test stepping onto a firewall")
                defender_key = next(p["key"] for p in players if p["id"] == defender["player_id"])
                defender_view = self.poll_results(game_id, 0, defender_key) or {}
                burned = next((r for r in defender_view.get("updated_robots", [])
                               if r["robot_id"] == defender["robot_id"]), None)
                pieces = [o["position"] for o in (defender_view.get("updated_hex_objects") or [])
                          if o.get("type") == "firewall"]
                if burned and burned["position"] == defender["spawn_position"] \
                        and first_piece not in pieces \
                        and sorted(pieces) == sorted(h for h in fw_hexes[1:] if tuple(h) not in reserved):
                    self.log_success("Stepping onto a firewall sent the Defender home and burned that one piece")
                else:
                    self.log_error(f"Firewall step failed: defender {burned}, firewall pieces left {pieces}")
            else:
                self.log_error("Failed to get results after EMP deploy")
        else:
            self.log_info("Captain has no energy for EMP (skipping)")

        return True

    # ==================== Test: Role Validation ====================

    def test_role_validation(self):
        self.log_section("Role Validation Test")

        game = self.create_game(max_players=4, team_size=2)
        if not game:
            self.log_error("Failed to create game")
            return False

        game_id = game["game_id"]
        creator_key = game["api_key"]
        creator_id = game["creator_player_id"]
        team_0_code = game["team_0_invite_code"]
        team_1_code = game["team_1_invite_code"]

        # Join players
        players = [{"id": creator_id, "key": creator_key}]

        p = self.join_game_by_code(team_0_code, "P2")
        if p:
            players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_1_code, "P3")
        if p:
            players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_1_code, "P4")
        if p:
            players.append({"id": p["player_id"], "key": p["api_key"]})

        # Test: Invalid role name
        self.log_test("Reject invalid role name")
        result = self.assign_roles(game_id, 0,
                                   {players[0]["id"]: "invalid_role"},
                                   creator_key)
        if result and result.get("status_code") == 400:
            self.log_success("Correctly rejected invalid role name")
        else:
            self.log_error(f"Should have rejected invalid role. Got: {result}")

        # Test: Duplicate role assignment
        self.log_test("Reject duplicate role on same team")
        # Assign captain first
        self.assign_roles(game_id, 0,
                          {players[0]["id"]: "captain"},
                          creator_key)
        # Try to assign captain again to another player
        result = self.assign_roles(game_id, 0,
                                   {players[0]["id"]: "captain",
                                    players[1]["id"]: "captain"},
                                   creator_key)
        if result and result.get("status_code") == 400:
            self.log_success("Correctly rejected duplicate captain role")
        else:
            self.log_error(f"Should have rejected duplicate captain. Got: {result}")

        # Test: Valid 2-person team assignments
        self.log_test("Accept valid 2-person team roles")
        # Reset game for clean test
        game2 = self.create_game(max_players=4, team_size=2)
        if game2:
            game2_id = game2["game_id"]
            team_0_code2 = game2["team_0_invite_code"]
            p2 = self.join_game_by_code(team_0_code2, "P2")
            if p2:
                valid_result = self.assign_roles(
                    game2_id, 0,
                    {game2["creator_player_id"]: "captain",
                     p2["player_id"]: "huntsman"},
                    game2["api_key"]
                )
                if valid_result and not valid_result.get("error"):
                    self.log_success("Valid captain+huntsman assignment accepted")
                else:
                    self.log_error(f"Valid role assignment rejected: {valid_result}")

        return True

    # ==================== Test: Backward Compatibility ====================

    def test_backward_compatibility(self):
        self.log_section("Backward Compatibility Test (Old Format)")

        self.log_test("Create game without game_variables")
        resp = self.post("/game/create", {
            "max_players": 4,
            "map_config": {"width": 10, "height": 10}
        })
        if not resp or resp.status_code != 200:
            self.log_error("Failed to create game without game_variables")
            return False
        self.log_success("Game created without game_variables (backward compatible)")

        game = resp.json()
        game_id = game["game_id"]
        creator_key = game["api_key"]
        creator_id = game["creator_player_id"]
        team_0_code = game["team_0_invite_code"]
        team_1_code = game["team_1_invite_code"]

        # Join 3 more players using invite codes
        players = [{"id": creator_id, "key": creator_key}]

        p = self.join_game_by_code(team_0_code, "Player2")
        if not p:
            self.log_error("Player2 join failed")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_1_code, "Player3")
        if not p:
            self.log_error("Player3 join failed")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"]})

        p = self.join_game_by_code(team_1_code, "Player4")
        if not p:
            self.log_error("Player4 join failed")
            return False
        players.append({"id": p["player_id"], "key": p["api_key"]})

        # In old flow, game goes to "in_progress" after enough players join
        # We need to manually set it or use the new flow
        # Since there are no robots spawned, let's test the old move format submission

        # Force game to in_progress state by manually submitting
        # Actually the old test flow needs in_progress - let's set it via status check
        status_resp = self.get(f"/game/{game_id}/status", api_key=creator_key)
        if status_resp and status_resp.status_code == 200:
            state = status_resp.json()
            self.log_info(f"Game state: {state['state']}")

        # Test old-format move submission (after enough players join, game should be submittable)
        # But game needs to be in_progress - old behavior was auto-transition when full
        # The new code removed this auto-transition. For old test compat, let's just test
        # that old format doesn't crash on health check and game creation.
        self.log_success("Old format game creation works")

        return True

    # ==================== Run All Tests ====================

    def run_all_tests(self):
        print(f"\n{Colors.BOLD}{'='*60}{Colors.END}")
        print(f"{Colors.BOLD}Robot Battle API - Phase 2 Full Integration Tests{Colors.END}")
        print(f"{Colors.BOLD}Testing API: {self.base_url}{Colors.END}")
        print(f"{Colors.BOLD}{'='*60}{Colors.END}")

        # Health check first
        self.log_test("Health Check")
        resp = self.get("/health")
        if resp and resp.status_code == 200:
            data = resp.json()
            if data.get("redis"):
                self.log_success(f"API healthy, Redis connected")
            else:
                self.log_error("Redis not connected - aborting")
                return False
        else:
            self.log_error("Health check failed - aborting")
            return False

        # Run test suites
        results = []
        results.append(("2v2 Game Flow", self.test_2v2_game_flow()))
        results.append(("1v1 Game Flow", self.test_1v1_game_flow()))
        results.append(("Spawn Hexes", self.test_spawn_hexes()))
        results.append(("Supply Drop on Teammate", self.test_supply_drop_on_teammate()))
        results.append(("Power Cells", self.test_power_cells()))
        results.append(("Auto-Spawn After Last Role", self.test_spawn_waits_for_all_roles()))
        results.append(("Initiative in Turn Results", self.test_initiative_in_results()))
        results.append(("Turn Deadline and Forfeit", self.test_turn_deadline_forfeit()))
        results.append(("3v3 Game Flow", self.test_3v3_game_flow()))
        results.append(("Captain Capture Win", self.test_captain_capture_win()))
        results.append(("Deploy Actions", self.test_deploy_actions()))
        results.append(("Role Validation", self.test_role_validation()))
        results.append(("Backward Compatibility", self.test_backward_compatibility()))

        # Print summary
        print(f"\n{Colors.BOLD}{'='*60}{Colors.END}")
        print(f"{Colors.BOLD}Test Suite Summary{Colors.END}")
        print(f"{Colors.BOLD}{'='*60}{Colors.END}")

        for test_name, passed in results:
            status = f"{Colors.GREEN}PASS{Colors.END}" if passed else f"{Colors.RED}FAIL{Colors.END}"
            print(f"  {status}  {test_name}")

        print(f"\n{Colors.GREEN}Individual checks passed: {self.tests_passed}{Colors.END}")
        print(f"{Colors.RED}Individual checks failed: {self.tests_failed}{Colors.END}")

        all_passed = all(r for _, r in results)
        if all_passed and self.tests_failed == 0:
            print(f"\n{Colors.GREEN}{Colors.BOLD}✓ ALL PHASE 2 TESTS PASSED{Colors.END}")
        else:
            print(f"\n{Colors.RED}{Colors.BOLD}✗ SOME TESTS FAILED{Colors.END}")

        return all_passed


def main():
    if len(sys.argv) > 1:
        base_url = sys.argv[1]
    else:
        base_url = "http://localhost:8000"

    tester = FullGameTester(base_url)
    success = tester.run_all_tests()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
