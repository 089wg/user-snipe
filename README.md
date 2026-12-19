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
 3  one word + swap           m1rage, l4vender
 4  two words + swap          noprom1ses
 5  random 3 letters          abc
 6  random 4 letters          abcd
 7  random 3 letters+digits   a0b
 8  random 4 letters+digits   a0bc
 9  4-6 digits (+1 letter)    48x32, 7316a
10  4-6 digits only           48213, 7316
11  everything above
 0  quit
```

Pick one or several, separated by commas (`1,4,6`). When you press **Ctrl+C**, it stops, shows a summary and returns to the menu.

**Swap** replaces one letter (sometimes two) with a look-alike digit: `i→1`, `o→0`, `e→3`, `a→4`, `s→5`.

## Command-line options

Run with options and it skips the menu and runs once.

```
python roblox_sniper.py --mode words           one aesthetic words
python roblox_sniper.py --mode combos          two-word combos
python roblox_sniper.py --mode swap            both swap types
python roblox_sniper.py --mode random --patterns 4l 4c
python roblox_sniper.py --mode digits          both digit options
python roblox_sniper.py --wordfile mine.txt    add your own words (one per line)
python roblox_sniper.py --hits-only            only print free names
python roblox_sniper.py --max-len 12           longest two-word name
```

## Speed

It starts at about 0.7 seconds between checks and speeds up while Roblox keeps answering (down to 0.3 seconds). When Roblox says "too many requests", it waits as long as Roblox asks, slows down, and remembers roughly where the limit was so it doesn't keep bouncing off it. After 5 errors in a row it pauses for a minute.

```
--delay 0.7        starting pause between checks, in seconds
--min-delay 0.3    fastest allowed pause (never below 0.25)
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
| `checked.txt` | every name checked (made on first run, ignored by git) |

## Good to know

- A name showing as **free** isn't guaranteed to be registrable. Roblox can still refuse some names when you sign up or change your username (filtered words, reserved names, and so on).
- Very short names and plain words are almost always taken. Two-word and swap names have much better odds.
- Roblox can change its site or endpoint at any time, which could break the tool.
- Changing a Roblox username costs Robux and has its own rules. Check Roblox's current policy.

## Disclaimer

This project is not affiliated with, endorsed by or sponsored by Roblox Corporation. "Roblox" is a trademark of its owner. Automated checking may be against Roblox's Terms of Use, and accounts or IP addresses that make a lot of automated requests can be limited or blocked. Use it at your own risk, keep the request rate reasonable, and don't use it to harass anyone or to take names for the purpose of impersonation or reselling.

## Help

dm **089wg** on Discord for help or questions.

## License

[MIT](LICENSE)
