"""Put the kit's deny lines into Claude Code's own settings file (user settings, ~/.claude/settings.json).

Why a second layer: the kit's guards.py already refuses these things from inside the plugin. Deny lines in settings.json
hold even when the plugin is switched off, not yet installed, or fails to load, so they cover the gap. A plugin cannot
carry deny lines itself, so this small script adds them to the person's settings, only with their yes (Prompt 2 asks).

  python settings_deny.py --dry-run      show what would be added; change nothing
  python settings_deny.py --apply        add the missing lines (keeps every other setting; saves a backup first)
  python settings_deny.py --remove       take out only the lines this script added
  python settings_deny.py --status       say which of the lines are in place
  --file PATH                            another settings file (the tests use this)

The lines: no skipping the git saving checks (`--no-verify`, `-n`), no moving the hooks folder (`core.hooksPath`), and no
reading of `.ssh`, `.aws`, `.env`, `.env.*` or Claude's own `.credentials.json`. `~` means the person's home folder on
Windows and Mac. Every deny line is written for both the Bash tool and the PowerShell tool.
Standard library only. A settings file that is not valid JSON is never touched.
"""
import datetime
import json
import os
import shutil
import sys
from pathlib import Path

HOME = Path.home()
DATA = Path(os.environ.get("UPN_KIT_HOME") or (HOME / ".claude" / "upn-kit"))
DEFAULT = HOME / ".claude" / "settings.json"
RECORD = DATA / "settings-added.json"

GIT = [
    "git commit --no-verify*", "git commit -n*", "git commit * --no-verify*",
    "git push --no-verify*", "git push * --no-verify*",
    "git config core.hooksPath*", "git config --local core.hooksPath*", "git config --global core.hooksPath*",
    "git config --unset core.hooksPath*", "git -c core.hooksPath*",
]
READS = ["Read(~/.ssh/**)", "Read(~/.aws/**)", "Read(~/.claude/.credentials.json)", "Read(**/.env)", "Read(**/.env.*)"]
DENY = ["%s(%s)" % (tool, g) for g in GIT for tool in ("Bash", "PowerShell")] + READS


def load(path):
    """The settings as a dict, or None when the file is there but is not a JSON object (then it is left alone)."""
    if not path.exists():
        return {}
    raw = path.read_text("utf-8-sig")
    if not raw.strip():
        return {}
    try:
        d = json.loads(raw)
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def recorded():
    try:
        return json.loads(RECORD.read_text("utf-8-sig"))
    except Exception:
        return {}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def backup(path):
    if path.exists():
        dest = path.with_name(path.name + ".upn-backup-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(path, dest)
        return dest
    return None


def plan(settings):
    deny = ((settings.get("permissions") or {}).get("deny")) or []
    return [r for r in DENY if r not in deny]


def apply(path, dry):
    s = load(path)
    if s is None:
        print("STOP: %s is not a JSON object, so it was not touched. Fix or move it, then run this again." % path)
        return 1
    perms = s.get("permissions")
    if perms is not None and not isinstance(perms, dict):
        print("STOP: 'permissions' in %s is not an object, so nothing was changed." % path)
        return 1
    if isinstance(perms, dict) and perms.get("deny") is not None and not isinstance(perms["deny"], list):
        print("STOP: 'permissions.deny' in %s is not a list, so nothing was changed." % path)
        return 1
    missing = plan(s)
    if not missing:
        print("Nothing to add: all %d deny lines are already in %s" % (len(DENY), path))
        return 0
    if dry:
        print("Would add %d deny lines to %s:" % (len(missing), path))
        for r in missing:
            print("  " + r)
        return 0
    bak = backup(path)
    perms = s.setdefault("permissions", {})
    perms.setdefault("deny", []).extend(missing)
    write(path, s)
    rec = recorded()
    rec[str(path)] = sorted(set(rec.get(str(path), [])) | set(missing))
    DATA.mkdir(parents=True, exist_ok=True)
    RECORD.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("Added %d deny lines to %s%s" % (len(missing), path, (" (backup: %s)" % bak.name) if bak else ""))
    return 0


def remove(path, dry):
    s = load(path)
    if s is None:
        print("STOP: %s is not a JSON object, so it was not touched." % path)
        return 1
    ours = set(recorded().get(str(path), []))
    deny = ((s.get("permissions") or {}).get("deny")) or []
    gone = [r for r in deny if r in ours]
    if not gone:
        print("Nothing to remove: none of the kit's deny lines were added to %s" % path)
        return 0
    if dry:
        print("Would remove %d lines from %s" % (len(gone), path))
        return 0
    backup(path)
    s["permissions"]["deny"] = [r for r in deny if r not in ours]
    write(path, s)
    rec = recorded()
    rec.pop(str(path), None)
    RECORD.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("Removed %d lines from %s" % (len(gone), path))
    return 0


def status(path):
    s = load(path)
    if s is None:
        print("%s is not a JSON object" % path)
        return 1
    have = len(DENY) - len(plan(s))
    print("%d of %d kit deny lines are in %s" % (have, len(DENY), path))
    return 0


def main(argv):
    path = DEFAULT
    if "--file" in argv:
        i = argv.index("--file")
        path = Path(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    if "--apply" in argv:
        return apply(path, False)
    if "--dry-run" in argv:
        return apply(path, True)
    if "--remove" in argv:
        return remove(path, False)
    if "--status" in argv:
        return status(path)
    print(__doc__)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
