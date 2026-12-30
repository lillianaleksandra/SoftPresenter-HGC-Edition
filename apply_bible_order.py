#!/usr/bin/env python3
"""Alphabetized books of the Bible, and capitalized abbreviations, on SoftPresenter 1.0.0.

Run from the repo root:   py apply_bible_order.py        (safe to run twice)

The Bible page's Book heading gets an order key, at the left of Keypad | Lists, with three choices:
  - Bible order (as it has always been: Old Testament, then New Testament);
  - A to Z: every book in one alphabetized list;
  - A to Z, Old and New Testament apart: each testament alphabetized on its own.
It applies to the keypad and to the lists, in the language the page reads in, and is kept between
starts. A book that begins with a number (1 Samuel, 1-я Царств, 1. Mose) is filed under its name, so
1 Samuel and 2 Samuel stand together, in order.
Every book's key on the keypad now has its first letter capital, in English too (1Sa, not 1sa), as it
already had in Russian, Ukrainian, German and Spanish.
If any step cannot be applied, every file is put back as it was."""
import json, pathlib, sys

SRC = pathlib.Path(".") / "crates/sp-app/src"
LOC = pathlib.Path(".") / "crates/sp-app/locales"
HOME, SERVICE, PAGE = SRC/"home.rs", SRC/"service.rs", SRC/"bible_page.rs"
LANGS = ("de", "es", "ru", "uk")
FILES = [HOME, SERVICE, PAGE] + [LOC/l/"biblepage.json" for l in LANGS]
failed = []

try:
    SNAPSHOT = {p: p.read_bytes() for p in FILES}
except OSError as why:
    sys.exit(f"Run this from the repo root (cannot read {why.filename}).")

def _read(p):
    raw = pathlib.Path(p).read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw

def _write(p, s, crlf):
    if crlf: s = s.replace("\n", "\r\n")
    pathlib.Path(p).write_bytes(s.encode("utf-8")); print(f"edited: {pathlib.Path(p).name}")

def edit(path, old, new, marker):
    s, crlf = _read(path)
    if marker in s:
        print(f"already done: {pathlib.Path(path).name} ({marker[:40]!r})"); return
    if s.count(old) != 1:
        failed.append(f"{path}: anchor found {s.count(old)} times: {old.strip()[:90]!r}"); return
    _write(path, s.replace(old, new), crlf)

# ================================================================ home.rs: the order, kept between starts
edit(HOME, "/// How the Bible page shows a passage: its chapter as a page to read, or its slides.\n",
'''/// The order the Bible page lists the books in.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum BookOrder {
    /// The Bible's own: the Old Testament, then the New.
    #[default]
    Bible,
    /// Every book in one list, A to Z.
    Alphabetical,
    /// The Old Testament A to Z, then the New Testament A to Z.
    AlphabeticalByTestament,
}

impl BookOrder {
    /// The name kept in the preferences file.
    pub fn name(self) -> &'static str {
        match self {
            BookOrder::Bible => "bible",
            BookOrder::Alphabetical => "az",
            BookOrder::AlphabeticalByTestament => "az_split",
        }
    }

    /// The order a preferences file names (the Bible's own for any other word).
    pub fn from_name(name: &str) -> BookOrder {
        match name {
            "az" => BookOrder::Alphabetical,
            "az_split" => BookOrder::AlphabeticalByTestament,
            _ => BookOrder::Bible,
        }
    }
}

/// How the Bible page shows a passage: its chapter as a page to read, or its slides.
''', "pub enum BookOrder")
edit(HOME, "    /// Keypad or lists for the books (kept between starts).\n    pub books: BookPicker,\n",
           "    /// Keypad or lists for the books (kept between starts).\n    pub books: BookPicker,\n    /// The order the books are listed in: the Bible's own, or A to Z (kept between starts).\n    pub order: BookOrder,\n",
           "    pub order: BookOrder,\n")
edit(HOME, "            books: BookPicker::Keypad,\n", "            books: BookPicker::Keypad,\n            order: BookOrder::Bible,\n", "            order: BookOrder::Bible,\n")
edit(HOME, """            bible_books: match self.bible.books {
                BookPicker::Keypad => "keypad",
                BookPicker::Lists => "lists",
            }
            .to_owned(),
""", """            bible_books: match self.bible.books {
                BookPicker::Keypad => "keypad",
                BookPicker::Lists => "lists",
            }
            .to_owned(),
            bible_order: self.bible.order.name().to_owned(),
""", "bible_order: self.bible.order.name().to_owned(),")
edit(HOME, '        self.bible.books = if prefs.bible_books == "lists" { BookPicker::Lists } else { BookPicker::Keypad };\n',
           '        self.bible.books = if prefs.bible_books == "lists" { BookPicker::Lists } else { BookPicker::Keypad };\n        self.bible.order = BookOrder::from_name(&prefs.bible_order);\n',
           "BookOrder::from_name(&prefs.bible_order)")
