#!/usr/bin/env python3
"""Create a new Factorio mod folder from templates/new-mod.

  python newmod.py PATH [--name NAME] [--title TITLE] [--author AUTHOR] [--description TEXT]
                         [--claude] [--selene] [--ticks N]

Copies templates/new-mod to PATH (which must not exist or be empty), renames the locale file to
locale/en/<name>.cfg, rewrites the placeholders (my-mod -> NAME, My Mod -> TITLE, my-item ->
NAME-item) and updates info.json, changelog date and README description.

  --name         Factorio mod name ([a-z0-9][a-z0-9_-]*); default: PATH's folder name, normalised.
  --title        displayed title; default: derived from the name ("my-mod" -> "My Mod").
  --author       default: git config user.name, else "your-name".
  --description  default: the template's one-line description.
  --claude       also write CLAUDE.md from templates/CLAUDE.md (placeholders filled: mod title/name,
                 installed Factorio version, this skill folder, test tick count).
  --selene       copy templates/selene/{selene.toml,factorio.yml} into the mod (for running selene
                 directly or an editor); lualint.py works without them.
  --ticks        value for {{TICKS}} in CLAUDE.md (default 600).

Exit codes: 0 = created, 1 = error (bad name, target not empty, ...).
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import env  # noqa: E402

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(SKILL_ROOT, "templates", "new-mod")
CLAUDE_TEMPLATE = os.path.join(SKILL_ROOT, "templates", "CLAUDE.md")
SELENE_TEMPLATE = os.path.join(SKILL_ROOT, "templates", "selene")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def normalise_name(text):
    s = re.sub(r"[^a-z0-9_-]+", "-", text.strip().lower())
    return s.strip("-_")


def title_from_name(name):
    return " ".join(w.capitalize() for w in re.split(r"[-_]+", name) if w)


def _git_user():
    try:
        r = subprocess.run(["git", "config", "--get", "user.name"], capture_output=True, text=True, timeout=10)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _game_version(fallback):
    try:
        return env.version()[0]
    except (SystemExit, Exception):
        return fallback


def _rewrite(path, replacements):
    if path.lower().endswith(".png"):
        return
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return
    new = text
    for old, repl in replacements:
        new = new.replace(old, repl)
    if new != text:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new)


def create(path, name=None, title=None, author=None, description=None, claude=False, selene=False, ticks=600):
    """Create the mod folder. Returns (mod_dir, info) or raises ValueError."""
    mod_dir = os.path.abspath(path)
    if os.path.exists(mod_dir) and (not os.path.isdir(mod_dir) or os.listdir(mod_dir)):
        raise ValueError("target exists and is not empty: %s" % mod_dir)
    if name is None:
        name = normalise_name(os.path.basename(mod_dir))
    if not NAME_RE.match(name):
        raise ValueError("invalid mod name %r (use lowercase letters, digits, '-' or '_', starting with a letter/digit)" % name)
    if title is None:
        title = title_from_name(name)
    if author is None:
        author = _git_user() or "your-name"
    shutil.copytree(TEMPLATE, mod_dir, dirs_exist_ok=True)

    # locale file must be locale/<language>/<mod-name>.cfg
    old_locale = os.path.join(mod_dir, "locale", "en", "my-mod.cfg")
    new_locale = os.path.join(mod_dir, "locale", "en", "%s.cfg" % name)
    if os.path.isfile(old_locale):
        os.replace(old_locale, new_locale)

    info_path = os.path.join(mod_dir, "info.json")
    with open(info_path, encoding="utf-8") as f:
        info = json.load(f)
    if description is None:
        description = info.get("description", "")
    info.update({"name": name, "title": title, "author": author, "description": description})
    with open(info_path, "w", encoding="utf-8", newline="") as f:
        json.dump(info, f, indent=2, ensure_ascii=False)
        f.write("\n")

    replacements = [
        ("my-item", "%s-item" % name),
        ("My item", "%s item" % title),
        ("My Mod", title),
        ("my-mod", name),
    ]
    today = datetime.date.today().isoformat()
    for root, _dirs, files in os.walk(mod_dir):
        for fn in files:
            _rewrite(os.path.join(root, fn), replacements)
    # changelog date -> today
    cl = os.path.join(mod_dir, "changelog.txt")
    if os.path.isfile(cl):
        with open(cl, encoding="utf-8") as f:
            text = f.read()
        text = re.sub(r"(?m)^Date: .*$", "Date: " + today, text)
        with open(cl, "w", encoding="utf-8", newline="") as f:
            f.write(text)
    # README: template description line -> the real description (one line)
    rd = os.path.join(mod_dir, "README.md")
    if os.path.isfile(rd):
        with open(rd, encoding="utf-8") as f:
            text = f.read()
        text = text.replace("What this mod does, in one or two sentences.", " ".join(description.split()))
        with open(rd, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    if claude:
        with open(CLAUDE_TEMPLATE, encoding="utf-8") as f:
            text = f.read()
        for key, val in (("{{MOD_TITLE}}", title), ("{{MOD_NAME}}", name),
                         ("{{FACTORIO_VERSION}}", _game_version(str(info.get("factorio_version", "2.1")))),
                         ("{{SKILL_DIR}}", SKILL_ROOT), ("{{TICKS}}", str(ticks))):
            text = text.replace(key, val)
        with open(os.path.join(mod_dir, "CLAUDE.md"), "w", encoding="utf-8", newline="") as f:
            f.write(text)
    if selene:
        for fn in ("selene.toml", "factorio.yml"):
            shutil.copyfile(os.path.join(SELENE_TEMPLATE, fn), os.path.join(mod_dir, fn))
    return mod_dir, info


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", help="folder to create (must not exist or be empty)")
    ap.add_argument("--name", help="Factorio mod name (default: from the folder name)")
    ap.add_argument("--title", help="displayed title (default: derived from the name)")
    ap.add_argument("--author", help="author (default: git config user.name)")
    ap.add_argument("--description", help="info.json description (default: template text)")
    ap.add_argument("--claude", action="store_true", help="also write CLAUDE.md from templates/CLAUDE.md")
    ap.add_argument("--selene", action="store_true", help="copy templates/selene into the mod")
    ap.add_argument("--ticks", type=int, default=600, help="value for {{TICKS}} in CLAUDE.md (default 600)")
    args = ap.parse_args(argv)
    try:
        mod_dir, info = create(args.path, name=args.name, title=args.title, author=args.author,
                               description=args.description, claude=args.claude, selene=args.selene,
                               ticks=args.ticks)
    except (ValueError, OSError) as exc:
        print("ERROR: %s" % exc)
        return 1
    print("Created mod %s (%s) in %s" % (info["name"], info["title"], mod_dir))
    print("next:")
    print("  python %s %s" % (os.path.join(SKILL_ROOT, "scripts", "lint.py"), mod_dir))
    print("  python %s check %s" % (os.path.join(SKILL_ROOT, "scripts", "test.py"), mod_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
