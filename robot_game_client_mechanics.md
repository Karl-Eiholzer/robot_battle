# Description of Robot Game Client Mechanics

Describes game set-up and how turns are input by the Godot game client

**Related Documentation:**
- [INVITE_CODE_GUIDE.md](./INVITE_CODE_GUIDE.md) - Visual guide for invite code system
- [robot_game_backend_mechanics.md](./robot_game_backend_mechanics.md) - Backend game mechanics

## Overview

Each player has a robot that is "Captain" and multiple other robots. Your team wins if one of your robots legally moves into the hex occupied by the other team's "Captain", which is called "Capture".

Players are trying to keep their Captain from being captured while simultaneously trying to capture the opponent's Captain.

### Full game steps

1. **Game Creation:** One player initiates the game and receives **two invite codes** (one for each team). This player sets game variables. See **Game Variables** below
2. **Team Formation:** The creator shares the **Team 0 code** with intended teammates and the **Team 1 code** with opponents. Players join by entering their invite code, which automatically assigns them to the correct team.
3. **Role Assignment:** Once all players have joined (2 for 1v1, 4 for 2v2, or 6 for 3v3), each team assigns player roles. See **Player Roles** below.
4. **Robot Spawning:** After both teams have assigned roles, robots are spawned and players download the initial map state.
5. **Gameplay:** Game proceeds in a series of "turns" where all players enter their moves for that "turn" simultaneously and all players get the results back at the same time. Each turn consists of 6 rounds - see **Player options within a turn** below
6. **Win Condition:** Turns continue until the win condition is met for one team. When the win condition is met, backend processing stops and a final replay and score are sent to the players. See **Single turn steps** below

### Single turn steps

Teams alternate having the "Initiative".

1. **Action Entry** Using Godot game client, all players plan their robots' actions by drawing each robot's path on the map (each step fills the next round) and fine-tuning timing in the timeline dock, before time runs out.
2. **Action Review** Player can review every robot's 6 rounds in the timeline dock, scrub the board to any round, and edit any step at any time before submitting.
3. **Submit and Transmit** Players click on "Submit Moves" button and the Godot game client sends the actions to the backend processor via API.
4. **Wait for Results** Upon receipt of moves from all players, the backend processor combines the moves together, generates results, and makes results available for players to download.
5. **Replay** Godot game client shows a replay of what happened during the turn, including the actions of any Robots controlled by other players that are in sight. A "Replay Last Turn" button allows the player to re-watch the replay any number of times before the next turn begins.


### Player options within a turn

* Each "Turn" consists of 6 "Rounds"
* In each "round" a Robot can either (a) "move" - move to an adjacent hex or (b) "wait" - stay in the same hex without moving
* In addition to any "move" or "wait" action, Robots can choose the "Deploy" action
* Turn data for the Robots are initiated with the assumption that all Robots will execute 6 consecutive "wait" actions and not take any "deploy" actions
* As the players input their actions, the initial "wait" actions are overwritten
* Robots have different numbers of "move" actions that Robot can make each turn, depending on the type of robot. See **Robot Types** below.
* Robots are not required to use all "move" actions
* Robots can combine "move" and "wait" actions in any order in the 6 rounds
* Player cannot enter a "move" action that would cause them to move into a hex that is "obstructed"
* Some hexes on the map have terrain or obstructions such that the robot cannot legally move into them
* What happens when the Robot uses the "Deploy" action depends on the type of robot. See **Robot Types** below.
* Each "deploy" action costs the Robot one "Energy Point"
* A "deploy" action cannot happen if the Robot has zero energy points
* If a Robot begins the Turn in a "Stunned" state, it will have no "move" actions available
* If no actions are entered prior to the time running out, the Robot performs 6 consecutive "wait" actions and 0 "deploy" actions
* While inputting actions for each Robot, the player cannot see the actions being input by the other Players
* While inputting actions for each Robot, the player can see the positions of all Robots

### Game View Interface

The game view screen is divided into three areas:

**Top Bar (across the full width):**
- Turn number, which team has initiative, and current phase (INPUT / REVIEWING)
- Countdown timer showing seconds remaining to submit
- Zoom In / Zoom Out buttons

