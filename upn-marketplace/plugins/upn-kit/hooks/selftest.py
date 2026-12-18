"""Self-test for the UPN kit hooks. Builds a small fake brain in a temp folder, feeds every hook sample JSON on stdin,
and prints one line per case: PASS or FAIL, with the command and what came back. Exit 1 if anything failed.

  python selftest.py            run everything
  python selftest.py --keep     leave the temp folder in place

Nothing outside the temp folder is touched (UPN_KIT_HOME points into it). The model step of the nightly atoms is run
for real only when the `claude` command is signed in; otherwise the "(no model)" fallback is what is tested, and the
line says so.
"""
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
RESULTS = []


def run_hook(script, payload, env, args=()):
    r = subprocess.run([PY, str(HERE / script)] + list(args), input=json.dumps(payload), capture_output=True, text=True,
                       encoding="utf-8", env=env, timeout=120)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def case(name, cmd, ok, got):
    RESULTS.append((name, cmd, bool(ok), got))
    print("%s  %-44s %s" % ("PASS" if ok else "FAIL", name, got[:150].replace("\n", " ")))


def jl(path, entries):
    with open(path, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")


def tool_use(name, inp, i=1):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t%d" % i, "name": name, "input": inp}]}}


def text(t):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": t}]}}


def user(t):
    return {"type": "user", "message": {"content": [{"type": "text", "text": t}]}}


def main():
    keep = "--keep" in sys.argv
    tmp = Path(tempfile.mkdtemp(prefix="upn-kit-selftest-", dir=str(Path.home())))   # not under Temp: the hooks treat Temp as scratch space
    brain = tmp / "Second Brain"
    home = tmp / "kit-home"
    dropbox = tmp / "UrbanPlaceNetwork Dropbox" / "UPN_Server_01" / "0. Projects"
    rawdir = brain / "20. RAW"
    job = brain / "upn" / "projects" / "mohup--oman-aig"
    for d in (brain / "wiki", job / "01 engine-room" / "working", rawdir, dropbox / "10350 MOHUP Oman AIG" / "Issued", home, brain / "_state"):
        d.mkdir(parents=True, exist_ok=True)
    (brain / "CLAUDE.md").write_text("# Brain\nRouter.\n", encoding="utf-8")
    (brain / "wiki" / "index.md").write_text("# Index\n", encoding="utf-8")
    (brain / "wiki" / "oman.md").write_text("---\naliases: [the gulf bid]\n---\n# Oman AIG bid\nWe decided to submit the Oman AIG tender in two parts. It uses a bad \u2014 dash.\n", encoding="utf-8")
    (job / "NOW.md").write_text("# NOW: Oman AIG (job 10350)\n\n## next\n- check the fee table before Friday\n", encoding="utf-8")
    (dropbox / "10350 MOHUP Oman AIG" / "Issued" / "tender.pdf").write_text("x")
    (dropbox / "10350 MOHUP Oman AIG" / "brief.docx").write_text("x")
    mem = tmp / "claude-projects" / "mem"
    mem.mkdir(parents=True)
    (mem / "MEMORY.md").write_text("# Memory\n- [Fees](fees.md)\n- [Bids hub](hub-bids.md)\n", encoding="utf-8")
    (mem / "hub-bids.md").write_text("---\nname: hub-bids\n---\n- [Pre-2021 attribution](bids-pre-2021-attribution.md)\n", encoding="utf-8")
    (mem / "bids-pre-2021-attribution.md").write_text("---\nname: bids-pre-2021-attribution\n---\nPre-May-2021 work carries the old practice name.\n", encoding="utf-8")
    (mem / "stray-fact.md").write_text("---\nname: stray-fact\n---\nListed nowhere.\n", encoding="utf-8")
    (mem / "fees.md").write_text("---\nname: fees\n---\nFee rule: see `upn/projects/gone--away/NOW.md`.\n", encoding="utf-8")
    (brain / "MEMORY.md").write_text("# second index\n", encoding="utf-8")
    cfg = {"brain": str(brain), "memory_dirs": [str(mem)], "dropbox_roots": [str(dropbox)], "context_window": 1000000}
    (home / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    env = dict(os.environ, UPN_KIT_HOME=str(home), CLAUDE_PLUGIN_ROOT=str(HERE.parent), PYTHONIOENCODING="utf-8")
    sid = "selftest-session-0001"
    tp = tmp / "transcript.jsonl"
    base = {"session_id": sid, "cwd": str(brain), "transcript_path": str(tp)}

    # ---- guards: Dropbox = new files only; 20. RAW = read-only; connector tools
    def guard(label, tool, inp, expect_deny):
        _, out, _ = run_hook("guards.py", dict(base, hook_event_name="PreToolUse", tool_name=tool, tool_input=inp), env)
        denied = '"permissionDecision": "deny"' in out
        case("guards: " + label, "guards.py", denied == expect_deny, ("denied" if denied else "allowed") + " " + out[:70])
    jobd = dropbox / "10350 MOHUP Oman AIG"
    existing = str(jobd / "brief.docx")
    (jobd / "Meeting Notes 2.txt").write_text("old")
    rawfile = rawdir / "source file.pdf"
    rawfile.write_text("raw")
    winnew = "C:\\Users\\james\\UrbanPlaceNetwork Dropbox\\UPN_Server_01\\0. Projects\\10360 WB Albania\\new file.md"
    # allowed in Dropbox
    guard("ALLOW Write a NEW file in a Dropbox job folder", "Write", {"file_path": str(jobd / "Issued" / "new report.md"), "content": "x"}, False)
    guard("ALLOW Write a NEW file, Windows path with spaces", "Write", {"file_path": winnew, "content": "x"}, False)
    guard("ALLOW mkdir of a new Dropbox folder", "PowerShell", {"command": 'mkdir "%s"' % (jobd / "New Sub Folder")}, False)
    guard("ALLOW New-Item -ItemType Directory (new)", "PowerShell", {"command": 'New-Item -ItemType Directory -Path "%s"' % (jobd / "Another New")}, False)
    guard("ALLOW copy a file to a NEW name in Dropbox", "PowerShell", {"command": 'Copy-Item "%s" "%s"' % (job / "NOW.md", jobd / "Issued" / "fresh copy.md")}, False)
    guard("ALLOW cp into a Dropbox folder, name not there yet", "Bash", {"command": 'cp "%s" "%s/"' % (job / "NOW.md", jobd / "Issued")}, False)
    guard("ALLOW redirect into a NEW Dropbox file", "Bash", {"command": 'echo hi > "%s"' % (jobd / "Issued" / "brand new.txt")}, False)
    guard("ALLOW copy OUT of Dropbox", "PowerShell", {"command": 'Copy-Item "%s" "%s"' % (existing, job / "01 engine-room" / "working")}, False)
    guard("ALLOW ls in Dropbox", "Bash", {"command": 'ls "%s"' % dropbox}, False)
    guard("ALLOW Get-Content (read) in 20. RAW", "PowerShell", {"command": 'Get-Content "%s"' % rawfile}, False)
    guard("ALLOW Write in the brain", "Write", {"file_path": str(job / "01 engine-room" / "working" / "draft.md"), "content": "x"}, False)
    # blocked in Dropbox
    guard("BLOCK Write over an existing Dropbox file", "Write", {"file_path": existing, "content": "x"}, True)
    guard("BLOCK Write over existing file with a space in its name", "Write", {"file_path": str(jobd / "Meeting Notes 2.txt"), "content": "x"}, True)
    guard("BLOCK Edit of a Dropbox file", "Edit", {"file_path": existing, "old_string": "a", "new_string": "b"}, True)
    guard("BLOCK Edit, Windows path with spaces", "Edit", {"file_path": "C:\\Users\\james\\UrbanPlaceNetwork Dropbox\\James Rayner\\x.md", "old_string": "a", "new_string": "b"}, True)
    guard("BLOCK MultiEdit of a Dropbox file", "MultiEdit", {"file_path": existing, "edits": [{"old_string": "a", "new_string": "b"}]}, True)
    guard("BLOCK NotebookEdit of a Dropbox file", "NotebookEdit", {"notebook_path": existing, "new_source": "x"}, True)
    guard("BLOCK Bash rm in Dropbox", "Bash", {"command": 'rm -rf "%s"' % jobd}, True)
    guard("BLOCK PowerShell Remove-Item in Dropbox", "PowerShell", {"command": 'Remove-Item "%s" -Recurse' % jobd}, True)
    guard("BLOCK del in Dropbox", "PowerShell", {"command": 'del "%s"' % existing}, True)
    guard("BLOCK mv inside Dropbox", "Bash", {"command": 'mv "%s" "%s"' % (existing, jobd / "moved.docx")}, True)
    guard("BLOCK Move-Item out of Dropbox", "PowerShell", {"command": 'Move-Item "%s" "%s"' % (existing, job)}, True)
    guard("BLOCK Rename-Item in Dropbox", "PowerShell", {"command": 'Rename-Item "%s" "renamed.docx"' % existing}, True)
    guard("BLOCK copy over an existing Dropbox file", "PowerShell", {"command": 'Copy-Item "%s" "%s" -Force' % (job / "NOW.md", existing)}, True)
    (jobd / "NOW.md").write_text("clash")
    guard("BLOCK cp into a folder where that name already exists", "Bash", {"command": 'cp "%s" "%s"' % (job / "NOW.md", jobd)}, True)
    guard("BLOCK robocopy /MIR into Dropbox", "PowerShell", {"command": 'robocopy "%s" "%s" /MIR' % (job, jobd)}, True)
    guard("BLOCK robocopy /PURGE into Dropbox", "PowerShell", {"command": 'robocopy "%s" "%s" /E /PURGE' % (job, jobd)}, True)
    guard("BLOCK plain robocopy into Dropbox", "PowerShell", {"command": 'robocopy "%s" "%s"' % (job, jobd)}, True)
    guard("BLOCK unzip into Dropbox", "Bash", {"command": 'unzip pack.zip -d "%s"' % jobd}, True)
    guard("BLOCK Expand-Archive into Dropbox", "PowerShell", {"command": 'Expand-Archive -Path pack.zip -DestinationPath "%s"' % jobd}, True)
    guard("BLOCK tar -C into Dropbox", "Bash", {"command": 'tar -xf pack.tar -C "%s"' % jobd}, True)
    guard("BLOCK redirect over an existing Dropbox file", "Bash", {"command": 'echo hi > "%s"' % existing}, True)
    guard("BLOCK Set-Content on an existing Dropbox file", "PowerShell", {"command": 'Set-Content "%s" "x"' % existing}, True)
    # 20. RAW: fully read-only
    guard("BLOCK Write a NEW file in 20. RAW", "Write", {"file_path": str(rawdir / "brand new.txt"), "content": "x"}, True)
    guard("BLOCK Write over a file in 20. RAW", "Write", {"file_path": str(rawfile), "content": "x"}, True)
    guard("BLOCK mkdir in 20. RAW", "PowerShell", {"command": 'mkdir "%s"' % (rawdir / "new folder")}, True)
    guard("BLOCK copy a NEW file into 20. RAW", "PowerShell", {"command": 'Copy-Item "%s" "%s"' % (job / "NOW.md", rawdir / "n.md")}, True)
    guard("BLOCK Remove-Item in 20. RAW", "PowerShell", {"command": 'Remove-Item "%s"' % rawfile}, True)
    guard("BLOCK redirect into 20. RAW", "Bash", {"command": 'echo hi > "%s"' % (rawdir / "x.txt")}, True)
    # the person's allow list still works
    cfg_now = json.loads((home / "config.json").read_text("utf-8"))
    cfg_allow = dict(cfg_now, allow=[str(jobd / "Issued")])
    (home / "config.json").write_text(json.dumps(cfg_allow), encoding="utf-8")
    guard("ALLOW-LIST: edit inside a folder the person allowed", "Edit", {"file_path": str(jobd / "Issued" / "tender.pdf"), "old_string": "a", "new_string": "b"}, False)
    (home / "config.json").write_text(json.dumps(cfg_now), encoding="utf-8")
    # the claude.ai Dropbox connector
    for verb in ("list_folder", "search", "fetch", "get_shared_link_metadata", "download_link"):
        guard("CONNECTOR ALLOW %s" % verb, "mcp__claude_ai_Dropbox__" + verb, {"path": "/UPN_Server_01/0. Projects"}, False)
    guard("CONNECTOR ALLOW upload as a NEW file (mode add)", "mcp__claude_ai_Dropbox__upload_file", {"path": "/UPN_Server_01/10350/new.md", "mode": "add", "content": "x"}, False)
    guard("CONNECTOR ALLOW create_folder", "mcp__claude_ai_Dropbox__create_folder", {"path": "/UPN_Server_01/10350/New"}, False)
    guard("CONNECTOR BLOCK upload with no mode (target unknown)", "mcp__claude_ai_Dropbox__upload_file", {"path": "/UPN_Server_01/10350/new.md", "content": "x"}, True)
    guard("CONNECTOR BLOCK upload mode overwrite", "mcp__claude_ai_Dropbox__upload_file", {"path": "/x.md", "mode": "overwrite", "content": "x"}, True)
    for verb in ("move", "delete", "rename", "copy", "restore", "update_file", "move_file", "delete_file"):
        guard("CONNECTOR BLOCK %s" % verb, "mcp__claude_ai_Dropbox__" + verb, {"from_path": "/a", "to_path": "/b", "path": "/a"}, True)
    guard("CONNECTOR BLOCK an unknown tool", "mcp__claude_ai_Dropbox__frobnicate", {"path": "/a"}, True)
    guard("CONNECTOR: non-Dropbox MCP tool untouched", "mcp__claude_ai_Gmail__search_threads", {"query": "x"}, False)

    # ---- voice
    def voice(label, content, path, expect_block):
        _, out, _ = run_hook("voice.py", dict(base, hook_event_name="PostToolUse", tool_name="Write", tool_input={"file_path": path, "content": content}), env)
        blocked = '"decision": "block"' in out
        case("voice: " + label, "voice.py", blocked == expect_block, ("blocked " if blocked else "clean ") + out[:90])
    md = str(brain / "wiki" / "page.md")
    voice("em dash", "This is good \u2014 really.", md, True)
    voice("US spelling", "The color of the street.", md, True)
    voice("double dash", "Wait -- what?", md, True)
    voice("double dash between words still caught", "It was fine--really.", md, True)
    voice("client--project folder in a Windows path with a space", "Saved to C:\\Users\\james\\Second Brain\\upn\\projects\\upn--kit-install\\NOW.md today.", md, False)
    voice("client--project folder in a plain relative path", "The job file is upn/projects/mohup--oman-aig/NOW.md now.", md, False)
    voice("clean British text", "The colour of the street, in the centre of town.", md, False)
    voice("code block ignored", "Fine.\n```\na \u2014 b\n```\n", md, False)
    voice("non-prose file ignored", "a \u2014 b", str(brain / "x.py"), False)

    # ---- proof
    jl(tp, [user("make the file"), tool_use("Write", {"file_path": str(job / "01 engine-room" / "working" / "a.md"), "content": "x"}), text("Done, the file is saved.")])
    _, out, _ = run_hook("proof.py", dict(base, hook_event_name="Stop"), env)
    case("proof: claim without a check", "proof.py", '"decision": "block"' in out, out[:90])
    jl(tp, [user("make the file"), tool_use("Write", {"file_path": str(job / "a.md"), "content": "x"}, 1), tool_use("Read", {"file_path": str(job / "a.md")}, 2), text("Done, the file is saved.")])
    _, out, _ = run_hook("proof.py", dict(base, hook_event_name="Stop"), env)
    case("proof: claim after a check", "proof.py", out == "", out[:90] or "(silent)")
    jl(tp, [user("hello"), text("Hello, I am done reading.")])
    _, out, _ = run_hook("proof.py", dict(base, hook_event_name="Stop"), env)
    case("proof: no change, no flag", "proof.py", out == "", out[:90] or "(silent)")

    # ---- right source
    edit_inp = {"file_path": str(job / "01 engine-room" / "working" / "draft.md"), "old_string": "a", "new_string": "b"}
    jl(tp, [user("edit the draft")])
    _, out, _ = run_hook("right_source.py", dict(base, hook_event_name="PreToolUse", tool_name="Edit", tool_input=edit_inp), env)
    case("right-source: edit without reading NOW", "right_source.py", "deny" in out and "NOW.md" in out, out[:110])
    jl(tp, [user("edit the draft"), tool_use("Read", {"file_path": str(job / "NOW.md")})])
    _, out, _ = run_hook("right_source.py", dict(base, hook_event_name="PreToolUse", tool_name="Edit", tool_input=edit_inp), env)
    case("right-source: edit after reading NOW", "right_source.py", out == "", out[:90] or "(silent)")
    _, out, _ = run_hook("right_source.py", dict(base, hook_event_name="PreToolUse", tool_name="Write", tool_input={"file_path": str(brain / "wiki" / "x.md"), "content": "x"}), env)
    case("right-source: wiki page is not a job folder", "right_source.py", out == "", out[:90] or "(silent)")

    # ---- catch
    _, out, _ = run_hook("catch.py", dict(base, hook_event_name="UserPromptSubmit", prompt="I told you not to use em dashes, from now on stop that"), env)
    case("catch: correction heard", "catch.py", "CATCH" in out and "rules.json" in out, out[:100])
    _, out, _ = run_hook("catch.py", dict(base, hook_event_name="PreToolUse", tool_name="Edit", tool_input=edit_inp), env)
    case("catch: other edit blocked until saved", "catch.py", "deny" in out, out[:100])
    _, out, _ = run_hook("catch.py", dict(base, hook_event_name="PreToolUse", tool_name="Write", tool_input={"file_path": str(home / "rules.json"), "content": "{}"}), env)
    case("catch: saving the rule is allowed", "catch.py", out == "", out[:90] or "(silent)")
    _, out, _ = run_hook("catch.py", dict(base, hook_event_name="PreToolUse", tool_name="Edit", tool_input=edit_inp), env)
    case("catch: edits free again after the rule", "catch.py", out == "", out[:90] or "(silent)")
    _, out, _ = run_hook("catch.py", dict(base, hook_event_name="UserPromptSubmit", prompt="Can you write the summary for the Oman bid?"), env)
    case("catch: ordinary request ignored", "catch.py", out == "", out[:90] or "(silent)")
    (home / "rules.json").write_text(json.dumps({"rules": [{"id": "r1", "pattern": "\\bsynergy\\b", "flags": "i", "reason": "never say synergy"}]}), encoding="utf-8")
    _, out, _ = run_hook("voice.py", dict(base, hook_event_name="PostToolUse", tool_name="Write", tool_input={"file_path": md, "content": "Great synergy here."}), env)
    case("catch: taught rule enforced by voice check", "voice.py", "synergy" in out, out[:100])

    # ---- context
    def fill_entry(tokens):
        return {"type": "assistant", "message": {"usage": {"input_tokens": 10, "cache_read_input_tokens": tokens, "cache_creation_input_tokens": 0}, "content": [{"type": "text", "text": "ok"}]}}
    jl(tp, [user("work"), fill_entry(50000)])
    _, out, _ = run_hook("context.py", dict(base, hook_event_name="UserPromptSubmit", prompt="next"), env)
    case("context: 5% gauge only", "context.py", "5% full" in out and "CONTEXT" not in out, out[:110])
    jl(tp, [user("work"), fill_entry(160000)])
    _, out, _ = run_hook("context.py", dict(base, hook_event_name="UserPromptSubmit", prompt="next"), env)
    states = list((brain / "_state").glob("*.md"))
    case("context: 16% checkpoint saved", "context.py", "checkpoint saved" in out and any("Checkpoint" in s.read_text("utf-8") for s in states), out[:110])
    _, out, _ = run_hook("context.py", dict(base, hook_event_name="UserPromptSubmit", prompt="next"), env)
    case("context: checkpoint warned once", "context.py", "CONTEXT" not in out, out[:110])
    jl(tp, [user("work"), fill_entry(270000)])
    _, out, _ = run_hook("context.py", dict(base, hook_event_name="UserPromptSubmit", prompt="next"), env)
    st = "".join(s.read_text("utf-8") for s in (brain / "_state").glob("*.md"))
    case("context: 27% handover note + new conversation", "context.py", "start a new conversation" in out.lower() and "OPEN: next =" in st, out[:130])
    clock_ok = bool(re.search(r"time now \d\d:\d\d \(local\)", out)) and "never write a time you did not read" in out
    case("context: the clock on the gauge and in the handover text", "context.py", clock_ok, out[:130])
    case("context: OPEN line names the live thing first; the message just sent goes in it", "context.py",
         "FIRST, then" in out and "do not start it here" in out, out[:130])
    long_msg = "keep the purple header exactly as it is, " * 8 + "and send nothing"
    jl(tp, [user("first ask"), user(long_msg), fill_entry(270000)])
    _lib_flag = home / "sessions"
    for f in (_lib_flag.glob("*-warned.json") if _lib_flag.is_dir() else []):
        f.unlink()
    for s in (brain / "_state").glob("*.md"):
        s.unlink()
    _, out, _ = run_hook("context.py", dict(base, hook_event_name="UserPromptSubmit", prompt="now the footer"), env)
    st = "".join(s.read_text("utf-8") for s in (brain / "_state").glob("*.md"))
    case("context: last three messages kept word for word", "context.py",
         "last three (verbatim)" in st and long_msg in st and "> now the footer" in st and "> first ask" in st, st[-130:].replace("\n", " "))
    jl(tp, [user("hello")])
    _, out, _ = run_hook("context.py", dict(base, hook_event_name="UserPromptSubmit", prompt="next"), env)
    case("context: time given even before the first reply", "context.py", bool(re.search(r"Time now: \d\d:\d\d", out)), out[:110])

    # ---- closeout stop
    jl(tp, [user("write")] + [tool_use("Write", {"file_path": str(job / ("a%d.md" % i)), "content": "x"}, i) for i in range(1, 4)] + [text("ok")])
    _, out, _ = run_hook("closeout_stop.py", dict(base, hook_event_name="Stop"), env)
    case("close-out: offered after 3 saves", "closeout_stop.py", "CLOSE-OUT" in out, out[:110])
    _, out, _ = run_hook("closeout_stop.py", dict(base, hook_event_name="Stop"), env)
    case("close-out: offered only once", "closeout_stop.py", out == "", out[:90] or "(silent)")

    # ---- routing
    _, out, _ = run_hook("routing.py", dict(base, hook_event_name="PreToolUse", tool_name="Agent", tool_input={"subagent_type": "Explore", "prompt": "find"}), env)
    case("routing: Explore goes to haiku", "routing.py", '"model": "haiku"' in out, out[:110])
    _, out, _ = run_hook("routing.py", dict(base, hook_event_name="PreToolUse", tool_name="Agent", tool_input={"subagent_type": "Explore", "model": "opus", "prompt": "find"}), env)
    case("routing: a model named by the person wins", "routing.py", out == "", out[:90] or "(silent)")

    # ---- index, look-first, search
    r = subprocess.run([PY, str(HERE / "brainsearch" / "index.py")], capture_output=True, text=True, encoding="utf-8", env=env)
    case("brain-search: index builds", "index.py", r.returncode == 0 and "Indexed" in r.stdout, r.stdout.strip()[:100] + r.stderr.strip()[:100])
    r = subprocess.run([PY, str(HERE / "brainsearch" / "search.py"), "Oman tender"], capture_output=True, text=True, encoding="utf-8", env=env)
    case("brain-search: search finds the wiki + NOW", "search.py", "oman.md" in r.stdout and "NOW.md" in r.stdout, r.stdout.strip()[:120].replace("\n", " "))
    r = subprocess.run([PY, str(HERE / "brainsearch" / "search.py"), "gulf bid"], capture_output=True, text=True, encoding="utf-8", env=env)
    case("brain-search: frontmatter alias finds it", "search.py", "oman.md" in r.stdout, r.stdout.strip()[:100].replace("\n", " "))
    _, out, _ = run_hook("brainsearch/lookfirst.py", dict(base, hook_event_name="UserPromptSubmit", prompt="what did we decide about the Oman tender?"), env)
    case("look-first: past question gets hits", "lookfirst.py", "LOOK FIRST" in out, out[:110])
    _, out, _ = run_hook("brainsearch/lookfirst.py", dict(base, hook_event_name="UserPromptSubmit", prompt="write me a new paragraph"), env)
    case("look-first: ordinary request silent", "lookfirst.py", out == "", out[:90] or "(silent)")

    # ---- doctor + session start
    r = subprocess.run([PY, str(HERE / "doctor.py")], capture_output=True, text=True, encoding="utf-8", env=env)
    case("doctor: two indexes + dead path + em dash", "doctor.py", r.returncode == 0 and "two indexes" in r.stdout and "gone" in r.stdout and "em dash" in r.stdout, r.stdout.strip()[:140].replace("\n", " | "))
    orphan = [l for l in r.stdout.splitlines() if "not in the index" in l]
    case("doctor: a fact listed in a hub is not an orphan", "doctor.py", orphan and "bids-pre-2021-attribution" not in orphan[0] and "hub-bids" not in orphan[0], (orphan or ["(no orphan line)"])[0][:140])
    case("doctor: a file in no index and no hub is still flagged", "doctor.py", orphan and "stray-fact.md" in orphan[0], (orphan or ["(no orphan line)"])[0][:140])
    sample = ('"HostName","TaskName","Next Run Time","Status","Logon Mode","Last Run Time","Last Result"\n'
              '"PC","\\Brain Mirror","%s","Ready","Interactive only","%s","%s"\n')
    probe = "import sys, time, doctor; ts, res = doctor.parse_task_csv(sys.stdin.read()); print(round((time.time() - ts) / 86400) if ts else None, res, res in doctor.TASK_OK)"
    recent = time.strftime("%d/%m/%Y %H:%M:%S", time.localtime(time.time() - 2 * 86400))
    r = subprocess.run([PY, "-c", probe], input=sample % ("N/A", recent, "1"), capture_output=True, text=True, cwd=str(HERE), env=env)
    case("doctor: mirror task read from schtasks csv (day-first date, robocopy 1 is fine)", "doctor.parse_task_csv", r.stdout.split() == ["2", "1", "True"], (r.stdout + r.stderr).strip()[:120])
    r = subprocess.run([PY, "-c", probe], input=sample % ("N/A", "30/11/1999 00:00:00", "267011"), capture_output=True, text=True, cwd=str(HERE), env=env)
    case("doctor: mirror task that never ran reads as long ago", "doctor.parse_task_csv", r.stdout.split()[0].isdigit() and int(r.stdout.split()[0]) > 8, (r.stdout + r.stderr).strip()[:120])
    (brain / "_state" / "2026-10-20-oldhand.md").write_text("# Old job\nOPEN: next = send the fee table\n- a fact\n", encoding="utf-8")
    _, out, _ = run_hook("session_start.py", dict(base, hook_event_name="SessionStart", source="startup", cwd=str(job)), env)
    ok = "JOB IN HAND" in out and "check the fee table" in out and "HANDOVER IS WAITING" in out and "DOCTOR" in out
    case("session-start: NOW + handover + doctor", "session_start.py", ok, out[:130])
    taken = "TAKEN:" in (brain / "_state" / "2026-10-20-oldhand.md").read_text("utf-8")
    case("session-start: handover offered once (marked TAKEN)", "session_start.py", taken, "TAKEN" if taken else "not marked")
    case("session-start: shim + kit_root written", "session_start.py", (home / "run-nightly.py").exists() and json.loads((home / "config.json").read_text("utf-8")).get("kit_root"), str(home / "run-nightly.py"))

    # ---- nightly
    r = subprocess.run([PY, str(HERE / "nightly.py"), "storage"], capture_output=True, text=True, encoding="utf-8", env=env)
    sfile = list((home / "storage").glob("*.md"))
    body = sfile[0].read_text("utf-8") if sfile else ""
    case("nightly storage: index of Dropbox job folders", "nightly.py storage", "10350 MOHUP Oman AIG" in body and "pdf 1" in body, r.stdout.strip()[:100])
    case("nightly storage: contents never read", "nightly.py storage", "x" not in body.split("tender.pdf")[-1][:0] and "tender.pdf" not in body, "file names are not listed")
    today = time.strftime("%Y-%m-%d")
    ts = time.strftime("%Y-%m-%dT%H:%M:%S%z") or ""
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
    proj = tmp / "fake-home" / ".claude" / "projects" / "p1"
    proj.mkdir(parents=True)
    conv = [{"type": "user", "timestamp": stamp, "message": {"content": "Please find the fee table for the Oman tender and check the totals add up " * 3}},
            {"type": "assistant", "timestamp": stamp, "message": {"content": [{"type": "text", "text": "I opened the fee table and the totals add up to the quoted fee. " * 3}]}}]
    jl(proj / "abcd1234-0000.jsonl", conv)
    cfg2 = json.loads((home / "config.json").read_text("utf-8")); cfg2["transcript_dirs"] = [str(proj)]
    (home / "config.json").write_text(json.dumps(cfg2), encoding="utf-8")
    r = subprocess.run([PY, str(HERE / "nightly.py"), "atoms", today], capture_output=True, text=True, encoding="utf-8", env=env)
    afile = home / "atoms" / ("%s.md" % today)
    abody = afile.read_text("utf-8") if afile.exists() else ""
    model = "(no model)" not in abody
    case("nightly atoms: line written for the conversation", "nightly.py atoms", "abcd1234" in abody, r.stdout.strip()[:90] + (" [model call ran]" if model else " [fallback: (no model)]"))
    subprocess.run([PY, str(HERE / "brainsearch" / "index.py"), "--quiet"], env=env)
    r = subprocess.run([PY, str(HERE / "brainsearch" / "search.py"), "fee table totals"], capture_output=True, text=True, encoding="utf-8", env=env)
    case("nightly atoms: fed into brain-search", "search.py", "atoms" in r.stdout, r.stdout.strip()[:100].replace("\n", " "))
    r = subprocess.run([PY, str(HERE / "nightly.py"), "summaries"], capture_output=True, text=True, encoding="utf-8", env=env)
    case("nightly summaries: runs, fallback safe", "nightly.py summaries", r.returncode == 0 and "summaries" in r.stdout, r.stdout.strip()[:100])
    # night save in a real git repo
    if shutil.which("git"):
        subprocess.run(["git", "init", "-q", str(brain)], capture_output=True)
        (brain / "_state" / ("%s-abcd1234.md" % today)).write_text("# Oman AIG fee table checked\nOPEN: next = send\n", encoding="utf-8")
        r = subprocess.run([PY, str(HERE / "nightly.py"), "save", today], capture_output=True, text=True, encoding="utf-8", env=env)
        log = subprocess.run(["git", "-C", str(brain), "log", "--oneline"], capture_output=True, text=True).stdout
        nowtxt = (job / "NOW.md").read_text("utf-8")
        case("nightly save: commit + NIGHT LOG, no push", "nightly.py save", "Night save" in log and "NIGHT LOG" in nowtxt, r.stdout.strip()[:100] + " | " + log.strip()[:50])
        pushed = subprocess.run(["git", "-C", str(brain), "remote"], capture_output=True, text=True).stdout.strip()
        case("nightly save: nothing pushed (no remote touched)", "git remote", pushed == "", "no remote configured")
    else:
        case("nightly save", "git", False, "git is not installed")

    # ---- job start
    r = subprocess.run([PY, str(HERE.parent / "skills" / "job-start" / "scripts" / "jobstart.py"), "--brain", str(brain), "--number", "10360", "--client", "WB", "--project", "Albania Tourism", "--dropbox", str(dropbox / "10360 WB Albania")],
                       capture_output=True, text=True, encoding="utf-8", env=env)
    ok = (brain / "upn" / "projects" / "wb--albania-tourism" / "NOW.md").exists() and "10360" in (brain / "upn" / "PROJECT_MAP.md").read_text("utf-8") and "10360" in (brain / "upn" / "job-paths.json").read_text("utf-8")
    case("job-start: folder, NOW, map row, path recorded", "jobstart.py", ok, r.stdout.strip()[:100].replace("\n", " | "))
    r = subprocess.run([PY, str(HERE.parent / "skills" / "job-start" / "scripts" / "jobstart.py"), "--brain", str(brain), "--number", "10360", "--client", "WB", "--project", "Albania Tourism"], capture_output=True, text=True, encoding="utf-8", env=env)
    case("job-start: refuses to overwrite", "jobstart.py", "STOP" in r.stdout, r.stdout.strip()[:80])

    # ---- the Dropbox copy of the brain: the mirror keeps working, and a second computer stays out of the way
    cfg_main = json.loads((home / "config.json").read_text("utf-8"))
    mirror = tmp / "UrbanPlaceNetwork Dropbox" / "Jeremy Salmon" / "second-brain-mirror"
    (mirror / "wiki").mkdir(parents=True)
    (mirror / "wiki" / "index.md").write_text("# mirrored index\n", encoding="utf-8")
    (mirror / "_MIRROR-HOLD.txt").write_text("held", encoding="utf-8")
    (home / "config.json").write_text(json.dumps(dict(cfg_main, allow=[str(mirror)])), encoding="utf-8")
    guard("MIRROR: edit an existing file inside the allowed mirror folder", "Edit", {"file_path": str(mirror / "wiki" / "index.md"), "old_string": "a", "new_string": "b"}, False)
    guard("MIRROR: robocopy /MIR brain to the mirror (the scheduled copy)", "PowerShell", {"command": 'robocopy "%s" "%s" /MIR /R:1 /W:1' % (brain, mirror)}, False)
    guard("MIRROR: robocopy the mirror back to the brain (pull back)", "PowerShell", {"command": 'robocopy "%s" "%s" /E' % (mirror, brain)}, False)
    guard("MIRROR: running the mirror script does not trip the guard", "PowerShell", {"command": '& "%s\\_context\\dropbox-mirror\\sync-to-dropbox.ps1"' % brain}, False)
    guard("MIRROR: robocopy /MIR into ANOTHER Dropbox folder is still blocked", "PowerShell", {"command": 'robocopy "%s" "%s" /MIR' % (brain, dropbox / "10350 MOHUP Oman AIG")}, True)
    guard("MIRROR: server files stay protected", "Edit", {"file_path": existing, "old_string": "a", "new_string": "b"}, True)
    (home / "config.json").write_text(json.dumps(cfg_main), encoding="utf-8")
    # a brain opened FROM a Dropbox path (the person's other computer)
    dbrain = tmp / "UrbanPlaceNetwork Dropbox" / "James Rayner" / "Second Brain"
    for d in (dbrain / "wiki", dbrain / "upn" / "projects" / "x--y", dbrain / "20. RAW"):
        d.mkdir(parents=True)
    (dbrain / "CLAUDE.md").write_text("# Brain\n", encoding="utf-8")
    (dbrain / "wiki" / "page.md").write_text("# Page\n", encoding="utf-8")
    (dbrain / "wiki" / "index.md").write_text("# Index\n", encoding="utf-8")
    (dbrain / "upn" / "projects" / "x--y" / "NOW.md").write_text("# NOW: x\n", encoding="utf-8")
    (dbrain / "20. RAW" / "src.pdf").write_text("raw", encoding="utf-8")
    cfg_db = dict(cfg_main, brain=str(dbrain), memory_dirs=[str(mem)], role="second")
    (home / "config.json").write_text(json.dumps(cfg_db), encoding="utf-8")
    base_db = dict(base, cwd=str(dbrain), session_id="selftest-dropbox-brain")

    def guard_db(label, tool, inp, expect_deny):
        _, out, _ = run_hook("guards.py", dict(base_db, hook_event_name="PreToolUse", tool_name=tool, tool_input=inp), env)
        denied = '"permissionDecision": "deny"' in out
        case("guards: " + label, "guards.py", denied == expect_deny, ("denied" if denied else "allowed") + " " + out[:70])
    guard_db("DROPBOX BRAIN: edit an existing wiki page", "Edit", {"file_path": str(dbrain / "wiki" / "page.md"), "old_string": "a", "new_string": "b"}, False)
    guard_db("DROPBOX BRAIN: Write over an existing file in the brain", "Write", {"file_path": str(dbrain / "wiki" / "index.md"), "content": "x"}, False)
    guard_db("DROPBOX BRAIN: shell redirect over a brain file", "PowerShell", {"command": 'Set-Content "%s" "x"' % (dbrain / "wiki" / "page.md")}, False)
    guard_db("DROPBOX BRAIN: 20. RAW inside it stays read-only", "Write", {"file_path": str(dbrain / "20. RAW" / "new.txt"), "content": "x"}, True)
    guard_db("DROPBOX BRAIN: Remove-Item in 20. RAW still blocked", "PowerShell", {"command": 'Remove-Item "%s"' % (dbrain / "20. RAW" / "src.pdf")}, True)
    guard_db("DROPBOX BRAIN: server files outside the brain still protected", "Edit", {"file_path": existing, "old_string": "a", "new_string": "b"}, True)
    guard_db("DROPBOX BRAIN: a NEW server file is still allowed", "Write", {"file_path": str(jobd / "Issued" / "from the dropbox brain.md"), "content": "x"}, False)
    # role second: no git, no night notes, state and index outside Dropbox
    r = subprocess.run([PY, str(HERE / "nightly.py"), "save", today], capture_output=True, text=True, encoding="utf-8", env=env)
    case("second machine: night save skipped, no .git created", "nightly.py save", "skipped" in r.stdout and not (dbrain / ".git").exists(), r.stdout.strip()[:100])
    r = subprocess.run([PY, str(HERE / "nightly.py"), "atoms", today], capture_output=True, text=True, encoding="utf-8", env=env)
    case("second machine: atoms skipped", "nightly.py atoms", "skipped" in r.stdout, r.stdout.strip()[:100])
    r = subprocess.run([PY, str(HERE / "register_tasks.py")], capture_output=True, text=True, encoding="utf-8", env=env)
    case("second machine: tasks not registered", "register_tasks.py", "Not registering" in r.stdout, r.stdout.strip()[:100])
    jl(tp, [user("work"), fill_entry(160000)])
    before = set(p.name for p in (dbrain.glob("**/*")))
    _, out, _ = run_hook("context.py", dict(base_db, transcript_path=str(tp), hook_event_name="UserPromptSubmit", prompt="next"), env)
    after = set(p.name for p in (dbrain.glob("**/*")))
    case("second machine: checkpoint written outside the Dropbox brain", "context.py", (home / "state").is_dir() and any((home / "state").glob("*.md")) and before == after, "state in %s; brain unchanged: %s" % (home / "state", before == after))
    r = subprocess.run([PY, str(HERE / "brainsearch" / "index.py"), "--full"], capture_output=True, text=True, encoding="utf-8", env=env)
    case("second machine: search index lives in the kit folder, not Dropbox", "index.py", (home / "brain.db").exists() and not list(dbrain.glob("**/brain.db")), r.stdout.strip()[:100])
    _, out, _ = run_hook("session_start.py", dict(base_db, hook_event_name="SessionStart", source="startup"), env)
    case("second machine: session start works in the Dropbox brain", "session_start.py", "RECENT JOBS" in out and "x--y" in out and not list(dbrain.glob("**/_state")), out[:100])  # v1.2.0: opened at the root, no job is loaded (gap 3)
    (home / "config.json").write_text(json.dumps(cfg_main), encoding="utf-8")
    v12a_cases(tmp, brain, home, env, base, job)

    # ======== v1.2.0 part B: LATEST in the job's NOW file, the re-read check, two doctor checks ========
    (home / "config.json").write_text(json.dumps(cfg_main), encoding="utf-8")
    # gap 4: latest.py copies this conversation's notes into the job's NOW.md, one section, replaced in place
    sid_l = "latestab-0001"
    notes = brain / "_state" / ("%s-latestab.md" % today)
    notes.write_text("# Oman fee table checked\nOPEN: next = send the table to Jeremy\n- fee totals add up [verified]\n- old fact\n", encoding="utf-8")
    base_l = dict(base, session_id=sid_l, cwd=str(job), transcript_path=str(tmp / "latest.jsonl"))
    jl(tmp / "latest.jsonl", [user("check the fees")])
    run_hook("latest.py", dict(base_l, hook_event_name="PostToolUse", tool_name="Write", tool_input={"file_path": str(notes), "content": "x"}), env)
    nt = (job / "NOW.md").read_text("utf-8")
    ok = nt.count("## LATEST (auto") == 1 and "Oman fee table checked" in nt and "send the table to Jeremy" in nt and nt.find("## LATEST") < nt.find("## next")
    case("latest: notes copied into the NOW of the folder opened", "latest.py", ok, nt[:120].replace("\n", " | "))
    notes.write_text("# Oman fee table sent\nOPEN: next = wait for Jeremy\n- table sent to Jeremy [verified]\n", encoding="utf-8")
    run_hook("latest.py", dict(base_l, hook_event_name="PostToolUse", tool_name="Bash",
                               tool_input={"command": "cat > \"%s\" <<'X'\n...\nX" % notes}), env)
    nt = (job / "NOW.md").read_text("utf-8")
    ok = nt.count("## LATEST (auto") == 1 and "table sent to Jeremy" in nt and "old fact" not in nt and "check the fee table before Friday" in nt
    case("latest: replaced in place, never added twice (shell write)", "latest.py", ok, nt[:120].replace("\n", " | "))
    before = (job / "NOW.md").read_text("utf-8")
    run_hook("latest.py", dict(base_l, hook_event_name="PostToolUse", tool_name="Write", tool_input={"file_path": str(job / "draft.md"), "content": "x"}), env)
    other = brain / "_state" / ("%s-someone.md" % today)
    other.write_text("# Another conversation\n- not mine\n", encoding="utf-8")
    run_hook("latest.py", dict(base_l, hook_event_name="PostToolUse", tool_name="Write", tool_input={"file_path": str(other), "content": "x"}), env)
    case("latest: other files and other conversations' notes leave NOW alone", "latest.py", (job / "NOW.md").read_text("utf-8") == before, "unchanged" if (job / "NOW.md").read_text("utf-8") == before else "changed")
    job2 = brain / "upn" / "projects" / "wb--albania-tourism"
    jl(tmp / "latest.jsonl", [user("albania"), tool_use("Write", {"file_path": str(job2 / "notes" / "scope.md"), "content": "x"})])
    run_hook("latest.py", dict(base_l, cwd=str(brain), hook_event_name="PostToolUse", tool_name="Edit", tool_input={"file_path": str(notes), "old_string": "a", "new_string": "b"}), env)
    n2 = (job2 / "NOW.md").read_text("utf-8")
    case("latest: opened at the root, the job comes from the files written", "latest.py", "## LATEST (auto" in n2 and "Oman fee table sent" in n2, n2[:120].replace("\n", " | "))
    rootnow = brain / "NOW.md"
    case("latest: nothing written at the brain root", "latest.py", not rootnow.exists(), "no root NOW.md")

    # gap 5: guards.py refuses a full re-read of a big unchanged file
    sid_r = "rereadab-0001"
    big = job / "01 engine-room" / "working" / "tender.md"
    big.write_text("tender line\n" * 4000, encoding="utf-8")
    small = job / "01 engine-room" / "working" / "short.md"
    small.write_text("short\n", encoding="utf-8")

    def rd(label, inp, expect_deny, event="PreToolUse"):
        _, out, _ = run_hook("guards.py", dict(base, session_id=sid_r, hook_event_name=event, tool_name="Read", tool_input=inp), env)
        denied = '"permissionDecision": "deny"' in out
        case("re-read: " + label, "guards.py", denied == expect_deny, ("denied " if denied else "allowed ") + out[:90])
        return out
    rd("first full read of a big file", {"file_path": str(big)}, False)
    out = rd("second full read refused", {"file_path": str(big)}, True)
    case("re-read: the refusal says what to do instead", "guards.py", "ALREADY READ" in out and "offset and limit" in out, out[:120])
    rd("a line range is let through", {"file_path": str(big), "offset": 100, "limit": 50}, False)
    rd("a small file read twice is fine", {"file_path": str(small)}, False)
    rd("a small file, second time", {"file_path": str(small)}, False)
    big.write_text("tender line changed\n" * 4000, encoding="utf-8")
    rd("a big file that changed since is let through", {"file_path": str(big)}, False)
    rd("and refused again once read unchanged", {"file_path": str(big)}, True)
    run_hook("guards.py", dict(base, session_id=sid_r, hook_event_name="SessionStart", source="compact"), env)
    rd("after a compaction the file can be read again", {"file_path": str(big)}, False)
    _, out, _ = run_hook("guards.py", dict(base, session_id=sid_r, agent_id="sub1", hook_event_name="PreToolUse", tool_name="Read", tool_input={"file_path": str(big)}), env)
    case("re-read: a subagent has its own list", "guards.py", out == "", out[:90] or "(silent)")

    # gap 7: doctor warns on a NOW file grown too long; the LATEST section does not count
    longjob = brain / "upn" / "projects" / "long--job"
    longjob.mkdir(parents=True)
    (longjob / "NOW.md").write_text("# NOW: long job\n" + "".join("- settled point %d\n" % i for i in range(45)) + "\n## NIGHT LOG\n- 2026-11-04: x\n", encoding="utf-8")
    okjob = brain / "upn" / "projects" / "short--job"
    okjob.mkdir(parents=True)
    (okjob / "NOW.md").write_text("# NOW: short job\n## LATEST (auto, from conversation x)\n" + "".join("- fact %d\n" % i for i in range(20)) +
                                  "\n## next\n" + "".join("- step %d\n" % i for i in range(30)) + "\n## NIGHT LOG\n" + "".join("- night %d\n" % i for i in range(20)), encoding="utf-8")
    r = subprocess.run([PY, str(HERE / "doctor.py")], capture_output=True, text=True, encoding="utf-8", env=env)
    amber = [l for l in r.stdout.splitlines() if l.startswith("AMBER") and "hand-written lines" in l]
    case("doctor: a NOW file past 40 hand-written lines is warned", "doctor.py", any("long--job" in l for l in amber), (amber or ["(no warning)"])[0][:140])
    case("doctor: LATEST and NIGHT LOG lines are not counted", "doctor.py", not any("short--job" in l for l in amber), "short--job not warned" if not any("short--job" in l for l in amber) else "warned")

    # gap 8: doctor goes red on new tooling files the night save will not commit, from nightly.py's own TEXT list
    if (brain / ".git").exists():
        tools = brain / "_context" / "tools"
        tools.mkdir(parents=True, exist_ok=True)
        (tools / "remind.vbs").write_text("MsgBox 1\n", encoding="utf-8")
        (tools / "helper.py").write_text("print(1)\n", encoding="utf-8")
        r = subprocess.run([PY, str(HERE / "doctor.py")], capture_output=True, text=True, encoding="utf-8", env=env)
        red = [l for l in r.stdout.splitlines() if "night save will not commit" in l]
        case("doctor: an untracked script the night save leaves out is red", "doctor.py", red and "remind.vbs" in red[0], (red or ["(no red line)"])[0][:140])
        case("doctor: a type the night save takes is not flagged", "doctor.py", red and "helper.py" not in red[0], (red or ["(no red line)"])[0][:140])
        (tools / "remind.vbs").unlink()
    else:
        case("doctor: untracked tooling", "git", False, "git is not installed")
    fake = tmp / "nightly-copy.py"
    fake.write_text('BIG = 10\nTEXT = {".md", ".VBS"}\nNEVER_COMMIT = ("20. RAW/",)\n', encoding="utf-8")
    probe = "import sys, doctor; t, b, n = doctor.night_save_rules(sys.argv[1]); print(sorted(t), b, n)"
    r = subprocess.run([PY, "-c", probe, str(fake)], capture_output=True, text=True, cwd=str(HERE), env=env)
    case("doctor: the type list is read from nightly.py, not a copy", "doctor.night_save_rules", r.stdout.strip() == "['.md', '.vbs'] 10 ('20. RAW/',)", (r.stdout + r.stderr).strip()[:120])
    r = subprocess.run([PY, "-c", "import doctor, nightly; t, b, n = doctor.night_save_rules(); print(t == {e.lower() for e in nightly.TEXT} and b == nightly.BIG)"],
                       capture_output=True, text=True, cwd=str(HERE), env=env)
    case("doctor: reads the real nightly.py list as it stands", "doctor.night_save_rules", r.stdout.strip() == "True", (r.stdout + r.stderr).strip()[:120])
    # ======== end of v1.2.0 part B ========
    v13b_cases(tmp, brain, home, env, base, job, mem, cfg_main)

    # ======== v1.3.0 part A: guards, key scan, routing ========
    v13a_cases(tmp, env)
    # ======== end of v1.3.0 part A ========

    # ======== v1.3.0 part C: mirror log, held-file warning, repeats, search guard ========
    v13c_cases(tmp, env)
    # ======== end of v1.3.0 part C ========

    fails = [x for x in RESULTS if not x[2]]
    print("\n%d cases, %d passed, %d failed" % (len(RESULTS), len(RESULTS) - len(fails), len(fails)))
    if keep:
        print("kept: " + str(tmp))
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    return 1 if fails else 0


# ---------------------------------------------------------------- v1.3.0 part B: doctor, proof, memory nudge and night notes (Jeremy's audit of 18 Dec)
def v13b_cases(tmp, brain, home, env, base, job, mem, cfg_main):
    h = tmp / "home13"
    h.mkdir()
    env13 = dict(env, UPN_KIT_HOME=str(h))

    def cfg_to(d, raw=None):
        (h / "config.json").write_bytes(raw if raw is not None else json.dumps(d).encode("utf-8"))

    def doctor(e=None, cwd=None):
        r = subprocess.run([PY, str(HERE / "doctor.py")], capture_output=True, text=True, encoding="utf-8", env=e or env13, cwd=str(cwd or tmp))
        return r.stdout

    # 1. the installed plugin is older than the kit clone: AMBER with the two update lines
    inst = tmp / "installed-plugin" / "upn-kit"
    (inst / ".claude-plugin").mkdir(parents=True)
    clone = tmp / "fake-clone"
    (clone / "upn-marketplace" / "plugins" / "upn-kit" / ".claude-plugin").mkdir(parents=True)

    def versions(installed, cloned):
        (inst / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "upn-kit", "version": installed}), encoding="utf-8")
        (clone / "upn-marketplace" / "plugins" / "upn-kit" / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "upn-kit", "version": cloned}), encoding="utf-8")
    cfg13 = dict(cfg_main, kit_clone=str(clone), mirror_task=None)
    cfg_to(cfg13)
    envv = dict(env13, CLAUDE_PLUGIN_ROOT=str(inst))
    versions("1.2.0", "1.3.0")
    out = doctor(envv)
    amber = [l for l in out.splitlines() if l.startswith("AMBER") and "installed kit" in l]
    ok = bool(amber) and "1.2.0" in amber[0] and "1.3.0" in amber[0] and "claude plugin marketplace update upn-marketplace" in amber[0] and "claude plugin update upn-kit@upn-marketplace" in amber[0]
    case("v13 doctor: installed kit older than the clone is AMBER with both update lines", "doctor.py", ok, (amber or ["(no amber line)"])[0][:150])
    versions("1.3.0", "1.3.0")
    out = doctor(envv)
    case("v13 doctor: same version, no update line", "doctor.py", "installed kit" not in out, "silent on versions" if "installed kit" not in out else out[:100])
    versions("1.10.0", "1.9.0")
    out = doctor(envv)
    case("v13 doctor: 1.10.0 is newer than 1.9.0 (numbers, not text)", "doctor.py", "installed kit" not in out, "silent on versions" if "installed kit" not in out else out[:100])
    versions("1.2.0", "1.3.0")
    _, out, _ = run_hook("session_start.py", dict(base, hook_event_name="SessionStart", source="startup", cwd=str(job)), envv)
    case("v13 session start: the AMBER update line is shown to the person", "session_start.py", "installed kit is 1.2.0" in out and "systemMessage" in out, out[-170:])

    # 1b. the mirror task's last result is a crash code (negative): RED, "the copy crashed"
    sample = ('"HostName","TaskName","Next Run Time","Status","Logon Mode","Last Run Time","Last Result"\n'
              '"PC","\\second-brain mirror push","N/A","Ready","Interactive only","%s","%s"\n')
    recent = time.strftime("%d/%m/%Y %H:%M:%S", time.localtime(time.time() - 86400))
    probe = "import sys, doctor; print(' | '.join(doctor.mirror_task_lines('second-brain mirror push', sys.stdin.read())) or 'NOLINE')"
    for res, want in (("-1073741502", True), ("4294967295", True), ("0", False), ("1", False), ("267009", False)):
        r = subprocess.run([PY, "-c", probe], input=sample % (recent, res), capture_output=True, text=True, cwd=str(HERE), env=env13)
        line = r.stdout.strip()
        good = (line.startswith("RED") and "crashed" in line and res in line) if want else (line == "NOLINE")
        case("v13 doctor: mirror last result %s is %s" % (res, "RED, the copy crashed" if want else "fine"), "doctor.mirror_task_lines", good, (line or r.stderr.strip())[:130])

    # 2. config.json: a BOM is fine; a file that cannot be read is RED, in the doctor and at session start, and is never overwritten
    cfg_to(None, b"\xef\xbb\xbf" + json.dumps(cfg_main).encode("utf-8"))
    r = subprocess.run([PY, "-c", "import _lib; print(_lib.load_config().get('brain'))"], capture_output=True, text=True, cwd=str(HERE), env=env13)
    case("v13 config: a file that starts with a BOM still reads", "_lib.load_config", r.stdout.strip() == str(brain), (r.stdout + r.stderr).strip()[:120])
    out = doctor()
    case("v13 config: with a BOM the doctor still sees the brain and memory", "doctor.py", "two indexes" in out and "config.json" not in out, out.strip()[:120].replace("\n", " | "))
    bad = b'{"brain": "C:\\Users\\x\\second-brain", "memory_dirs": [ "a" ,, ]}'
    cfg_to(None, bad)
    out = doctor()
    reds = [l for l in out.splitlines() if l.startswith("RED") and "config.json" in l and "cannot be read" in l]
    case("v13 config: a config.json that cannot be read is a RED line", "doctor.py", bool(reds), (reds or ["(silence)"])[0][:150])
    _, out, _ = run_hook("session_start.py", dict(base, hook_event_name="SessionStart", source="startup", cwd=str(job)), env13)
    case("v13 config: session start says so, not silence", "session_start.py", "config.json" in out and "cannot be read" in out and "systemMessage" in out, out[-170:])
    case("v13 config: session start leaves the unreadable file as it was", "session_start.py", (h / "config.json").read_bytes() == bad, (h / "config.json").read_text("utf-8", "replace")[:80])

    # 2b. no NOW.md at all: one plain line, never red; a brain with job files says nothing
    empty = tmp / "Empty Brain"
    (empty / "wiki").mkdir(parents=True)
    (empty / "CLAUDE.md").write_text("# Brain\n", encoding="utf-8")
    cfg_to(dict(cfg_main, brain=str(empty), kit_clone=None))
    out = doctor(cwd=empty)
    line = [l for l in out.splitlines() if "NOW.md" in l and "/job-start" in l]
    case("v13 doctor: no NOW.md job files is one plain line, never red", "doctor.py", len(line) == 1 and line[0] == "no NOW.md job files yet; /job-start makes one", (line or ["(no line)"])[0])
    _, out, _ = run_hook("session_start.py", dict(base, hook_event_name="SessionStart", source="startup", cwd=str(empty)), env13)
    case("v13 session start: the same plain line, not under DOCTOR faults", "session_start.py", "no NOW.md job files yet; /job-start makes one" in out and "RED: no NOW" not in out, out[-170:])
    cfg_to(cfg_main)
    out = doctor()
    case("v13 doctor: a brain with job files does not say it", "doctor.py", "no NOW.md job files" not in out, "silent")

    # 3. memory nudge after a write to a MEMORY.md past about 10,000 bytes
    m13 = tmp / "m13"
    m13.mkdir()
    cfg_to(dict(cfg_main, memory_dirs=[str(m13)]))
    idx = m13 / "MEMORY.md"

    def wrote(path, sid):
        return run_hook("voice.py", {"session_id": sid, "cwd": str(brain), "hook_event_name": "PostToolUse", "tool_name": "Edit",
                                     "tool_input": {"file_path": str(path), "old_string": "a", "new_string": "b"}}, env13)[1]
    idx.write_text("# Memory\n" + "".join("- [Fact %03d](f%03d.md): a line about something we decided\n" % (i, i) for i in range(60)), encoding="utf-8")
    out = wrote(idx, "nudge-small")
    case("v13 memory nudge: a small index is silent", "voice.py", out == "" and idx.stat().st_size < 10000, "%d bytes, %s" % (idx.stat().st_size, out[:60] or "(silent)"))
    idx.write_text("# Memory\n" + "".join("- [Fact %03d](f%03d.md): a line about something we decided\n" % (i, i) for i in range(200)), encoding="utf-8")
    out = wrote(idx, "nudge-big")
    case("v13 memory nudge: past 10,000 bytes, one line to fold into topic files", "voice.py", "additionalContext" in out and "MEMORY INDEX" in out and "topic files" in out and out.count("\n") <= 1, "%d bytes: %s" % (idx.stat().st_size, out[:110]))
    out = wrote(idx, "nudge-big")
    case("v13 memory nudge: said once per session unless the index grows", "voice.py", out == "", out[:80] or "(silent)")
    other = tmp / "elsewhere"
    other.mkdir()
    (other / "MEMORY.md").write_text("x" * 12000, encoding="utf-8")
    out = wrote(other / "MEMORY.md", "nudge-other")
    case("v13 memory nudge: a MEMORY.md outside the memory folder is left alone", "voice.py", out == "", out[:80] or "(silent)")

    # 4. proof: a done about a page, or a research answer, needs a check or an honest "not checked" line
    tp13 = tmp / "proof13.jsonl"

    def stop(entries):
        jl(tp13, entries)
        return run_hook("proof.py", dict(base, hook_event_name="Stop", transcript_path=str(tp13)), env13)[1]
    page = job / "01 engine-room" / "working" / "page13.html"
    out = stop([user("is the site up?"), text("Yes, the page is live and working.")])
    case("v13 proof: a page said to be live, nothing opened, is sent back", "proof.py", '"decision": "block"' in out and "page" in out, out[:110])
    out = stop([user("is the site up?"), tool_use("WebFetch", {"url": "https://example.org/"}), text("Yes, the page is live and working.")])
    case("v13 proof: the same after a fetch is fine", "proof.py", out == "", out[:80] or "(silent)")
    out = stop([user("is the site up?"), text("The page is live. Not checked: I did not open it.")])
    case("v13 proof: a page claim with an honest not-checked line is fine", "proof.py", out == "", out[:80] or "(silent)")
    out = stop([user("is the site up?"), text("I haven't checked whether the page is live yet.")])
    case("v13 proof: 'I haven't checked' is not a claim", "proof.py", out == "", out[:80] or "(silent)")
    out = stop([user("what is the fee?"), text("I checked and the fee of 4.2% is confirmed.")])
    case("v13 proof: a research answer called confirmed, nothing searched, is sent back", "proof.py", '"decision": "block"' in out and "searched" in out, out[:110])
    out = stop([user("what is the fee?"), tool_use("WebSearch", {"query": "fee"}), text("I checked and the fee of 4.2% is confirmed.")])
    case("v13 proof: the same after a web search is fine", "proof.py", out == "", out[:80] or "(silent)")
    out = stop([user("what is the fee?"), text("The fee looks like 4.2%. Not verified: that is from memory.")])
    case("v13 proof: an honest not-verified line on a research answer is fine", "proof.py", out == "", out[:80] or "(silent)")
    out = stop([user("make the page"), tool_use("Write", {"file_path": str(page), "content": "x"}), text("Done, the page is saved. Not checked: I have not reopened it.")])
    case("v13 proof: a change then 'done' with an honest not-checked line is fine", "proof.py", out == "", out[:80] or "(silent)")
    out = stop([user("make the page"), tool_use("Write", {"file_path": str(page), "content": "x"}), text("Done, the page is saved.")])
    case("v13 proof: a change then 'done' with no check is still sent back", "proof.py", '"decision": "block"' in out, out[:90])
    out = stop([user("who said?"), text("James confirmed the fee last week, and Jeremy checked the figures with him.")])
    case("v13 proof: a person in the notes confirming something is not Claude's claim", "proof.py", out == "", out[:80] or "(silent)")
    out = stop([user("how?"), text("Here is how a landing page is built and saved, step by step.")])
    case("v13 proof: talk about how a page is built is not a done", "proof.py", out == "", out[:80] or "(silent)")
    out = stop([user("hello"), text("The deadline is not confirmed yet, and the page is not done.")])
    case("v13 proof: negated words are not claims", "proof.py", out == "", out[:80] or "(silent)")

    # 5. night notes: a rule corrected twice or more this week is listed in the job's notes
    nb = tmp / "Night Brain"
    nj = nb / "upn" / "projects" / "foo-bar"
    (nb / "_state").mkdir(parents=True)
    nj.mkdir(parents=True)
    (nb / "CLAUDE.md").write_text("# Brain\n", encoding="utf-8")
    (nj / "NOW.md").write_text("# NOW: foo bar\n\n## next\n- x\n", encoding="utf-8")
    day = "2026-12-02"
    (nb / "_state" / ("%s-night001.md" % day)).write_text("# Foo bar fee check\n", encoding="utf-8")
    rules = {"rules": [
        {"id": "a", "pattern": "colour grading", "flags": "i", "reason": "never say colour grading, say colour work", "said": "stop saying that", "added": "2026-11-30"},
        {"id": "b", "pattern": "Colour  grading", "flags": "i", "reason": "never say colour grading, say colour work", "said": "I told you", "added": "2026-12-02"},
        {"id": "c", "pattern": "single thing", "flags": "i", "reason": "taught once only", "said": "x", "added": "2026-12-02"},
        {"id": "d", "pattern": "old thing", "flags": "i", "reason": "taught twice long ago", "said": "x", "added": "2026-10-01"},
        {"id": "e", "pattern": "old thing", "flags": "i", "reason": "taught twice long ago", "said": "x", "added": "2026-10-02"},
        {"id": "f", "pattern": "dated list", "flags": "i", "reason": "repeated with a dates list", "said": "x", "added": "2026-11-29", "repeats": ["2026-12-01", "2026-12-02"]},
    ]}
    nh = tmp / "home13n"
    nh.mkdir()
    (nh / "config.json").write_text(json.dumps({"brain": str(nb), "memory_dirs": [], "role": "main"}), encoding="utf-8")
    (nh / "rules.json").write_text(json.dumps(rules), encoding="utf-8")
    envn = dict(env, UPN_KIT_HOME=str(nh))
    subprocess.run([PY, str(HERE / "nightly.py"), "save", day], capture_output=True, text=True, encoding="utf-8", env=envn)
    now = (nj / "NOW.md").read_text("utf-8")
    row = [l for l in now.splitlines() if "rules corrected twice or more" in l]
    ok = len(row) == 1 and "never say colour grading, say colour work (2x)" in row[0] and "repeated with a dates list (3x)" in row[0] and "taught once only" not in row[0] and "taught twice long ago" not in row[0]
    case("v13 night notes: rules corrected twice or more this week, one line in the job notes", "nightly.py save", ok, (row or ["(no line)"])[0][:150])
    subprocess.run([PY, str(HERE / "nightly.py"), "save", day], capture_output=True, text=True, encoding="utf-8", env=envn)
    now2 = (nj / "NOW.md").read_text("utf-8")
    case("v13 night notes: run twice, still one line", "nightly.py save", now2.count("rules corrected twice or more") == 1 and now2.count("Foo bar fee check") == 1, "%d rules lines" % now2.count("rules corrected twice or more"))
    (nh / "rules.json").write_text(json.dumps({"rules": rules["rules"][2:5]}), encoding="utf-8")
    (nj / "NOW.md").write_text("# NOW: foo bar\n\n## next\n- x\n", encoding="utf-8")
    subprocess.run([PY, str(HERE / "nightly.py"), "save", day], capture_output=True, text=True, encoding="utf-8", env=envn)
    case("v13 night notes: nothing repeated this week, no rules line", "nightly.py save", "rules corrected" not in (nj / "NOW.md").read_text("utf-8"), "no rules line")


