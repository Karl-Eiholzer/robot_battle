# Robot Game Backend Mechanics

Describes game start after initialization and how the backend should combine the collective set of moves submitted by the players and produce a result

**Related Documentation:**
- [api_architecture.md](./api_architecture.md) - Complete API endpoint specifications
- [INVITE_CODE_GUIDE.md](./INVITE_CODE_GUIDE.md) - User guide for invite code system
- [robot_game_client_mechanics.md](./robot_game_client_mechanics.md) - Client-side game mechanics

## **Prerequisites**

* Four or six players have joined the game and been assigned to teams via the invite code system (see **Team Assignment** below)
* Each player has been uniquely identified with a player_id and API key
* The **Game Variables** were submitted by the player initiating the game sufficient to generate a map, generate Robots of correct types and number, assign Robots to players, set initial settings for Robots

## **Team Assignment**

### Game Creation and Invite Codes

When a player creates a new game via `POST /game/create`, the backend:
1. Creates a unique game_id
2. Generates **two invite codes** using a 2-word memorable format (e.g., `golden-dragon`)
   - **team_0_invite_code**: Share with your teammates
   - **team_1_invite_code**: Share with opponents
3. Returns both codes to the creator
4. Creator is automatically assigned to Team 0

### Joining with Invite Codes

Players join via `POST /game/invite/{invite_code}/join`:
- The invite code determines which team they join (Team 0 or Team 1)
- Backend validates:
  - Code exists and hasn't expired
  - Game is accepting players (`waiting_for_players` state)
  - The team encoded in the code has available slots (max_players / 2)
- Player receives their player_id, API key, and team assignment
- When all slots are filled (4 or 6 players total), game transitions to `in_progress`

### Team Composition

**2v2 Games (4 players):**
- Team 0: 2 players (creator + 1 who used team_0_code)
- Team 1: 2 players (both used team_1_code)

**3v3 Games (6 players):**
- Team 0: 3 players (creator + 2 who used team_0_code)
- Team 1: 3 players (all used team_1_code)

**Key Advantage:** The creator controls team composition by sharing specific codes with intended teammates vs. opponents, eliminating the unpredictability of auto-assignment by join order.

## **Game Variables**

While the game is in development, certain variables need to be changeable to test the gameplay under different conditions.

