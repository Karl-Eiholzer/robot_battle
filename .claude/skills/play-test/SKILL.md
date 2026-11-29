---
name: play-test
description: Play-test Robot Battle in real browsers. Drives up to 4 headless Chromium pages (one per player) through the Godot web client, against production or a local backend plus a local web export. Use to start a 1v1/2v2/3v3 game in the browser, check a client change on screen, or reproduce a UI bug.
---

# Play-test Robot Battle in browsers

The web client is a Godot canvas, so there's no DOM to query. You drive it
with mouse coordinates and keys, and read it from screenshots. **Look at every
screenshot** (Read the PNG) before the next action. The layout shifts as
things change.

Files in this folder:
- `driver.js`: a Playwright server holding 4 isolated pages, taking commands on `localhost:9333`
- `d.sh`: sends one JSON command to it
- `run_local.py`: the backend on `127.0.0.1:8765` with in-memory Redis (fakeredis)

Keep everything you generate (node_modules, venv, screenshots, logs) in the
session scratchpad, never in the repo. Below, `$SK` is this skill folder,
`$W` is a scratchpad work dir, and `$REPO` is the repo root.

## 1. Start the driver

```bash
mkdir -p $W && cd $W
[ -d node_modules/playwright ] || npm install --no-save playwright@1.49.1
npx playwright install chromium        # once per machine; cached in ~/Library/Caches/ms-playwright
NODE_PATH=$W/node_modules SHOTS_DIR=$W/shots node $SK/driver.js > $W/driver.log 2>&1 &   # run_in_background
```

Wait for `driver ready on 9333` in the log. Stop it with `pkill -f play-test/driver.js`.
If the log says `EADDRINUSE`, an old driver is still running: stop it with
`kill $(lsof -t -iTCP:9333 -sTCP:LISTEN)` and start again.

Ops (`p` = player page 0-3):

| op | fields | notes |
|---|---|---|
| `goto` | `url` | wait ~6 s afterwards; Godot takes a while to boot |
| `shot` | `name` | prints the PNG path `$W/shots/p<p>_<name>.png` |
| `click` | `x, y, button?` | |
| `drag` | `x, y, path:[[x,y]...]` | also scrolls a menu by dragging its scrollbar |
| `wheel` | `x, y, dy` | scroll / zoom |
| `type` | `text` | click the field first |
| `press` | `key` | Playwright key names: `Enter`, `Escape`, `Tab`, `Space` (not `space`), `a` |
| `wait` | `ms` | |
| `eval` | `js` | |
| `console` | | drains that page's log; grep it for `error` / `pageerror` |

```bash
$SK/d.sh '{"p":0,"op":"goto","url":"https://zonal-recreation-robotbattle.up.railway.app/"}'
```

In zsh, issue commands one per line or with a plain `for p in 0 1 2 3; do ...; done`.
Don't build argument lists with `set --`: zsh doesn't word-split them, so the
commands fail silently and the pages stay on about:blank.

## 2a. Against production

Client: `https://zonal-recreation-robotbattle.up.railway.app/`. It talks to the
production API. Games you leave behind time out and end in a forfeit.

## 2b. Against a local backend and client (to test unmerged changes)

```bash
python3 -m venv $W/venv && $W/venv/bin/pip install -q -r $REPO/backend/requirements.txt fakeredis
$W/venv/bin/python $SK/run_local.py $REPO/backend > $W/server.log 2>&1 &      # run_in_background

# Point the client at the local API for the export only, then restore it right away
cd $REPO/game_client
sed -i '' 's#const BASE_URL = "https://robotbattle-production.up.railway.app"#const BASE_URL = "http://127.0.0.1:8765"#' scripts/api_client.gd
./export_web.sh; git checkout scripts/api_client.gd            # build/ is git-ignored
python3 -m http.server -d build/web 8099 > $W/web.log 2>&1 &    # run_in_background
```

Client: `http://127.0.0.1:8099/`. Check `git diff scripts/api_client.gd` is
empty before you commit. Stop everything with `pkill -f run_local.py; pkill -f "http.server 8099"`.

The export needs Godot 4.3 at `/Applications/Godot.app` with the 4.3.stable
web export templates installed.

## 3. Start a game (1280×800 viewport)

**Main menu** (page 0 creates the game):
1. Click the name field (200, 285), then `type` a name.
2. To change the team size, click the dropdown (200, 380). The options are 1v1 (90, 418), 2v2 (90, 445) and 3v3 (90, 472).
3. Click Create New Game (200, 464).
4. The invite codes appear below the fold. Scroll by dragging the scrollbar: `{"op":"drag","x":1275,"y":300,"path":[[1275,500],[1275,790]]}`. Then read the codes from the screenshot. Team 1's code is last.

**Other players:** `goto` `<client>/?code=<invite-code>`. The link pre-fills the code. Type a name at (200, 285), then click Join Game (200, 643). A teammate of the creator uses the Team 0 code.

**Role assignment** (centered): pick a role from the dropdown if needed, then click Assign Roles (640, 388) on every page. After that, any one page clicks Spawn Robots & Start Game (640, 450).

## 4. Playing a turn

- Read the robot list from the plan timeline (bottom left). Rows start at y≈485 and are 29 px apart. Click a row's name (x≈50) to select that robot. That's more reliable than clicking on the map, because the camera recenters each turn.
- Keys while a robot is selected: QWEASD moves (NW N NE / SW S SE), `Space` waits, `F` deploys, `Tab` picks the next robot, `T` hides or shows the plan grid, and `Esc` deselects.
- Deploy targeting: the purple hexes are the valid targets. QWEASD or Tab moves the white outline, and Enter confirms.
- The Submit Turn button is at (1142, 231) with no robot selected, and moves down to (1142, 254) when one is. Press `Esc` first and click (1142, 231). Then check that the "Waiting for other players… (n/N submitted)" overlay appeared.
- Results take ~10–15 s after the last submit, including the replay animation. The header (top left) shows Turn, Initiative and Phase.
- At the end, drain `console` on every page and report any errors.

## Gotchas

- Clicks land on screen coordinates. Zooming or panning (arrow keys, `C` to center a robot) changes what's under them, so take a screenshot before each map click.
- Spawn hexes are impassable for everyone, including their owner. Step off them in round 1.
- `eval` can't see the Godot scene tree. Use screenshots, plus the API through `curl` when you need exact state (see `test_full_game.py` for request shapes).