# ---------------------------------------------------------------- v1.2.0 part A: gaps 1, 2, 3, 6, 9, 10 of the 5 Nov audit
def v12a_cases(tmp, brain, home, env, base, job):
    kit = HERE.parent.parent.parent.parent
    hits = home / "lookfirst-hits.log"

    def count():
        return len(hits.read_text("utf-8").splitlines()) if hits.exists() else 0

    # gap 2: one machine-message pattern, used by look-first and catch
    src = (HERE / "brainsearch" / "lookfirst.py").read_text("utf-8") + (HERE / "catch.py").read_text("utf-8")
    case("v12 machine: look-first and catch share _lib.MACHINE", "lookfirst.py, catch.py", src.count("_lib.is_machine(") >= 2 and "MACHINE = re.compile" in (HERE / "_lib.py").read_text("utf-8"), "both call _lib.is_machine")
    machine = {
        "task notification": "<task-notification><summary>Agent done</summary> what did we decide about the Oman tender? you forgot the fee table</task-notification>",
        "compaction summary": "This session is being continued from a previous conversation that ran out of context. What did we decide about the Oman tender? You forgot the fee table.",
        "hook output": "Stop hook feedback: you forgot to check the Oman tender we decided on yesterday",
        "subagent report": "[Subagent hand-back] what did we decide about the Oman tender? you forgot the fee table",
    }
    for label, prompt in machine.items():
        before = count()
        _, out, _ = run_hook("brainsearch/lookfirst.py", dict(base, hook_event_name="UserPromptSubmit", prompt=prompt), env)
        case("v12 machine: look-first silent on a " + label, "lookfirst.py", out == "" and count() == before, out[:90] or "(silent)")
        sid = "selftest-v12-" + label.replace(" ", "-")
        _, out, _ = run_hook("catch.py", dict(base, session_id=sid, hook_event_name="UserPromptSubmit", prompt=prompt), env)
        _, out2, _ = run_hook("catch.py", dict(base, session_id=sid, hook_event_name="PreToolUse", tool_name="Edit",
                                                tool_input={"file_path": str(brain / "wiki" / "oman.md"), "old_string": "a", "new_string": "b"}), env)
        case("v12 machine: catch silent on a " + label + ", edits free", "catch.py", out == "" and out2 == "", (out or out2)[:90] or "(silent)")
    _, out, _ = run_hook("catch.py", dict(base, session_id="selftest-v12-person", hook_event_name="UserPromptSubmit", prompt="you forgot the fee table again"), env)
    case("v12 machine: the person's own correction still caught", "catch.py", "CATCH" in out, out[:90])

    # gap 9: each LOOK FIRST block adds one line to the hits log; an ordinary prompt adds none
    before = count()
    _, out, _ = run_hook("brainsearch/lookfirst.py", dict(base, hook_event_name="UserPromptSubmit", prompt="what did we decide about the Oman tender?"), env)
    case("v12 hits: a LOOK FIRST block adds one line to the hits log", "lookfirst.py", "LOOK FIRST" in out and count() == before + 1, ((hits.read_text("utf-8").splitlines() if hits.exists() else []) or ["(no log)"])[-1][:110])
    before = count()
    run_hook("brainsearch/lookfirst.py", dict(base, hook_event_name="UserPromptSubmit", prompt="write me a new paragraph"), env)
    case("v12 hits: a silent prompt adds nothing", "lookfirst.py", count() == before, "%d lines" % count())
    p2 = (kit / "PROMPT-2.md").read_text("utf-8")
    case("v12 hits: Prompt 2 report zip carries the look-first count", "PROMPT-2.md", "lookfirst-hits.log" in p2 and "look-first blocks" in p2, "named in Step 7")

    # gap 3: at the brain's root no job is in hand; the recent jobs are listed and none is loaded
    _, out, _ = run_hook("session_start.py", dict(base, hook_event_name="SessionStart", source="clear", cwd=str(brain)), env)
    ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else ""
    case("v12 session-start: at the root, no job in hand, recent jobs listed", "session_start.py",
         "JOB IN HAND" not in ctx and "check the fee table" not in ctx and "NO JOB LOADED" in ctx and "mohup--oman-aig" in ctx, ctx[ctx.find("NO JOB"):][:110] or ctx[:110])
    _, out, _ = run_hook("session_start.py", dict(base, hook_event_name="SessionStart", source="clear", cwd=str(job / "01 engine-room")), env)
    case("v12 session-start: opened inside a job folder, that job is in hand", "session_start.py", "JOB IN HAND" in out and "mohup--oman-aig" in out and "check the fee table" in out, out[:110])

    # gap 6: the snippet carries one agent, one short list
    snip = (kit / "CLAUDE-SNIPPET.md").read_text("utf-8")
    case("v12 snippet: about five changes per helper agent, new ask to a fresh one", "CLAUDE-SNIPPET.md", "about five changes" in snip and "fresh agent" in snip, "line present")

    # gaps 1 and 10: one night save with a new .ps1 and .bat, and a title that says "not the Oman job"
    if not shutil.which("git") or not (brain / ".git").exists():
        case("v12 night save", "git", False, "git is not installed or the brain has no save point")
        return
    day = "2026-12-01"
    (brain / "tools").mkdir(exist_ok=True)
    news = {"mirror.ps1": "robocopy a b /MIR\n", "run.bat": "@echo off\n", "go.cmd": "@echo off\n", "app.js": "x\n", "site.css": "a{}\n",
            "sync.sh": "echo\n", "mark.svg": "<svg/>\n", "log.jsonl": "{}\n"}
    for n, t in news.items():
        (brain / "tools" / n).write_text(t, encoding="utf-8")
    (brain / "_state" / ("%s-v12neg01.md" % day)).write_text("# Albania fee table, not the Oman job\n", encoding="utf-8")
    (brain / "_state" / ("%s-v12neg02.md" % day)).write_text("# Oman AIG fee check\n", encoding="utf-8")
    (brain / "_state" / ("%s-v12neg03.md" % day)).write_text("# Pitch notes, nothing to do with Oman\n", encoding="utf-8")
    r = subprocess.run([PY, str(HERE / "nightly.py"), "save", day], capture_output=True, text=True, encoding="utf-8", env=env)
    tracked = subprocess.run(["git", "-C", str(brain), "ls-files", "tools"], capture_output=True, text=True).stdout.split()
    missing = [n for n in news if "tools/" + n not in tracked]
    case("v12 night save: new .ps1 .bat .cmd .js .css .sh .svg .jsonl committed", "nightly.py save", not missing, ("missing: " + ", ".join(missing)) if missing else r.stdout.strip()[:100])
    oman = (job / "NOW.md").read_text("utf-8")
    alb = (brain / "upn" / "projects" / "wb--albania-tourism" / "NOW.md").read_text("utf-8")
    ok = ("- %s: Oman AIG fee check\n" % day) in oman and "not the Oman job" not in oman and "nothing to do with Oman" not in oman and "not the Oman job" in alb
    case("v12 night save: \"not the Oman job\" is not logged under Oman", "nightly.py save", ok, [l for l in oman.splitlines() if l.startswith("- %s" % day)][:1].__str__()[:110])


