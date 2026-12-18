"""PreToolUse guard for Dropbox and "20. RAW". Reading is always allowed.

Dropbox (any folder with "dropbox" in its name): Claude MAY create a NEW file or folder (a Write to a path that does not
exist yet, a copy whose target name does not exist yet, mkdir of a new folder). It may NOT overwrite or edit an existing
file, move, rename or delete anything, copy over an existing file, run robocopy there, or unzip/tar into the folder.
"20. RAW" (and any root in config.json "protected"): fully read-only, no new files either.
Paths in config.json "allow" are let through (the person edits that list, Claude does not). PROMPT-1 puts the brain's Dropbox
mirror folder there, so the mirror (robocopy /MIR in or out, the hold file, pulling it back) keeps working exactly as before.
If the brain itself lives inside Dropbox (the person opens the Dropbox copy on their other computer), normal edits inside
that brain are exempt; "20. RAW" inside it stays read-only, and the rest of Dropbox stays new-files-only.

Covers Write / Edit / MultiEdit / NotebookEdit, shell commands (Bash or PowerShell), and the claude.ai Dropbox
connector's tools (mcp__claude_ai_Dropbox__*): read, list, search and get-link tools pass; a tool that uploads or creates
passes only when its input says it adds a new file and cannot overwrite; move, delete, rename, copy, restore, update and
anything unknown are blocked.
Limit: a command that builds its target path at run time (python -c, a variable) cannot be read by a hook.

v1.3.0 adds three more refusals (a hook's deny holds in every permission mode, so these stand even in auto mode):
  * git: Claude may not skip the saving checks (`git commit --no-verify` or `-n`, `git push --no-verify`, the same on
    merge, rebase and am), switch them off (`core.hooksPath`, also with `git -c`), or delete or rewrite files in
    `.git/hooks` or `.git/config`. The key scan lives in that hook, so skipping it would defeat it.
  * credential files, on Windows or Mac paths: Read (and shell commands that read: cat, type, Get-Content, copy, grep and
    the like) refuses `.ssh` and `.aws` folders, `.env` and `.env.*` (examples included, as in Louis's own rules),
    and `.claude/.credentials.json`. Listing a folder, and every normal brain, wiki, memory or Dropbox read, is untouched.
  * the key scan hook (precommit_keyscan.py) is put into the brain's git save point by itself, once per session, on the
    main computer only; a second computer, or a brain with no git save point, is left alone.

Re-reads: a full Read of a file over 30 KB that this conversation has already read is refused, unless the file changed
since (size or time) or a line range is asked (offset, limit or pages). Bids and tenders are long, and each re-read
brings the handover line nearer. A compaction or a clear empties the list (the SessionStart hook with matcher
"clear|compact" runs this file), because the file is then no longer in the conversation.
"""
import json
import os
import posixpath
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lib  # noqa: E402

DROPBOX = re.compile(r"(^|/)[^/]*dropbox[^/]*(/|$)", re.I)
RAW = re.compile(r"(^|/)20\. ?raw(/|$)", re.I)

DELETE_MOVE = re.compile(r"(^|[\s;&|(])(rm|rmdir|del|erase|rd|mv|move|ren|rename|move-item|remove-item|rename-item|ri|mi|rni|trash|git\s+mv|git\s+rm)(\s|$)", re.I)
COPY = re.compile(r"(^|[\s;&|(])(cp|copy|copy-item|cpi|xcopy|robocopy|rsync|scp|install)(\s|$)", re.I)
ROBO = re.compile(r"(^|[\s;&|(])robocopy(\s|$)", re.I)
MKDIR = re.compile(r"(^|[\s;&|(])(mkdir|md)(\s|$)", re.I)
NEWITEM_DIR = re.compile(r"(^|[\s;&|(])(new-item|ni)(\s|$).*-ItemType\s+Directory", re.I)
WRITERS = re.compile(r"(^|[\s;&|(])(set-content|add-content|out-file|new-item|ni|tee|tee-object|sc|ac|clear-content|touch|truncate|sed\s+-i|compress-archive)(\s|$)", re.I)
EXTRACT = re.compile(r"(^|[\s;&|(])(expand-archive|unzip|tar|7z|7za|gunzip)(\s|$)", re.I)

