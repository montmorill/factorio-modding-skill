#!/usr/bin/env python3
"""Look up exact contracts in the official Factorio API JSON (schema api_version 6). Standard library only.

  python lookup_api.py LuaEntity --member destroy
  python lookup_api.py LuaEntity --member destroy --brief
  python lookup_api.py ItemPrototype --stage prototype --member stack_size
  python lookup_api.py --grep split --stage runtime
  python lookup_api.py LuaEntity --members
  python lookup_api.py on_entity_died
  python lookup_api.py defines --member inventory
  python lookup_api.py defines                (list all define group names)

The JSON snapshot for a version is taken from the installed game first: `<install>/doc-html/<stage>-api.json`
(the Steam/standalone install ships it since 2.0.x) is used when its application_version matches. Otherwise
it is downloaded from https://lua-api.factorio.com/<version>/<stage>-api.json and cached in a per-user
folder (~/.cache/factorio-modding-skill/api on Unix, %LOCALAPPDATA%\\factorio-modding-skill\\api on
Windows). The version defaults to the locally installed Factorio (fenv.py). Use --version latest to
resolve the newest release from lua-api.

Symbols are sorted alphabetically in the JSON, NOT in the order shown on the website; the `order`
field of each member gives the documented order. Member lookup follows the parent chain, so inherited
members are found and `declared_on` tells you where they really live.

Adapted from NurNichtWilly/facmodkit (MIT) and SirEdvin/factorio-modding-skills (MIT);
see THIRD_PARTY_NOTICES.md at the skill root.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fenv  # noqa: E402

BASE_URL = "https://lua-api.factorio.com"
API_VERSION = 6
GROUPS = {
    "runtime": ("classes", "events", "concepts", "defines", "global_objects", "global_functions"),
    "prototype": ("prototypes", "types"),
}
MEMBER_CATEGORIES = ("methods", "attributes", "properties")
LABELS = {"classes": "class", "events": "event", "concepts": "concept", "defines": "define",
          "global_objects": "global_object", "global_functions": "global_function",
          "prototypes": "prototype", "types": "type"}


class LookupError_(Exception):
    pass


def _default_version():
    if fenv.ROOT and fenv.EXE:
        try:
            return fenv.version()[0]
        except Exception:
            pass
    return "latest"


def _cache_root(api_dir):
    return api_dir or os.path.join(fenv.cache_dir(), "api")


def _snapshot_path(api_dir, version, stage):
    return os.path.join(api_dir, version, stage + "-api.json")


def _download(url, dest, timeout=120):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "factorio-modding-skill/lookup_api"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dest)
    return data


def _validate(data, stage, url):
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LookupError_("%s did not return valid JSON (%s)" % (url, exc))
    if doc.get("api_version") != API_VERSION:
        raise LookupError_("%s has api_version %r, expected %d" % (url, doc.get("api_version"), API_VERSION))
    if doc.get("application") != "factorio" or doc.get("stage") != stage:
        raise LookupError_("%s is not a Factorio %s API document" % (url, stage))
    return doc


def _local_doc_path(stage):
    """The API JSON shipped with the installed game (`<install>/doc-html/<stage>-api.json`), if any."""
    if not (fenv.ROOT and fenv.EXE):
        return None
    p = os.path.join(fenv.ROOT, "doc-html", stage + "-api.json")
    return p if os.path.isfile(p) else None


def load_doc(stage, version, api_dir=None, fetch=True):
    """Load (and if needed download) the API JSON. Returns (doc, path)."""
    api_dir = _cache_root(api_dir)
    if version != "latest":
        local = _local_doc_path(stage)
        if local:
            try:
                with open(local, encoding="utf-8") as f:
                    doc = json.load(f)
                if doc.get("api_version") == API_VERSION and str(doc.get("application_version")) == version:
                    return doc, local
            except (OSError, ValueError):
                pass  # fall through to the cache / download
    if version == "latest":
        # Resolve through the latest/ URL first; note the concrete version it reports.
        probe = os.path.join(api_dir, "latest-check.json")
        url = "%s/latest/%s-api.json" % (BASE_URL, stage)
        data = _download(url, probe) if fetch else open(probe, "rb").read()
        doc = _validate(data, stage, url)
        real = str(doc.get("application_version", ""))
        dest = _snapshot_path(api_dir, real, stage)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(data)
        return doc, dest
    path = _snapshot_path(api_dir, version, stage)
    if not os.path.isfile(path):
        if not fetch:
            raise LookupError_("no API snapshot at %s (run without --no-fetch to download it)" % path)
        url = "%s/%s/%s-api.json" % (BASE_URL, version, stage)
        try:
            data = _download(url, path)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise LookupError_("lua-api.factorio.com has no %s API for version %s (%s). "
                                   "Check the version, or use --version latest." % (stage, version, url))
            raise LookupError_("download failed: %s (%s). Behind a proxy? Set HTTPS_PROXY." % (exc, url))
        except urllib.error.URLError as exc:
            raise LookupError_("download failed: %s (%s). Behind a proxy? Set HTTPS_PROXY." % (exc.reason, url))
        doc = _validate(data, stage, url)
    else:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    app_version = str(doc.get("application_version"))
    if version != "latest" and app_version != version:
        raise LookupError_("snapshot %s reports application_version %s, not %s" % (path, app_version, version))
    return doc, path


def _strip_descriptions(obj, keep_top=True):
    """--brief: drop description/notes/examples text at every depth, keeping structure and types."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in ("description", "notes", "examples") and not (keep_top and k == "description"):
                continue
            out[k] = _strip_descriptions(v, False)
        return out
    if isinstance(obj, list):
        return [_strip_descriptions(v, False) for v in obj]
    return obj


