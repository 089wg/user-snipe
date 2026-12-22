```
#   #  #### ##### ####       #### #   # ##### ####  #####
#   # #     #     #   #     #     ##  #   #   #   # #
#   #  ###  ####  ####       ###  # # #   #   ####  ####
#   #     # #     #  #          # #  ##   #   #     #
 ###  ####  ##### #   #     ####  #   # ##### #     #####
```

# USER SNIPE

A terminal tool that checks whether **Roblox usernames** are free. It uses the same public username check the Roblox signup page uses, so there's **no login, no cookies and nothing to paste**. It tells you the moment a name comes back free.

- Pure Python, standard library only. Nothing to `pip install`.
- Menu-driven: pick what to snipe, press Ctrl+C to stop, and you're back at the menu.
- Themed word lists, extra name styles, and tools to verify your hits and recheck old names.
- Colored terminal UI with a text-art start screen.
- Speeds up on its own and slows down when Roblox pushes back.
- Remembers every name it checked, so a restart carries on where it stopped.

## Quick start

1. Install [Python 3.9+](https://www.python.org/downloads/) (on Windows, tick **Add python.exe to PATH**).
2. Download or clone this repo.
3. Run it:

| System | How |
| --- | --- |
| Windows | double-click `run.bat` (it can install Python for you with `winget`) |
| macOS / Linux | `./run.sh` (or `sh run.sh`) |
| Anywhere | `python roblox_sniper.py` |

## The menu

```
 1  one aesthetic words       lunar, velvet, mirage
 2  two aesthetic words       lunarvelvet
 3  word + tag                itsluna, lunacore, luna_xo
 4  one word + swap           m1rage, l4vender
 5  two words + swap          noprom1ses
 6  random 3 letters          abc
 7  random 4 letters          abcd
 8  random 3 letters+digits   a0b
 9  random 4 letters+digits   a0bc
10  random 5 letters          abcde
11  random 6 letters          abcdef
12  random 5 letters+digits   a0bc1
13  random 6 letters+digits   a0bc1d
14  everything above
 0  quit

tools
 v  verify my hits          check they're still free
 c  recheck old names       taken names older than 14 days
 h  show my hits
 e  export hits to hits.csv
 t  word theme: all         press t to change (all, soft, dark, nature, cosmic)
```

Pick one or several, separated by commas (`1,4,6`). Press **Ctrl+C** to stop and go back to the menu.

**Swap** replaces one letter (sometimes two) with a look-alike digit: `i→1`, `o→0`, `e→3`, `a→4`, `s→5`.

**Word themes:** about 460 built-in words across `soft`, `dark`, `nature` and `cosmic`, which gives about 211,000 two-word combinations. Press `t` to switch, or use `--theme`. Add your own with `--wordfile mywords.txt` (one word per line).

**The screen:** the bottom line always shows how many names you've searched, your hits, speed, elapsed time and the last name found. Hits are printed with a ★ and a beep (`--quiet` turns the beep off), and when you stop you get a list of everything found in that run.

**Tools:** `v` re-checks your saved hits to see which are still free. `c` rechecks taken names that haven't been checked for 14 days (`--recheck-days`), because names can free up later. `e` saves your hits as `hits.csv`.

## Command-line options

Run with `--mode` or `--patterns` and it skips the menu and runs once.

```
python roblox_sniper.py --mode words           one aesthetic words
python roblox_sniper.py --mode combos          two-word combos
python roblox_sniper.py --mode tags --theme dark
python roblox_sniper.py --mode swap            both swap types
python roblox_sniper.py --mode random --patterns 4l 5l 6c
python roblox_sniper.py --mode verify          check saved hits are still free
python roblox_sniper.py --mode recheck         recheck old taken names
python roblox_sniper.py --wordfile mine.txt    add your own words (one per line)
python roblox_sniper.py --hits-only --quiet    only print free names, no beep
python roblox_sniper.py --max-len 12           longest two-word name
```

## Speed

It starts at about 0.7 seconds between checks and speeds up while Roblox keeps answering (down to 0.3 seconds). When Roblox says "too many requests", it waits as long as Roblox asks (with a countdown on the status line), slows down, and remembers roughly where the limit was. After the first rate limit it also **learns how many checks it can do in a row and takes a short rest before reaching that point next time**. After 5 errors in a row it pauses for a minute.

```
--delay 0.7        starting pause between checks, in seconds
--min-delay 0.3    fastest allowed pause (never below 0.25)
--burst 0          checks before an automatic rest (0 = it learns the number)
--rest 2           minutes to rest between bursts
--fixed            no automatic speed changes, always use --delay
```

How fast you can actually go depends on Roblox's limits for your connection.

## Your own text art

The start screen shows whatever is in `art.txt`. Replace it with your own art. It's skipped automatically if your window is too small for it.

## Files

| File | What it is |
| --- | --- |
| `roblox_sniper.py` | the tool |
| `art.txt` | start-screen text art |
| `run.bat` / `run.sh` | launchers for Windows / macOS and Linux |
| `hits.txt` | free names it found (made on first run, ignored by git) |
| `hits.csv` | made by the export tool (ignored by git) |
| `checked.txt` | every name checked, with the time (made on first run, ignored by git) |

## Good to know

- A name showing as **free** isn't guaranteed to be registrable. Roblox can still refuse some names when you sign up or change your username (filtered words, reserved names, and so on).
- Very short names and plain words are almost always taken. Two-word and swap names have much better odds.
- Roblox can change its site or endpoint at any time, which could break the tool.
- Changing a Roblox username costs Robux and has its own rules. Check Roblox's current policy.

- **History lives in the tool's folder.** `checked.txt` and `hits.txt` sit next to the script, and the menu shows the folder they're saved in. If you download a new copy into a different folder, copy those two files across, or the new copy starts with an empty history and will check names again.
- It never checks the same name twice in a run, and if you leave two windows open from the same folder, each skips what the other has already checked. Saved hits are never written twice.
- The recheck tool (`c`) only rechecks names that have a saved time older than 14 days, so names checked before the time was saved are skipped.

## Disclaimer

This project is not affiliated with, endorsed by or sponsored by Roblox Corporation. "Roblox" is a trademark of its owner. Automated checking may be against Roblox's Terms of Use, and accounts or IP addresses that make a lot of automated requests can be limited or blocked. Use it at your own risk, keep the request rate reasonable, and don't use it to harass anyone or to take names for the purpose of impersonation or reselling.

## Help

dm **089wg** on Discord for help or questions.

## License

[MIT](LICENSE)