# connector tool names: the last part of mcp__claude_ai_Dropbox__<verb>
CONNECTOR = re.compile(r"^mcp__[A-Za-z0-9_]*dropbox[A-Za-z0-9_]*__(.+)$", re.I)
READ_VERBS = re.compile(r"^(list|search|get|fetch|download|read|preview|view|find|lookup|metadata|check|stat)", re.I)
CREATE_VERBS = re.compile(r"^(upload|create|save|put|write|add|mkdir|make|new)", re.I)


def load_config():
    """config.json, read so that a byte order mark (Windows Notepad adds one) does not empty the settings and so lose the allow list."""
    try:
        d = json.loads(_lib.CONFIG.read_text("utf-8-sig"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def config_lists():
    cfg = load_config()
    return [_lib.norm(p) for p in cfg.get("protected", [])], [_lib.norm(p) for p in cfg.get("allow", [])]


EXEMPT_BRAINS = []   # brain roots that sit inside Dropbox and are the person's working copy (set in main)


def find_brain_in_dropbox(cwd):
    """Brain roots (config brain, or the one the session runs in) that live under a Dropbox path."""
    found = []
    cands = []
    cfg_brain = load_config().get("brain")
    if cfg_brain:
        cands.append(Path(cfg_brain))
    if cwd:
        c = Path(cwd)
        for p in [c] + list(c.parents):
            try:
                if (p / "CLAUDE.md").is_file() and ((p / "wiki").is_dir() or (p / "upn").is_dir()):
                    cands.append(p)
                    break
            except OSError:
                break
    for b in cands:
        n = _lib.norm(b)
        if DROPBOX.search(n + "/") and n not in found:
            found.append(n)
    return found


def kind(path):
    """'raw' (fully read-only), 'dropbox' (new files only) or None."""
    if not path:
        return None
    p = _lib.norm(path)
    extra, allow = config_lists()
    if any(p == a or p.startswith(a + "/") for a in allow):
        return None
    if RAW.search(p + "/") or any(p == r or p.startswith(r + "/") for r in extra):
        return "raw"
    if any(p == b or p.startswith(b + "/") for b in EXEMPT_BRAINS):
        return None
    if DROPBOX.search(p + "/"):
        return "dropbox"
    return None


def exists(path):
    try:
        return os.path.exists(path)
    except (OSError, ValueError):
        return True   # cannot tell: treat as existing, so it is blocked


def tokens(cmd):
    try:
        return shlex.split(cmd, posix=False)
    except ValueError:
        return cmd.split()


def clean(tok):
    return tok.strip("'\"").rstrip(";|&)")


def is_switch(t):
    """-r, -Recurse, /S, /E:x are options; /var/x and C:\\x are paths."""
    return t.startswith("-") or bool(re.match(r"^/[A-Za-z?]{1,3}(:.*)?$", t))


def new_only(path, what):
    """Return a block reason if `path` is protected and the action is not a plain create of a new thing."""
    k = kind(path)
    if k is None:
        return None
    if k == "raw":
        return "%s is in \"20. RAW\", which is read-only (no new files either)" % path
    if exists(path):
        return "%s already exists in Dropbox; Claude only saves new files there, never overwrites or edits" % path
    return None


def block_any(path, what):
    k = kind(path)
    if k is None:
        return None
    return "%s is in %s; Claude cannot %s anything there" % (path, "\"20. RAW\"" if k == "raw" else "Dropbox", what)


def command_block(cmd):
    """Return a reason if the shell command would break the rules, else None."""
    for seg in re.split(r"(?:&&|\|\||;|\n)", cmd):
        seg_s = seg.strip()
        if not seg_s:
            continue
        toks = [clean(t) for t in tokens(seg_s)]
        # redirects: > creates, >> appends; both fine only into a NEW file in Dropbox
        for m in re.finditer(r"\d?>>?\s*(\"[^\"]+\"|'[^']+'|[^\s;|&]+)", seg_s):
            r = new_only(clean(m.group(1)), "write")
            if r:
                return r
        args = [t for t in toks[1:] if t and not is_switch(t)]
        paths = [t for t in args if re.search(r"[\\/]|^[A-Za-z]:", t)]

        if DELETE_MOVE.search(seg_s):
            for t in paths:
                r = block_any(t, "move, rename or delete")
                if r:
                    return r
        if EXTRACT.search(seg_s):
            dests = re.findall(r"(?:-DestinationPath|-Dest|-d|-C)\s+(\"[^\"]+\"|'[^']+'|[^\s]+)", seg_s, re.I)
            dests += re.findall(r"\s-o(\"[^\"]+\"|'[^']+'|[^\s]+)", seg_s)
            if re.search(r"expand-archive", seg_s, re.I) and not dests and len(paths) > 1:
                dests = [paths[-1]]
            if re.search(r"\b(tar|unzip)\b", seg_s, re.I) and not dests:
                dests = []
            for d in dests:
                r = block_any(clean(d), "unpack into")
                if r:
                    return r
        if ROBO.search(seg_s):
            nonflag = [t for t in toks[1:] if t and not is_switch(t)]
            dest = nonflag[1] if len(nonflag) > 1 else None
            if dest and kind(dest):
                return "robocopy into %s is blocked (it can replace or purge files; /MIR and /PURGE delete). Save a new file instead" % dest
        elif COPY.search(seg_s):
            nonflag = [t for t in toks[1:] if t and not is_switch(t)]
            m = re.search(r"-(?:Destination|Dest)\s+(\"[^\"]+\"|'[^']+'|\S+)", seg_s, re.I)
            dest = clean(m.group(1)) if m else (nonflag[-1] if len(nonflag) > 1 else None)
            srcs = [t for t in nonflag if t != dest and not t.startswith("-")]
            if dest and kind(dest):
                if kind(dest) == "raw":
                    return "%s is in \"20. RAW\", which is read-only" % dest
                target = dest
                if exists(dest) and os.path.isdir(dest):
                    if any(os.path.isdir(s) for s in srcs):
                        return "copying a folder into the existing folder %s could replace files; copy single new files instead" % dest
                    names = [os.path.basename(s.rstrip("\\/")) for s in srcs]
                    clash = [n for n in names if exists(os.path.join(dest, n))]
                    if clash:
                        return "%s already exists in %s; Claude never copies over an existing file" % (clash[0], dest)
                    continue
                if exists(target):
                    return "%s already exists in Dropbox; Claude never copies over an existing file" % target
        if MKDIR.search(seg_s) or NEWITEM_DIR.search(seg_s):
            for t in paths:
                r = new_only(t, "create")
                if r:
                    return r
        elif WRITERS.search(seg_s):
            for t in paths:
                r = new_only(t, "write")
                if r:
                    return r
        if re.search(r"\b(python|py|node)\b", seg_s, re.I):
            m = re.search(r"([A-Za-z]:[\\/][^\"'\s]*(?:dropbox|20\. ?raw)[^\"'\s]*)", seg_s, re.I)
            if m and re.search(r"(open\(|write|unlink|rmtree|copy|move|rename|remove|replace)", seg_s, re.I):
                return "a script that writes to %s cannot be checked; Claude saves new files with the Write tool instead" % m.group(1)
    return None


def connector_block(tool, ti):
    m = CONNECTOR.match(tool)
    if not m:
        return None
    verb = m.group(1)
    if READ_VERBS.match(verb):
        return None
    if CREATE_VERBS.match(verb):
        mode = str(ti.get("mode") or ti.get("write_mode") or ti.get("conflict") or "").lower()
        overwrite = ti.get("overwrite")
        adds = mode in ("add", "new", "create", "autorename", "fail") or ti.get("autorename") is True
        if re.search(r"folder|dir", verb, re.I) and not overwrite:
            return None
        if adds and overwrite not in (True, "true") and mode not in ("overwrite", "update", "replace"):
            return None
        return ("the Dropbox connector tool %s does not say it adds a NEW file without overwriting (its input has no mode of add / "
                "autorename), so Claude cannot know the target is new. Save the file in the job folder in the brain instead" % tool)
    return "the Dropbox connector tool %s changes or removes existing things (move, delete, rename, copy, restore, update); Claude may only read, list, search and add new files" % tool


# ---------------------------------------------------------------- v1.3.0: git saving checks, credential files, key scan install

def split_commands(cmd):
    """A shell command as a list of commands, each a list of words. Quotes are honoured and removed; backslashes are kept (Windows paths)."""
    cmds, words, cur, quote, has = [], [], "", None, False

    def end_word():
        nonlocal cur, has
        if cur or has:
            words.append(cur)
        cur, has = "", False

    def end_cmd():
        nonlocal words
        end_word()
        if words:
            cmds.append(words)
        words = []

    for c in cmd:
        if quote:
            if c == quote:
                quote = None
            else:
                cur += c
        elif c in "\"'":
            quote, has = c, True
        elif c in " \t\r":
            end_word()
        elif c in ";\n|&":
            end_cmd()
        else:
            cur += c
    end_cmd()
    return cmds


def exe_name(word):
    base = re.split(r"[\\/]", word.strip("$(`"))[-1].lower()
    return base[:-4] if base.endswith(".exe") else base


WRAPPERS = {"sudo", "command", "time", "nohup", "exec", "env", "call", "start"}
SHELLS = {"bash", "sh", "zsh", "dash", "cmd", "powershell", "pwsh", "wsl"}
GIT_VALUE_GLOBALS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--exec-path", "--super-prefix"}
COMMIT_VALUE_OPTS = {"-m", "-F", "-C", "-c", "-t", "--message", "--file", "--author", "--date", "--template", "--reuse-message",
                     "--reedit-message", "--fixup", "--squash", "--cleanup", "--gpg-sign"}
COMMIT_VALUE_LETTERS = "mFCctSu"      # a flag letter that takes a value: whatever follows it in the same word is that value
SKIP_VERBS = ("commit", "push", "merge", "rebase", "am")
SKIP_FLAG = re.compile(r"^--no-veri(?:f(?:y)?)?$", re.I)

GIT_WHY = ("GUARD: %s. The brain's saving checks (git hooks, which include the key scan) are never skipped or switched off by Claude. "
           "Save normally, and if a check stops the save, fix what it names or ask the person; they can change it themselves in a terminal outside Claude.")


def git_words_problem(words, depth=0):
    """A reason when one command (a list of words) skips or switches off git's saving checks, else None."""
    words = list(words)
    while words and (exe_name(words[0]) in WRAPPERS or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0])):
        words = words[1:]
    if not words:
        return None
    first = exe_name(words[0])
    if first in SHELLS or first == "env":
        if depth < 2:
            for w in words[1:]:
                if re.search(r"\bgit\b", w, re.I):
                    for sub in split_commands(w):
                        why = git_words_problem(sub, depth + 1)
                        if why:
                            return why
        return None
    if first != "git":
        return None
    i = 1
    while i < len(words) and words[i].startswith("-"):
        t = words[i]
        val = words[i + 1] if i + 1 < len(words) else ""
        if t in GIT_VALUE_GLOBALS:
            if t in ("-c", "--config-env") and "hookspath" in val.lower():
                return GIT_WHY % "switching the hooks folder (core.hooksPath) off or elsewhere would skip the key scan"
            i += 2
            continue
        if "hookspath" in t.lower():
            return GIT_WHY % "switching the hooks folder (core.hooksPath) off or elsewhere would skip the key scan"
        i += 1
    sub = words[i].lower() if i < len(words) else ""
    args = words[i + 1:]
    if sub == "config" and any("hookspath" in a.lower() for a in args):
        return GIT_WHY % "changing core.hooksPath would switch the saving checks off"
    if sub in SKIP_VERBS:
        skip_next = False
        for a in args:
            if skip_next:
                skip_next = False
                continue
            if a == "--":
                break
            if SKIP_FLAG.match(a):
                return GIT_WHY % ("git %s with the skip-the-checks flag would bypass the key scan" % sub)
            if sub == "commit":
                if a in COMMIT_VALUE_OPTS:
                    skip_next = True
                    continue
                if re.match(r"^-[A-Za-z]+$", a):
                    for ch in a[1:]:
                        if ch == "n":
                            return GIT_WHY % "git commit -n is the short form of the skip-the-checks flag and would bypass the key scan"
                        if ch in COMMIT_VALUE_LETTERS:
                            break
    return None


