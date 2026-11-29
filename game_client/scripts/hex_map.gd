extends Node2D
class_name HexMap

# Renders the hex grid, hex objects, robots, and planned robot paths.
# Emits hex input signals (click, hover, drag, right-click) for game_view.
# Manages fog of war by dimming/hiding hexes and enemies.

signal hex_clicked(hex: Vector2i)
signal hex_hovered(hex: Vector2i)
# Left button held while the mouse enters a new hex (path painting).
signal hex_drag_entered(hex: Vector2i)
# Right press+release without dragging (dragging pans the camera).
signal hex_right_clicked(hex: Vector2i, screen_pos: Vector2)

# ==================== Constants ====================

const HEX_SIZE: float = 48.0
const TERRAIN_COLORS: Dictionary = {
	"plains":   Color(0.55, 0.76, 0.29),
	"forest":   Color(0.18, 0.49, 0.18),
	"mountain": Color(0.55, 0.47, 0.35),
	"water":    Color(0.20, 0.45, 0.80),
	"obstacle": Color(0.35, 0.30, 0.25),
	"spawn":    Color(0.70, 0.70, 0.50),
	"default":  Color(0.50, 0.65, 0.40),
}
const HEX_OBJECT_COLORS: Dictionary = {
	"emp":         Color(0.6, 0.1, 0.8),   # Purple
	"firewall":    Color(0.9, 0.5, 0.1),   # Orange
	"supply_drop": Color(0.1, 0.8, 0.2),   # Green
	"power_cell":  Color(1.0, 0.85, 0.1),  # Yellow
	"obstacle":    Color(0.4, 0.35, 0.3),  # Brown
}
# Hazard pieces drawn faded and underneath, so pickups on their hex stay visible
const SEE_THROUGH_OBJECTS: Dictionary = {"emp": true, "firewall": true}
const SEE_THROUGH_ALPHA: float = 0.55

# ==================== State ====================

# hex_coords: Dictionary  Vector2i -> bool (all known hexes)
var _hex_coords: Dictionary = {}
# hex_terrain: Dictionary  Vector2i -> String
var _hex_terrain: Dictionary = {}
# Reserved spawn hexes: Vector2i -> team (no robot may move onto one)
var _hex_spawn_team: Dictionary = {}
# visible_hexes: set of Vector2i (for fog of war)
var _visible_hexes: Dictionary = {}
# highlight_hexes: Dictionary  Vector2i -> Color  (deploy targeting)
var _highlight_hexes: Dictionary = {}
# adjacent_highlight_hexes: Dictionary  Vector2i -> Color  (valid moves for selected robot)
var _adjacent_highlight_hexes: Dictionary = {}
# Planned paths for the player's robots, rebuilt by update_plan_display():
# Array of {points: PackedVector2Array, color: Color, selected: bool,
#           tip: Vector2, labels: Dictionary Vector2i -> Array[String],
#           issues: Array[Vector2i], deploys: Array[{hex, label}]}
var _plan_paths: Array = []
# Hover preview route from the selected robot's cursor: Array of Vector2 points.
var _hover_points: PackedVector2Array = PackedVector2Array()
var _hover_valid: bool = true

# Keyboard-chosen deploy target, outlined in white (when _has_focus_hex).
var _focus_hex: Vector2i = Vector2i.ZERO
var _has_focus_hex: bool = false
# Hex where a Captain was captured (end of game), drawn as a red ring.
var _capture_hex: Vector2i = Vector2i.ZERO
var _has_capture_hex: bool = false

# Mouse tracking for hover/drag/right-click detection
var _last_hover_hex: Vector2i = Vector2i(-9999, -9999)
var _right_press_pos: Vector2 = Vector2.ZERO

# Robot sprite nodes: robot_id -> RobotSprite node
var _robot_sprites: Dictionary = {}

# Currently selected robot id (for highlight)
var _selected_robot_id: String = ""

# Hex objects shown on the map: key String "q,r,type" -> object Dictionary.
# Follows the replay round by round, then GameState.hex_objects once a turn's results apply.
var _shown_objects: Dictionary = {}

# ==================== Init ====================

func _ready() -> void:
	set_process_input(true)
	GameState.hex_objects_updated.connect(_sync_hex_objects)

# ==================== Map Population ====================