**Hex Map (center) — draw the path:**
- Click one of your robots (or press **Tab**) to select it. The view pans only if the robot is off-screen or hidden under a panel.
- Click an adjacent green hex to add a move; each click fills the **next round**. Click a farther hex to auto-route around obstacles using the moves and rounds left. Left-drag across hexes paints a path one step at a time.
- A dashed preview shows the route to the hovered hex (green = reachable, red = not).
- **Space** adds a wait for the next round; **Backspace / Ctrl+Z** undoes the last step.
- Every robot's planned path is drawn: numbered markers show which round a robot arrives on a hex, `w3` marks a wait in round 3, `D4` marks a deploy target for round 4. The selected robot's path is bright, others faded.
- Right-click a step marker for the step menu; right-drag or middle-drag pans; the scroll wheel zooms.

**Timeline Dock (bottom):** one row per robot, six round columns, plus moves used/max and energy.
- Cells show the move direction (N, NE, SE, S, SW, NW), `wait`, or `·` for an unplanned round; `+D` marks a deploy. The cursor cell (where the next map click writes) is outlined in yellow.
- Click a row name to select that robot. Click a cell (or press **1–6**) to aim the next map click at that round, which also shows the board at the start of that round.
- Drag a cell onto another cell in the same row to swap their timing.
- Right-click a cell: Wait this round / Insert wait before / Delete step / Deploy here / Clear deploy / Clear this robot's plan.
- Click a column header (R1–R6) to see where every robot will be at the start of that round; click it again to return to the full-path view.

**Edits keep later steps:** steps are stored as directions, so changing an early step shifts the rest of the path along with it. Inserting or deleting a step shifts later rounds. Steps that become illegal (blocked hex, over the move limit, not enough energy, deploy target out of range) turn **red** with the reason shown, rather than being deleted. Submitting with red steps asks for a second press; red steps are sent as waits.

**Timeline Dock size:** the dock sizes itself to its contents in the bottom-left corner. **T** (or the Hide/Show plan button) collapses it so robots underneath can be clicked.

**Deploy:** press **F** or the Deploy button (applies to the cursor round), or use "Deploy here" in the step menu. Purple hexes show valid targets; click one to confirm, or press **Esc** / right-click to cancel. A Scout's Leap replaces the step in that round.

**Keyboard-only play:** every action has a key.

