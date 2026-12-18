"""Key scan for the brain's git saves. Standard library only; Python 3.8 or newer; the same file runs on Windows and Mac.

It is a git pre-commit hook: before a save (commit) is made it reads the lines the save ADDS and stops the save when one
holds an API key, a token, a private key or a password, or when a secrets file such as `.env` is being saved. It never
pushes, never sends anything anywhere and never prints a whole key.

  python precommit_keyscan.py                      run as the hook (git calls it with no arguments, inside the repo)
  python precommit_keyscan.py --install [brain]    put the hook in the brain's git save point (Python is called by name,
                                                   so it works under Git for Windows); safe to run again
  python precommit_keyscan.py --uninstall [brain]  take it out and put back any hook that was there before
  python precommit_keyscan.py --status [brain]     say whether it is installed

Two modes, chosen by who is saving:
  * a person's save (or Claude's): refused, with a plain message saying which file and line, and what to do.
  * the night save (git author name "UPN kit", or UPN_KEYSCAN_MODE=hold): the file with the key is left out of that
    night's save, everything else is saved, and the file is listed in keyscan-held.txt in the kit's folder. The night
    save therefore always commits; a key never goes in.
A line may carry the words keyscan:allow to say "this is not a real key". The scan is a net, not a wall: it knows the
common key shapes and quoted or exported secrets, so a password written in plain prose is not found.
If the scan itself fails, or takes more than 25 seconds, the save goes ahead and the failure is logged; a broken scan
must never lock the brain.
"""
import datetime
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

MARK = "# upn-kit key scan v1"
HOOK_SH = ("#!/bin/sh\n"
           + MARK + " (installed by the UPN kit; python precommit_keyscan.py --uninstall removes it)\n"
           'HOOKDIR="$(dirname "$0")"\n'
           'if [ -f "$HOOKDIR/pre-commit.upn-previous" ]; then\n'
           '  "$HOOKDIR/pre-commit.upn-previous" "$@" || exit $?\n'
           "fi\n"
           '[ -f "$HOOKDIR/upn_keyscan.py" ] || exit 0\n'
           "for PY in python py python3; do\n"
           '  if command -v "$PY" >/dev/null 2>&1 && "$PY" -c "import sys" >/dev/null 2>&1; then\n'
           '    "$PY" -X utf8 "$HOOKDIR/upn_keyscan.py" "$@"\n'
           "    exit $?\n"
           "  fi\n"
           "done\n"
           'echo "UPN kit: Python was not found, so this save was not checked for keys." >&2\n'
           "exit 0\n")
INSTALLED_NAME = "upn_keyscan.py"
PREVIOUS = "pre-commit.upn-previous"
WAIT = 25.0
DATA = Path(os.environ.get("UPN_KIT_HOME") or (Path.home() / ".claude" / "upn-kit"))

# a made-up or example value is not a secret: these words in a value switch the loose rules off
PLACEHOLDER = re.compile(r"(?i)example|your[_-]|xxxx|placeholder|changeme|replace|dummy|sample|redacted|<[^>]*>|\.\.\.|token_here|key_here")