edit(HOME, '        assert_eq!([key(0, "en"), key(8, "en"), key(joh, "en")], ["Gen", "1sa", "Joh"]);\n',
           '        assert_eq!([key(0, "en"), key(8, "en"), key(joh, "en")], ["Gen", "1Sa", "Joh"]);\n', '["Gen", "1Sa", "Joh"]')

# ================================================================ service.rs: the preference
edit(SERVICE, "    #[serde(default)]\n    pub bible_books: String,\n",
              "    #[serde(default)]\n    pub bible_books: String,\n    /// The order the Bible page lists the books in: `bible` (its own, the default), `az` or\n    /// `az_split` (A to Z with the Old and New Testament apart).\n    #[serde(default)]\n    pub bible_order: String,\n",
              "pub bible_order: String,")
edit(SERVICE, "            bible_books: String::new(),\n", "            bible_books: String::new(),\n            bible_order: String::new(),\n", "            bible_order: String::new(),")

# ================================================================ bible_page.rs
edit(PAGE, "use crate::home::{BiblePage, BibleSide, BookPicker, HomeState};\n",
           "use crate::home::{BiblePage, BibleSide, BookOrder, BookPicker, HomeState};\n", "use crate::home::{BiblePage, BibleSide, BookOrder, BookPicker, HomeState};")

# -- the capital letter of every key, English too
edit(PAGE, """        _ => {
            let mut code = entry.code.chars();
            return code.next().into_iter().chain(code.flat_map(char::to_lowercase)).collect();
        }
""", """        _ => {
            // The code in lower case with its first letter capital, after any number: `Gen`, `1Sa`, `Joh`.
            let mut seen = false;
            return entry
                .code
                .chars()
                .flat_map(|c| {
                    if !seen && c.is_alphabetic() {
                        seen = true;
                        c.to_uppercase().collect::<Vec<_>>()
                    } else {
                        c.to_lowercase().collect()
                    }
                })
                .collect();
        }
""", "The code in lower case with its first letter capital, after any number")
edit(PAGE, "/// letter capital (`Gen`, `1sa`, `Joh`); in Russian,", "/// letter capital (`Gen`, `1Sa`, `Joh`); in Russian,", "(`Gen`, `1Sa`, `Joh`)")
edit(PAGE, """    if name.chars().count() <= 4 && !name.contains(' ') {
        return name.to_owned();
    }
    let digits: String = name.chars().take_while(char::is_ascii_digit).collect();
    let word = name.split_whitespace().rfind(|word| !joins.contains(&word.to_lowercase().as_str())).unwrap_or(name);
    format!("{digits}{}", word.chars().take(4 - digits.chars().count().min(3)).collect::<String>())
}
""", """    if name.chars().count() <= 4 && !name.contains(' ') {
        return capital(name);
    }
    let digits: String = name.chars().take_while(char::is_ascii_digit).collect();
    let word = name.split_whitespace().rfind(|word| !joins.contains(&word.to_lowercase().as_str())).unwrap_or(name);
    capital(&format!("{digits}{}", word.chars().take(4 - digits.chars().count().min(3)).collect::<String>()))
}

/// The books of the Bible in the groups the keypad and the lists lay them out in, each group in the
/// order chosen: the Bible's own (the Old Testament, then the New), every book A to Z in one group, or
/// each testament A to Z on its own. A to Z goes by the name in the language the page reads in.
fn book_groups(order: BookOrder, names: &str, new_testament: usize) -> Vec<Vec<usize>> {
    let all = sp_bible::BOOKS.len();
    let by_name = |mut books: Vec<usize>| {
        books.sort_by_cached_key(|book| name_key(sp_bible::book_name(*book, names)));
        books
    };
    match order {
        BookOrder::Bible => vec![(0..new_testament).collect(), (new_testament..all).collect()],
        BookOrder::Alphabetical => vec![by_name((0..all).collect())],
        BookOrder::AlphabeticalByTestament => {
            vec![by_name((0..new_testament).collect()), by_name((new_testament..all).collect())]
        }
    }
}

/// What a book is filed under: its name in lower case, a number it begins with (1 Samuel, 1-я Царств,
/// 1. Mose) moved to the end, so the books that share a name stand together and in order.
fn name_key(name: &str) -> String {
    let mut words = name.split_whitespace();
    let first = words.next().unwrap_or("");
    let rest: Vec<&str> = words.collect();
    if first.chars().next().is_some_and(|c| c.is_ascii_digit()) && !rest.is_empty() {
        format!("{} {first}", rest.join(" ")).to_lowercase()
    } else {
        name.to_lowercase()
    }
}

/// The key at the left of Keypad | Lists that says how the books are ordered, and its menu: the Bible's
/// own order, A to Z, or A to Z with the Old and New Testament apart.
fn book_order_key(ui: &mut egui::Ui, page: &mut BiblePage, rect: Rect) {
    let response = ui.interact(rect, ui.id().with("bible book order"), Sense::click());
    let options = [
        (BookOrder::Bible, t("biblepage.order.bible", "Bible order")),
        (BookOrder::Alphabetical, t("biblepage.order.az", "A to Z")),
        (BookOrder::AlphabeticalByTestament, t("biblepage.order.az_split", "A to Z, Old and New Testament apart")),
    ];
    let short = match page.order {
        BookOrder::Bible => t("biblepage.order.bible.short", "Bible order"),
        BookOrder::Alphabetical => t("biblepage.order.az.short", "A-Z"),
        BookOrder::AlphabeticalByTestament => t("biblepage.order.az_split.short", "A-Z OT/NT"),
    };
    let hovered = response.hovered();
    ui.painter().rect_filled(rect, 7.0, if hovered { BUTTON_HOVER } else { BUTTON });
    ui.painter().text(
        rect.center(),
        Align2::CENTER_CENTER,
        short,
        FontId::proportional(11.5),
        if hovered { TEXT } else { TEXT_DIM },
    );
    let response = response.hint(t("biblepage.order.hint", "The order of the books: the Bible's own, or A to Z"));
    egui::Popup::from_toggle_button_response(&response).frame(crate::kit::menu_frame()).gap(4.0).show(|ui| {
        ui.spacing_mut().item_spacing = vec2(0.0, 0.0);
        ui.set_min_width(250.0);
        for (order, words) in options {
            if crate::kit::menu_row(ui, Some(page.order == order), None, words).clicked() {
                page.order = order;
                // Opened on the book chosen.
                page.list_scroll = true;
            }
        }
    });
}
""", "fn book_groups(")

