#!/usr/bin/env python3
"""Makes the window's panels draggable, as the media bin already is.

Run it in the folder that holds Cargo.toml (your 1.0.0.x folder):

    python apply_resizable_panels.py

What it adds (Service and Bible views; the Edit view follows the left column's width):

  * the LEFT column (the schedule/playlist and libraries): drag the strip at its right edge
    to make it wider or narrower;
  * the RIGHT column (preview, layer keys, tabs for timers, messages, props, ...): drag the
    strip at its left edge;
  * the TAB SECTION (timers, messages, props and the rest): drag the strip above its tab keys
    up to make the section taller, which squeezes everything above it (the preview's picture
    first, down to a small one, then the layer keys and Clear All), and down to give that back.

The sizes are kept with the other settings. Nothing changes until something is dragged: the
usual sizes are the starting point, and the middle column always keeps at least 440 points.

It checks every place it will change BEFORE changing anything, and writes nothing if one is
missing. Run twice, it says it is already done.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path.cwd()
SRC = ROOT / "crates" / "sp-app" / "src"
LOC = ROOT / "crates" / "sp-app" / "locales"
MARK = "panel_grip"  # present in studio.rs once this has been applied


def read(path):
    return path.read_text(encoding="utf-8")


files = {}  # path -> new text
problems = []


def text_of(path):
    if path not in files:
        files[path] = read(path)
    return files[path]


def replace_once(path, old, new, what):
    s = text_of(path)
    if s.count(old) != 1:
        problems.append(f"{what}: found {s.count(old)} places in {path.relative_to(ROOT)}, expected 1")
        return
    files[path] = s.replace(old, new)


studio = SRC / "studio.rs"
home = SRC / "home.rs"
bible = SRC / "bible_page.rs"
service = SRC / "service.rs"

if not studio.exists():
    sys.exit("Run this in the folder that holds Cargo.toml (crates/sp-app/src/studio.rs not found).")
if MARK in read(studio):
    sys.exit("Already applied: the panels are draggable.")

# ---------------------------------------------------------------- studio.rs: the helpers
replace_once(
    studio,
    "/// The left column: a small label saying whether a playlist or a library is listed, the name\n",
    '''/// Which part of the window a grip drags: the left column's right edge, the right column's left
/// edge, or the top of the right column's tab section.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PanelGrip {
    Left,
    Right,
    Tabs,
}

/// How much wider (or narrower) than usual the left column may be dragged, in points.
const LEFT_EXTRA: std::ops::RangeInclusive<f32> = -50.0..=200.0;
/// And the right column.
const RIGHT_EXTRA: std::ops::RangeInclusive<f32> = -30.0..=220.0;
/// The least room the middle column keeps in any window.
const MIDDLE_LEAST: f32 = 440.0;
/// The least height the preview's picture may be given by hand (it is 180 in a tall window, and
/// a short window keeps it at [`LEAST_PICTURE`] or more); the picture follows its room, 16 to 9.
const LEAST_PICTURE_BY_HAND: f32 = 48.0;
/// The most the preview may be made shorter by hand.
const PREVIEW_LESS_MOST: f32 = 180.0 - LEAST_PICTURE_BY_HAND;
/// What the layer keys, Clear All and the gap above the tab keys give up, at most, when the tab
/// section is made taller after the preview has given all it can: the difference between the
/// usual sizes (44, 50, 18) and the ones a short window has (36, 40, 12), two rows of keys over.
const KEYS_SQUEEZE_MOST: f32 = 2.0 * 8.0 + 10.0 + 6.0;
/// The most room the tab section may be given, from the preview and then the keys above it.
const TABS_MORE_MOST: f32 = PREVIEW_LESS_MOST + KEYS_SQUEEZE_MOST;

/// How wide the left column is: its usual width and what was dragged.
pub fn left_width(state: &HomeState) -> f32 {
    LEFT_WIDTH + state.left_extra
}

/// How wide the right column is, in the Service and Bible views.
pub fn right_width(state: &HomeState) -> f32 {
    RIGHT_WIDTH + state.right_extra
}

/// Keeps what was dragged within its range, and narrows what was widened when the window is too
/// narrow to give the middle column its room (the left first, then the right).
pub fn fit_column_extras(state: &mut HomeState, window: f32) {
    for extra in [&mut state.left_extra, &mut state.right_extra, &mut state.tabs_more] {
        if !extra.is_finite() {
            *extra = 0.0;
        }
    }
    state.left_extra = state.left_extra.clamp(*LEFT_EXTRA.start(), *LEFT_EXTRA.end());
    state.right_extra = state.right_extra.clamp(*RIGHT_EXTRA.start(), *RIGHT_EXTRA.end());
    state.tabs_more = state.tabs_more.clamp(0.0, TABS_MORE_MOST);
    let over = column_outer(left_width(state)) + column_outer(right_width(state)) + MIDDLE_LEAST - window;
    if over > 0.0 {
        let from_left = over.min(state.left_extra.max(0.0));
        state.left_extra -= from_left;
        let from_right = (over - from_left).min(state.right_extra.max(0.0));
        state.right_extra -= from_right;
    }
}

/// A grip on the edge of a side column: a strip in the room beside the column's card (`inner`),
/// with a short bar that shows while the pointer is on it. Dragging it sideways makes the
/// column wider or narrower, as far as the window lets the middle column keep its room.
pub fn column_grip(ui: &egui::Ui, state: &mut HomeState, inner: Rect, which: PanelGrip) {
    let strip = match which {
        PanelGrip::Left => {
            Rect::from_min_max(pos2(inner.max.x, inner.min.y + 16.0), pos2(inner.max.x + GAP, inner.max.y - 16.0))
        }
        _ => Rect::from_min_max(pos2(inner.min.x - GAP, inner.min.y + 16.0), pos2(inner.min.x, inner.max.y - 16.0)),
    };
    let response = ui
        .interact(strip, ui.scope_id().with(("column grip", which as u8)), Sense::drag())
        .on_hover_cursor(egui::CursorIcon::ResizeHorizontal)
        .hint(t("common.column_grip", "Drag to make this column wider or narrower"));
    let at = ui.input(|input| input.pointer.interact_pos());
    let extra_now = if which == PanelGrip::Left { state.left_extra } else { state.right_extra };
    if response.drag_started()
        && let Some(at) = at
    {
        state.panel_grip = Some((which, at.x, extra_now));
    }
    if response.dragged()
        && let (Some((grip, from, start)), Some(at)) = (state.panel_grip, at)
        && grip == which
    {
        ui.ctx().set_cursor_icon(egui::CursorIcon::ResizeHorizontal);
        let moved = if which == PanelGrip::Left { at.x - from } else { from - at.x };
        let window = ui.ctx().content_rect().width();
        let (base, range, other) = if which == PanelGrip::Left {
            (LEFT_WIDTH, LEFT_EXTRA, right_width(state))
        } else {
            (RIGHT_WIDTH, RIGHT_EXTRA, left_width(state))
        };
        // The most this column may grow while the middle one keeps its room.
        let most = (window - MIDDLE_LEAST - column_outer(other) - column_outer(base)).max(*range.start());
        let extra = (start + moved).clamp(*range.start(), range.end().min(most));
        if which == PanelGrip::Left {
            state.left_extra = extra;
        } else {
            state.right_extra = extra;
        }
    }
    if response.drag_stopped() {
        state.panel_grip = None;
    }
    if response.hovered() || response.dragged() {
        let bar = Rect::from_center_size(strip.center(), vec2(3.0, 36.0));
        ui.painter().rect_filled(bar, 2.0, BUTTON_HOVER);
    }
}

/// A grip above the tab keys: dragging it up makes the tab section (timers, messages, props and
/// the rest) taller, the preview and then the keys above it giving up the room; dragging it down
/// gives it back. `strip` is the gap above the tab keys; `most` how much room may be taken.
fn tabs_grip(ui: &egui::Ui, state: &mut HomeState, strip: Rect, most: f32) {
    let response = ui
        .interact(strip, ui.scope_id().with("tabs grip"), Sense::drag())
        .on_hover_cursor(egui::CursorIcon::ResizeVertical)
        .hint(t("common.tabs_grip", "Drag to give the tabs below more height and the preview above less, or back"));
    let at = ui.input(|input| input.pointer.interact_pos());
    if response.drag_started()
        && let Some(at) = at
    {
        state.panel_grip = Some((PanelGrip::Tabs, at.y, state.tabs_more));
    }
    if response.dragged()
        && let (Some((PanelGrip::Tabs, from, start)), Some(at)) = (state.panel_grip, at)
    {
        ui.ctx().set_cursor_icon(egui::CursorIcon::ResizeVertical);
        state.tabs_more = (start + (from - at.y)).clamp(0.0, most);
    }
    if response.drag_stopped() {
        state.panel_grip = None;
    }
    if response.hovered() || response.dragged() {
        let bar = Rect::from_center_size(strip.center(), vec2(36.0, 3.0));
        ui.painter().rect_filled(bar, 2.0, BUTTON_HOVER);
    }
}

/// The left column: a small label saying whether a playlist or a library is listed, the name
''',
    "the helpers",
)

# ---------------------------------------------------------------- studio.rs: the library (left column)
replace_once(
    studio,
    '''pub fn library(ui: &mut egui::Ui, show: &Show, state: &mut HomeState, commands: &mut Vec<Command>) {
    let frame = column_frame(Column::Left).inner_margin(egui::Margin { left: 10, right: 10, top: 16, bottom: 12 });
    let panel = egui::Panel::left("library")
        .resizable(false)
        .show_separator_line(false)
        .exact_size(column_outer(LEFT_WIDTH))''',
    '''pub fn library(ui: &mut egui::Ui, show: &Show, state: &mut HomeState, commands: &mut Vec<Command>) {
    fit_column_extras(state, ui.ctx().content_rect().width());
    let frame = column_frame(Column::Left).inner_margin(egui::Margin { left: 10, right: 10, top: 16, bottom: 12 });
    let panel = egui::Panel::left("library")
        .resizable(false)
        .show_separator_line(false)
        .exact_size(column_outer(left_width(state)))''',
    "the library panel's width",
)
replace_once(
    studio,
    "    round_corners(ui, column_panel(shown.response.rect, Column::Left));\n",
    "    round_corners(ui, column_panel(shown.response.rect, Column::Left));\n"
    "    column_grip(ui, state, column_panel(shown.response.rect, Column::Left), PanelGrip::Left);\n",
    "the library's grip",
)

# ---------------------------------------------------------------- studio.rs: the right column
replace_once(
    studio,
    '''fn right_panel() -> egui::Panel {
    egui::Panel::right("live")
        .resizable(false)
        .show_separator_line(false)
        .exact_size(column_outer(RIGHT_WIDTH))''',
    '''fn right_panel(width: f32) -> egui::Panel {
    egui::Panel::right("live")
        .resizable(false)
        .show_separator_line(false)
        .exact_size(column_outer(width))''',
    "right_panel's width",
)
replace_once(
    studio,
    '''    let shown = right_panel().show(ui, |ui| {
        let viewport = ui.max_rect();
        let fold = video_fold_room(state);''',
    '''    fit_column_extras(state, ui.ctx().content_rect().width());
    let shown = right_panel(right_width(state)).show(ui, |ui| {
        let viewport = ui.max_rect();
        let fold = video_fold_room(state);''',
    "the right column's panel",
)
replace_once(
    studio,
    '''        let short_by = (LEAST_BODY - (body_room + VIDEO_ROOM_ADDED)).clamp(0.0, 180.0 - LEAST_PICTURE);
        let contents = |ui: &mut egui::Ui, column: Rect| {''',
    '''        let short_by = (LEAST_BODY - (body_room + VIDEO_ROOM_ADDED)).clamp(0.0, 180.0 - LEAST_PICTURE);
        // And what was dragged, by the grip above the tab keys, to give the tab section room: the
        // preview gives up height first, then (in a window tall enough to have the full-size keys)
        // the layer keys, Clear All and the gap above the tabs shrink, a little at a time.
        let most_less = (PREVIEW_LESS_MOST - short_by).max(0.0);
        let most_keys = if short { 0.0 } else { KEYS_SQUEEZE_MOST };
        let squeeze = state.tabs_more.clamp(0.0, most_less + most_keys);
        let from_keys = (squeeze - most_less).clamp(0.0, most_keys);
        let short_by = short_by + squeeze.min(most_less);
        let shrunk = if most_keys > 0.0 { from_keys / most_keys } else { 0.0 };
        let (key_tall, clear_tall, above_tabs) =
            (key_tall - 8.0 * shrunk, clear_tall - 10.0 * shrunk, above_tabs - 6.0 * shrunk);
        let contents = |ui: &mut egui::Ui, column: Rect| {''',
    "the preview's height",
)
replace_once(
    studio,
    "            column_body(ui, under, state, body);\n        };\n",
    "            let strip = Rect::from_min_max(pos2(left, rect.max.y + 1.0), pos2(left + width, rect.max.y + above_tabs - 1.0));\n"
    "            tabs_grip(ui, state, strip, most_less + most_keys);\n"
    "            column_body(ui, under, state, body);\n        };\n",
    "the tab section's grip",
)
replace_once(
    studio,
    "        let overflow = LEAST_BODY_WITH_VIDEO_CONTROLS - (body_room + short_by - fold);\n",
    "        let overflow = LEAST_BODY_WITH_VIDEO_CONTROLS - (body_room + short_by + from_keys - fold);\n",
    "the room the open video controls need",
)
replace_once(
    studio,
    '''    let shown = right_panel().show(ui, |ui| {
        let column = ui.max_rect();
        ui.allocate_rect(column, Sense::hover());
        column_body(ui, column.shrink(RIGHT_INSET), state, body);''',
    '''    let shown = right_panel(RIGHT_WIDTH).show(ui, |ui| {
        let column = ui.max_rect();
        ui.allocate_rect(column, Sense::hover());
        column_body(ui, column.shrink(RIGHT_INSET), state, body);''',
    "the edit column's panel",
)

# The right column's own grip goes after its corners are rounded (the first of the two places).
s = text_of(studio)
needle = "    round_corners(ui, column_panel(shown.response.rect, Column::Right));\n"
first = s.find(needle)
if first < 0 or s.count(needle) != 2:
    problems.append("the right column's corners: expected 2 places in studio.rs, found %d" % s.count(needle))
else:
    files[studio] = (
        s[:first]
        + needle
        + "    column_grip(ui, state, column_panel(shown.response.rect, Column::Right), PanelGrip::Right);\n"
        + s[first + len(needle):]
    )

# a test of the helpers
s = text_of(studio)
anchor = "    use super::*;\n    use crate::home::{Picking, Sweep};\n"
i = s.find("pub mod tests {")
j = s.find(anchor, i)
if i < 0 or j < 0:
    problems.append("the tests module of studio.rs was not found")
else:
    j += len(anchor)
    files[studio] = (
        s[:j]
        + '''
    #[test]
    fn the_columns_start_at_their_usual_width_and_always_leave_the_middle_its_room() {
        let mut state = HomeState::default();
        assert_eq!((left_width(&state), right_width(&state)), (LEFT_WIDTH, RIGHT_WIDTH));
        // Widened as far as they go, a wide window lets them stay so.
        state.left_extra = 500.0;
        state.right_extra = 500.0;
        fit_column_extras(&mut state, 3000.0);
        assert_eq!((state.left_extra, state.right_extra), (200.0, 220.0), "held to their ranges");
        // A narrow one takes it back, the left column's first, never below the usual width.
        fit_column_extras(&mut state, 1280.0);
        assert!(column_outer(left_width(&state)) + column_outer(right_width(&state)) + MIDDLE_LEAST <= 1280.0);
        assert!(state.left_extra >= 0.0 && state.right_extra >= 0.0);
        fit_column_extras(&mut state, 900.0);
        assert_eq!((state.left_extra, state.right_extra), (0.0, 0.0), "back to the usual width");
        state.left_extra = f32::NAN;
        state.tabs_more = 9999.0;
        fit_column_extras(&mut state, 1280.0);
        assert_eq!((state.left_extra, state.tabs_more), (0.0, TABS_MORE_MOST));
    }
'''
        + s[j:]
    )

# ---------------------------------------------------------------- bible_page.rs: its left column
replace_once(
    bible,
    '''    let panel = egui::Panel::left("bible books")
        .resizable(false)
        .show_separator_line(false)
        .exact_size(column_outer(LEFT_WIDTH))''',
    '''    let panel = egui::Panel::left("bible books")
        .resizable(false)
        .show_separator_line(false)
        .exact_size(column_outer(crate::studio::left_width(state)))''',
    "the Bible view's left column",
)
replace_once(
    bible,
    "    round_corners(ui, column_panel(shown.response.rect, Column::Left));\n",
    "    round_corners(ui, column_panel(shown.response.rect, Column::Left));\n"
    "    crate::studio::column_grip(ui, state, column_panel(shown.response.rect, Column::Left), crate::studio::PanelGrip::Left);\n",
    "the Bible view's grip",
)
# LEFT_WIDTH is no longer used in bible_page.rs: take it out of its import list.
s = text_of(bible)
if s.count("LEFT_WIDTH") == 1:
    files[bible] = re.sub(r"\bLEFT_WIDTH, ", "", s, count=1)

# ---------------------------------------------------------------- home.rs: state, the Edit view, saving
s = text_of(home)
old_edit = "        .exact_size(crate::studio::column_outer(crate::studio::LEFT_WIDTH))\n"
if s.count(old_edit) != 2:
    problems.append("the Edit view's left columns: expected 2 places in home.rs, found %d" % s.count(old_edit))
else:
    files[home] = s.replace(old_edit, "        .exact_size(crate::studio::column_outer(crate::studio::left_width(state)))\n")
replace_once(
    home,
    "    pub media_grip_place: Option<Rect>,\n",
    "    pub media_grip_place: Option<Rect>,\n"
    "    /// How much wider (or narrower) than usual the left and the right column have been dragged, and\n"
    "    /// how much room the right column's tab section has been given from the preview and the keys\n"
    "    /// above it: points, kept with the settings.\n"
    "    pub left_extra: f32,\n"
    "    pub right_extra: f32,\n"
    "    pub tabs_more: f32,\n"
    "    /// The grip being dragged: which, the pointer's place when the drag began (across or down), and\n"
    "    /// the size it had then.\n"
    "    pub panel_grip: Option<(crate::studio::PanelGrip, f32, f32)>,\n",
    "HomeState's fields",
)
replace_once(
    home,
    "            media_grip_place: None,\n",
    "            media_grip_place: None,\n"
    "            left_extra: 0.0,\n"
    "            right_extra: 0.0,\n"
    "            tabs_more: 0.0,\n"
    "            panel_grip: None,\n",
    "HomeState's defaults",
)
replace_once(
    home,
    "            media_rows: self.media_rows,\n",
    "            media_rows: self.media_rows,\n"
    "            left_extra: self.left_extra,\n"
    "            right_extra: self.right_extra,\n"
    "            tabs_more: self.tabs_more,\n",
    "saving the sizes",
)
replace_once(
    home,
    "        self.video_level = prefs.video_level.min(100);\n",
    "        self.video_level = prefs.video_level.min(100);\n"
    "        // (A file from before has none: the usual sizes. They are held to their ranges when drawn.)\n"
    "        self.left_extra = prefs.left_extra;\n"
    "        self.right_extra = prefs.right_extra;\n"
    "        self.tabs_more = prefs.tabs_more;\n",
    "loading the sizes",
)

# ---------------------------------------------------------------- service.rs: the saved settings
replace_once(
    service,
    "    pub media_rows: u8,\n",
    "    pub media_rows: u8,\n"
    "    /// How much wider (or narrower) than usual the left and the right column are, and how much\n"
    "    /// room the tab section was given from the preview and the keys above it: dragged at their\n"
    "    /// edges, in points.\n"
    "    #[serde(default)]\n"
    "    pub left_extra: f32,\n"
    "    #[serde(default)]\n"
    "    pub right_extra: f32,\n"
    "    #[serde(default)]\n"
    "    pub tabs_more: f32,\n",
    "Prefs' fields",
)
replace_once(
    service,
    "            media_rows: 1,\n",
    "            media_rows: 1,\n            left_extra: 0.0,\n            right_extra: 0.0,\n            tabs_more: 0.0,\n",
    "Prefs' defaults",
)

# ---------------------------------------------------------------- words, in every language
WORDS = {
    "en": ("Drag to make this column wider or narrower", "Drag to give the tabs below more height and the preview above less, or back"),
    "de": (
        "Ziehen, um diese Spalte breiter oder schmaler zu machen",
        "Ziehen, um den Reitern darunter mehr Höhe und der Vorschau darüber weniger zu geben, oder zurück",
    ),
    "es": (
        "Arrastra para ensanchar o estrechar esta columna",
        "Arrastra para dar más altura a las pestañas de abajo y menos a la vista previa de arriba, o al revés",
    ),
    "ru": (
        "Потяните, чтобы сделать колонку шире или уже",
        "Потяните, чтобы дать вкладкам внизу больше высоты, а предпросмотру выше меньше, или вернуть",
    ),
    "uk": (
        "Потягніть, щоб зробити колонку ширшою або вужчою",
        "Потягніть, щоб дати вкладкам внизу більше висоти, а попередньому перегляду вище менше, або повернути",
    ),
}
for lang, (grip, tabs) in WORDS.items():
    if lang == "en":
        continue  # the English is in the code
    path = LOC / lang / "common.json"
    if not path.exists():
        problems.append(f"{path.relative_to(ROOT)} not found")
        continue
    lines = read(path).split("\n")
    at = next((n for n, line in enumerate(lines) if re.match(r'\s+"[a-z]', line) and line.rstrip().endswith(",")), None)
    if at is None:
        problems.append(f"no place for the words in {path.relative_to(ROOT)}")
        continue
    lines[at + 1:at + 1] = [
        f'  {json.dumps("common.column_grip", ensure_ascii=False)}: {json.dumps(grip, ensure_ascii=False)},',
        f'  {json.dumps("common.tabs_grip", ensure_ascii=False)}: {json.dumps(tabs, ensure_ascii=False)},',
    ]
    new = "\n".join(lines)
    try:
        json.loads(new)
    except ValueError as why:
        problems.append(f"{path.relative_to(ROOT)} would not be valid: {why}")
        continue
    files[path] = new

# ---------------------------------------------------------------- the changelog
changelog = ROOT / "CHANGELOG.md"
if changelog.exists():
    s = text_of(changelog)
    at = s.find("## Unreleased")
    new_at = s.find("### New\n\n", at) if at >= 0 else -1
    nxt = s.find("\n## ", at + 5) if at >= 0 else -1
    if at >= 0 and new_at >= 0 and (nxt < 0 or new_at < nxt):
        bullet = (
            "- **Drag the panels.** The left column (the schedule and the libraries) and the right column "
            "(the preview, the layer keys and the tabs for timers, messages, props and the rest) can be made "
            "wider or narrower by dragging the strip at their edge, and the tab section can be made taller by "
            "dragging the strip above its tab keys up, which squeezes the preview and then the layer keys above "
            "it, as the media bin's grip does for the bin. "
            "The middle column keeps at least 440 points, nothing changes until something is dragged, and "
            "the sizes are kept with the settings. The Edit view's left column follows the width; its "
            "right column keeps its usual width.\n"
        )
        files[changelog] = s[: new_at + len("### New\n\n")] + bullet + s[new_at + len("### New\n\n"):]
    else:
        print("(no Unreleased > New list found in CHANGELOG.md: the changelog was left alone)")

# ---------------------------------------------------------------- all or nothing
if problems:
    print("NOTHING was changed. These places were not as expected:")
    for line in problems:
        print("  -", line)
    sys.exit(1)
for path, text in files.items():
    path.write_text(text, encoding="utf-8")
    print("edited:", path.relative_to(ROOT))
print("\nDone. Now run:  cargo build --bin softpresenter")