def git_block(cmd):
    for words in split_commands(cmd):
        why = git_words_problem(words)
        if why:
            return why
    return None


MUTATORS = {"rm", "rmdir", "del", "erase", "rd", "mv", "move", "ren", "rename", "remove-item", "ri", "move-item", "mi", "rename-item", "rni",
            "set-content", "add-content", "out-file", "tee", "tee-object", "sc", "ac", "clear-content", "truncate", "sed", "cp", "copy", "copy-item", "cpi",
            "xcopy", "robocopy", "install", "ln", "chmod", "attrib", "icacls", "new-item", "ni", "touch"}


def hooks_tamper(cmd, path_hint=""):
    """A reason when a command or a target path would change files in .git/hooks or .git/config."""
    def touches(p):
        n = _lib.norm(p).strip("$(`)")
        return ".git/hooks" in n or n.endswith(".git/config") or n.endswith(".git/config.worktree")
    if path_hint and touches(path_hint):
        return GIT_WHY % "files in .git/hooks and .git/config hold the brain's saving checks, and Claude does not change them"
    for words in split_commands(cmd):
        verb = exe_name(words[0]) if words else ""
        if verb in MUTATORS and any(touches(w) for w in words[1:]):
            return GIT_WHY % "files in .git/hooks and .git/config hold the brain's saving checks, and Claude does not change them"
    for m in re.finditer(r"\d?>>?\s*(\"[^\"]+\"|'[^']+'|[^\s;|&]+)", cmd):
        if touches(m.group(1).strip("\"'")):
            return GIT_WHY % "files in .git/hooks and .git/config hold the brain's saving checks, and Claude does not change them"
    return None