# (label, regex, needs_digit_and_letter_with_entropy, group)  -- the first four are exact shapes and need no further test
RULES = [
    ("an Anthropic key", re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"), None, 0),
    ("an OpenAI key", re.compile(r"(?<![A-Za-z0-9_./-])sk-(?:proj-|svcacct-|admin-)?(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{32,}"), None, 0),
    ("an AWS access key id", re.compile(r"(?<![A-Z0-9])(?:AKIA|ASIA|AGPA|AIDA|AROA)[0-9A-Z]{16}(?![A-Z0-9])"), None, 0),
    ("an AWS secret key", re.compile(r"(?i)aws_?secret_?access_?key[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9/+=]{40}"), None, 0),
    ("a GitHub token", re.compile(r"(?<![A-Za-z0-9])(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})"), None, 0),
    ("a Google API key", re.compile(r"(?<![A-Za-z0-9])AIza[0-9A-Za-z_-]{35}(?![0-9A-Za-z_-])"), None, 0),
    ("a Slack token", re.compile(r"(?<![A-Za-z0-9])xox[abprs]-[0-9A-Za-z-]{10,}"), None, 0),
    ("a Stripe live key", re.compile(r"(?<![A-Za-z0-9])[sr]k_live_[0-9a-zA-Z]{20,}"), None, 0),
    ("a Hugging Face or npm token", re.compile(r"(?<![A-Za-z0-9])(?:hf_[A-Za-z0-9]{34,}|npm_[A-Za-z0-9]{36})(?![A-Za-z0-9])"), None, 0),
    ("a Dropbox token", re.compile(r"(?<![A-Za-z0-9])sl\.[A-Za-z0-9_-]{100,}"), None, 0),
    ("a private key", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----"), None, 0),
    ("a JWT token", re.compile(r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"), None, 0),
    ("a bearer token", re.compile(r"(?i)\bbearer\s+([A-Za-z0-9._~+/=-]{30,})"), 3.3, 1),
    ("a secret set in quotes", re.compile(r"(?i)\b[\w.-]*(?:api[_-]?key|apikey|secret|token|passwd|password|pwd|auth)[\w.-]*[\"']?\s*[:=]\s*[\"']([A-Za-z0-9/+_=.~!@#$%^&*-]{24,})[\"']"), 3.3, 1),
    ("a secret set in an environment file", re.compile(r"^\s*(?:export\s+|set\s+)?[A-Z][A-Z0-9_]*(?:KEY|SECRET|TOKEN|PASSWORD|PASSWD)[A-Z0-9_]*\s*=\s*([^\s\"'#]{24,})\s*$"), 3.3, 1),
]
# files that are secrets by their name (an example file for a team to copy is not)
SECRET_NAME = re.compile(r"(?i)(?:^|/)(?:\.env(?:\.[^/]*)?|\.credentials\.json|id_rsa|id_dsa|id_ecdsa|id_ed25519|\.netrc)$")
SECRET_NAME_OK = re.compile(r"(?i)\.(?:example|sample|template|dist|defaults?)$")
SECRET_DIR = re.compile(r"(?i)(?:^|/)\.(?:ssh|aws)/")
MAX_LINE = 20000


def entropy(s):
    if not s:
        return 0.0
    n = float(len(s))
    return -sum((s.count(c) / n) * math.log(s.count(c) / n, 2) for c in set(s))


def find_in_line(line):
    """Yield (label, start_of_secret) for each secret-shaped thing on one added line. Never returns the secret itself."""
    if "keyscan:allow" in line:
        return
    line = line[:MAX_LINE]
    seen = []
    for label, rx, ent, grp in RULES:
        for m in rx.finditer(line):
            val = m.group(grp)
            if ent is not None:
                if PLACEHOLDER.search(val) or not (re.search(r"\d", val) and re.search(r"[A-Za-z]", val)) or entropy(val) < ent:
                    continue
            if any(m.start() < e and s < m.end() for s, e in seen):
                continue   # already named by an earlier, more exact rule
            seen.append((m.start(), m.end()))
            yield label, val[:6]


def secret_file_name(path):
    p = path.replace("\\", "/")
    if SECRET_DIR.search(p) and not SECRET_NAME_OK.search(p):
        return True
    return bool(SECRET_NAME.search(p)) and not SECRET_NAME_OK.search(p)


def git(*args, **kw):
    return subprocess.run(["git", "--literal-pathspecs", "-c", "core.quotepath=false"] + list(args), capture_output=True, **kw)


def staged_findings(deadline):
    """Walk the staged diff (added lines only). Returns (findings, timed_out); a finding is (path, line_no or 0, label, hint)."""
    findings = []
    cmd = ["git", "-c", "core.quotepath=false", "diff", "--cached", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames",
           "-U0", "--diff-filter=ACMRTUXB"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    path, in_hunk, lineno, timed_out = "", False, 0, False
    try:
        for raw in proc.stdout:
            if time.time() > deadline:
                timed_out = True
                break
            line = raw.rstrip(b"\r\n").decode("utf-8", "replace")
            if line.startswith("diff --git "):
                in_hunk = False
                rest = line[len("diff --git a/"):]
                path = rest[: (len(rest) - 3) // 2] if len(rest) >= 3 else rest
                if len(path) >= 2 and path[0] == '"':
                    path = path.strip('"')
                if secret_file_name(path):
                    findings.append((path, 0, "a secrets file (by its name)", ""))
            elif line.startswith("@@"):
                in_hunk = True
                m = re.search(r"\+(\d+)", line)
                lineno = int(m.group(1)) - 1 if m else 0
            elif in_hunk:
                if line.startswith("+"):
                    lineno += 1
                    for label, hint in find_in_line(line[1:]):
                        findings.append((path, lineno, label, hint))
                elif line.startswith("\\"):
                    pass
    finally:
        if timed_out:
            proc.kill()
        proc.stdout.close()
        proc.wait()
    return findings, timed_out


def is_night_save():
    if os.environ.get("UPN_KEYSCAN_MODE", "").lower() == "hold":
        return True
    r = git("config", "--get", "user.name", text=True, errors="replace")
    return r.returncode == 0 and r.stdout.strip() == "UPN kit"


def log(text):
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        with open(DATA / "keyscan.log", "a", encoding="utf-8") as f:
            f.write("%s  %s\n" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), text))
    except OSError:
        pass


def say(text):
    try:
        sys.stderr.write(text + "\n")
    except Exception:
        pass


def describe(findings, limit=10):
    lines = []
    for path, no, label, hint in findings[:limit]:
        where = "%s, line %d" % (path, no) if no else path
        lines.append("  %s: %s%s" % (where, label, (" (it starts %s...)" % hint) if hint else ""))
    if len(findings) > limit:
        lines.append("  ...and %d more" % (len(findings) - limit))
    return "\n".join(lines)


def hook():
    start = time.time()
    findings, timed_out = staged_findings(start + WAIT)
    if timed_out and not findings:
        say("UPN kit: the key scan took too long, so this save was not fully checked.")
        log("scan timed out, save allowed")
        return 0
    if not findings:
        if is_night_save():
            try:
                (DATA / "keyscan-held.txt").unlink()   # a night with nothing held clears last night's list
            except OSError:
                pass
        return 0
    paths = []
    for f in findings:
        if f[0] not in paths:
            paths.append(f[0])
    if is_night_save():
        for p in paths:
            git("reset", "-q", "--", p)
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            with open(DATA / "keyscan-held.txt", "w", encoding="utf-8") as f:
                f.write("These files were left out of the night save of %s because they look as if they hold a secret key or password.\n"
                        "Take the key out of each file (keys belong in a password manager, never in the brain); the next night save will then include it.\n\n%s\n"
                        % (datetime.date.today().isoformat(), describe(findings, 200)))
        except OSError:
            pass
        log("night save: held back %d file(s): %s" % (len(paths), ", ".join(paths)[:300]))
        say("UPN kit: %d file(s) with a possible key were left out of tonight's save and listed in keyscan-held.txt; everything else was saved." % len(paths))
        return 0
    log("save refused: %d file(s): %s" % (len(paths), ", ".join(paths)[:300]))
    say("UPN kit: this save was stopped, because it looks as if it holds a secret key or password.\n\n"
        + describe(findings)
        + "\n\nNothing was saved. To fix it: take the key out of that file (keys belong in a password manager, never in the brain), then save again."
        "\nIf it is not a real key, add the words keyscan:allow to the end of that line.")
    return 1


# ---------------------------------------------------------------- install

def hooks_dir(repo):
    r = subprocess.run(["git", "-C", str(repo), "rev-parse", "--git-path", "hooks"], capture_output=True, text=True, errors="replace")
    if r.returncode != 0 or not r.stdout.strip():
        return None
    p = Path(r.stdout.strip())
    return p if p.is_absolute() else Path(repo) / p


def brain_arg(args):
    if args:
        return Path(args[0])
    try:
        import json
        cfg = json.loads((DATA / "config.json").read_text("utf-8-sig"))
        if cfg.get("brain"):
            return Path(cfg["brain"])
    except Exception:
        pass
    return Path.cwd()


def has_save_point(repo):
    return (Path(repo) / ".git").exists()


def install(repo):
    """Put the hook in the repo's save point. Returns (ok, message)."""
    repo = Path(repo)
    if not has_save_point(repo):
        return True, "no git save point in %s, so no key scan was installed" % repo
    hd = hooks_dir(repo)
    if hd is None:
        return False, "could not find the hooks folder of %s" % repo
    hd.mkdir(parents=True, exist_ok=True)
    me = Path(__file__).resolve()
    target = hd / INSTALLED_NAME
    data = me.read_bytes()
    if not target.exists() or target.read_bytes() != data:
        target.write_bytes(data)
    hook_file = hd / "pre-commit"
    body = HOOK_SH.encode("utf-8")
    if hook_file.exists():
        cur = hook_file.read_bytes()
        if MARK.encode() not in cur:
            prev = hd / PREVIOUS
            if not prev.exists():
                hook_file.replace(prev)
        elif cur == body:
            return True, "key scan already installed in %s" % hd
    hook_file.write_bytes(body)
    for f in (hook_file, hd / PREVIOUS):
        try:
            if f.exists():
                os.chmod(f, 0o755)
        except OSError:
            pass
    return True, "key scan installed in %s" % hd


def uninstall(repo):
    repo = Path(repo)
    hd = hooks_dir(repo) if has_save_point(repo) else None
    if hd is None:
        return True, "no git save point in %s, nothing to remove" % repo
    hook_file = hd / "pre-commit"
    if hook_file.exists() and MARK.encode() in hook_file.read_bytes():
        hook_file.unlink()
        prev = hd / PREVIOUS
        if prev.exists():
            prev.replace(hook_file)
    for name in (INSTALLED_NAME,):
        try:
            (hd / name).unlink()
        except OSError:
            pass
    return True, "key scan removed from %s" % hd


def status(repo):
    repo = Path(repo)
    hd = hooks_dir(repo) if has_save_point(repo) else None
    if hd is None:
        return "not installed (no git save point in %s)" % repo
    f = hd / "pre-commit"
    if f.exists() and MARK.encode() in f.read_bytes() and (hd / INSTALLED_NAME).exists():
        return "installed in %s" % hd
    return "not installed in %s" % hd


def ensure_installed(repo):
    """Quietly make sure the hook is in the brain's save point; the guard calls this. Never raises."""
    try:
        repo = Path(repo)
        if not has_save_point(repo):
            return False
        hd = hooks_dir(repo)
        if hd is not None:
            f, s = hd / "pre-commit", hd / INSTALLED_NAME
            me = Path(__file__).resolve()
            if f.exists() and MARK.encode() in f.read_bytes() and s.exists() and s.read_bytes() == me.read_bytes():
                return True
        ok, msg = install(repo)
        log("auto-install: " + msg)
        return ok
    except Exception:
        return False


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if argv and argv[0] in ("--install", "--uninstall", "--status"):
        repo = brain_arg(argv[1:])
        if argv[0] == "--install":
            ok, msg = install(repo)
        elif argv[0] == "--uninstall":
            ok, msg = uninstall(repo)
        else:
            ok, msg = True, status(repo)
        print(msg)
        return 0 if ok else 1
    try:
        return hook()
    except Exception as e:   # a broken scan must never lock the brain
        log("scan error, save allowed: %r" % (e,))
        say("UPN kit: the key scan hit a problem and was skipped for this save.")
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