func populate_from_game_state() -> void:
	_clear_all()
	_build_hex_grid()
	_rebuild_visible_hexes()
	_place_robots()
	_place_hex_objects()
	queue_redraw()

func _build_hex_grid() -> void:
	var map = GameState.map_data
	var hexes = map.get("hexes", [])
	for hex_data in hexes:
		var q = int(hex_data.get("q", 0))
		var r = int(hex_data.get("r", 0))
		var coord = Vector2i(q, r)
		_hex_coords[coord] = true
		_hex_terrain[coord] = hex_data.get("terrain", "default")
		if hex_data.has("spawn_team"):
			_hex_spawn_team[coord] = int(hex_data["spawn_team"])

# Returns true if hex exists in the map grid.
func has_hex(hex: Vector2i) -> bool:
	return hex in _hex_coords

# Returns the average world position of the player's robots (for camera centering).
func get_player_robots_centroid() -> Vector2:
	if GameState.player_robots.is_empty():
		return Vector2.ZERO
	var sum := Vector2.ZERO
	for robot in GameState.player_robots:
		var pos = robot.get("position", [0, 0])
		sum += HexMath.axial_to_pixel(Vector2i(int(pos[0]), int(pos[1])), HEX_SIZE)
	return sum / float(GameState.player_robots.size())

func _rebuild_visible_hexes() -> void:
	_visible_hexes.clear()
	for robot in GameState.player_robots:
		var pos = robot.get("position", [0, 0])
		var center = Vector2i(int(pos[0]), int(pos[1]))
		var robot_type = robot.get("type", "captain")
		var sight = TurnInput.ROBOT_STATS.get(robot_type, {}).get("sight_range", 5)
		for hex in HexMath.hexes_in_radius(center, sight):
			_visible_hexes[hex] = true

# ==================== Robot Management ====================

func _place_robots() -> void:
	for robot in GameState.player_robots:
		_add_or_update_robot(robot, true)
	for robot in GameState.visible_enemies:
		_add_or_update_robot(robot, false)

func _add_or_update_robot(robot: Dictionary, is_mine: bool) -> void:
	var robot_id = robot.get("robot_id", "")
	var pos = robot.get("position", [0, 0])
	var hex = Vector2i(int(pos[0]), int(pos[1]))
	var pixel = HexMath.axial_to_pixel(hex, HEX_SIZE)

	if robot_id in _robot_sprites:
		var existing := _robot_sprites[robot_id] as RobotSprite
		existing.position = pixel
		existing.axial_pos = hex
		existing.set_stunned(robot.get("state", "active") == "stunned")
		return

	var sprite := RobotSprite.new()
	add_child(sprite)
	sprite.setup(robot_id,
		robot.get("team", 0),
		robot.get("type", "captain"),
		hex, is_mine)
	sprite.position = pixel
	sprite.set_stunned(robot.get("state", "active") == "stunned")
	_robot_sprites[robot_id] = sprite

func update_robot_position(robot_id: String, hex: Vector2i) -> void:
	if robot_id in _robot_sprites:
		var sprite = _robot_sprites[robot_id]
		sprite.axial_pos = hex
		sprite.position = HexMath.axial_to_pixel(hex, HEX_SIZE)

func remove_robot(robot_id: String) -> void:
	if robot_id in _robot_sprites:
		_robot_sprites[robot_id].queue_free()
		_robot_sprites.erase(robot_id)

func get_robot_sprite(robot_id: String) -> Node2D:
	return _robot_sprites.get(robot_id, null)

# Reset map visuals to the state at the start of a turn for replay rewatching.
func reset_for_replay(replay_data: Dictionary) -> void:
	clear_capture()
	var rounds = replay_data.get("rounds", [])
	if not rounds.is_empty():
		for robot_replay in rounds[0]:
			var robot_id = robot_replay.get("robot_id", "")
			var before = robot_replay.get("before_position", [0, 0])
			var hex = Vector2i(int(before[0]), int(before[1]))
			if robot_id in _robot_sprites:
				_robot_sprites[robot_id].position = HexMath.axial_to_pixel(hex, HEX_SIZE)

	for obj in replay_data.get("hex_objects_created", []):
		var pos = obj.get("position", [0, 0])
		remove_hex_object(int(pos[0]), int(pos[1]), obj.get("type", ""))
	for obj in replay_data.get("hex_objects_destroyed", []):
		_add_hex_object_node(obj)

	queue_redraw()