READERS = {"cat", "type", "get-content", "gc", "more", "less", "head", "tail", "bat", "cp", "copy", "copy-item", "cpi", "xcopy", "scp", "rsync",
           "select-string", "sls", "findstr", "grep", "egrep", "fgrep", "rg", "ag", "awk", "sed", "sort", "base64", "certutil", "strings", "xxd",
           "od", "hexdump", "source", ".", "import-clixml", "get-filehash", "tar", "zip", "compress-archive", "7z", "curl", "wget"}
ENV_FILE = re.compile(r"^\.env(?:$|[.*?\[])")

CRED_WHY = ("GUARD: %s holds passwords or keys, so Claude does not read it. If a setting from it is needed, ask the person to tell you "
            "the value, or to put the value somewhere safe for you.")


def credential_path(path):
    """True when a path is a credential file: an .ssh or .aws folder, .env or .env.*, or .claude/.credentials.json (Windows or Mac)."""
    if not path:
        return False
    p = _lib.norm(path).strip("$(`)")
    p = p.split("::")[0]
    p = posixpath.normpath(p) if p else p
    parts = [x for x in p.split("/") if x]
    if not parts:
        return False
    base = parts[-1].split(":")[0] if not re.match(r"^[a-z]:$", parts[-1]) else parts[-1]
    base = base.rstrip(". ")
    dirs = parts[:-1] + ([base] if base in (".ssh", ".aws") else [])
    if any(d.rstrip(". ") in (".ssh", ".aws") for d in dirs):
        return True
    if base == ".credentials.json" and len(parts) >= 2 and parts[-2] == ".claude":
        return True
    if ENV_FILE.match(base):
        return True
    return False