| Key | Action |
|---|---|
| Tab / Shift+Tab | Next / previous robot |
| Q W E / A S D | Move NW, N, NE / SW, S, SE (next round) |
| Space | Wait (next round) |
| Backspace, Ctrl+Z | Undo last step |
| Shift+Backspace | Clear the selected robot's plan |
| 1–6 | Aim at a round (next move/wait key writes there) and show the board at that round |
| 0 or ` | Back to full-path view |
| X / Delete | Delete the step at the aimed round (later steps move earlier) |
| I / Insert | Insert a wait at the aimed round (later steps move later) |
| [ / ] | Move the aimed step one round earlier / later |
| F | Deploy at the aimed round (press again to clear). While targeting: Q W E A S D move the white target outline, Tab cycles valid targets, Enter / Space / F confirms |
| M | Open the step menu (arrow keys + Enter to choose) |
| C | Center camera on the selected robot |
| Arrow keys, + / − | Pan, zoom |
| T | Hide / show the plan grid |
| R | Replay last turn |
| Enter | Submit turn |
| Esc | Cancel deploy / close menu / deselect |

**Right Panel:** the selected robot's card (type, moves used, energy, which round the next click sets, any flagged steps), the Deploy button, Submit Turn (**Enter**), Replay Last Turn, hints, and a controls cheat sheet.

### Player Timeout

Two timers are operating:
1. Timer 1: time elapsed since result data was generated (counts forward from timestamp received from back-end - same for all players)
2. Timer 2: time elapsed since player started input of actions (counts forward from timestamp when Godot loaded screen to input actions - slightly different for each player)

Three different variables are used for calculations, as set at the beginning of the game: **Input Time**, **Review Time**, and **Buffer Time**

Initial time runs out if either condition is true:
1. Timer 1 is greater than **Input Time** plus **Review Time**
2. Timer 2 is greater than **Input Time**

While player is inputting actions Timer 2 displays on the screen. When initial time runs out the screen changes to new countdown timer (Timer 3) in bright red set to **Buffer Time**

When Timer 3 elapses, the game auto-submits the set of actions for the player. Note that actions default to "wait" action if no other action was written over that action.


## **Invite Code System**

### How Invite Codes Work

When a game is created, the backend generates two unique 2-word codes:
- **Format:** `adjective-noun` (e.g., `golden-dragon`)
- **Team 0 Code:** Determines Team 0 membership
- **Team 1 Code:** Determines Team 1 membership

**Key Features:**
- Memorable and easy to share verbally or via text
- ~3,850 possible unique combinations
- Auto-expire when the game ends
- Cannot be reused across different games

**Team Control:**
The creator controls who plays on which team by deciding who gets which code:
- Share Team 0 code only with intended teammates
- Share Team 1 code only with intended opponents
- No risk of friends accidentally ending up on opposing teams

### Example Flow

**Creator (Alice):**
1. Creates game → receives codes:
   - Team 0: `swift-fortress`
   - Team 1: `shadow-tiger`
2. Texts Bob: "Join Team 0: swift-fortress"
3. Tells Carol: "Join Team 1: shadow-tiger"

**Bob (Teammate):**
1. Enters name: "Bob"
2. Pastes: `swift-fortress`
3. Joins as Team 0 ✓

**Carol (Opponent):**
1. Enters name: "Carol"
2. Pastes: `shadow-tiger`
3. Joins as Team 1 ✓

## **Game Start**

### Joining a Game

**Creating a Game:**
1. Player enters their name in the main menu
2. Selects team size (1v1, 2v2 or 3v3) and other game variables
3. Clicks "Create New Game"
4. Receives two invite codes displayed on screen:
   - **Team 0 Code** (green) - for their teammates
   - **Team 1 Code** (red) - for opponents
   - In 1v1 only the Team 1 code is shown, since the creator fills Team 0
5. Each code has **Copy Code** and **Copy Link** buttons; the link opens the web client with the code filled in

**Joining a Game:**
1. Player enters their name in the main menu
2. Pastes the invite code they received from the creator
3. Clicks "Join Game"
4. Automatically assigned to Team 0 or Team 1 based on which code was used
5. Waits for all player slots to fill (1 per team for 1v1, 2 per team for 2v2, 3 per team for 3v3)

### Role Assignment Phase

Once all players have joined:
1. Game transitions from `waiting_for_players` to `in_progress` state
2. Each team sees the role assignment screen
3. **Each player assigns their own role** by selecting from available options:
   - 1v1: Commander (the only role)
   - 2v2 teams: Captain or Huntsman
   - 3v3 teams: Captain, Huntsman, or Engineer
4. Backend validates that each team has exactly one of each required role
5. The game starts by itself when the last player chooses a role: the server spawns every robot and all clients move to the map (there is no Spawn button)

### Initial State Download

After robots are spawned:
1. Each player downloads the initial game state via `GET /game/{game_id}/initial_state`
2. Includes:
   - Player's own robots (full data: type, position, energy)
   - Visible enemy robots (limited by fog of war based on sight range)
   - Map terrain and hex objects
   - Which team has initiative for turn 0
3. Game view loads with all robots on the hex map

## **Robot Types**

### **Captain**
* Moves actions per turn: 3
* Starting number of energy points: set by variable
* Maximum Energy: 2
* Type of Deployment Action: **EMP**
* Sight Range: 5 hexes
* Team Order: 1

### **Scout**
* Moves actions per turn: 4
* Starting number of energy points: set by variable
* Maximum Energy: 6
* Type of Deployment Action: **Leap**
* Sight Range: 7 hexes
* Team Order: 3

### **Defender**
* Moves actions per turn: 2
* Starting number of energy points: set by variable
* Maximum Energy: 3
* Type of Deployment Action: **Firewall**
* Sight Range: 3 hexes
* Team Order: 3

### **Engineer**
* Moves actions per turn: 6
* Starting number of energy points: set by variable
* Maximum Energy: 3
* Type of Deployment Action: **Supply Drop**
* Sight Range: 5 hexes
* Team Order: 0


## **Player Roles**

The types and numbers of Robots available to the Player depends on their role

### Roles in One-Person Teams (1v1)
The single player commands the whole army a two-person team would field.

1. **Commander** has the following Robot types and counts
* 1 Captain Type
* 4 Scout Type
* 2 Defender Type
* 3 Engineer Type

### Roles in Two-Person Teams
Only one of each type is allowed.

1. **Captain** has the following Robot types and counts
* 1 Captain Type
* 0 Scout Type
* 2 Defender Type
* 2 Engineer Type

2. **Huntsman**
* 0 Captain Type
* 4 Scout Type
* 0 Defender Type
* 1 Engineer Type

### Roles in Three-Person Teams
Only one of each type is allowed.

1. **Captain** has the following Robot types and counts
* 1 Captain Type
* 0 Scout Type
* 3 Defender Type
* 0 Engineer Type

2. **Huntsman**
* 0 Captain Type
* 5 Scout Type
* 0 Defender Type
* 0 Engineer Type

3. **Engineer**
* 0 Captain Type
* 0 Scout Type
* 0 Defender Type
* 5 Engineer Type

## **Deploy Actions**

Action required by player when using the "deploy" action

### **EMP**
1. User selects a hex between 4 and 6 hexes away from the Robot in a straight line (based on where the Robot is at the beginning of the "round")
2. Create list containing coordinates of (a) target hex and (b) all hexes within 3 hexes of target hex
3. Show location of EMP target hexes to user using EMP tokens
4. List of EMP hexes sent to backend processing API as part of "turn" submission
5. Effects handled by backend processing

### **Leap**
1. User selects a target hex 2 or 3 hexes away from the Scout in a straight line (based on where the Scout is at the beginning of the "round"), ignoring anything in between: water, forest, firewalls and robots
2. The target hex cannot be water, forest or off the map
3. The leap replaces that round's step and counts as one of the Scout's move actions; at most one leap per turn
4. Sent to the backend as a "move" action whose after_position is the landing hex, with deploy `{"type": "leap", "target_hexes": [landing hex]}`
5. Backend resolves the landing like any move (bump, power move, capture). Energy is spent only when the leap succeeds; a blocked leap retries next round

### **Firewall**
1. User selects a target hex 4 hexes away from the Robot in a straight line (based on where the Robot is at the beginning of the "round")
2. Calculate coordinates of target hex as well as the hexes in the line between the Robot hex and the target hex and add them to a list of firewall hexes
3. Show location of 4 Firewall hexes to the user using Firewall tokens
4. List of firewall hexes sent to backend processing API as part of "turn" submission
5. Effects handled by backend processing: a robot that steps onto (or lands a leap on) or waits on a firewall hex is sent home stunned and that piece is removed. Pieces are permanent until triggered, hit both teams, and become active the round after they are placed
6. Planning: auto-routing avoids known firewall hexes, and the robot card warns about any planned step that ends on one

### **Supply Drop**
1. Select a target hex adjacent to the Robot (based on where the Robot is at the beginning of the "round")
2. Cannot be select a hex for placement if that hex that is "obstructed" or that already has a supply drop in it
3. Add coordinates of the target hex to a list of new supply drops
4. List of new supply drop hexes sent to backend processing API as part of "turn" submission
5. Effects handled by backend processing

## **Game Variables**

While the game is in development, certain variables need to be changeable to test the gameplay under different conditions.

The player who initiates a new game is provided a menu of options to select the variables. These variables include:
* **Team Size** number of players on each team (2 or 3). Default 2
* **Map Size** defined by the number of tiles high and number of tiles wide. Default "medium" (19 height 19 width). Choice of "small" (14 height by 21 width) or "Large" (28 height 42 width).
* **Input Time** amount of time each player has to enter their actions. Default to 120 seconds. Other options: 60 seconds, 90 seconds, 150 seconds.
* **Review Time** amount of time each player has to view the replay at the end of the Turn. Default to 40 seconds. Other options: 20 seconds, 30 seconds, 50 seconds, 60 seconds.
* **Energy Points** number of energy points each Robot starts with, between 0 and 3 (up to that Robot type's maximum), default to 2

Another variable **Buffer Time** defaults to 10 seconds

## **Game End**

If the win condition was met by one team, the game will show the replay but not allow new actions to be input. Instead the player will have an "End Game" option.

The "End Game" option will display a new page with:
* score, ranging from 0 to 1,000. The score will be calculated by the backend and provided at the end of the game.
* "restart game with same players" option
* "Return to main menu" option