def lookup(stage, symbol, member=None, version="latest", api_dir=None, fetch=True, brief=False, members=False):
    doc, path = load_doc(stage, version, api_dir, fetch)
    if stage == "runtime" and symbol == "defines":
        defines = doc.get("defines", [])
        result = {"version": doc.get("application_version"), "stage": stage, "symbol": "defines", "kind": "defines"}
        if member:
            ent = next((d for d in defines if d.get("name") == member), None)
            if not ent:
                raise LookupError_("no define group %r (try --grep %r --stage runtime)" % (member, member[:6]))
            result["group"] = member
            result["values"] = [{k: v for k, v in val.items() if not (brief and k in ("description", "notes"))}
                                for val in ent.get("values", [])]
            return result
        result["groups"] = [d["name"] for d in defines]
        return result
    groups = GROUPS[stage]
    found = [(g, o) for g in groups for o in doc.get(g, []) if o.get("name") == symbol]
    if not found:
        raise LookupError_("symbol %r not found in the %s API (%s). Try --grep %r to search names."
                           % (symbol, stage, doc.get("application_version"), symbol[:8]))
    if len(found) > 1:
        raise LookupError_("ambiguous symbol %r: found in groups %s" % (symbol, ", ".join(g for g, _ in found)))
    group, obj = found[0]
    result = {"version": doc.get("application_version"), "stage": stage, "symbol": symbol, "kind": group}
    if members:
        if group in ("classes", "prototypes", "types"):
            result["declared_members"] = {c: [m["name"] for m in obj.get(c, [])] for c in MEMBER_CATEGORIES if c in obj}
            result["parent"] = obj.get("parent")
        else:
            result["contract"] = obj if not brief else _strip_descriptions(obj)
        return result
    if member:
        if group not in ("classes", "prototypes", "types"):
            raise LookupError_("--member works for classes, prototypes and types, not %s" % group)
        index = {entry["name"]: entry for entry in doc.get(group, [])}
        cur, seen = obj, set()
        while cur:
            name = cur["name"]
            if name in seen:
                raise LookupError_("cyclic parent chain at %s" % name)
            seen.add(name)
            for cat in MEMBER_CATEGORIES:
                for entry in cur.get(cat, []):
                    if entry["name"] == member:
                        hit = dict(entry)
                        if brief:
                            hit = _strip_descriptions(hit, keep_top=False)
                        result.update(member=member, declared_on=name, member_kind=cat, contract=hit)
                        return result
            parent = cur.get("parent")
            if parent and parent not in index:
                raise LookupError_("unresolved parent %r of %r" % (parent, name))
            cur = index.get(parent)
        raise LookupError_("%s has no member %r (looked through its whole parent chain). Use --members to list names."
                           % (symbol, member))
    contract = {k: v for k, v in obj.items() if k not in MEMBER_CATEGORIES}
    result["contract"] = _strip_descriptions(contract) if brief else contract
    if group in ("classes", "prototypes"):
        counts = {c: len(obj.get(c, [])) for c in MEMBER_CATEGORIES if obj.get(c)}
        result["declared_member_counts"] = counts
        if not brief:
            result["declared_members"] = {c: [m["name"] for m in obj.get(c, [])] for c in counts}
    return result


def grep(stage, needle, version="latest", api_dir=None, fetch=True):
    doc, _ = load_doc(stage, version, api_dir, fetch)
    needle = needle.lower()
    hits = []
    for g in GROUPS[stage]:
        for o in doc.get(g, []):
            if needle in o.get("name", "").lower():
                hits.append((g, o.get("name")))
    return doc.get("application_version"), hits


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("symbol", nargs="?", help="class / prototype / type / event / concept / define / global name")
    p.add_argument("--stage", choices=tuple(GROUPS), help="runtime or prototype (auto-tried if omitted)")
    p.add_argument("--member", help="member (method, attribute, property) to look up, including inherited ones")
    p.add_argument("--members", action="store_true", help="list the symbol's declared member names")
    p.add_argument("--brief", action="store_true", help="omit description/notes/examples text")
    p.add_argument("--grep", metavar="SUBSTR", help="list symbols whose name contains SUBSTR")
    p.add_argument("--version", default=None, help="Factorio version (default: installed game version, else latest)")
    p.add_argument("--api-dir", default=None, help="folder holding downloaded snapshots (default: per-user cache)")
    p.add_argument("--no-fetch", action="store_true", help="never download; fail if the snapshot is missing")
    args = p.parse_args(argv)
    version = args.version or _default_version()
    fetch = not args.no_fetch
    try:
        if args.grep:
            stages = [args.stage] if args.stage else ["runtime", "prototype"]
            for st in stages:
                ver, hits = grep(st, args.grep, version, args.api_dir, fetch)
                print("# %s API %s: %d name(s) containing %r" % (st, ver, len(hits), args.grep))
                for g, n in hits:
                    print("%s: %s" % (LABELS.get(g, g), n))
            return 0
        if not args.symbol:
            p.error("give a symbol, or --grep SUBSTR")
        stages = [args.stage] if args.stage else ["runtime", "prototype"]
        last = None
        for st in stages:
            try:
                res = lookup(st, args.symbol, args.member, version, args.api_dir, fetch, args.brief, args.members)
                print(json.dumps(res, ensure_ascii=False, indent=1))
                return 0
            except LookupError_ as exc:
                last = exc
                if "not found in the" not in str(exc):
                    break  # a real failure (download, member missing, ambiguous): do not try the other stage
        raise last
    except LookupError_ as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
