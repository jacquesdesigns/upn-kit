# PROMPT 1: save point and clean-up

Open your second brain folder in VS Code (the folder that holds `CLAUDE.md`, `wiki` and `upn`), start a new Claude conversation, and paste everything below the line.

You can paste this again at any time. Every step first checks whether it is already done and skips itself if so, so a second run changes nothing and an interrupted run carries on where it stopped.

---

You are going to get my brain ready for a new working kit. Work through the steps in order. Rules for the whole job:

- Explain each step in one plain sentence before you do it. I am not technical.
- **Resume, never repeat.** Before each step, check whether it is already done (the checks are written in each step). If it is, say "Step N: already done, skipping" in one line and go to the next step. Running this prompt twice must change nothing the second time.
- **Never stall on a question.** Ask at most one yes or no question per step, and always say which answer you recommend. If I answer "skip", "I don't know", "later", or anything that is not a clear yes, take the safe answer ("leave everything as it is"), note it in the report as "skipped by choice", and carry on to the next step. A step I skipped can be done another day by pasting this prompt again.
- If a test fails, stop there, write down in the report where you stopped and what failed, and tell me in one sentence that pasting this prompt again will carry on from that step.
- Nothing is deleted. Anything that moves goes to an archive folder, and you tell me where.
- Ask me "yes or no" before anything that moves, switches off or changes a file, and show me exactly what will change first. Reading and listing need no question.
- `config.json` can start with a hidden byte order mark that Windows Notepad adds. Read it so that a mark does not matter (Python: `encoding="utf-8-sig"`), and when you write it, write plain UTF-8 with no mark, using Python (`json.dump`) and not PowerShell `Set-Content`, which adds one. If the file cannot be read as JSON, show me the problem and ask before rewriting it; never overwrite it blindly.
- When I have to type something back (a name, an email, a path, or a command such as `/context`), ask in plain text in your reply, never with a question form: the form hides the box I type in. Say "type it, then tell me", and wait.
- In Dropbox you may only read, and save new files; never overwrite, edit, move, rename or delete anything there. `20. RAW` is read-only. The only Dropbox-related change in this job is to my own mirror script, and only after I say yes.
- British English. No em dashes, no double dashes, in anything you write.
- After each step run one test, show me what it printed, and say PASS or FAIL. If a step fails, stop and tell me; do not work around it.
- **Do not change how my Dropbox copy of the brain works.** Its schedule, its target folder, its method (robocopy /MIR) and its hold logic (for example `_MIRROR-HOLD.txt`) stay exactly as they are. The only change this job makes to the mirror is adding the memory folder copy in Step 3, with my yes.
- Keep a short report as you go, in a file at `%USERPROFILE%\upn-kit-reports\prompt-1-report.md` (create the folder). That folder is outside my brain and outside Dropbox. If the file is already there, add to it under a new dated heading; never start it again.

## Step 0: look around