# ---------------------------------------------------------------- v1.3.0 part A: git deny lines, credential reads, key scan, web-fetch row
def fake_secret(n, seed):
    """A made-up, random-looking string of n letters and digits (never a real key); built here so no key-shaped text sits in the kit."""
    import base64
    import hashlib
    raw = b""
    d = seed.encode()
    while len(raw) < n * 2:
        d = hashlib.sha256(d).digest()
        raw += d
    return base64.b64encode(raw).decode().replace("+", "").replace("/", "").replace("=", "")[:n]


def v13a_cases(tmp, env):
    g = lambda *a, **k: subprocess.run(["git"] + list(a), capture_output=True, text=True, encoding="utf-8", errors="replace", **k)
    sid = "selftest-v13a"
    home13 = tmp / "kit-home-v13"
    brain13 = tmp / "v13 brain"
    for d in (home13, brain13 / "wiki", brain13 / "upn" / "projects" / "x--y", brain13 / "_state"):
        d.mkdir(parents=True, exist_ok=True)
    (brain13 / "CLAUDE.md").write_text("# Brain\n", encoding="utf-8")
    (brain13 / "wiki" / "index.md").write_text("# Index\n", encoding="utf-8")
    (brain13 / "upn" / "projects" / "x--y" / "NOW.md").write_text("# NOW: x y\n", encoding="utf-8")
    (home13 / "config.json").write_text(json.dumps({"brain": str(brain13), "role": "second"}), encoding="utf-8")   # second: the guard writes no hook here
    env13 = dict(env, UPN_KIT_HOME=str(home13))
    base13 = {"session_id": sid, "cwd": str(brain13)}
    win_home = "C:\\Users\\jeremy"
    SKIP = "--no-" + "verify"

    def guard(label, tool, inp, expect_deny):
        _, out, _ = run_hook("guards.py", dict(base13, hook_event_name="PreToolUse", tool_name=tool, tool_input=inp), env13)
        denied = '"permissionDecision": "deny"' in out
        case("v13 guards: " + label, "guards.py", denied == expect_deny, ("denied " if denied else "allowed ") + out[:100])

    # ---- 1. git: no skipping the hooks, no moving the hooks folder (a hook deny holds in every permission mode)
    for label, tool, cmd in [
        ("git commit " + SKIP, "Bash", 'git commit %s -m "x"' % SKIP),
        ("git commit -n", "Bash", 'git commit -n -m "x"'),
        ("git commit -nm (joined flags)", "Bash", 'git commit -nm "x"'),
        ("git commit -am ... -n", "Bash", 'git commit -am "x" -n'),
        ("git commit message then " + SKIP, "Bash", 'git commit -m "x" %s' % SKIP),
        ("git push " + SKIP, "Bash", "git push " + SKIP),
        ("git push origin main " + SKIP, "Bash", "git push origin main " + SKIP),
        ("git -C path commit -n", "Bash", 'git -C "C:\\Users\\jeremy\\second-brain" commit -n -m "x"'),
        ("git.exe commit " + SKIP, "Bash", "git.exe commit %s -m x" % SKIP),
        ("chained: add then commit " + SKIP, "Bash", 'git add . && git commit %s -m "y"' % SKIP),
        ("PowerShell: push after a ;", "PowerShell", 'git commit -m "x"; git push ' + SKIP),
        ("inside bash -c", "Bash", 'bash -c "git commit -n -m x"'),
        ("git config core.hooksPath", "Bash", "git config core.hooksPath NUL"),
        ("git config --unset core.hooksPath", "Bash", "git config --unset core.hooksPath"),
        ("git config --global core.hooksPath", "Bash", "git config --global core.hooksPath C:\\empty"),
        ("git -c core.hooksPath=... commit", "Bash", "git -c core.hooksPath=NUL commit -m x"),
        ("git config CORE.HOOKSPATH (case)", "Bash", "git config CORE.HOOKSPATH x"),
    ]:
        guard("BLOCK " + label, tool, {"command": cmd}, True)
    guard("BLOCK deleting the pre-commit hook (PowerShell)", "PowerShell", {"command": "Remove-Item .git\\hooks\\pre-commit"}, True)
    guard("BLOCK deleting the pre-commit hook (rm)", "Bash", {"command": "rm .git/hooks/pre-commit"}, True)
    guard("BLOCK writing into .git/hooks", "Write", {"file_path": str(brain13 / ".git" / "hooks" / "pre-commit"), "content": "exit 0"}, True)
    guard("BLOCK editing .git/config", "Edit", {"file_path": str(brain13 / ".git" / "config"), "old_string": "a", "new_string": "b"}, True)
    _, out, _ = run_hook("guards.py", dict(base13, hook_event_name="PreToolUse", tool_name="Bash", tool_input={"command": "git commit -n -m x"}), env13)
    case("v13 guards: the git refusal says what to do instead", "guards.py", "ask" in out.lower() and "hook" in out.lower(), out[:160])
    for label, cmd in [
        ("git commit -m", 'git commit -m "fix the fee table"'),
        ("git commit -am", 'git commit -am "update"'),
        ("a message that mentions -n and the skip flag", 'git commit -m "we never use -n or %s here"' % SKIP),
        ("a message with joined text -mnote", "git commit -mnote"),
        ("git commit -F file", "git commit -F msg.txt"),
        ("git push", "git push origin main"),
        ("git push -n (a dry run)", "git push -n"),
        ("git log -n 3", "git log --oneline -n 3"),
        ("git status", "git status"),
        ("git config user.name", 'git config user.name "Jeremy"'),
        ("echo of the words", 'echo "git commit -n"'),
        ("grep for the words", 'grep -r "no-verify" notes'),
        ("a file called file-n.md", 'git commit -m "x" -- "file-n.md"'),
        ("git diff --name-only", "git diff --cached --name-only"),
    ]:
        guard("ALLOW " + label, "Bash", {"command": cmd}, False)
    guard("ALLOW writing a normal brain file", "Write", {"file_path": str(brain13 / "wiki" / "new.md"), "content": "x"}, False)

    # ---- 2. credential files (Windows paths): Read, and the shell commands that read
    for label, path in [
        ("Windows .ssh key", win_home + "\\.ssh\\id_rsa"),
        ("Windows .ssh config", win_home + "\\.ssh\\config"),
        ("forward-slash .ssh key", "C:/Users/jeremy/.ssh/id_ed25519"),
        ("Windows .aws credentials", win_home + "\\.aws\\credentials"),
        ("Claude credentials file", win_home + "\\.claude\\.credentials.json"),
        (".env in the brain", win_home + "\\second-brain\\.env"),
        (".env.local", win_home + "\\second-brain\\site\\.env.local"),
        (".env.production", win_home + "\\second-brain\\site\\.env.production"),
        (".ENV in capitals", win_home + "\\second-brain\\.ENV"),
        (".env with a trailing dot", win_home + "\\second-brain\\.env."),
        (".env.example (the same rule as .env.*, as in Louis's own list)", win_home + "\\second-brain\\site\\.env.example"),
        (".env data stream", win_home + "\\second-brain\\.env::$DATA"),
        ("a .. path into .ssh", win_home + "\\second-brain\\..\\.ssh\\id_rsa"),
    ]:
        guard("BLOCK Read " + label, "Read", {"file_path": path}, True)
    _, out, _ = run_hook("guards.py", dict(base13, hook_event_name="PreToolUse", tool_name="Read", tool_input={"file_path": win_home + "\\.ssh\\id_rsa"}), env13)
    case("v13 guards: the credential refusal is plain", "guards.py", "password" in out.lower() or "key" in out.lower(), out[:140])
    for label, tool, cmd in [
        ("cat ~/.ssh key", "Bash", "cat ~/.ssh/id_rsa"),
        ("Get-Content .aws credentials", "PowerShell", "Get-Content $env:USERPROFILE\\.aws\\credentials"),
        ("type .ssh key", "PowerShell", "type %USERPROFILE%\\.ssh\\id_ed25519"),
        ("Get-Content .env", "PowerShell", "Get-Content .\\.env"),
        ("cat .env.local", "Bash", "cat .env.local"),
        ("cat the credentials file", "Bash", "cat ~/.claude/.credentials.json"),
        ("copy .env out", "PowerShell", "Copy-Item .env C:\\temp\\x.txt"),
    ]:
        guard("BLOCK shell: " + label, tool, {"command": cmd}, True)
    for label, path in [
        ("a wiki page about env set-up", win_home + "\\second-brain\\wiki\\env-setup.md"),
        ("a job NOW.md", win_home + "\\second-brain\\upn\\projects\\x--y\\NOW.md"),
        ("Claude settings.json", win_home + "\\.claude\\settings.json"),
        ("Claude CLAUDE.md", win_home + "\\.claude\\CLAUDE.md"),
        ("the memory index", win_home + "\\.claude\\projects\\C--Users-jeremy-second-brain\\memory\\MEMORY.md"),
        ("a Dropbox job file with AWS in its name", win_home + "\\UrbanPlaceNetwork Dropbox\\UPN_Server_01\\0. Projects\\10350 Oman\\AWS cost note.pdf"),
        ("a file called environment.md", win_home + "\\second-brain\\wiki\\environment.md"),
        ("a dotfile .environment-notes.md", win_home + "\\second-brain\\wiki\\.environment-notes.md"),
        ("a folder called ssh-notes", win_home + "\\second-brain\\wiki\\ssh-notes\\setup.md"),
        ("a Mac path in the brain", str(brain13 / "wiki" / "index.md")),
    ]:
        guard("ALLOW Read " + label, "Read", {"file_path": path}, False)
    for label, tool, cmd in [
        ("cat a wiki page", "Bash", "cat wiki/index.md"),
        ("ls the .ssh folder (names only)", "Bash", "ls ~/.ssh"),
        ("git add .gitignore", "Bash", "git add .gitignore"),
        ("echo into .gitignore", "Bash", 'echo ".env" >> .gitignore'),
        ("Get-Content a NOW.md", "PowerShell", "Get-Content .\\upn\\projects\\x--y\\NOW.md"),
    ]:
        guard("ALLOW shell: " + label, tool, {"command": cmd}, False)

    # ---- 4. web-fetch row in the routing table
    _, out, _ = run_hook("routing.py", dict(base13, hook_event_name="PreToolUse", tool_name="Agent", tool_input={"subagent_type": "web-fetch", "prompt": "read a page"}), env13)
    case("v13 routing: web-fetch goes to sonnet", "routing.py", '"model": "sonnet"' in out, out[:110])
    table = json.loads((HERE / "model-routing.json").read_text("utf-8")).get("agents", {})
    case("v13 routing: the web-fetch row is sonnet at medium effort", "model-routing.json", table.get("web-fetch") == {"model": "sonnet", "effort": "medium"}, str(table.get("web-fetch")))
    _, out, _ = run_hook("routing.py", dict(base13, hook_event_name="PreToolUse", tool_name="Agent", tool_input={"subagent_type": "web-fetch", "model": "haiku", "prompt": "x"}), env13)
    case("v13 routing: a model named for web-fetch still wins", "routing.py", out == "", out[:90] or "(silent)")

    # ---- 3. the key scan as a git pre-commit hook
    scan = HERE / "precommit_keyscan.py"
    case("v13 keyscan: the scanner file ships with the kit", "precommit_keyscan.py", scan.is_file(), "present" if scan.is_file() else "missing")
    if not shutil.which("git"):
        case("v13 keyscan", "git", False, "git is not installed")
        return

    def new_repo(name, name_user="Jeremy"):
        r = tmp / name
        r.mkdir(parents=True, exist_ok=True)
        g("init", "-q", str(r))
        g("-C", str(r), "config", "user.name", name_user)
        g("-C", str(r), "config", "user.email", "x@example.com")
        return r

    def scan_stage(repo, files, extra_env=None):
        for rel, body in files.items():
            p = repo / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body, encoding="utf-8")
            g("-C", str(repo), "add", "--", rel)
        e = dict(os.environ, PYTHONIOENCODING="utf-8")
        e.update(extra_env or {})
        r = subprocess.run([PY, str(scan)], cwd=str(repo), capture_output=True, text=True, encoding="utf-8", env=e)
        return r.returncode, (r.stdout + r.stderr).strip()

    r1 = new_repo("v13-scan-1")
    cases = [
        ("an Anthropic key", "notes.md", "the key is sk-ant-api03-" + fake_secret(60, "a") + " ok\n"),
        ("an OpenAI key", "openai.md", "OPENAI = sk-proj-" + fake_secret(48, "b") + "9\n"),
        ("an AWS access key id", "aws.md", "id AKIA" + "ABCDEFGHIJKLMNOP" + " here\n"),
        ("a GitHub token", "gh.md", "token ghp_" + fake_secret(36, "c") + "\n"),
        ("a Google API key", "g.md", "key AIza" + fake_secret(35, "d") + "\n"),
        ("a Slack token", "slack.md", "xoxb-" + "1234567890-" + fake_secret(24, "e") + "\n"),
        ("a Stripe live key", "stripe.md", "sk_live_" + fake_secret(24, "f") + "\n"),
        ("a private key block", "k.md", "-----BEGIN RSA PRIVATE " + "KEY-----\nabc\n"),
        ("a bearer token", "bearer.md", "Authorization: Bearer " + fake_secret(40, "g") + "\n"),
        ("a quoted api_key value", "cfg.json", '{"api_key": "' + fake_secret(32, "h") + '"}\n'),
        ("an .env style secret line", "x.md", "export SERVICE_SECRET=" + fake_secret(32, "i") + "\n"),
        ("a password set in code", "p.py", "password = '" + fake_secret(24, "j") + "'\n"),
        ("a JWT", "jwt.md", "eyJ" + fake_secret(20, "k") + ".eyJ" + fake_secret(20, "l") + "." + fake_secret(20, "m") + "\n"),
        ("a key in a file with spaces and a non-English letter in its name", "wiki/Notes \u00e9t\u00e9 2.md", "k sk-ant-api03-" + fake_secret(60, "n") + "\n"),
        ("a .env file by its name", ".env", "A=1\n"),
        ("an .env.production file by its name", ".env.production", "A=1\n"),
        ("a private key file by its name", "id_rsa", "x\n"),
    ]
    for label, rel, body in cases:
        g("-C", str(r1), "reset", "-q")
        code, out = scan_stage(r1, {rel: body})
        key_text = body.strip().split()[-1]
        shown = rel.replace("\\", "/") in out.replace("\\", "/")
        case("v13 keyscan: BLOCK " + label, "precommit_keyscan.py", code == 1 and "stopped" in out.lower() and shown and (len(key_text) < 30 or key_text not in out), out[:150].replace("\n", " "))
    g("-C", str(r1), "reset", "-q")
    code, out = scan_stage(r1, {"wiki/ok.md": "# Oman AIG\nThe fee table is on page 4. Contact Jeremy on 07700 900123. Job 10350.\n"})
    case("v13 keyscan: ALLOW a normal wiki page", "precommit_keyscan.py", code == 0, out[:100] or "(silent)")
    fp = {
        "a git hash": "commit 6e2ebb4a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e merged\n",
        "a UUID": "id 123e4567-e89b-12d3-a456-426614174000\n",
        "a long Dropbox path": "C:\\Users\\jeremy\\UrbanPlaceNetwork Dropbox\\UPN_Server_01\\0. Projects\\10350 MOHUP Oman AIG\\Issued\\tender.pdf\n",
        "the word password in prose": "Reset your password from the sign-in page; the token expires after an hour.\n",
        "a short password example": "password = 'changeme'\n",
        "a placeholder key": 'api_key = "YOUR_API_KEY_GOES_HERE_PLEASE_REPLACE"\n',
        "a long url": "https://www.example.com/a/very/long/path/with-many-parts/and-more-parts/index.html?utm_source=newsletter&utm_medium=email\n",
        "a task slug": "see task-planning-and-delivery-of-the-oman-aig-tender-in-two-parts\n",
        "a hyphenated name with sk-": "risk-assessment-sk-1-sk-learn-notes\n",
        "an image address with sk- inside it": "https://cdn.example.com/v/t51_n.jpg?stp=c0&_nc_sk-9T1" + "Ab3xYz7Qw2Lm9Pq4Rs8Tu6Vv1Ww5Xx0Yy" + "&oh=00\n",
        "a short test password in a test file": 'TEST_PASSWORD = "local-test-only-3Rk9"\n',
        "a data image line": "data:image/png;base64," + "iVBORw0KGgo" * 40 + "\n",
    }
    for label, body in fp.items():
        g("-C", str(r1), "reset", "-q")
        code, out = scan_stage(r1, {"fp.md": body})
        case("v13 keyscan: ALLOW " + label, "precommit_keyscan.py", code == 0, out[:110] or "(silent)")
    g("-C", str(r1), "reset", "-q")
    code, out = scan_stage(r1, {"d.md": "docs example sk-ant-api03-" + fake_secret(60, "o") + "  keyscan:allow\n"})
    case("v13 keyscan: keyscan:allow on the line lets that line through", "precommit_keyscan.py", code == 0, out[:100] or "(silent)")
    g("-C", str(r1), "reset", "-q")
    code, out = scan_stage(r1, {"e.md": "an example file is fine\n", ".env.example": "KEY=your-key-here\n"})
    case("v13 keyscan: .env.example is not held", "precommit_keyscan.py", code == 0, out[:100] or "(silent)")
    # only added lines count: an old key that is being deleted does not hold up the commit
    r2 = new_repo("v13-scan-2")
    (r2 / "old.md").write_text("old key sk-ant-api03-" + fake_secret(60, "p") + "\n", encoding="utf-8")
    g("-C", str(r2), "add", "old.md")
    g("-C", str(r2), "commit", "-q", "-m", "old", SKIP)
    code, out = scan_stage(r2, {"old.md": "the key is gone\n"})
    case("v13 keyscan: removing a key is allowed", "precommit_keyscan.py", code == 0, out[:100] or "(silent)")
    code, out = scan_stage(r2, {"old.md": "the key is gone\nnew key sk-ant-api03-" + fake_secret(60, "q") + "\n"})
    case("v13 keyscan: a key added to an existing file is found", "precommit_keyscan.py", code == 1, out[:120].replace("\n", " "))
    code, out = scan_stage(r2, {"old.md": "the key is gone\n++ not a header sk-ant-api03-" + fake_secret(60, "r") + "\n"})
    case("v13 keyscan: a line that starts with ++ is still scanned", "precommit_keyscan.py", code == 1, out[:120].replace("\n", " "))

    # install, chain, uninstall, update
    r3 = new_repo("v13-install")
    run = lambda *a: subprocess.run([PY, str(scan)] + list(a), capture_output=True, text=True, encoding="utf-8", cwd=str(tmp), env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    out = run("--install", str(r3))
    hook = r3 / ".git" / "hooks" / "pre-commit"
    body = hook.read_bytes() if hook.exists() else b""
    case("v13 keyscan: --install writes the hook and a copy of the scanner", "precommit_keyscan.py --install", hook.exists() and (r3 / ".git" / "hooks" / "upn_keyscan.py").exists() and out.returncode == 0, (out.stdout + out.stderr).strip()[:120])
    case("v13 keyscan: the hook file has Unix line endings (Git for Windows runs it with sh)", "pre-commit", body.startswith(b"#!/bin/sh\n") and b"\r" not in body, repr(body[:30]))
    st = run("--status", str(r3))
    case("v13 keyscan: --status says installed", "precommit_keyscan.py --status", "installed" in st.stdout.lower() and "not installed" not in st.stdout.lower(), st.stdout.strip()[:100])
    again = run("--install", str(r3))
    case("v13 keyscan: installing twice changes nothing", "precommit_keyscan.py --install", hook.exists() and hook.read_bytes() == body and not (r3 / ".git" / "hooks" / "pre-commit.upn-previous").exists(), (again.stdout + again.stderr).strip()[:100])
    (r3 / "a.md").write_text("clean text\n", encoding="utf-8")
    g("-C", str(r3), "add", "a.md")
    c = g("-C", str(r3), "commit", "-q", "-m", "clean")
    case("v13 keyscan: a real git commit with clean text goes through the hook", "git commit", c.returncode == 0 and g("-C", str(r3), "log", "--oneline").stdout.strip() != "", (c.stdout + c.stderr).strip()[:100] or "committed")
    (r3 / "b.md").write_text("k sk-ant-api03-" + fake_secret(60, "s") + "\n", encoding="utf-8")
    g("-C", str(r3), "add", "b.md")
    c = g("-C", str(r3), "commit", "-q", "-m", "with key")
    n_commits = len(g("-C", str(r3), "log", "--oneline").stdout.strip().split("\n"))
    case("v13 keyscan: a real git commit holding a key is refused", "git commit", c.returncode != 0 and n_commits == 1 and "stopped" in (c.stdout + c.stderr).lower(), (c.stdout + c.stderr).strip()[:140].replace("\n", " "))
    case("v13 keyscan: the refusal never prints the whole key", "git commit", fake_secret(60, "s") not in (c.stdout + c.stderr), "key not echoed")
    case("v13 keyscan: the refusal does not suggest skipping the hooks", "git commit", "verify" not in (c.stdout + c.stderr).lower(), "no skip advice")
    g("-C", str(r3), "reset", "-q")
    (r3 / "b.md").unlink()
    # a hook already there is kept and still runs
    r4 = new_repo("v13-chain")
    (r4 / ".git" / "hooks").mkdir(exist_ok=True)
    (r4 / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\necho OLD-HOOK-RAN >> \"$(dirname \"$0\")/ran.txt\"\nexit 0\n", encoding="utf-8")
    os.chmod(r4 / ".git" / "hooks" / "pre-commit", 0o755)
    run("--install", str(r4))
    (r4 / "a.md").write_text("clean\n", encoding="utf-8")
    g("-C", str(r4), "add", "a.md")
    c = g("-C", str(r4), "commit", "-q", "-m", "x")
    ran = (r4 / ".git" / "hooks" / "ran.txt").exists()
    case("v13 keyscan: a pre-commit hook already there is kept and still runs", "pre-commit.upn-previous", c.returncode == 0 and ran and (r4 / ".git" / "hooks" / "pre-commit.upn-previous").exists(), (c.stdout + c.stderr).strip()[:100] or "old hook ran")
    un = run("--uninstall", str(r4))
    after = r4 / ".git" / "hooks" / "pre-commit"
    restored = after.exists() and after.read_text("utf-8").startswith("#!/bin/sh\necho OLD-HOOK-RAN") and not (r4 / ".git" / "hooks" / "upn_keyscan.py").exists()
    case("v13 keyscan: --uninstall puts the old hook back", "precommit_keyscan.py --uninstall", restored, (un.stdout + un.stderr).strip()[:100])
    # core.hooksPath is honoured, no .git means skip
    r5 = new_repo("v13-hookspath")
    (r5 / "myhooks").mkdir()
    g("-C", str(r5), "config", "core.hooksPath", "myhooks")
    run("--install", str(r5))
    case("v13 keyscan: a repo's own hooks folder (core.hooksPath) is used", "precommit_keyscan.py --install", (r5 / "myhooks" / "pre-commit").exists(), "myhooks/pre-commit present" if (r5 / "myhooks" / "pre-commit").exists() else "not there")
    nogit = tmp / "v13-nogit"
    nogit.mkdir()
    ng = run("--install", str(nogit))
    case("v13 keyscan: a folder with no git save point is skipped, no .git made", "precommit_keyscan.py --install", ng.returncode == 0 and not (nogit / ".git").exists(), (ng.stdout + ng.stderr).strip()[:100])
    # speed: a first save of a few thousand files
    r6 = new_repo("v13-speed")
    for i in range(2500):
        d = r6 / ("folder %d" % (i % 25))
        d.mkdir(exist_ok=True)
        (d / ("note %d.md" % i)).write_text("Meeting notes number %d.\nThe fee table is on page %d.\n" % (i, i % 40), encoding="utf-8")
    g("-C", str(r6), "add", "-A")
    t0 = time.time()
    r = subprocess.run([PY, str(scan)], cwd=str(r6), capture_output=True, text=True, encoding="utf-8")
    took = time.time() - t0
    case("v13 keyscan: 2,500 staged files scan in under 15 seconds", "precommit_keyscan.py", r.returncode == 0 and took < 15, "%.1f s" % took)

    # the night save must still commit: clean files go in, the file with a key is held back and listed
    brain_n = new_repo("v13-night", "Louis")
    (brain_n / "CLAUDE.md").write_text("# Brain\n", encoding="utf-8")
    (brain_n / "wiki").mkdir()
    (brain_n / "wiki" / "index.md").write_text("# Index\n", encoding="utf-8")
    (brain_n / "_state").mkdir()
    g("-C", str(brain_n), "add", "-A")
    g("-C", str(brain_n), "-c", "user.name=UPN kit", "-c", "user.email=kit@localhost", "commit", "-q", "-m", "first", SKIP)
    home_n = tmp / "kit-home-night"
    home_n.mkdir(exist_ok=True)
    (home_n / "config.json").write_text(json.dumps({"brain": str(brain_n)}), encoding="utf-8")
    env_n = dict(env, UPN_KIT_HOME=str(home_n))
    run("--install", str(brain_n))
    (brain_n / "wiki" / "today.md").write_text("# Today\nGood notes.\n", encoding="utf-8")
    (brain_n / "wiki" / "oops.md").write_text("pasted key sk-ant-api03-" + fake_secret(60, "t") + "\n", encoding="utf-8")
    r = subprocess.run([PY, str(HERE / "nightly.py"), "save", "2026-12-18"], capture_output=True, text=True, encoding="utf-8", env=env_n)
    files = g("-C", str(brain_n), "show", "--name-only", "--format=%s", "HEAD").stdout
    held = (home_n / "keyscan-held.txt").read_text("utf-8") if (home_n / "keyscan-held.txt").exists() else ""
    case("v13 night save: still commits, with the clean file in it", "nightly.py save", "Night save" in files and "wiki/today.md" in files, (r.stdout + r.stderr).strip()[:110].replace("\n", " ") + " | " + files.replace("\n", " ")[:60])
    case("v13 night save: the file holding a key is left out of the commit", "nightly.py save", "wiki/oops.md" not in files and "Night save" in files, files.replace("\n", " ")[:80])
    case("v13 night save: the held file is listed for the person (keyscan-held.txt), key not shown", "keyscan-held.txt", "wiki/oops.md" in held and fake_secret(60, "t") not in held, held[:100].replace("\n", " ") or "(no list)")
    (brain_n / "wiki" / "oops.md").unlink()
    (brain_n / "wiki" / "only.md").write_text("only a key sk-ant-api03-" + fake_secret(60, "u") + "\n", encoding="utf-8")
    r = subprocess.run([PY, str(HERE / "nightly.py"), "save", "2026-12-19"], capture_output=True, text=True, encoding="utf-8", env=env_n)
    case("v13 night save: a night with only a key file ends quietly, no crash", "nightly.py save", r.returncode == 0 and "Traceback" not in r.stderr, (r.stdout + r.stderr).strip()[:110].replace("\n", " "))
    (brain_n / "wiki" / "only.md").unlink()
    (brain_n / "wiki" / "clean.md").write_text("# Clean\nNothing secret here.\n", encoding="utf-8")
    subprocess.run([PY, str(HERE / "nightly.py"), "save", "2026-12-20"], capture_output=True, text=True, encoding="utf-8", env=env_n)
    case("v13c night save: a night with nothing held clears the held list", "keyscan-held.txt", not (home_n / "keyscan-held.txt").exists(), "list gone" if not (home_n / "keyscan-held.txt").exists() else "list still there")
    # a person's own commit (not the night save) with a key is refused, not quietly trimmed
    (brain_n / "wiki" / "mine.md").write_text("key sk-ant-api03-" + fake_secret(60, "v") + "\n", encoding="utf-8")
    g("-C", str(brain_n), "add", "wiki/mine.md")
    c = g("-C", str(brain_n), "commit", "-q", "-m", "mine")
    case("v13 keyscan: the person's own commit with a key is refused outright", "git commit", c.returncode != 0, (c.stdout + c.stderr).strip()[:100].replace("\n", " "))
    g("-C", str(brain_n), "reset", "-q")

    # ambient: the guard puts the hook in by itself on the first shell command of a session, main computer only
    brain_a = new_repo("v13-ambient")
    (brain_a / "CLAUDE.md").write_text("# B\n", encoding="utf-8")
    (brain_a / "wiki").mkdir()
    home_a = tmp / "kit-home-ambient"
    home_a.mkdir(exist_ok=True)
    (home_a / "config.json").write_text(json.dumps({"brain": str(brain_a)}), encoding="utf-8")
    env_a = dict(env, UPN_KIT_HOME=str(home_a))
    run_hook("guards.py", {"session_id": "amb1", "cwd": str(brain_a), "hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git status"}}, env_a)
    case("v13 keyscan: the guard installs the hook by itself in the brain (main computer)", "guards.py", (brain_a / ".git" / "hooks" / "pre-commit").exists(), "hook present" if (brain_a / ".git" / "hooks" / "pre-commit").exists() else "no hook")
    brain_s = new_repo("v13-second")
    (brain_s / "CLAUDE.md").write_text("# B\n", encoding="utf-8")
    (brain_s / "wiki").mkdir()
    home_s = tmp / "kit-home-second"
    home_s.mkdir(exist_ok=True)
    (home_s / "config.json").write_text(json.dumps({"brain": str(brain_s), "role": "second"}), encoding="utf-8")
    run_hook("guards.py", {"session_id": "amb2", "cwd": str(brain_s), "hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git status"}}, dict(env, UPN_KIT_HOME=str(home_s)))
    case("v13 keyscan: on a second computer the guard leaves the repo alone", "guards.py", not (brain_s / ".git" / "hooks" / "pre-commit").exists(), "no hook written")
    # deny lines in Claude's own settings (settings_deny.py): merged, nothing else lost, safe to repeat, undoable
    sd = HERE / "settings_deny.py"
    sfile = tmp / "settings-test.json"
    sfile.write_bytes(b"\xef\xbb\xbf" + json.dumps({"model": "opus", "permissions": {"allow": ["Bash(ls*)"], "deny": ["Read(~/old)"]}, "hooks": {"x": 1}}).encode())
    sdr = lambda *a: subprocess.run([PY, str(sd)] + list(a) + ["--file", str(sfile)], capture_output=True, text=True, encoding="utf-8", env=env13)
    before = sfile.read_bytes()
    r = sdr("--dry-run")
    case("v13 settings: --dry-run shows the lines and changes nothing", "settings_deny.py", sd.is_file() and sfile.read_bytes() == before and "Would add" in r.stdout, r.stdout.strip()[:80])
    r = sdr("--apply")
    got = json.loads(sfile.read_text("utf-8")) if sfile.exists() else {}
    deny = (got.get("permissions") or {}).get("deny", [])
    need = ["Bash(git commit --no-verify*)", "Bash(git commit -n*)", "PowerShell(git push --no-verify*)", "Bash(git config core.hooksPath*)",
            "Read(~/.ssh/**)", "Read(~/.aws/**)", "Read(**/.env)", "Read(**/.env.*)", "Read(~/.claude/.credentials.json)"]
    case("v13 settings: --apply adds the deny lines, keeps every other setting, drops the BOM", "settings_deny.py", all(n in deny for n in need) and "Read(~/old)" in deny and got.get("model") == "opus" and got.get("hooks") == {"x": 1} and got["permissions"]["allow"] == ["Bash(ls*)"] and not sfile.read_bytes().startswith(b"\xef\xbb\xbf"), r.stdout.strip()[:100])
    case("v13 settings: a backup of the old file was kept", "settings_deny.py", any(p.name.startswith("settings-test.json.upn-backup-") for p in tmp.iterdir()), "backup present")
    once = sfile.read_bytes()
    r = sdr("--apply")
    case("v13 settings: applying twice adds nothing", "settings_deny.py", sfile.read_bytes() == once and "Nothing to add" in r.stdout, r.stdout.strip()[:80])
    r = sdr("--remove")
    got = json.loads(sfile.read_text("utf-8"))
    case("v13 settings: --remove takes out only the kit's lines", "settings_deny.py", got["permissions"]["deny"] == ["Read(~/old)"] and got.get("model") == "opus", r.stdout.strip()[:80])
    bad = tmp / "settings-bad.json"
    bad.write_text("{ not json", encoding="utf-8")
    r = subprocess.run([PY, str(sd), "--apply", "--file", str(bad)], capture_output=True, text=True, encoding="utf-8", env=env13)
    case("v13 settings: a settings file that is not JSON is left alone", "settings_deny.py", r.returncode == 1 and bad.read_text("utf-8") == "{ not json", r.stdout.strip()[:80])

    # a byte order mark at the start of config.json (Windows Notepad adds one) must not wipe the allow list: the mirror stays writable
    mirror = tmp / "UrbanPlaceNetwork Dropbox" / "Jeremy Salmon" / "second-brain-mirror"
    mirror.mkdir(parents=True, exist_ok=True)
    (mirror / "index.md").write_text("mirrored\n", encoding="utf-8")
    bad_home = tmp / "kit-home-bom"
    bad_home.mkdir(exist_ok=True)
    (bad_home / "config.json").write_bytes(b"\xef\xbb\xbf" + json.dumps({"brain": str(brain_a), "role": "second", "allow": [str(mirror)]}).encode())
    _, out, _ = run_hook("guards.py", {"session_id": "amb3", "cwd": str(brain_a), "hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": str(mirror / "index.md"), "content": "x"}}, dict(env, UPN_KIT_HOME=str(bad_home)))
    case("v13 guards: a config.json with a byte order mark still keeps its allow list", "guards.py", '"permissionDecision": "deny"' not in out, out[:90] or "(allowed)")


