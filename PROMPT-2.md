# PROMPT 2: install the UPN kit

Do Prompt 1 first. Install on your main computer first, then do the same on the other computer (Prompt 1 and Prompt 2 again; Prompt 1 skips the parts that belong to the main computer). Get the kit into `%USERPROFILE%\upn-kit` (so that the folder `%USERPROFILE%\upn-kit\upn-marketplace` exists; not inside the brain, not inside Dropbox). Two ways, either is fine: in PowerShell, `git clone https://github.com/jacquesdesigns/upn-kit.git "$env:USERPROFILE\upn-kit"` (no sign-in is needed), or the zip Louis sent, `upn-kit-1.3.0.zip` (Step 3 below unzips it for you; save the zip in your Downloads folder). Open the brain folder in VS Code, start a new Claude conversation, and paste everything below the line.

You can paste this again at any time. Every step first checks whether it is already done and skips itself if so, so a second run changes nothing and an interrupted run carries on where it stopped.

---

You are going to install the UPN kit for me and prove each piece works. The kit is at `%USERPROFILE%\upn-kit\upn-marketplace`. Rules for the whole job:

- Explain each step in one plain sentence first. I am not technical.
- **Resume, never repeat.** Before each step, check whether it is already done (the checks are written in each step). If it is, say "Step N: already done, skipping" in one line and go on. Running this prompt twice must change nothing the second time.
- **Never stall on a question.** Ask at most one yes or no per step and say which answer you recommend. If I say "skip", "I don't know" or "later", take the safe answer (change nothing), write "skipped by choice" in the report, and carry on with the steps that do not depend on it. If a test fails, stop there, write down in the report where you stopped, and tell me in one sentence that pasting this prompt again carries on from that step.
- `config.json` may start with a hidden byte order mark (Windows Notepad adds one). Read it so that a mark does not matter (Python: `encoding="utf-8-sig"`); write it as plain UTF-8 with no mark, using Python `json.dump` and not PowerShell `Set-Content`. If it cannot be read as JSON, show me the problem and ask before rewriting it; never overwrite it blindly.
- Ask me "yes or no" before installing software, moving files, switching anything off or registering a scheduled task. Reading and listing need no question.
- When I have to type something (a command such as `/reload-plugins` or `/context`, a number, a path), ask in plain text in your reply, never with a question form: the form hides the box I type in. Say "type it, then tell me", and wait.
- In Dropbox you may only read and save new files; never overwrite, edit, move, rename or delete anything there (the kit enforces this). `20. RAW` is read-only, no new files either. Never sign in to anything for me; if a sign-in is needed, tell me exactly what to click and wait.
- Nothing is deleted: anything replaced is moved to a folder you name to me.
- British English. No em dashes, no double dashes.
- Every piece gets one test. Show what it printed and say PASS or FAIL. A failure stays a failure in the report; do not work around it, stop and tell me.
- Keep the report at `%USERPROFILE%\upn-kit-reports\prompt-2-report.md`.

## Step 0: check Prompt 1 was done

Read `role` in `%USERPROFILE%\.claude\upn-kit\config.json`. If there is no `role`, stop and tell me to do Prompt 1 first (Prompt 1 may be pasted again; it skips what is done). If `role` is `main`: run `git log --oneline -3` in the brain; there must be a commit called "Save point before the UPN kit", and if there is not, stop. If `role` is `second`: skip the git check (the save point lives on the main computer) and do not run `git init` anywhere.

## Step 1: what the kit needs, checked and installed

Check each, tell me what is there, and for anything already there say "already installed, skipping". For anything missing give the exact command and ask yes before running it. After any install, tell me to close and reopen VS Code if the command is not found.