func set_selected_robot(robot_id: String) -> void:
	if _selected_robot_id != "" and _selected_robot_id in _robot_sprites:
		_robot_sprites[_selected_robot_id].set_selected(false)
	_selected_robot_id = robot_id
	if robot_id != "" and robot_id in _robot_sprites:
		_robot_sprites[robot_id].set_selected(true)

# ==================== Plan Display ====================

# Place the player's robot sprites for view_round (-1 = turn start) and
# rebuild the path overlay for every robot in TurnInput.plans.
func update_plan_display(selected_robot_id: String, view_round: int) -> void:
	_plan_paths.clear()

	for robot_id in TurnInput.plans.keys():
		var robot = GameState.robot_lookup.get(robot_id, {})
		if robot.is_empty():
			continue

		if robot_id in _robot_sprites:
			var shown_hex = TurnInput.get_projected_hex(robot_id, view_round - 1)
			_robot_sprites[robot_id].position = HexMath.axial_to_pixel(shown_hex, HEX_SIZE)
			_robot_sprites[robot_id].axial_pos = shown_hex

		var color = RobotSprite.TEAM_COLORS.get(robot.get("team", 0), {}).get(
			robot.get("type", "captain"), Color.WHITE)
		var is_selected = robot_id == selected_robot_id
		var issues = TurnInput.get_step_issues(robot_id)
		var steps = TurnInput.get_steps(robot_id)

		var hex = TurnInput.get_start_hex(robot_id)
		var points := PackedVector2Array([HexMath.axial_to_pixel(hex, HEX_SIZE)])
		var labels: Dictionary = {}
		var issue_hexes: Array = []
		var deploys: Array = []
		for i in range(steps.size()):
			if i in TurnInput.get_deploys(robot_id):
				deploys.append(_deploy_marker(robot_id, i))
			var label: String
			if TurnInput.is_move_step(steps[i]):
				hex += TurnInput.step_offset(steps[i])
				points.append(HexMath.axial_to_pixel(hex, HEX_SIZE))
				# L3 = landed here by a leap in round 3
				label = ("L%d" if steps[i].get("type", "wait") == "leap" else "%d") % (i + 1)
			else:
				label = "w%d" % (i + 1)
			if not labels.has(hex):
				labels[hex] = []
			labels[hex].append(label)
			if i in issues:
				issue_hexes.append(hex)
		# Deploys can be planned on implicit-wait rounds past the last step.
		for i in range(steps.size(), TurnInput.ROUNDS_PER_TURN):
			if i in TurnInput.get_deploys(robot_id):
				deploys.append(_deploy_marker(robot_id, i))
				if i in issues:
					issue_hexes.append(hex)

		_plan_paths.append({
			"points": points,
			"color": color,
			"selected": is_selected,
			"tip": points[points.size() - 1],
			"labels": labels,
			"issues": issue_hexes,
			"deploys": deploys,
		})

	queue_redraw()

func _deploy_marker(robot_id: String, round_num: int) -> Dictionary:
	var target = TurnInput.get_deploy_target(robot_id, round_num)
	var from_hex = TurnInput.get_projected_hex(robot_id, round_num - 1)
	return {
		"hex": target,
		"label": "D%d" % (round_num + 1),
		"area": TurnInput.get_deploy_area(TurnInput.get_deploy_type(robot_id), from_hex, target),
	}

# Dashed preview of the route the selected robot would take to the hovered hex.
func set_hover_route(hexes: Array, valid: bool) -> void:
	_hover_points = PackedVector2Array()
	for h in hexes:
		_hover_points.append(HexMath.axial_to_pixel(h, HEX_SIZE))
	_hover_valid = valid
	queue_redraw()

func clear_hover_route() -> void:
	if _hover_points.is_empty():
		return
	_hover_points = PackedVector2Array()
	queue_redraw()

# ==================== Hex Object Management ====================

func _place_hex_objects() -> void:
	for obj in GameState.hex_objects:
		_add_hex_object_node(obj)

# The turn's results are in: show exactly what the server says is on the map.
func _sync_hex_objects() -> void:
	_shown_objects.clear()
	_place_hex_objects()
	queue_redraw()