def credential_command(cmd):
    """A reason when a shell command reads a credential file (cat, type, Get-Content, copy, grep and so on)."""
    for words in split_commands(cmd):
        if not words:
            continue
        verb = exe_name(words[0])
        if verb not in READERS:
            continue
        for w in words[1:]:
            if w.startswith("-") and not re.search(r"[\\/]", w):
                continue
            if credential_path(w):
                return CRED_WHY % w
    return None


def ambient_key_scan(d):
    """Once per session, on the main computer: make sure the brain's git save point carries the key scan hook. Never raises."""
    try:
        cfg = load_config()
        if str(cfg.get("role", "main")).lower() == "second":
            return
        flag = _lib.session_file(d.get("session_id"), "keyscan")
        if flag.exists():
            return
        brain = cfg.get("brain")
        root = Path(brain) if brain and Path(brain).is_dir() else None
        if root is None and d.get("cwd"):
            c = Path(d["cwd"])
            for p in [c] + list(c.parents):
                if (p / "CLAUDE.md").is_file() and ((p / "wiki").is_dir() or (p / "upn").is_dir()):
                    root = p
                    break
        if root is None or not (root / ".git").exists():
            return   # no save point yet (Prompt 1 makes it): try again on a later command
        flag.write_text("1", encoding="utf-8")
        import precommit_keyscan
        precommit_keyscan.ensure_installed(root)
    except Exception:
        pass