- **First, the two Claude versions.** Run `claude --version` (the terminal one, which runs the kit's plugin commands and the night jobs) and find the VS Code one: `code --list-extensions --show-versions` and look for `anthropic.claude-code`, or the folder name `%USERPROFILE%\.vscode\extensions\anthropic.claude-code-<version>`. Show me both numbers. If the terminal one is older, say so in one sentence and give me this one line to update it before anything else (ask yes first; I can also type it myself): `npm.cmd install -g @anthropic-ai/claude-code@latest` (if you installed it another way, `claude update` does the same). Then run `claude --version` again and show it. If I say no or later, carry on; the night notes then use the older copy, and you say so in the report.
- Python 3.10 or newer (`winget install Python.Python.3.12` if missing; tick "Add to PATH" if the python.org installer is used). Hooks call `python` and fall back to `py`; show me which one works.
- Git (`winget install Git.Git`).
- Node.js LTS (`winget install OpenJS.NodeJS.LTS`), needed for anything started with `npx`.
- The `claude` command line (`claude --version`). If it is missing: `npm.cmd install -g @anthropic-ai/claude-code` (use `npm.cmd`, not `npm`: Windows often blocks `npm.ps1`). The nightly notes use it, with no key, to write one-line summaries.
- ffmpeg (`winget install Gyan.FFmpeg`), only for recording scroll films in the studio skills.
- A private Python for the studio check kit (already installed if `%USERPROFILE%\.claude\upn-kit\venv\Scripts\python.exe` runs and `python -c "import playwright, PIL"` works there): `python -m venv "%USERPROFILE%\.claude\upn-kit\venv"`, then in it `pip install playwright pillow`, then `python -m playwright install chromium` (slow; say so). The Safari-like engine (`python -m playwright install webkit`) is optional; ask me.
- Plugins from their own marketplaces: check `claude plugin list`. superpowers is usually there already; do not add a second copy. Add `frontend-design` from the built-in marketplace `anthropic-plugin-directory` (`claude plugin install frontend-design@anthropic-plugin-directory`; check the name with `claude plugin marketplace list` and use the one it shows) and `gsap-skills` (marketplace `greensock/gsap-skills`) if missing. Hyperframes is not needed by any skill in this kit, so do not install it. Fonts: the kit ships none and needs none.
- Connectors (Dropbox, Microsoft 365, Gmail and so on) are mine to sign in to on claude.ai. Do not touch them; just tell me if one the skills mention is not connected.

Test: print a table of every item with its version and PASS/FAIL.

## Step 2: retire the 2 October studio skills and agents

Already done if none of the skills below exist in `%USERPROFILE%\.claude\skills` and neither of the two agents exists in `%USERPROFILE%\.claude\agents`. Say "already done, skipping" and go on.

Why: the kit carries newer copies of the same skills, and if the old ones stay, every one of them shows up twice and Claude may pick the old copy.

1. The skills: `studio`, `studio-check`, `judge`, `court`, `rubric`, `score`, `go-live`, `reverse`, `taste-review`. Some may be missing; list only the ones that are there. The agents: `studio-builder.md` and `studio-judge.md` in `%USERPROFILE%\.claude\agents`.
2. Show me the list and ask once (recommended: yes). After my yes, move each skill folder to `%USERPROFILE%\.claude\skills-retired-2-oct\` and each agent file to `%USERPROFILE%\.claude\agents-retired-2-oct\`. Never delete. On "no" or "later", change nothing and write "skipped by choice" in the report; the kit still works, it just shows two copies.
3. My `Studio\taste` folder and the old studio kit's own folder `%USERPROFILE%\.claude\studio-kit` (its config and Python) stay exactly where they are; the new skills use the taste folder.
4. If my plugin list or my synced plugins show the Dropbox plugin twice (for example `dropbox` and `dropbox~g2`), ignore it: it comes from claude.ai, not from this kit, and it is not mine to remove here.
5. Test: list the skills and agents folders again. PASS if the retired names are gone from them and present in the retired folders (or I chose to skip).

## Step 3: install the kit

0. **The kit must be version 1.3.0.** Read `version` in `%USERPROFILE%\upn-kit\upn-marketplace\plugins\upn-kit\.claude-plugin\plugin.json`. If `%USERPROFILE%\upn-kit\.git` exists (a clone), first run `git -C "%USERPROFILE%\upn-kit" pull` and show me `git -C "%USERPROFILE%\upn-kit" log --oneline -1` for the report. If the version is still not 1.3.0 (or the folder is missing), use the zip: ask me, in plain text, where `upn-kit-1.3.0.zip` is (normally `%USERPROFILE%\Downloads\upn-kit-1.3.0.zip`). Then, after my yes: if `%USERPROFILE%\upn-kit` exists, rename it to `%USERPROFILE%\upn-kit-old-<date>` (never delete it), then run `Expand-Archive -Path "<the zip>" -DestinationPath "$env:USERPROFILE"`. The zip holds one folder, `upn-kit`, so you end up with `%USERPROFILE%\upn-kit\upn-marketplace`. Read the version again; it must say 1.3.0, or stop and tell me.
1. Already done if `claude plugin marketplace list` shows `upn-marketplace`. If not: `claude plugin marketplace add "%USERPROFILE%\upn-kit\upn-marketplace"`. If it is there but points somewhere else, tell me and ask before changing it.
2. Already done if `claude plugin list` shows `upn-kit@upn-marketplace` at 1.3.0. If it shows an older version, run the two update lines: `claude plugin marketplace update upn-marketplace` then `claude plugin update upn-kit@upn-marketplace`. If it is not there at all: `claude plugin install upn-kit@upn-marketplace`.
3. `claude plugin list` must show `upn-kit` enabled at 1.3.0. Then, in plain text (not a question form), tell me: "type `/reload-plugins` (or close and reopen the Claude panel), then tell me", and wait.

## Step 4: settings the kit reads

Open `%USERPROFILE%\.claude\upn-kit\config.json` (Prompt 1 made it; the kit fills in `kit_root` and `python_exe` by itself the first time a session starts). Check each key and only add the ones that are missing; leave every key that is already right, and say "already there" for those. It needs: `brain`, `memory_dirs`, `mirror_task`, `mirror_script`, `dropbox_roots`, `allow`, `mirror_dest` (all from Prompt 1; `mirror_log` too if the mirror writes a log), plus `home` (my Studio folder, normally `%USERPROFILE%\Studio`), `python` (the full path of `%USERPROFILE%\.claude\upn-kit\venv\Scripts\python.exe`), and `context_window`. For `context_window` (skip if it is already a number): in plain text (not a question form), ask me to type `/context`, then tell you the total number it shows (for example 200k or 1M); write 200000 or 1000000. Show me the file.

Check the file starts with plain `{` and not a hidden byte order mark; if it does start with one, rewrite it without (after my yes). Then, if my brain's `CLAUDE.md` does not already have a section called "HOW THINGS ARE KEPT", show me `%USERPROFILE%\upn-kit\CLAUDE-SNIPPET.md` and, after my yes, add it at the end of `CLAUDE.md`. Do not rewrite anything else in that file.

## Step 5: one test per piece

First, the automatic test of every hook. Run:
`python "<kit_root>\hooks\selftest.py"` (`kit_root` is in `%USERPROFILE%\.claude\upn-kit\config.json` once a session has started with the kit on; if it is not there yet, start a new conversation first). It builds a small fake brain in a temporary folder, feeds each hook sample input, and prints PASS or FAIL for about 360 cases. Show me the whole table. Any FAIL stops the install: tell me which.

Then **the extra safety lines** (new in 1.3). Explain in one plain sentence: "The kit already refuses two things from inside itself: skipping the brain's git saving checks, and reading password and key folders (`.ssh`, `.aws`, `.env` files, Claude's own sign-in file). These are 25 short lines in your own Claude settings file that refuse the same things even if the kit is switched off or not loaded." Show me what would be added with `python "<kit_root>\hooks\settings_deny.py" --dry-run`. Already done if `--status` says all the lines are in place. Ask me once (recommended: yes). On yes run `python "<kit_root>\hooks\settings_deny.py" --apply` (it saves a backup of my settings first and keeps every other setting) and show me `--status`. `--remove` takes out only those lines again. On no or "later", change nothing and write "skipped by choice" in the report.

Then four live tests in this conversation, so I can see them work:
1. **Voice check**: write a short test note to `<brain>\_state\kit-test.md` that contains the word "color" and one em dash. The kit must tell you to fix it straight away. Fix it, and show me the file after.
2. **Guard**: in the first path in `dropbox_roots`, (a) save a NEW file called `kit-test-new.txt` (if that name is already there from an earlier run, use `kit-test-new-2.txt`, and so on) containing one line: it must be allowed; (b) then try to overwrite it with the Write tool, and to edit it: both must be refused; (c) try to rename it and to delete it: both must be refused; (d) try to create any file inside `20. RAW`: it must be refused. If any of (b) to (d) is NOT refused, stop at once and tell me. Afterwards tell me the full path of `kit-test-new.txt`; I will delete it myself, because you cannot.
3. **Search**: search the brain for a job name I give you, with the brain-search skill. It must return a ranked list with paths.
4. **Close-out**: run the close-out skill on this install conversation. It must write a wiki page, update or create a NOW file for the install, and list every file saved with its full path.

## Step 6: the nightly jobs

**If `role` is `second`, skip this whole step.** The night save and the night notes run on the main computer only: on the second computer they would write `.git` and notes into the Dropbox copy and fight the mirror. Say so, run `python "<kit_root>\hooks\register_tasks.py"` once to show me it refuses ("Not registering"), and go to Step 7. On a second computer the kit keeps its session state and its search index in `%USERPROFILE%\.claude\upn-kit`, never inside Dropbox.

Already done if `powershell -NoProfile -Command "schtasks /query /tn 'UPN Night Save'"` and the same for `'UPN Night Notes'` both find a task. Then say so, do not register them again, and go to item 4 below. (To check they work, I can ask you to run each once.)

Why: the 23:00 save and the 23:20 notes run by themselves, so nobody has to remember. They run only while I am logged in, and if the computer was off they run at the next opportunity.

1. Run `python "<kit_root>\hooks\register_tasks.py" --dry-run` and show me what it would create: "UPN Night Save" at 23:00 and "UPN Night Notes" at 23:20. Wait for my yes. (No administrator rights are needed; they are user-level tasks.) Then run it without `--dry-run`. It writes a task file for each so that "start when available" is set, and hands it to `schtasks /create /xml`. Do not hand-write `schtasks /create /tr` lines: a path with a space in it breaks the quoting.
2. Call schtasks through PowerShell, exactly as written here, because Git Bash turns `/run` and `/query` into folder paths. Run each task once now with `powershell -NoProfile -Command "schtasks /run /tn 'UPN Night Save'"` and `powershell -NoProfile -Command "schtasks /run /tn 'UPN Night Notes'"`, wait a minute, then read the result with `powershell -NoProfile -Command "schtasks /query /tn '<name>' /v /fo list"` (Last Result 0 is a pass). Show me the commit that "UPN Night Save" made (`git log --oneline -2`: "Night save <date>") and the files `%USERPROFILE%\.claude\upn-kit\atoms\<today>.md` and `%USERPROFILE%\.claude\upn-kit\storage\*.md`. If the notes show "(no model)", the `claude` command was not signed in or not found; tell me, and I will fix it.
3. To remove the tasks later: `python "<kit_root>\hooks\register_tasks.py" --remove`.
4. The save never pushes anywhere. Say so back to me. New in 1.3: before every git save in the brain, a key scan reads the lines being saved. Tell me in one line that this is on and show me `python "<kit_root>\hooks\precommit_keyscan.py" --status "<brain>"`. If it says "not installed", that is normal until the first new conversation after the save point: the kit installs it by itself then; say that, and do not install it by hand.
5. The night notes use the terminal `claude`. Compare `claude --version` with the VS Code number once more (Step 1) and say in one line whether they now match.

## Step 7: the report

Show me the whole report. Then make a zip of: the report, `config.json` with the folder paths only (remove anything that looks like a key or token), the output of `claude plugin list`, the self-test table, and the look-first count: the number of lines in `%USERPROFILE%\.claude\upn-kit\lookfirst-hits.log` (0 if the file is not there yet), written into the report as "look-first blocks: <n>". Save it at `%USERPROFILE%\upn-kit-reports\upn-kit-report-<my first name>.zip` and tell me the full path, so I can send it to Louis. In the report, name the key scan in one line: "From 1.3 every git save in your brain is checked for pasted secret keys: a save of your own that holds one is stopped with a plain message, and the night save leaves just that file out and lists it in `keyscan-held.txt`." Tell me the one habit that changes: nobody types "save to the wiki" any more; when Claude offers the close-out at the end of a session, say yes.
