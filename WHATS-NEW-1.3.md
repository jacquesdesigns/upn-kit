# What is new in kit 1.3 (for James and Jeremy: day to day, almost nothing changes)
1. **Nothing new to learn.** No new skills, commands or habits.
2. **A few more things are refused, with a plain reason.** Claude will not skip the brain's git saving checks, move the git hooks folder, or read password and key folders (`.ssh`, `.aws`, `.env` files). That is the kit working.
3. **A key scan before every git save.** If a save would put a pasted secret key or password into the brain, your own save is stopped with a message naming the file. The night save leaves just that file out and saves the rest.
4. **One amber line if a file was held back.** It points at the list (`keyscan-held.txt`). Take the key out of the file and the next night save clears the line.
5. **The start-of-session health check reads two more things:** your Dropbox copy's own log (red if it records a crash as "OK"), and whether the installed kit is older than the kit folder.
6. **Corrections count.** If you correct Claude on a rule it already has, the date is noted, and the night notes list rules you had to repeat in a week.
7. **Smaller things.** Claude is sent back if it calls a page done without opening it. One line appears if `MEMORY.md` is nearly full.
8. **Prompts 1 and 2 can be pasted again.** They skip what is done and never stop on a choice you cannot make.
9. **One amber line if you fall behind:** "the installed kit is older than the kit copy on this computer". It gives the two lines to type: `claude plugin marketplace update upn-marketplace`, then `claude plugin update upn-kit@upn-marketplace`.