REREAD_BYTES = 30000


def reads_file(d):
    return _lib.session_file(d.get("session_id"), "reads" + (("-" + str(d["agent_id"])) if d.get("agent_id") else ""))


def reread_block(d, ti):
    """A reason when this is a full re-read of a big file the conversation already holds, unchanged. Records each read."""
    path = ti.get("file_path") or ""
    if not path:
        return None
    try:
        st = os.stat(path)
    except (OSError, ValueError):
        return None
    if any(ti.get(k) is not None for k in ("offset", "limit", "pages")):
        return None
    f = reads_file(d)
    seen = _lib.load_json(f, {})
    key = _lib.norm(path)
    now = [st.st_size, st.st_mtime_ns]
    if seen.get(key) == now and st.st_size > REREAD_BYTES:
        return "%s (%d KB) is already in this conversation and has not changed since it was read" % (
            os.path.basename(path), round(st.st_size / 1024))
    seen[key] = now
    _lib.dump_json(f, seen)
    return None


def main():
    d = _lib.read_input()
    if d.get("hook_event_name") == "SessionStart":   # after a compaction or a clear nothing is held any more
        try:
            reads_file(d).unlink()
        except OSError:
            pass
        ambient_key_scan(d)
        return
    tool = d.get("tool_name", "")
    ti = d.get("tool_input") or {}
    if tool == "Read":
        if credential_path(ti.get("file_path") or ""):
            _lib.deny(CRED_WHY % (ti.get("file_path") or "that file"))
            return
        why = reread_block(d, ti)
        if why:
            _lib.deny("ALREADY READ: %s. Use what you already have; to change it, use Edit; to look at one part again, Read "
                      "with offset and limit (a line range)." % why)
        return
    if tool in ("Grep", "Glob") and credential_path(ti.get("path") or ""):
        _lib.deny(CRED_WHY % (ti.get("path") or "that folder"))
        return
    safe = None   # a refusal that is not about Dropbox carries its own wording
    if tool in ("Bash", "PowerShell"):
        cmd = ti.get("command", "") or ""
        safe = git_block(cmd) or hooks_tamper(cmd) or credential_command(cmd)
        ambient_key_scan(d)
    elif tool in _lib.WRITE_TOOLS:
        safe = hooks_tamper("", _lib.target_path(ti))
    if safe:
        _lib.deny(safe)
        return
    EXEMPT_BRAINS[:] = find_brain_in_dropbox(d.get("cwd"))
    why = None
    if tool in ("Edit", "MultiEdit", "NotebookEdit"):
        why = block_any(_lib.target_path(ti), "edit")
    elif tool == "Write":
        why = new_only(_lib.target_path(ti), "write")
    elif tool in ("Bash", "PowerShell"):
        why = command_block(ti.get("command", "") or "")
    elif tool.lower().startswith("mcp__") and "dropbox" in tool.lower():
        why = connector_block(tool, ti)
    if why:
        _lib.deny("GUARD: %s. In Dropbox Claude can read and save NEW files only (never overwrite, edit, move, rename or delete); "
                  "\"20. RAW\" is read-only. Save the work in the job folder in the brain and tell the person the full path." % why)


if __name__ == "__main__":
    _lib.run(main)