func add_hex_object(obj: Dictionary) -> void:
	_add_hex_object_node(obj)
	queue_redraw()

func remove_hex_object(pos_q: int, pos_r: int, type: String) -> void:
	_shown_objects.erase("%d,%d,%s" % [pos_q, pos_r, type])
	queue_redraw()

func _add_hex_object_node(obj: Dictionary) -> void:
	var pos = obj.get("position", [0, 0])
	var key = "%d,%d,%s" % [int(pos[0]), int(pos[1]), obj.get("type", "")]
	_shown_objects[key] = obj

# ==================== Highlights ====================

func show_capture(hex: Vector2i) -> void:
	_capture_hex = hex
	_has_capture_hex = true
	queue_redraw()

func clear_capture() -> void:
	_has_capture_hex = false
	queue_redraw()

# Deploy targeting highlights (purple).
func highlight_hexes(hexes: Array, color: Color) -> void:
	_highlight_hexes.clear()
	for h in hexes:
		_highlight_hexes[h] = color
	queue_redraw()

func clear_highlights() -> void:
	_highlight_hexes.clear()
	_has_focus_hex = false
	queue_redraw()

func set_focus_hex(hex: Vector2i) -> void:
	_focus_hex = hex
	_has_focus_hex = true
	queue_redraw()

# Adjacent move highlights (green) — valid destinations for the selected robot.
func highlight_adjacent_hexes(hexes: Array) -> void:
	_adjacent_highlight_hexes.clear()
	for h in hexes:
		_adjacent_highlight_hexes[h] = Color(0.3, 0.9, 0.3, 0.45)
	queue_redraw()

func clear_adjacent_highlights() -> void:
	_adjacent_highlight_hexes.clear()
	queue_redraw()

# Clear planned path overlay (called when entering replay).
func clear_path_highlights() -> void:
	_plan_paths.clear()
	_hover_points = PackedVector2Array()
	queue_redraw()

# ==================== Fog of War ====================

func apply_fog_of_war(visible_hexes: Array) -> void:
	_visible_hexes.clear()
	for h in visible_hexes:
		_visible_hexes[h] = true
	queue_redraw()

func _is_visible(hex: Vector2i) -> bool:
	return _visible_hexes.is_empty() or hex in _visible_hexes

# ==================== Drawing ====================

func _draw() -> void:
	for coord in _hex_coords.keys():
		_draw_hex(coord)

	# EMP and firewall pieces first and see-through, so a crate or power cell
	# on the same hex is drawn on top and the pieces show through each other
	for see_through in [true, false]:
		for obj in _shown_objects.values():
			var type: String = obj.get("type", "")
			if SEE_THROUGH_OBJECTS.has(type) != see_through:
				continue
			var pos = obj.get("position", [0, 0])
			var hex = Vector2i(int(pos[0]), int(pos[1]))
			if not _hex_coords.has(hex):
				continue  # Off the map (older games stored EMP pieces past the edge)
			var pixel = HexMath.axial_to_pixel(hex, HEX_SIZE)
			var color: Color = HEX_OBJECT_COLORS.get(type, Color.MAGENTA)
			var alpha: float = SEE_THROUGH_ALPHA if see_through else 1.0
			draw_circle(pixel, HEX_SIZE * 0.4, Color(color, 0.35 * alpha))
			_draw_object_icon(type, pixel, color, alpha)

	_draw_plan_paths()