The JSON posted to the API from the Godot Client by the player who initiates a new game will include variables which affect game set-up. These variables include:
* **Team Size** number of players on each team (2 or 3). Default 2
* **Map Size** defined by the number of tiles high and number of tiles wide. Default "medium" (19 height 19 width). Choice of "small" (14 height by 21 width) or "Large" (28 height 42 width).
* **Input Time** amount of time each player has to enter their actions. Default 120 seconds.
* **Review Time** amount of time each player has to view the replay at the end of the Turn
* **Energy Points** number of energy points each Robot starts with, between 0 and 3 (up to that Robot type's maximum), default to 2

The backend processor uses these variables to configure the game at the start.

## **Start of Game**

One player on each team has assigned the roles to the players on that team and clicked "Ready", and that information is posted to the API

Once the Ready Signal is received from both sides, the map and starting positions are generated and made available to be retrieved

### Spawning Robots (`POST /game/{game_id}/spawn_robots`)

Any player can call this endpoint once both teams have assigned roles. The endpoint:

1. Validates that both Team 0 and Team 1 have role assignments stored
2. **Marks the game `in_progress` immediately** (before spawning), so any concurrent spawn request from another player hits an idempotency check and receives the existing robots instead of attempting a second spawn
3. Calls `spawn_robots_for_game()` to create Robot instances at their starting positions
4. If spawning fails, rolls back game state to `lobby` and returns an error
5. Stores the robots and initializes the hex objects list (empty at game start)

**Idempotency:** If the game is already `in_progress` when this endpoint is called (e.g., a second player clicked Spawn simultaneously), the backend returns the existing robots immediately without re-spawning. This ensures multiple simultaneous Spawn clicks from different players are safe.

### Data to send to Godot Clients at start:

NOTE: a customized JSON is sent to each player

Minimum JSON contents at start of game:
* fields necessary for preventing cheating (customized to each player)
* which team has "initiative" the first turn
* timestamp of start-of-turn (same for all players)
* map data (same for all players)
* Player Robot data for each Robot controlled by Player: (a) Robot type, (b) Robot position at start of first turn, and (c) Robot energy level (customized to each player)
* Robot data for all other Robots: (a) Robot type, (b) Robot Team, and (b) Robot position at start of turn (customized to each player)

## **Turn Processing**

Upon receipt of submitted actions by all players, the backend moves through the following steps

NOTES:
* each turn consists of 6 rounds
* "initiative" alternates between teams each turn

###  Parse input data

Input data should include the following for each player for each Robot for each round in the turn:
 - **Robot ID**
 - **Coordinates Before Action** Hex coordinates the Robot started the round in, if all prior actions successful
 - **Coordinates After Action** Hex coordinates the Robot will end the round in, if that action is successful (same as **Coordinates Before Action** if "wait" action)
 - **Deploy action** May be NULL, will have Deploy Action Type and associated data is not NULL

### Establish order that robots will go in in each round
 1. all Robots on the team with "initiative" for the turn go first before any Robot on the team without initiative go
 2. on a given team, Robot Types have the variable "Team Order". All Robots go in order from lowest "Team Order" to highest "Team Order"
 3. if two Robots are on the same team and have the same "Team Order", one is chosen randomly to go next
The order established in this step should be repeated for every round of the turn.
All Robots should appear once in the list.

### Spawn hexes and respawning
 * Spawn locations: each player's robots spawn in a cluster at that role's anchor, and team 1 mirrors team 0 through the map center. Captains (and the 1v1 Commander) spawn in opposite corners, Huntsmen in the other two corners, and 3v3 Engineers at the middle of the left and right sides. A role's first robot (the Captain, for the Captain role) gets the hex nearest the anchor. No two spawn hexes touch, so every robot can walk out. Obstacles are kept 2 hexes clear of every spawn hex. The map stores these as `role_spawn_positions` `{team: {role: [[q, r], ...]}}`
 * Every Robot's spawn hex (where it starts the game) is reserved for it. The map marks these hexes with terrain "spawn", `passable: false` and `spawn_team`
 * No Robot may move or leap onto any spawn hex, including its own. Such a move is a validation error, and if submitted anyway it is treated like an obstructed hex (case 10). A Captain on its spawn hex therefore can't be captured
 * Deploys never leave objects on spawn hexes
 * "Sent home" (cases 1, 2, 8 and 13) means killed: the Robot moves to its own spawn hex, its `deaths` count goes up by one, and it is "Stunned" for the rest of the turn **plus `deaths` more full turns** (`respawn_until_turn` = current turn + deaths). Being stunned in place by an EMP (case 3) is not a death

### Evaluating single round for single Robot - Repeat for each round
Stunned vs Active - all Robots start the turn "Active", except Robots still serving a respawn penalty, which start "Stunned". Any Robot may change to "Stunned" during the turn
 1. If Robot is in "Stunned" state: update replay file with animation type: "Stunned", do nothing and skip to next Robot in Order
 2. If Robot not in "Stunned" state: identify action with lowest round number where action status is not "Success" and evaluate that action, even if "round" for that action was prior round

Processing earliest action that has not been recorded as "Success":
 1. If Robot being evaluated **Coordinates Before Action** are the same as coordinates of a Robot on the opposing team that has a higher Strength Score: change the hex location of the Robot being processed to where it started at the beginning of the first turn of the game, set state to "Stunned", update replay file with animation type: "Stunned", and skip to next Robot in Order
 2. If "wait" action and hex has "Firewall" Object: delete the "Firewall" object, change the hex location of the Robot being processed to where it started at the beginning of the first turn of the game, set state to "Stunned", update replay file with animation type: "Stunned", and skip to next Robot in Order
 3. If "wait" action and hex has "EMP" object: set state to "Stunned", coordinates of robot being processed remain **Coordinates Before Action**, update replay file with animation type: "Stunned", and skip to next Robot in Order
 4. If "wait" action: process "deploy" action (if any), record action status as "Success", coordinates of robot being processed remain **Coordinates Before Action**, update replay file with animation type: "Waiting", and skip to next Robot in Order
 5. If "move" action and **Coordinates After Action** is unoccupied: process "deploy" action (if any), record action status as "Success", coordinates change to **Coordinates After Action**, update replay file with animation type: "Move", and skip to next Robot in Order
 6. If "move" action and **Coordinates After Action** have same hex coordinates as "Captain" Robot on other team: record game status as "Win" for team, record action status as "Win", coordinates of robot being processed remain **Coordinates Before Action**, update replay file with animation type: "Bump", and skip to next Robot in Order
 7. If "move" action and **Coordinates After Action** have same hex coordinates of a Robot on same team: do not process the deploy action (if any), record action status as "Fail", coordinates of robot being processed remain **Coordinates Before Action**, update replay file with animation type: "Bump", and skip to next Robot in Order
 8. If "move" action and **Coordinates After Action** have same hex coordinates as a Robot on opposing team and opposing Robot has lower strength score than Robot being processed: process deploy action (if any), record action status as "Success", coordinates change to **Coordinates After Action**, update replay file with animation type: "Power Move", and skip to next Robot in Order
 9. If "move" action and **Coordinates After Action** have same hex coordinates as a Robot on opposing team and opposing Robot has higher strength score than Robot being processed: do not process the deploy action (if any), record action status as "Fail", coordinates of robot being processed remain **Coordinates Before Action**, update replay file with animation type: "Bump", and skip to next Robot in Order
 10. If "move" action and **Coordinates After Action** have same hex coordinates as "obstructed" hex: record action status as "Error", coordinates of robot being processed remain **Coordinates Before Action**, log an error for the game, update replay file with animation type: "Bump", and skip to next Robot in Order
 11. If "move" action and **Coordinates After Action** have same hex coordinates as a "Supply Drop" object dropped by the **other** team (enemy steals it), add one energy to the Robot energy count, delete the "Supply Drop" object, process deploy action (if any), record action status as "Success", coordinates change to **Coordinates After Action**, update replay file with animation type: "Move", and skip to next Robot in Order
 12. If none of the above, record action as "Error", log an error for the game, coordinates of robot being processed remain **Coordinates Before Action**, update replay file with animation type: "Puzzled", and skip to next Robot in Order
 13. If "move" action (a step, or a Scout's leap landing) and **Coordinates After Action** has a "Firewall" object, after any collision with a robot there has been resolved (a capture still wins; a power move still pushes the enemy home): delete that "Firewall" object, change the hex location of the Robot being processed to where it started at the beginning of the first turn of the game, set state to "Stunned", update replay file with animation type: "Stunned", and skip to next Robot in Order. A leap still spends its energy; no other deploy is processed. Hexes a leap passes over are never checked

#### Processing Deploy Actions:

Deploy action is "EMP":
 - assign "EMP" object to all hexes identified by the submitted JSON

 Deploy action is "Firewall":
 - assign "Firewall" object to all hexes identified by the submitted JSON

 Deploy action is "Supply Drop":
 - assign "Supply Drop" object to the hex identified by the submitted JSON (it records the dropping team). The hex must be passable and not a spawn hex
 - Team pickup rule: after every robot's action, and after each round's new objects are placed, any "Supply Drop" on the same hex as a robot of the dropping team (any state) gives that robot one energy and is deleted. A robot at maximum energy doesn't collect it; the crate stays

### Power Cells (Engineer recharge)
 - Engineers recharge from "Power Cell" objects (`power_cell`, `created_by: null`) that drop near the center of the map
 - Drop zone: every hex within `max(2, min(width, height) // 5)` of the center hex `[(width-1)//2, (height-1)//2]` (the point the spawns mirror through, so it's fair to both teams)
 - Two cells drop when the robots spawn, and two more at the end of every turn that doesn't end the game (they show up in that turn's `hex_objects_created`). At most 6 cells are on the map at once
 - A cell drops only on a random passable hex in the zone with no robot, spawn hex, firewall, supply drop or other cell on it (EMP fields are allowed)
 - Pickup rule: checked at the same moments as the team pickup rule. An Engineer of **either team** (any state) on a cell's hex gains one energy and the cell is deleted. An Engineer at maximum energy leaves it. Other robot types never collect cells; standing on one leaves it in place

### Creation of replay file for each players
As the actions are processed for each round for each turn, a replay file should be built so that the players can see the turn replayed after it downloads.
Animations may be of the following types for each round: "Stunned", "Waiting", "Move", "Bump", "Power Move", or "Puzzled".

## **Robot Types**

### **Captain**
* Moves actions per turn: 3
* Starting number of energy points: set by variable
* Maximum Energy: 2
* Type of Deployment Action: **EMP**
* Sight Range: 5 hexes
* Team Order: 1
* Strength: 7

### **Scout**
* Moves actions per turn: 4
* Starting number of energy points: set by variable
* Maximum Energy: 6
* Type of Deployment Action: **Leap** (move 2-3 hexes over obstacles; once per turn; counts as a move)
* Sight Range: 7 hexes
* Team Order: 3
* Strength: 3

### **Defender**
* Moves actions per turn: 2
* Starting number of energy points: set by variable
* Maximum Energy: 3
* Type of Deployment Action: **Firewall**
* Sight Range: 3 hexes
* Team Order: 3
* Strength: 5

### **Engineer**
* Moves actions per turn: 6
* Starting number of energy points: set by variable
* Maximum Energy: 3
* Type of Deployment Action: **Supply Drop**
* Sight Range: 5 hexes
* Team Order: 0
* Strength: 0