Run and show me: `python --version` (or `py --version`), `git --version`, `node --version`, `claude --version`. Say which of them are missing; do not install anything yet. Then tell me: the full path of this brain folder, whether it sits inside Dropbox or OneDrive (it must not), and how big it is (files and gigabytes). Find my Claude memory folder (it lives under `%USERPROFILE%\.claude\projects\`, in the folder named after this brain's path, then `memory`) and give me its full path.

## Step 1: which computer is which

Already done if `config.json` has both `role` and `second_use`: show me them in one line and skip. Otherwise ask me once, in these words: "Which computer is your main one, and how do you use the other: do you open the Dropbox copy of the brain directly, or pull it back first?" If I have only one computer, that computer is `main` and `second_use` is `not used`; do not ask. Wait for my answer. This computer is `main` if it holds the master brain (the one the mirror copies FROM), otherwise `second`. Create or update `%USERPROFILE%\.claude\upn-kit\config.json` now (make the folder if needed) with `role` (`main` or `second`) and `second_use` (`open-dropbox-copy` or `pull-back` or `not used`), keeping any other keys. If this brain sits inside a Dropbox path, that is normal for a second computer that opens the Dropbox copy; do not move it. Show me the file.

## Step 1b: a save point (git, outside Dropbox)

**Main computer only.** If `role` is `second` (set in Step 1, just before this), skip this step and Step 3 completely: the git history and the Dropbox copy belong to the main computer, and no `.git` is made inside a Dropbox copy. If the mirror already copies a `.git` folder into Dropbox, leave that as it is; the kit neither adds nor removes it.

Why: every later step can then be undone.

Already done if `git log --oneline --grep "Save point before the UPN kit"` shows a commit: show me that one line, say "already done, skipping", and go to Step 2. Do not make a second save point, and do not commit the changes I have made since: those are mine.

1. If this folder is not already a git repository, run `git init`. If it is, tell me and carry on.
2. Check `git config user.name` and `user.email`. If either is empty, ask me for a name and an email and set them for this repository only.
3. Make a `.gitignore` that leaves out: `20. RAW/`, `.raw/`, `.playwright-mcp/`, `node_modules/`, `.obsidian/workspace*.json`, any `claude-obsidian/` clone (it has its own git folder), temporary files, and any single file over 50 MB. Show me the list and wait for my yes before you write it.
4. Make the first save point: `git add -A` then `git commit -m "Save point before the UPN kit, <today's date>"`. Never run `git push` and never add a remote.
5. Test: show `git log --oneline -1`, `git status --short` (it should be empty) and the number of files committed. PASS only if the commit exists and the status is clean.

## Step 2: reshape the memory

Already done if all of these hold: the auto-memory `MEMORY.md` is under 150 lines and 15,000 bytes, there is no `MEMORY.md` at the root of the brain, and `memory\_archive` holds a `MEMORY-<date>-old.md`. Show me the three facts in one line and skip. If the index has grown past the limits since, say so and offer the plan below again for the index only.

Why: both of our setups have two "main" memory files competing, one of them is not loaded automatically, and the loaded one grows until entries drop off silently.

1. Read my auto-memory `MEMORY.md` (in the memory folder from Step 0; the folder may be empty, which is fine) and, if it exists, the `MEMORY.md` at the root of the brain (it may be the one real index, with the auto-memory folder empty). Tell me the size of each (bytes and lines) and how many memory files sit in the folder. Also tell me if my `CLAUDE.md` names the root `MEMORY.md` (for example "the one memory index") and show me that exact line. A `MEMORY.md` that sits in the memory folder of a different project (another folder under `%USERPROFILE%\.claude\projects\`) is not part of this job: list it as "left alone".
2. Make a plan and show it as a table, before touching anything:
   - ONE index only: the auto-memory `MEMORY.md`, because Claude Code loads that one by itself. The root `MEMORY.md` is archived, not deleted.
   - The index stays small: under 150 lines and 15,000 bytes. It holds one line per hub (area), not one line per fact.
   - One hub file per area (for example: bids, the website, Urban Hive, personal, Dropbox and the mirror, voice and style), each listing its facts with a short line and a link.
   - One fact per file, with a name, a one-line description, and the source and date of the fact. A fact keeps the wording it has now.
   - Show which existing line or file goes where. Anything you are not sure about stays where it is and is listed as "left alone".
3. Wait for my yes. Then do it: copy the old index(es) to `memory\_archive\MEMORY-<date>-old.md` (and the root one to `_archive\MEMORY-root-<date>.md` in the brain), write the new index and hubs. If `CLAUDE.md` named the root `MEMORY.md`, change only that line, in the same step and under the same yes, so it names the auto-memory index (which loads by itself) instead; first save a copy as `%USERPROFILE%\upn-kit-reports\CLAUDE.md.bak-<date>`, and show me the old and new line. Never leave `CLAUDE.md` pointing at a file that has moved.
4. Test: count the facts (lines starting with "- " or memory files) before and after; every old fact must appear somewhere in the new set. Show the two numbers, the new index size, and PASS only if nothing was lost, the index is under the limits, and no line of `CLAUDE.md` points at a file that is no longer there.

## Step 3: put the memory folder in the Dropbox mirror

Why: both reports found the memory folder is outside the brain, so my daily or weekly Dropbox copy does not back it up.

Already done if the mirror script already copies the memory folder (it names `_claude-memory` or my memory folder) and `config.json` already has `mirror_task`, `mirror_script`, `mirror_dest`, `allow`, `dropbox_roots` and `memory_dirs`. Then do not change the script or ask about it again; only do item 5 below, then go on.

1. Find my mirror: the Task Scheduler task that copies the brain into Dropbox (look at `powershell -NoProfile -Command "schtasks /query /fo list"` for names containing "mirror" or "Dropbox"; the name may begin with a backslash, for example `\Second Brain Dropbox Mirror`, and it may run weekly rather than daily, both are fine; always call schtasks through PowerShell like this, because Git Bash turns `/query` into a folder path), and the script it runs. Show me the task name and the full path of the script.
2. Do not touch the schedule (if `CLAUDE.md` says a different day or time from the task, tell me in one line and leave both as they are), the target, the /MIR method or the hold logic. Show me the exact lines you would add so that the memory folder is copied too, into a folder called `_claude-memory` next to the brain copy. Same method the script already uses (robocopy). Wait for my yes, keep a copy of the old script next to it as `<name>.bak-<date>`, then make the change.
3. Test: run the script once the way the task does, then list the copied memory folder and compare the file count with the source. PASS only if the counts match. (If running the script is slow or would copy gigabytes, tell me and ask first.)
4. Create or update `%USERPROFILE%\.claude\upn-kit\config.json` with these keys (add `mirror_dest`, the full path of the folder in Dropbox the mirror writes into, and put that same path in a list called `allow`, so the kit's Dropbox guard never gets in the way of the mirror, of pulling it back, or of editing inside it; keep any entries already there), keeping any that exist: `brain` (the brain folder), `memory_dirs` (a list with my memory folder; if I have a second memory folder for another project, ask me and add it), `mirror_task` (the task name), `mirror_script` (the script path). Ask me for `dropbox_roots`: the full path of the folder that holds my job folders in Dropbox (for example the server's projects folder), and add it as a list. Show me the file.
5. **The mirror's own log.** Read the mirror script and find the log file it writes (a path after `Add-Content`, `Out-File`, `>>` or `/LOG`). It may be one file, or a folder when the script writes one log file per run (then the folder is the path); the kit's health check reads the newest few files of a folder. Show me the path and ask me to confirm it, or to type `none` if there is no log. If I confirm, add it to `config.json` as `mirror_log`. The kit's health check reads that log and shows a red line if a robocopy crash (a negative exit code, for example `-1073741502`) was written down as "OK", which some copy scripts do. Then read the last 30 days of that log and tell me in one line how many such "OK" crashes you find. If there are some, offer once (yes or no, no is fine) to show me the one line of the script that decides OK or failed, so a negative code counts as a failure. Change nothing in the script without a yes, and keep the copy `<name>.bak-<date>` first. The schedule, the target and the /MIR method stay exactly as they are.

## Step 4: the lean pass (optional: switch off what is unused, delete nothing)

Why: skills and plugins I never use still cost attention. **This step is optional and the recommended answer is "leave everything as it is".** I can come back to it on another day.

Already done if the report says this step was done or skipped by choice. Then say so and go on.

1. List what is installed, short: my skills (`%USERPROFILE%\.claude\skills`, and `.claude\skills` in this brain), my plugins (`claude plugin list`) and which plugin hooks run at every session start and every turn. Show it as one small table: name, what it is for in one line. Do not search my conversation logs for how often each was used unless I ask; it is slow and not needed to decide.
2. Two things are named in the table:
   - **claude-obsidian**: I use it. Its hooks run at every session start and at the end of every turn, and the kit I am about to install does its own close-out, so the two overlap a little. Recommended: leave it exactly as it is. The only other option is to keep the plugin and its commands but switch its hooks off (back up its `hooks\hooks.json` as `hooks.json.off`, then leave an empty hooks file; a plugin update brings the hooks back). My wiki, notes and vault are not touched either way.
   - **superpowers**, if it is installed twice (two versions): recommended: leave both. The only other option is to switch off the older copy.
3. Ask me **once**, in these words: "Leave everything as it is? Say yes to skip this step (recommended), or tell me which items to switch off." Then:
   - "yes", "skip", "I don't know", "later", or no clear answer: change nothing, write "Step 4: skipped by choice, everything left as it is" in the report, and go to Step 4b. Do not ask again, do not explain the options again.
   - A clear list from me: do exactly what I named and nothing else. A plugin goes through `claude plugin disable <name>`; a skill folder moves to `%USERPROFILE%\.claude\_skills-off\` (so putting it back is one move).
4. Say plainly whether Graphify is installed anywhere (skills, plugins, MCP servers). One line.
5. Test: list what is on and what is off; start nothing new. PASS if the lists match what I agreed (when nothing was switched off, PASS means nothing changed).

## Step 4b: the Dropbox rule in my CLAUDE.md

Why: my `CLAUDE.md` may still say Claude must never add files to Dropbox. I have since agreed that Claude may save NEW files there, as long as nothing already there is overwritten, edited, moved, renamed or deleted. The kit enforces exactly that, so the two should say the same thing.

Already done if my brain's `CLAUDE.md` has no line forbidding new files in Dropbox, or already says new files are allowed. Then skip. A rule such as "only save into Dropbox when I ask for it in the request" counts as a restriction here: it is the same old rule in softer words, so it goes through this step too. Otherwise:

1. Show me the exact current line (or lines) about Dropbox in `CLAUDE.md`, and below it the exact wording you would put in its place:
   "Dropbox: Claude may read Dropbox and save NEW files into job folders there. It never overwrites, edits, moves, renames or deletes anything that is already in Dropbox, the Dropbox connector included. `20. RAW` is fully read-only: no new files either."
2. Ask me once, yes or no (recommended: yes; "only when asked" is also a fair answer, and if I prefer it, say so and leave the line as it is). On yes, make a copy `%USERPROFILE%\upn-kit-reports\CLAUDE.md.bak-<date>`, replace only those lines, and show me the result. On no, or anything unclear, change nothing and write "Step 4b: skipped by choice" in the report.
3. Test: show the Dropbox lines of `CLAUDE.md` now, and say PASS if they match what I agreed.

## Step 5: report

Show me the report file. It should list each step, what you changed, where anything was archived, and one of PASS, FAIL, "already done, skipping" or "skipped by choice". Tell me the full path. Then tell me the next step is Prompt 2, and not to start it in this conversation: open a new one. A step that failed or was skipped by choice never stops Prompt 2 from running, except Step 1 (the role) and Step 1b (the save point), which Prompt 2 needs.
