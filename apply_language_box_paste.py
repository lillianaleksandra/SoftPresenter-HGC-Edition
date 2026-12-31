#!/usr/bin/env python3
"""A box linked to Main or Translation keeps its place when it is copied and pasted, on SoftPresenter 1.0.0.

Run from the repo root:   py apply_language_box_paste.py        (safe to run twice)

A text box linked to Main or Translation holds that language's place, so every screen's theme draws
it where that screen puts the language. Copying and pasting one took both away: the copy had its
place written out as fixed coordinates, and it was made to belong to no theme box, so it kept its look
but sat where the original was on one screen and nowhere right on the others, and choosing Main or
Translation again changed nothing, since it was linked already.
  - A copy of such a box keeps its language place, and keeps following the theme if the original did.
  - A box linked to Main or Translation that has lost its language (one pasted before this) has it
    put back when you select it.
If any step cannot be applied, every file is put back as it was."""
import pathlib, sys

SRC = pathlib.Path(".") / "crates/sp-app/src"
EDITOR, INSPECTOR = SRC/"editor.rs", SRC/"inspector.rs"
FILES = [EDITOR, INSPECTOR]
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

if "TextLink::Main" not in _read(INSPECTOR)[0]:
    sys.exit("The Main and Translation step is not in this folder, so nothing was changed. Run it first.")

# ---- copying: a box that follows its language's place on each theme keeps following it
edit(EDITOR, "            .map(|o| Object { frame: Some(object_frame(&self.slide, o, theme)), ..o.clone() })\n",
"""            .map(|o| {
                // A box that holds the Main or Translation place follows it on every screen's theme:
                // writing its place out would pin it to the one this editor shows.
                let follows = o.role.is_some()
                    && o.frame.is_none()
                    && matches!(o.link, Some(sp_model::TextLink::Main | sp_model::TextLink::Translation));
                Object { frame: if follows { None } else { Some(object_frame(&self.slide, o, theme)) }, ..o.clone() }
            })
""", "let follows = o.role.is_some()")

# ---- pasting: such a box keeps its language place
edit(EDITOR, "            if !self.keeps_roles && !self.layered {\n                copy.role = None;\n            }\n",
"""            // Except a box linked to Main or Translation, which holds that language's place: it
            // keeps it, so it still shows where each screen puts the language.
            let language_box = copy.role.is_some()
                && matches!(copy.link, Some(sp_model::TextLink::Main | sp_model::TextLink::Translation));
            if !self.keeps_roles && !self.layered && !language_box {
                copy.role = None;
            }
""", "let language_box = copy.role.is_some()")

# ---- a box linked to Main or Translation that has lost its place gets it back
edit(INSPECTOR, """            object.link = link;
            // A new link is an undo step of its own, as a new look is.
            inspector.new_step = true;
        }
""", """            object.link = link;
            // A new link is an undo step of its own, as a new look is.
            inspector.new_step = true;
        }
        // A box linked to Main or Translation holds that language's place. One copied and pasted
        // before this had lost it (and choosing the same link again changes nothing above), so it is
        // put back here, as it would have been had the link just been chosen.
        if item.is_none() && object.role.is_none() {
            match object.link {
                Some(sp_model::TextLink::Main) => object.role = Some(sp_model::Role::primary()),
                Some(sp_model::TextLink::Translation) => object.role = Some(sp_model::Role::translation()),
                _ => {}
            }
        }
""", "put back here, as it would have been had the link just been chosen")

if failed:
    for path, data in SNAPSHOT.items():
        path.write_bytes(data)
    print("\nCOULD NOT APPLY, so every file was put back as it was:"); [print("  " + f) for f in failed]; sys.exit(1)
print("\nDone.")