# -- the key beside Keypad | Lists
edit(PAGE, "    if chosen != usize::from(page.books == BookPicker::Lists) {\n        // Opened on what is chosen.\n",
           "    // The order of the books, at the left of Keypad | Lists.\n    book_order_key(ui, page, Rect::from_min_size(pos2(at.x - 78.0, at.y), vec2(72.0, 24.0)));\n"
           "    if chosen != usize::from(page.books == BookPicker::Lists) {\n        // Opened on what is chosen.\n", "book_order_key(ui, page, Rect::from_min_size(")

# -- the keypad
edit(PAGE, """    let (open_book, open_chapter) = (page.list_book, page.list_chapter);
    let new_testament = sp_bible::BOOKS.iter().position(|book| book.code == "MAT").unwrap_or(39);
    let mut clicked = None;
""", """    let (open_book, open_chapter) = (page.list_book, page.list_chapter);
    let order = page.order;
    let new_testament = sp_bible::BOOKS.iter().position(|book| book.code == "MAT").unwrap_or(39);
    let mut clicked = None;
""", "    let order = page.order;\n    let new_testament")
edit(PAGE, """            for (testament, books) in [(0, 0..new_testament), (1, new_testament..sp_bible::BOOKS.len())] {
                if testament == 1 {
                    ui.add_space(KEY_GAP + 5.0 + KEY_GAP);
                }
                let first = books.start;
                key_grid(ui, books.len(), None, |ui, at, rect| {
                    let book = first + at;
""", """            for (group, books) in book_groups(order, &names, new_testament).into_iter().enumerate() {
                if group == 1 {
                    ui.add_space(KEY_GAP + 5.0 + KEY_GAP);
                }
                key_grid(ui, books.len(), None, |ui, at, rect| {
                    let book = books[at];
""", "book_groups(order, &names, new_testament).into_iter().enumerate()")