# Each hex object type's icon, drawn with shapes (the web build's font has no emoji).
func _draw_object_icon(type: String, c: Vector2, color: Color, alpha: float = 1.0) -> void:
	var s = HEX_SIZE * 0.22
	color.a *= alpha
	var ink = Color(0.08, 0.08, 0.1, 0.9 * alpha)
	match type:
		"power_cell":
			# Upright battery, two-thirds charged
			var body = Rect2(c + Vector2(-0.55, -0.75) * s, Vector2(1.1, 1.75) * s)
			draw_rect(Rect2(c + Vector2(-0.28, -1.0) * s, Vector2(0.56, 0.25) * s), color)
			draw_rect(body, ink)
			draw_rect(body, color, false, 2.0)
			draw_rect(Rect2(c + Vector2(-0.35, -0.05) * s, Vector2(0.7, 0.85) * s), color)
		"supply_drop":
			# Crate with cross straps
			var box = Rect2(c - Vector2(0.85, 0.85) * s, Vector2(1.7, 1.7) * s)
			draw_rect(box, ink)
			draw_rect(box, color, false, 2.0)
			draw_line(box.position, box.end, color, 1.5)
			draw_line(Vector2(box.position.x, box.end.y), Vector2(box.end.x, box.position.y), color, 1.5)
		"emp":
			# Lightning bolt
			var bolt = PackedVector2Array([
				Vector2(0.25, -1.1), Vector2(-0.6, 0.15), Vector2(-0.05, 0.15),
				Vector2(-0.25, 1.1), Vector2(0.6, -0.15), Vector2(0.05, -0.15)])
			for i in bolt.size():
				bolt[i] = c + bolt[i] * s
			draw_colored_polygon(bolt, color)
			draw_polyline(_close_polygon(bolt), ink, 1.0, true)
		"firewall":
			# Brick wall
			var wall = Rect2(c - Vector2(0.95, 0.75) * s, Vector2(1.9, 1.5) * s)
			draw_rect(wall, color)
			var row_h = wall.size.y / 4.0
			for row in 4:
				var y0 = wall.position.y + row * row_h
				if row > 0:
					draw_line(Vector2(wall.position.x, y0), Vector2(wall.end.x, y0), ink, 1.0)
				# Staggered joints, like laid bricks
				for joint in ([0.5] if row % 2 == 0 else [0.25, 0.75]):
					var x = wall.position.x + wall.size.x * joint
					draw_line(Vector2(x, y0), Vector2(x, y0 + row_h), ink, 1.0)
			draw_rect(wall, ink, false, 1.0)
		"obstacle":
			# Rock
			var rock = PackedVector2Array([
				Vector2(-0.9, 0.6), Vector2(-0.6, -0.4), Vector2(-0.1, -0.85),
				Vector2(0.6, -0.5), Vector2(0.9, 0.6)])
			for i in rock.size():
				rock[i] = c + rock[i] * s
			draw_colored_polygon(rock, color)
			draw_polyline(_close_polygon(rock), ink, 1.0, true)
		_:
			draw_arc(c, s * 0.7, 0, TAU, 16, color, 2.0)