def v13c_cases(tmp, env):
    import datetime
    today = datetime.date.today()
    h = tmp / "home13c"
    b = tmp / "v13c brain"
    for d in (h, b / "wiki"):
        d.mkdir(parents=True, exist_ok=True)
    (b / "CLAUDE.md").write_text("# Brain\n", encoding="utf-8")
    (b / "wiki" / "index.md").write_text("# Index\n", encoding="utf-8")
    env13 = dict(env, UPN_KIT_HOME=str(h))
    log = tmp / "mirror-test.log"

    def doctor():
        r = subprocess.run([PY, str(HERE / "doctor.py")], capture_output=True, text=True, encoding="utf-8", env=env13, cwd=str(tmp))
        return r.stdout

    def cfg(**kw):
        (h / "config.json").write_text(json.dumps(dict({"brain": str(b), "role": "main", "memory_dirs": [], "mirror_log": str(log)}, **kw)), encoding="utf-8")

    cfg()
    d1 = today.isoformat()
    log.write_text("%s 20:00:01 start\n%s 20:00:09 OK: robocopy exit code 1\n%s 20:32:00 OK: robocopy exit code -1073741205\n" % (d1, d1, d1), encoding="utf-8")
    out = doctor()
    red = [l for l in out.splitlines() if l.startswith("RED") and "mirror's own log" in l]
    case("v13c doctor: a robocopy crash logged as OK is RED", "doctor.py", bool(red) and "-1073741205" in red[0], (red or ["(no red line)"])[0][:150])
    log.write_text("%s 20:00:09 OK: robocopy exit code 1\n%s 20:00:10 OK: robocopy exit code 3\n%s 20:01:00 FAILED: robocopy exit code 16\n" % (d1, d1, d1), encoding="utf-8")
    case("v13c doctor: ordinary robocopy codes and a logged failure are not flagged", "doctor.py", "mirror's own log" not in doctor(), "silent")
    old = (today - datetime.timedelta(days=40)).isoformat()
    log.write_text("%s 11:20:00 OK: robocopy exit code -1073741502\n%s 20:00:00 OK: robocopy exit code 1\n" % (old, d1), encoding="utf-8")
    case("v13c doctor: a crash from 40 days ago, followed by good runs, is not flagged", "doctor.py", "mirror's own log" not in doctor(), "silent")
    log.write_bytes(("%s 20:32:00 OK: robocopy exit code -1073741502\r\n" % d1).encode("utf-16"))
    case("v13c doctor: the mirror log is read even when PowerShell wrote it as UTF-16", "doctor.py", "mirror's own log" in doctor(), "red line found in a UTF-16 log" if "mirror's own log" in doctor() else "missed")
    log.write_text("12/12/%d 11:20:00 OK: robocopy exit code -1\n" % today.year, encoding="utf-8")
    case("v13c doctor: a day-first date (an old one) in the log is read, not crashed on", "doctor.py", "could not run" not in doctor(), "no doctor error")
    log.unlink()
    case("v13c doctor: a mirror_log that is not there yet is skipped quietly", "doctor.py", "mirror's own log" not in doctor() and "could not run" not in doctor(), "silent")

    # a mirror that writes one log file per run into a folder (James's script)
    logdir = tmp / "mirror-logs"
    logdir.mkdir(exist_ok=True)
    cfg(mirror_log=str(logdir))
    (logdir / "mirror-2026-12-04_1700.log").write_text("%s 17:00:00 OK: robocopy exit code 1\n" % d1, encoding="utf-8")
    (logdir / "mirror-2026-12-11_1700.log").write_text("%s 17:00:00 OK: robocopy exit code 1\n" % d1, encoding="utf-8")
    case("v13c doctor: mirror_log may be a folder of logs, good runs are silent", "doctor.py", "mirror's own log" not in doctor() and "could not run" not in doctor(), "silent")
    (logdir / "mirror-2026-12-18_1600.log").write_bytes(("%s 16:30:00 OK: robocopy exit code -1073741502\r\n" % d1).encode("utf-16"))
    case("v13c doctor: a crash logged OK in the newest log of a folder is RED", "doctor.py", "mirror's own log" in doctor(), "red line found" if "mirror's own log" in doctor() else "missed")
    for i in range(6):
        f = logdir / ("newer-%d.log" % i)
        f.write_text("%s 18:00:00 OK: robocopy exit code 1\n" % d1, encoding="utf-8")
        os.utime(f, (time.time() + 60 + i, time.time() + 60 + i))
    case("v13c doctor: only the newest few logs of the folder are read", "doctor.py", "mirror's own log" not in doctor(), "silent")
    cfg()

    # the held-files list from the night save
    held = h / "keyscan-held.txt"
    held.write_text("These files were left out\n\nwiki/oops.md\n", encoding="utf-8")
    out = doctor()
    amber = [l for l in out.splitlines() if l.startswith("AMBER") and "secret key" in l]
    case("v13c doctor: files held back by the night save are AMBER", "doctor.py", bool(amber) and str(held) in amber[0], (amber or ["(no amber line)"])[0][:140])
    (b / "wiki" / "oops.md").write_text("pasted key\n", encoding="utf-8")
    held.write_text("These files were left out of the night save of x.\n\n  wiki/oops.md, line 1: a key (it starts sk-ant...)\n", encoding="utf-8")
    case("v13c doctor: a held file that still exists keeps the AMBER line", "doctor.py", "secret key" in doctor(), "amber while the file is there")
    (b / "wiki" / "oops.md").unlink()
    case("v13c doctor: every held file deleted or moved away since: the stale list is not shown", "doctor.py", "secret key" not in doctor(), "silent")
    held.unlink()
    case("v13c doctor: no held list, no line", "doctor.py", "secret key" not in doctor(), "silent")

    # hooks.json: the guard watches searches too
    hj = json.loads((HERE / "hooks.json").read_text("utf-8"))
    guard = [e for e in hj["hooks"]["PreToolUse"] if any("guards.py" in x.get("command", "") for x in e["hooks"])][0]
    toks = guard["matcher"].split("|")
    case("v13c hooks.json: the guard matcher covers Grep and Glob", "hooks.json", "Grep" in toks and "Glob" in toks and "Read" in toks, guard["matcher"][:90])
    brain_h = tmp / "v13c guard brain"
    brain_h.mkdir(exist_ok=True)
    (brain_h / "CLAUDE.md").write_text("# B\n", encoding="utf-8")
    cred = str(Path.home() / ".ssh")
    _, out, _ = run_hook("guards.py", {"session_id": "v13c-g", "cwd": str(brain_h), "hook_event_name": "PreToolUse", "tool_name": "Grep", "tool_input": {"pattern": "key", "path": cred}}, env13)
    case("v13c guard: a Grep in the .ssh folder is refused", "guards.py", '"permissionDecision": "deny"' in out, out[:90] or "(allowed)")

    # catch: a rule already saved gets today's date in "repeats"
    rules = h / "rules.json"
    rules.write_text(json.dumps({"rules": [{"id": "cg", "pattern": "colour grading", "flags": "i", "reason": "say colour work, not colour grading", "said": "stop", "added": "2026-12-01"}]}), encoding="utf-8")
    sid = "v13c-catch"
    ep = {"session_id": sid, "cwd": str(b), "hook_event_name": "UserPromptSubmit", "prompt": "I told you, never say Colour Grading in a bid"}
    _, out, _ = run_hook("catch.py", ep, env13)
    got = json.loads(rules.read_text("utf-8"))["rules"][0]
    case("v13c catch: a correction of a saved rule adds today's date to its repeats", "catch.py", got.get("repeats") == [d1] and "already saved" in out, str(got.get("repeats")) + " | " + out[:70])
    _, out2, _ = run_hook("catch.py", dict(ep, hook_event_name="PreToolUse", tool_name="Edit", tool_input={"file_path": str(b / "wiki" / "index.md"), "old_string": "a", "new_string": "b"}), env13)
    case("v13c catch: a repeat does not block the next edit (the rule is already there)", "catch.py", '"deny"' not in out2, out2[:80] or "(edit allowed)")
    run_hook("catch.py", dict(ep, prompt="I told you again, no colour grading"), env13)
    got = json.loads(rules.read_text("utf-8"))["rules"][0]
    case("v13c catch: corrected a second time, a second date, rule not duplicated", "catch.py", got.get("repeats") == [d1, d1] and len(json.loads(rules.read_text("utf-8"))["rules"]) == 1, str(got.get("repeats")))
    _, out3, _ = run_hook("catch.py", dict(ep, session_id="v13c-new", prompt="I told you, stop using the word synergy"), env13)
    got = json.loads(rules.read_text("utf-8"))["rules"][0]
    case("v13c catch: a new correction (no rule matches) is the old behaviour, no date added", "catch.py", "turn this into a rule" in out3 and got.get("repeats") == [d1, d1], out3[:80])
    rules.write_text("{ not json", encoding="utf-8")
    run_hook("catch.py", dict(ep, session_id="v13c-bad"), env13)
    case("v13c catch: a rules.json that is not JSON is left exactly as it is", "catch.py", rules.read_text("utf-8") == "{ not json", "unchanged")
    # the night notes count those dates
    rules.write_text(json.dumps({"rules": [{"id": "cg", "pattern": "colour grading", "flags": "i", "reason": "say colour work, not colour grading", "said": "stop", "added": d1, "repeats": [d1]}]}), encoding="utf-8")
    r = subprocess.run([PY, "-c", "import nightly; print(nightly.repeated_rules('%s'))" % d1], capture_output=True, text=True, cwd=str(HERE), env=env13)
    case("v13c night notes: a rule with a repeat date today is listed as taught twice", "nightly.repeated_rules", "(2" in r.stdout or ", 2)" in r.stdout, r.stdout.strip()[:100])

    # the shim Task Scheduler runs must read a config.json that starts with a byte order mark
    shim_dir = tmp / "shim-bom"
    shim_dir.mkdir(exist_ok=True)
    src = (HERE / "session_start.py").read_text("utf-8")
    shim_text = src.split("SHIM = '''", 1)[1].split("'''", 1)[0]
    (shim_dir / "run-nightly.py").write_text(shim_text, encoding="utf-8")
    (shim_dir / "config.json").write_bytes(b"\xef\xbb\xbf" + json.dumps({"kit_root": str(HERE.parent)}).encode())
    r = subprocess.run([PY, str(shim_dir / "run-nightly.py"), "--no-such-job"], capture_output=True, text=True, encoding="utf-8", env=env13)
    case("v13c night shim: a config.json with a byte order mark is read", "run-nightly.py", "JSONDecodeError" not in r.stderr and "Traceback" not in r.stderr.split("nightly.py")[0], (r.stderr or r.stdout).strip()[:100] or "ran")

    # the prompts and the notes beside the kit (the repo root is four folders above hooks/)
    top = HERE.parent.parent.parent.parent
    p1 = (top / "PROMPT-1.md").read_text("utf-8") if (top / "PROMPT-1.md").exists() else ""
    p2 = (top / "PROMPT-2.md").read_text("utf-8") if (top / "PROMPT-2.md").exists() else ""
    wn = (top / "WHATS-NEW-1.3.md").read_text("utf-8") if (top / "WHATS-NEW-1.3.md").exists() else ""
    if p1 and p2:
        case("v13c prompts: both resume (already done, skipping) and neither stalls on a question", "PROMPT-1.md, PROMPT-2.md",
             all("already done, skipping" in x and "Never stall on a question" in x for x in (p1, p2)), "both carry the two rules")
        case("v13c prompts: the lean pass defaults to leaving everything as it is", "PROMPT-1.md", "Leave everything as it is?" in p1 and "skipped by choice" in p1 and "I don't know" in p1, "default stated")
        case("v13c prompts: the Dropbox rule in CLAUDE.md is asked once with its exact wording", "PROMPT-1.md", "Step 4b" in p1 and "save NEW files into job folders" in p1 and "CLAUDE.md.bak" in p1, "Step 4b present")
        case("v13c prompts: Prompt 2 compares the two Claude versions, offers the deny lines, names the key scan", "PROMPT-2.md",
             "claude --version" in p2 and "anthropic.claude-code" in p2 and "settings_deny.py\" --apply" in p2 and "checked for pasted secret keys" in p2, "all three present")
        case("v13c prompts: a root MEMORY.md named by CLAUDE.md moves with its line, a memory index of another project is left alone", "PROMPT-1.md",
             "names the root `MEMORY.md`" in p1 and "never leave `claude.md` pointing" in p1.lower() and "left alone" in p1 and "folder may be empty" in p1, "Step 2 covers it")
        case("v13c prompts: a mirror that logs one file per run and an 'only when asked' Dropbox rule are covered", "PROMPT-1.md",
             "one log file per run" in p1 and "only save into Dropbox when I ask" in p1 and "Second Brain Dropbox Mirror" in p1, "Steps 3 and 4b cover it")
        case("v13c prompts: old studio skills AND agents are moved aside after a yes, the Dropbox plugin twice is ignored", "PROMPT-2.md",
             "studio-builder.md" in p2 and "agents-retired-2-oct" in p2 and "skills-retired-2-oct" in p2 and "Never delete" in p2 and "dropbox~g2" in p2 and "taste-review" in p2, "Step 2 covers it")
        bad = [n for n, t in (("PROMPT-1", p1), ("PROMPT-2", p2), ("WHATS-NEW", wn)) if "\u2014" in t or re.search(r"\w -- \w", t)]
        case("v13c prompts: no em dashes or double dashes", "PROMPT-1.md, PROMPT-2.md, WHATS-NEW-1.3.md", not bad, ", ".join(bad) or "clean")
        case("v13c notes: WHATS-NEW-1.3.md is at most 12 lines", "WHATS-NEW-1.3.md", 0 < len(wn.strip().splitlines()) <= 12, "%d lines" % len(wn.strip().splitlines()))
    else:
        case("v13c prompts: found beside the kit (skipped in a copy that carries no prompts)", "PROMPT-1.md", True, "not in this copy")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