# -- the lists
edit(PAGE, """    let new_testament = sp_bible::BOOKS.iter().position(|book| book.code == "MAT").unwrap_or(39);
    let (open_book, open_chapter) = (page.list_book, page.list_chapter);

    // Books: every one, the ones this Bible lacks dimmed.
""", """    let new_testament = sp_bible::BOOKS.iter().position(|book| book.code == "MAT").unwrap_or(39);
    let (open_book, open_chapter) = (page.list_book, page.list_chapter);
    let order = page.order;

    // Books: every one, the ones this Bible lacks dimmed.
""", "    let order = page.order;\n\n    // Books: every one")
edit(PAGE, """        let width = ui.available_width();
        for book in 0..sp_bible::BOOKS.len() {
            if book == 0 || book == new_testament {
                let room = if book == 0 { 18.0 } else { 28.0 };
                let heading = ui.allocate_space(vec2(width, room)).1;
                // The testament's name, or its short form where the column is too narrow for it.
                let (key, english) = if book == 0 {
""", """        let width = ui.available_width();
        let groups = book_groups(order, &names, new_testament);
        let divided = groups.len() > 1;
        // (its group, the book): the books of one testament, then the other, or every book in one list.
        let rows: Vec<(usize, usize)> =
            groups.iter().enumerate().flat_map(|(group, books)| books.iter().map(move |book| (group, *book))).collect();
        for (at, &(group, book)) in rows.iter().enumerate() {
            // A testament's heading above its first book, where the books are in testaments.
            if divided && (at == 0 || rows[at - 1].0 != group) {
                let room = if group == 0 { 18.0 } else { 28.0 };
                let heading = ui.allocate_space(vec2(width, room)).1;
                // The testament's name, or its short form where the column is too narrow for it.
                let (key, english) = if group == 0 {
""", "let divided = groups.len() > 1;")

# ================================================================ translations
W = {
 "de": [("biblepage.order.bible", "Reihenfolge der Bibel"), ("biblepage.order.az", "A bis Z"),
        ("biblepage.order.az_split", "A bis Z, Altes und Neues Testament getrennt"), ("biblepage.order.bible.short", "Bibelfolge"),
        ("biblepage.order.az.short", "A-Z"), ("biblepage.order.az_split.short", "A-Z AT/NT"),
        ("biblepage.order.hint", "Die Reihenfolge der Bücher: wie in der Bibel oder von A bis Z")],
 "es": [("biblepage.order.bible", "Orden de la Biblia"), ("biblepage.order.az", "De la A a la Z"),
        ("biblepage.order.az_split", "De la A a la Z, Antiguo y Nuevo Testamento por separado"), ("biblepage.order.bible.short", "Biblia"),
        ("biblepage.order.az.short", "A-Z"), ("biblepage.order.az_split.short", "A-Z AT/NT"),
        ("biblepage.order.hint", "El orden de los libros: el de la Biblia o de la A a la Z")],
 "ru": [("biblepage.order.bible", "Порядок Библии"), ("biblepage.order.az", "От А до Я"),
        ("biblepage.order.az_split", "От А до Я, Ветхий и Новый Завет отдельно"), ("biblepage.order.bible.short", "Библия"),
        ("biblepage.order.az.short", "А-Я"), ("biblepage.order.az_split.short", "А-Я ВЗ/НЗ"),
        ("biblepage.order.hint", "Порядок книг: как в Библии или от А до Я")],
 "uk": [("biblepage.order.bible", "Порядок Біблії"), ("biblepage.order.az", "Від А до Я"),
        ("biblepage.order.az_split", "Від А до Я, Старий і Новий Заповіт окремо"), ("biblepage.order.bible.short", "Біблія"),
        ("biblepage.order.az.short", "А-Я"), ("biblepage.order.az_split.short", "А-Я СЗ/НЗ"),
        ("biblepage.order.hint", "Порядок книг: як у Біблії або від А до Я")],
}
for lang in LANGS:
    p = LOC/lang/"biblepage.json"
    raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    if '"biblepage.order.bible"' in raw:
        print(f"already done: {lang}/biblepage.json"); continue
    lines = raw.rstrip("\r\n").split(nl)
    close = max(i for i, line in enumerate(lines) if line.strip() == "}")
    if not lines[close - 1].rstrip().endswith(","):
        lines[close - 1] = lines[close - 1].rstrip() + ","
    new = [f'  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in W[lang]]
    lines[close:close] = [line + "," for line in new[:-1]] + [new[-1]]
    text = nl.join(lines) + nl
    json.loads(text); p.write_bytes(text.encode("utf-8")); print(f"edited: {lang}/biblepage.json")

if failed:
    for path, data in SNAPSHOT.items():
        path.write_bytes(data)
    print("\nCOULD NOT APPLY, so every file was put back as it was:"); [print("  " + f) for f in failed]; sys.exit(1)
print("\nDone.")