# Planned paths: unselected robots faded, selected robot on top.
func _draw_plan_paths() -> void:
	var font = ThemeDB.fallback_font
	var ordered: Array = []
	for path in _plan_paths:
		if not path["selected"]:
			ordered.append(path)
	for path in _plan_paths:
		if path["selected"]:
			ordered.append(path)

	for path in ordered:
		var alpha = 1.0 if path["selected"] else 0.4
		var c: Color = path["color"]
		var line_color = Color(c.r, c.g, c.b, 0.9 * alpha)
		var points: PackedVector2Array = path["points"]
		if points.size() > 1:
			draw_polyline(points, line_color, 4.0 if path["selected"] else 2.5, true)
			# End-of-path ghost
			draw_arc(path["tip"], RobotSprite.SHAPE_SIZE, 0, TAU, 24, line_color, 2.0)

		for hex in path["issues"]:
			var center = HexMath.axial_to_pixel(hex, HEX_SIZE)
			draw_polyline(_close_polygon(_hex_corners(center)), Color(1, 0.15, 0.15, alpha), 3.0)

		for hex in path["labels"].keys():
			var center = HexMath.axial_to_pixel(hex, HEX_SIZE)
			var text = " ".join(path["labels"][hex])
			var pos = center + Vector2(-HEX_SIZE * 0.6, HEX_SIZE * 0.72)
			draw_rect(Rect2(pos + Vector2(-2, -13), Vector2(HEX_SIZE * 1.2, 17)), Color(0, 0, 0, 0.55 * alpha))
			draw_string(font, pos, text, HORIZONTAL_ALIGNMENT_CENTER, HEX_SIZE * 1.2, 13,
				Color(1, 1, 1, alpha))

		for deploy in path["deploys"]:
			# Outline every hex the EMP / Firewall will cover
			for area_hex in deploy["area"]:
				if area_hex != deploy["hex"]:
					var ac = HexMath.axial_to_pixel(area_hex, HEX_SIZE)
					draw_polyline(_close_polygon(_hex_corners(ac)), Color(0.8, 0.4, 1.0, 0.5 * alpha), 2.0)
			var center = HexMath.axial_to_pixel(deploy["hex"], HEX_SIZE)
			draw_circle(center, HEX_SIZE * 0.3, Color(0.8, 0.4, 1.0, 0.6 * alpha))
			draw_string(font, center + Vector2(-HEX_SIZE * 0.5, 5), deploy["label"],
				HORIZONTAL_ALIGNMENT_CENTER, HEX_SIZE, 13, Color(1, 1, 1, alpha))

	if _has_capture_hex:
		var cc = HexMath.axial_to_pixel(_capture_hex, HEX_SIZE)
		var red = Color(1.0, 0.2, 0.2)
		draw_polyline(_close_polygon(_hex_corners(cc)), red, 5.0)
		draw_arc(cc, HEX_SIZE * 1.6, 0, TAU, 48, red, 3.0)
		var cap_font = ThemeDB.fallback_font
		var text_pos = cc + Vector2(-HEX_SIZE * 2.0, -HEX_SIZE * 1.9)
		draw_rect(Rect2(text_pos + Vector2(0, -18), Vector2(HEX_SIZE * 4.0, 24)), Color(0, 0, 0, 0.7))
		draw_string(cap_font, text_pos, "CAPTURED!", HORIZONTAL_ALIGNMENT_CENTER, HEX_SIZE * 4.0, 18, red)

	if _has_focus_hex:
		var fc = HexMath.axial_to_pixel(_focus_hex, HEX_SIZE)
		draw_polyline(_close_polygon(_hex_corners(fc)), Color.WHITE, 4.0)

	# Hover preview, dashed
	if _hover_points.size() > 1:
		var hc = Color(0.4, 1.0, 0.4, 0.9) if _hover_valid else Color(1.0, 0.3, 0.3, 0.9)
		for i in range(_hover_points.size() - 1):
			draw_dashed_line(_hover_points[i], _hover_points[i + 1], hc, 2.5, 8.0)
		draw_circle(_hover_points[_hover_points.size() - 1], 6.0, hc)

func _draw_hex(coord: Vector2i) -> void:
	var center = HexMath.axial_to_pixel(coord, HEX_SIZE)
	var terrain = _hex_terrain.get(coord, "default")
	var color = TERRAIN_COLORS.get(terrain, TERRAIN_COLORS["default"])

	var is_hex_visible = _is_visible(coord)
	if not is_hex_visible:
		color = color.darkened(0.55)
		color.a = 0.6

	var points = _hex_corners(center)
	draw_colored_polygon(points, color)

	# Adjacent move highlight (green) — drawn first, lowest priority overlay
	if coord in _adjacent_highlight_hexes:
		draw_colored_polygon(points, _adjacent_highlight_hexes[coord])

	# Deploy targeting highlight — highest priority, drawn on top
	if coord in _highlight_hexes:
		var hcolor = _highlight_hexes[coord]
		hcolor.a = 0.45
		draw_colored_polygon(points, hcolor)

	var border_color = Color(0, 0, 0, 0.25) if is_hex_visible else Color(0, 0, 0, 0.1)
	draw_polyline(_close_polygon(points), border_color, 1.0)

	# Spawn hex: inner ring in the team's color plus a "no entry" bar
	if coord in _hex_spawn_team:
		var tc: Color = RobotSprite.TEAM_COLORS.get(_hex_spawn_team[coord], {}).get("captain", Color.WHITE)
		if not is_hex_visible:
			tc.a = 0.5
		var inner = PackedVector2Array()
		for p in points:
			inner.append(center + (p - center) * 0.8)
		draw_polyline(_close_polygon(inner), tc, 3.0)
		draw_line(center + Vector2(-HEX_SIZE * 0.45, 0), center + Vector2(HEX_SIZE * 0.45, 0),
			Color(tc.r, tc.g, tc.b, tc.a * 0.6), 4.0)

func _hex_corners(center: Vector2) -> PackedVector2Array:
	var points = PackedVector2Array()
	for i in range(6):
		var angle_deg = 60.0 * i
		var angle_rad = deg_to_rad(angle_deg)
		points.append(center + Vector2(cos(angle_rad), sin(angle_rad)) * HEX_SIZE)
	return points

func _close_polygon(points: PackedVector2Array) -> PackedVector2Array:
	var closed = PackedVector2Array(points)
	if closed.size() > 0:
		closed.append(closed[0])
	return closed

# ==================== Input ====================

# Unhandled so clicks on UI panels never reach the map.
func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var hex = HexMath.pixel_to_axial(get_local_mouse_position(), HEX_SIZE)
		if event.button_index == MOUSE_BUTTON_LEFT:
			# Only process the first click of a potential double-click to avoid
			# duplicate actions.
			if event.pressed and not event.double_click and hex in _hex_coords:
				_last_hover_hex = hex
				hex_clicked.emit(hex)
		elif event.button_index == MOUSE_BUTTON_RIGHT:
			if event.pressed:
				_right_press_pos = event.position
			elif event.position.distance_to(_right_press_pos) < 6.0 and hex in _hex_coords:
				hex_right_clicked.emit(hex, event.position)
	elif event is InputEventMouseMotion:
		var hex = HexMath.pixel_to_axial(get_local_mouse_position(), HEX_SIZE)
		if hex == _last_hover_hex or not hex in _hex_coords:
			return
		_last_hover_hex = hex
		if event.button_mask & MOUSE_BUTTON_MASK_LEFT:
			hex_drag_entered.emit(hex)
		else:
			hex_hovered.emit(hex)

# ==================== Cleanup ====================

func _clear_all() -> void:
	_hex_coords.clear()
	_hex_terrain.clear()
	_hex_spawn_team.clear()
	_visible_hexes.clear()
	_highlight_hexes.clear()
	_adjacent_highlight_hexes.clear()
	_plan_paths.clear()
	_hover_points = PackedVector2Array()

	for sprite in _robot_sprites.values():
		sprite.queue_free()
	_robot_sprites.clear()

	_shown_objects.clear()

# ==================== Replay Animation ====================

func animate_replay_round(round_replays: Array, hex_objects_created: Array,
		hex_objects_destroyed: Array) -> void:
	for robot_replay in round_replays:
		var robot_id = robot_replay.get("robot_id", "")
		var anim_type = robot_replay.get("animation_type", "Waiting")
		var before_pos = robot_replay.get("before_position", [0, 0])
		var after_pos = robot_replay.get("after_position", [0, 0])

		var sprite = get_robot_sprite(robot_id)
		if sprite == null:
			continue

		var from_hex = Vector2i(int(before_pos[0]), int(before_pos[1]))
		var to_hex = Vector2i(int(after_pos[0]), int(after_pos[1]))
		var from_pixel = HexMath.axial_to_pixel(from_hex, HEX_SIZE)
		var to_pixel = HexMath.axial_to_pixel(to_hex, HEX_SIZE)

		match anim_type:
			"Move", "PowerMove":
				sprite.animate_move(from_pixel, to_pixel, 0.4)
			"Bump":
				# A bump never changes position, so aim it at the hex the robot tried to enter
				var target = robot_replay.get("target_position", after_pos)
				var target_pixel = HexMath.axial_to_pixel(Vector2i(int(target[0]), int(target[1])), HEX_SIZE)
				if robot_replay.get("status", "") == "win":
					# The capture: lunge most of the way onto the Captain's hex
					sprite.animate_move(from_pixel, from_pixel.lerp(target_pixel, 0.7), 0.4)
				else:
					sprite.animate_bump((target_pixel - from_pixel).normalized(), 0.2)
			"Stunned":
				if to_hex != from_hex:
					# Sent home (firewall, or standing on a stronger enemy)
					var via = robot_replay.get("target_position", before_pos)
					var via_pixel = HexMath.axial_to_pixel(Vector2i(int(via[0]), int(via[1])), HEX_SIZE)
					sprite.animate_sent_home(from_pixel, via_pixel, to_pixel)
				else:
					# Already stunned this turn; make sure it's drawn where it is (e.g. pushed home)
					sprite.position = to_pixel
					sprite.show_stunned_flash()
			"Waiting", "Puzzled":
				pass

	for obj in hex_objects_created:
		add_hex_object(obj)
	for obj in hex_objects_destroyed:
		var pos = obj.get("position", [0, 0])
		remove_hex_object(int(pos[0]), int(pos[1]), obj.get("type", ""))

	queue_redraw()
