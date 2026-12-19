"""USER SNIPE, roblox username sniper.

Checks whether Roblox usernames are free using Roblox's public signup
username-validation endpoint. No login, no cookies, nothing to paste.

Run it with no options and you get a menu. Pick what to snipe, and press
Ctrl+C any time to stop and come back to the menu.

    python roblox_sniper.py                       menu
    python roblox_sniper.py --mode words          skip the menu, run once
    python roblox_sniper.py --mode swap           both swap types
    python roblox_sniper.py --mode digits
    python roblox_sniper.py --mode random --patterns 4l 4c
    python roblox_sniper.py --wordfile mine.txt   add your own words (one per line)

Speed: it starts fast and speeds up on its own while Roblox keeps answering,
then slows down whenever Roblox says "too many requests", remembering roughly
where that happened so it doesn't keep bouncing off the limit. It also waits
as long as Roblox asks, and backs off if errors pile up.
    --delay 0.7       starting pause between checks, in seconds
    --min-delay 0.3   fastest it's allowed to go (never below 0.25)
    --fixed           no auto speed changes, always use --delay

Name types:
    words       one aesthetic word          (lunar, velvet, mirage)
    combos      two aesthetic words joined  (lunarvelvet)
    swapwords   one word with a letter swapped for a digit   (m1rage)
    swapcombos  two words with a swap                        (noprom1ses)
    3l / 4l     random letters
    3c / 4c     random letters + digits, at least one digit
    digits      4-6 characters, mostly digits with one letter (48x32)
    numbers     4-6 digits only                              (48213)

Optional: art.txt next to this script holds the text art shown on the
start screen. Replace it with your own (only shown if the window is tall
enough for it).

Files next to this script:
    hits.txt      free names
    checked.txt   every name checked, so a restart picks up where it left off

Needs Python 3.9+ and nothing else.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import secrets
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
HITS = HERE / "hits.txt"
CHECKED = HERE / "checked.txt"
ART = HERE / "art.txt"

URL = "https://auth.roblox.com/v1/usernames/validate"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0"
CONTACT = "dm 089wg on dc for help/question"

LETTERS = "abcdefghijklmnopqrstuvwxyz"
ALNUM = LETTERS + "0123456789"

# Roblox rules: 3-20 chars, letters/digits/one underscore, no leading or
# trailing underscore. All-digit names are only tried by the "numbers" option.
VALID = re.compile(r"^(?!_)(?!.*_.*_)(?!.*_$)[a-z0-9_]{3,20}$")

AESTHETIC = """
abyss amber angel arcane ash aura aurora azure bliss bloom blush bonsai breeze cadence calm cascade
celeste chime cinder citrine cloud clover cobalt comet coral cosmic crescent crimson crystal dahlia
dawn daydream delight dew dove dream drift dusk dust echo eclipse eden elixir ember enigma ethereal
euphoria fable fairy fantasy fawn feather fern fable flora flare fleur flicker flora fog frost gale
garnet gem ghost glacier glimmer glint gloam glow golden grace halo harbor haven haze hazel heaven
hollow honey hush indigo iris isle ivory ivy jade jasmine jewel juniper karma kismet lace lagoon
lantern lark lavender leaf lilac lily linen lotus lucid lumen luna lunar lush lyric magic marble
meadow melody mellow mercury mirage mist misty moon moonlit moss muse mystic myth nebula nectar
night nimbus noir nova nymph oasis ocean olive onyx opal orbit orchid pastel pearl petal phantom
phoenix pixie plume pluto poise prism pulse quartz quiet rain raven reverie ripple rose ruby rue
sable saffron sage satin scarlet seraph serene shade shadow shimmer silk silver sketch sky slumber
smoke snow solace solstice sonnet soul spark spell spirit spring star stardust stellar still storm
stream sugar summer sunbeam sunlit sunset swan sweet tea teal tempest thorn thunder tide tidal
twilight umbra unity valley vapor veil velvet venus vesper vibe violet vivid void waltz wander
whisper wild willow wind winter wisp wish wonder xenon yarn zen zenith zephyr zinc
""".split()

# ---------------------------------------------------------------- terminal

os.system("")  # makes the Windows console understand colour codes
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
RST = "\033[0m" if COLOR else ""
BOLD = "\033[1m" if COLOR else ""
DIM = "\033[2m" if COLOR else ""


def fg(n: int) -> str:
    """256-colour foreground."""
    return f"\033[38;5;{n}m" if COLOR else ""


PINK, PURPLE, CYAN, GREEN, YELLOW, RED, GREY = fg(213), fg(141), fg(51), fg(84), fg(221), fg(203), fg(245)
GRADIENT = [93, 99, 135, 171, 207]  # purple to pink, one per banner row

FONT = {
    "U": ["█   █", "█   █", "█   █", "█   █", " ███ "],
    "S": [" ████", "█    ", " ███ ", "    █", "████ "],
    "E": ["█████", "█    ", "████ ", "█    ", "█████"],
    "R": ["████ ", "█   █", "████ ", "█  █ ", "█   █"],
    "N": ["█   █", "██  █", "█ █ █", "█  ██", "█   █"],
    "I": ["█████", "  █  ", "  █  ", "  █  ", "█████"],
    "P": ["████ ", "█   █", "████ ", "█    ", "█    "],
    " ": ["   ", "   ", "   ", "   ", "   "],
}

SCOPE = [
    "  ╭─┼─╮  ",
    " ╭╯ │ ╰╮ ",
    " ─┼─◉─┼─ ",
    " ╰╮ │ ╭╯ ",
    "  ╰─┼─╯  ",
]


def block_text(text: str) -> list[str]:
    rows = [""] * 5
    for ch in text:
        glyph = FONT[ch]
        for i in range(5):
            rows[i] += glyph[i] + " "
    return [r.rstrip() for r in rows]


def clear() -> None:
    if COLOR:
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


BANNER_LINES = 15  # rows the banner takes, for fitting the art above it


def load_art() -> list[str] | None:
    """The text art from art.txt, or None if it's missing or won't fit the window."""
    if not ART.exists():
        return None
    art = ART.read_text(encoding="utf-8", errors="replace").rstrip().splitlines()
    size = shutil.get_terminal_size((80, 24))
    if not art or len(art) + BANNER_LINES + 3 > size.lines or max(len(a) for a in art) > size.columns - 4:
        return None
    return art


def show_banner(art: list[str] | None = None) -> None:
    width = shutil.get_terminal_size((80, 24)).columns
    letters = block_text("USER SNIPE")
    wide = max(len(r) for r in letters)
    with_scope = width >= wide + len(SCOPE[0]) + 8

    print()
    if art:
        for i, line in enumerate(art):
            print("  " + fg(GRADIENT[min(4, i * 5 // len(art))]) + line + RST)
        print()

    rule = "  " + PURPLE + "·" + "─" * (min(width - 6, wide + (len(SCOPE[0]) + 3 if with_scope else 0))) + "·" + RST
    print(rule)
    print()
    for i, row in enumerate(letters):
        scope = (fg(51) + SCOPE[i] + RST + "   ") if with_scope else ""
        print("  " + scope + BOLD + fg(GRADIENT[i]) + row + RST)
    print()
    print("  " + PINK + "✦ " + RST + GREY + "roblox username sniper" + RST + PINK + " ✦" + RST)
    print("  " + CYAN + CONTACT + RST)
    print()
    print(rule)


# ---------------------------------------------------------------- checking


def is_valid_shape(name: str) -> bool:
    return bool(VALID.match(name)) and not name.isdigit()


def check(name: str) -> tuple[str, str]:
    """Returns (status, detail): free, taken, invalid, limited or error."""
    query = urllib.parse.urlencode({
        "request.username": name,
        "request.birthday": "2000-01-01",
        "request.context": "Signup",
    })
    req = urllib.request.Request(f"{URL}?{query}", headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return "limited", str(e.headers.get("Retry-After") or "")
        return "error", f"http {e.code}"
    except (urllib.error.URLError, TimeoutError, OSError):
        return "error", "network"
    except json.JSONDecodeError:
        return "error", "bad answer"

    code = data.get("code")
    if code == 0:
        return "free", ""
    if code == 1:
        return "taken", ""
    return "invalid", str(data.get("message", ""))[:40]  # 2 = filtered, 3 = bad format, ...


def read_names(path: Path) -> set[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return set()
    return {ln.split("\t")[0].strip().lower() for ln in text.splitlines() if ln.strip()}


# ---------------------------------------------------------------- name makers
# Each maker returns a function that gives the next untried name, or None
# when it has run out.


def make_words(words: list[str], done: set[str]):
    pool = [w for w in dict.fromkeys(words) if is_valid_shape(w) and w not in done]
    random.shuffle(pool)
    it = iter(pool)

    def nxt():
        for w in it:
            done.add(w)
            return w
        return None
    return nxt


def make_combos(words: list[str], done: set[str], max_len: int):
    pool = [w for w in dict.fromkeys(words) if w.isalpha()]

    def nxt():
        for _ in range(500):
            a, b = random.sample(pool, 2)
            name = a + b
            if len(name) <= max_len and name not in done and is_valid_shape(name):
                done.add(name)
                return name
        return None
    return nxt


SWAPS = {"i": "1", "o": "0", "e": "3", "a": "4", "s": "5"}


def swap_letters(name: str) -> str | None:
    """Swaps one letter (sometimes two) for a look-alike digit: mirage -> m1rage."""
    spots = [i for i, ch in enumerate(name) if ch in SWAPS]
    if not spots:
        return None
    count = 1 if random.random() < 0.7 or len(spots) == 1 else 2
    out = list(name)
    for i in random.sample(spots, count):
        out[i] = SWAPS[out[i]]
    return "".join(out)


def make_swap_words(words: list[str], done: set[str]):
    pool = [w for w in dict.fromkeys(words) if w.isalpha()]

    def nxt():
        for _ in range(500):
            name = swap_letters(random.choice(pool))
            if name and name not in done and is_valid_shape(name):
                done.add(name)
                return name
        return None
    return nxt


def make_swap_combos(words: list[str], done: set[str], max_len: int):
    pool = [w for w in dict.fromkeys(words) if w.isalpha()]

    def nxt():
        for _ in range(500):
            a, b = random.sample(pool, 2)
            name = swap_letters(a + b)
            if name and len(name) <= max_len and name not in done and is_valid_shape(name):
                done.add(name)
                return name
        return None
    return nxt


def make_numbers(done: set[str]):
    """4-6 digits and nothing else (48213)."""
    def nxt():
        for _ in range(300):
            name = "".join(secrets.choice("0123456789") for _ in range(random.randint(4, 6)))
            if name not in done and VALID.match(name):
                done.add(name)
                return name
        return None
    return nxt


def make_digits(done: set[str]):
    """4-6 characters: digits with one letter (Roblox refuses all-digit names)."""
    def nxt():
        for _ in range(300):
            n = random.randint(4, 6)
            chars = [secrets.choice("0123456789") for _ in range(n)]
            chars[secrets.randbelow(n)] = secrets.choice(LETTERS)
            name = "".join(chars)
            if name not in done and is_valid_shape(name):
                done.add(name)
                return name
        return None
    return nxt


def make_random(patterns: list[str], done: set[str]):
    def build(p: str) -> str:
        n = int(p[0])
        if p[1] == "l":
            return "".join(secrets.choice(LETTERS) for _ in range(n))
        while True:  # letters + digits, at least one digit
            name = "".join(secrets.choice(ALNUM) for _ in range(n))
            if any(c.isdigit() for c in name) and not name.isdigit():
                return name

    def nxt():
        for _ in range(300):
            name = build(random.choice(patterns))
            if name not in done and is_valid_shape(name):
                done.add(name)
                return name
        return None
    return nxt


# ---------------------------------------------------------------- menu

MENU = [
    ("words", "one aesthetic words", "lunar, velvet, mirage"),
    ("combos", "two aesthetic words", "lunarvelvet"),
    ("swapwords", "one word + swap", "m1rage, l4vender"),
    ("swapcombos", "two words + swap", "noprom1ses"),
    ("3l", "random 3 letters", "abc"),
    ("4l", "random 4 letters", "abcd"),
    ("3c", "random 3 letters+digits", "a0b"),
    ("4c", "random 4 letters+digits", "a0bc"),
    ("digits", "4-6 digits (+1 letter)", "48x32, 7316a"),
    ("numbers", "4-6 digits only", "48213, 7316"),
]
EVERYTHING = len(MENU) + 1


def show_menu(session: dict) -> None:
    print()
    print("  " + BOLD + PINK + "what do you want to snipe?" + RST)
    print()
    for i, (_, label, example) in enumerate(MENU, 1):
        print(f"   {PINK}{i:>2}{RST}  {label:<26}{DIM}{GREY}{example}{RST}")
    print(f"   {PINK}{EVERYTHING:>2}{RST}  {'everything above':<26}")
    print(f"   {GREY} 0  quit{RST}")
    print()
    print("  " + GREY + "pick one or more, separated by commas (example: 1,4,6)" + RST)
    if session["runs"]:
        print()
        print("  " + GREY + f"this session: {session['checked']} checked · " + RST + GREEN + f"{len(session['hits'])} free" + RST)
        if session["hits"]:
            print("  " + GREEN + "  " + ", ".join(session["hits"][-8:]) + RST + GREY + "   (all saved in hits.txt)" + RST)


def ask_menu(session: dict) -> set[str] | None:
    """Returns the picked name types, or None to quit."""
    show_menu(session)
    while True:
        try:
            raw = input("\n  " + CYAN + ">" + RST + " ").strip().lower().replace(" ", "")
        except (EOFError, KeyboardInterrupt):
            return None
        if raw in ("0", "q", "quit", "exit"):
            return None
        if raw in (str(EVERYTHING), "all", "a"):
            return {key for key, _, _ in MENU}
        picks = set()
        for part in raw.split(","):
            if part.isdigit() and 1 <= int(part) <= len(MENU):
                picks.add(MENU[int(part) - 1][0])
            elif part:
                picks = set()
                break
        if picks:
            return picks
        print("  " + RED + "x" + RST + f" type numbers from 1 to {EVERYTHING}, like 2 or 1,4,6 (0 to quit)")


# ---------------------------------------------------------------- running


def run(chosen: set[str], words: list[str], args, session: dict) -> None:
    """Checks names until Ctrl+C, then returns."""
    done = read_names(CHECKED) | read_names(HITS)
    makers = {}
    if "words" in chosen:
        makers["word"] = make_words(words, done)
    if "combos" in chosen:
        makers["combo"] = make_combos(words, done, args.max_len)
    if "swapwords" in chosen:
        makers["swap-word"] = make_swap_words(words, done)
    if "swapcombos" in chosen:
        makers["swap-combo"] = make_swap_combos(words, done, args.max_len)
    patterns = [p for p in ("3l", "4l", "3c", "4c") if p in chosen]
    if patterns:
        makers["+".join(patterns)] = make_random(patterns, done)
    if "digits" in chosen:
        makers["digits"] = make_digits(done)
    if "numbers" in chosen:
        makers["numbers"] = make_numbers(done)

    kinds = list(makers)
    checked = free = 0
    tries: dict[str, int] = {}
    backoff = 30
    delay = args.delay  # adapts: faster while all is well, slower after a rate limit
    learned = 0.0       # pace that got rate limited last time; we stay a bit slower than it
    bad_run = 0         # errors in a row (not counting dropped connections)
    started = time.time()
    pending: tuple[str, str] | None = None  # a name being retried
    turn = 0

    print()
    print("  " + BOLD + PINK + "sniping" + RST + "  " + CYAN + ", ".join(kinds) + RST)
    print("  " + GREY + "ctrl+c to stop and go back to the menu" + RST)
    print()

    with HITS.open("a", encoding="utf-8") as hits, CHECKED.open("a", encoding="utf-8") as log:
        try:
            while kinds:
                if pending:
                    kind, name = pending
                    pending = None
                else:
                    kind = kinds[turn % len(kinds)]
                    turn += 1
                    name = makers[kind]()
                    if name is None:
                        kinds.remove(kind)
                        print("  " + GREY + f"ran out of {kind} names" + RST)
                        continue

                status, detail = check(name)
                stamp = GREY + datetime.now().strftime("%H:%M:%S") + RST

                if status == "limited":
                    if not args.fixed:
                        learned = delay * 1.25
                        delay = min(max(delay * 1.5, delay + 0.3), 6.0)
                    try:  # Roblox may say how long to wait
                        wait_for = min(max(float(detail), 5.0), 120.0)
                    except ValueError:
                        wait_for = backoff
                    print(f"  {stamp}  {YELLOW}!{RST} {YELLOW}rate limited, waiting {wait_for:.0f}s, "
                          f"slowing to one check every {delay:.1f}s{RST}")
                    pending = (kind, name)
                    time.sleep(wait_for)
                    backoff = min(backoff * 2, 600)
                    continue
                if status == "error":
                    if detail != "network":
                        bad_run += 1
                        if bad_run >= 5:  # something's wrong; ease off instead of hammering
                            print(f"  {stamp}  {YELLOW}!{RST} {YELLOW}lots of errors in a row, pausing 60s{RST}")
                            delay = max(delay, 2.0)
                            bad_run = 0
                            time.sleep(60)
                    tries[name] = tries.get(name, 0) + 1
                    if tries[name] < 3:
                        pending = (kind, name)
                    if not args.hits_only:
                        print(f"  {stamp}  {YELLOW}?{RST} {YELLOW}{name:<20}{detail}{RST}")
                    time.sleep(10 if detail == "network" else delay)
                    continue

                backoff = 30
                bad_run = 0
                checked += 1
                log.write(f"{name}\t{status}\n")
                log.flush()
                if status == "free":
                    free += 1
                    session["hits"].append(name)
                    hits.write(f"{name}\t{kind}\t{datetime.now().isoformat(timespec='seconds')}\n")
                    hits.flush()
                    print(f"  {stamp}  {BOLD}{GREEN}+ {name:<20}FREE{RST}  {GREY}({kind}){RST}\a")
                elif not args.hits_only:
                    print(f"  {stamp}  {DIM}{GREY}- {name:<20}{status}{RST}")
                if not args.fixed:
                    learned *= 0.995  # slowly forget the old limit and probe a little faster again
                    delay = max(args.min_delay, learned, delay * 0.97)
                time.sleep(delay + random.uniform(0.0, 0.3))
        except KeyboardInterrupt:
            pass

    session["checked"] += checked
    session["runs"] += 1
    print()
    minutes = max((time.time() - started) / 60, 0.01)
    print("  " + PURPLE + "stopped" + RST + f"  {checked} checked · " + GREEN + f"{free} free" + RST
          + GREY + f" · ~{checked / minutes:.0f} per minute" + RST
          + (GREY + f" · saved in {HITS.name}" + RST if free else ""))
    time.sleep(1.5)


def splash() -> None:
    """Start screen with the text art. Skipped if there's no art or the window is too small."""
    art = load_art()
    if not art:
        return
    clear()
    show_banner(art)
    try:
        input("\n  " + GREY + "press enter to start" + RST + " ")
    except (EOFError, KeyboardInterrupt):
        pass


def main() -> None:
    ap = argparse.ArgumentParser(description="USER SNIPE: checks whether Roblox usernames are free.")
    ap.add_argument("--mode", choices=("all", "words", "combos", "swap", "random", "digits"), default="all")
    ap.add_argument("--patterns", nargs="+", choices=("3l", "4l", "3c", "4c"), default=["3l", "4l", "3c", "4c"],
                    help="random names to try (default: all four)")
    ap.add_argument("--wordfile", help="extra words, one per line (added to the built-in aesthetic list)")
    ap.add_argument("--max-len", type=int, default=14, help="longest two-word combo (default 14, max 20)")
    ap.add_argument("--delay", type=float, default=0.7, help="starting seconds between checks (default 0.7)")
    ap.add_argument("--min-delay", type=float, default=0.3, help="fastest allowed pause (default 0.3, minimum 0.25)")
    ap.add_argument("--fixed", action="store_true", help="don't change speed automatically")
    ap.add_argument("--hits-only", action="store_true", help="only print free names")
    args = ap.parse_args()
    args.max_len = max(6, min(20, args.max_len))
    args.delay = max(0.3, args.delay)
    args.min_delay = max(0.25, min(args.min_delay, args.delay))

    words = list(AESTHETIC)
    if args.wordfile:
        path = Path(args.wordfile)
        if not path.exists():
            sys.exit(f"  x can't find {args.wordfile}")
        words += [w for w in (ln.strip().lower() for ln in path.read_text(encoding="utf-8").splitlines()) if w]

    session = {"checked": 0, "hits": [], "runs": 0}

    # options given: run once and exit. No options: menu, and back to it after every stop.
    if len(sys.argv) > 1:
        chosen = set()
        if args.mode in ("all", "words"):
            chosen.add("words")
        if args.mode in ("all", "combos"):
            chosen.add("combos")
        if args.mode in ("all", "swap"):
            chosen.update(("swapwords", "swapcombos"))
        if args.mode in ("all", "random"):
            chosen.update(args.patterns)
        if args.mode in ("all", "digits"):
            chosen.update(("digits", "numbers"))
        show_banner()
        run(chosen, words, args, session)
        return

    try:
        splash()
        while True:
            clear()
            show_banner()
            chosen = ask_menu(session)
            if chosen is None:
                break
            run(chosen, words, args, session)
    except KeyboardInterrupt:
        pass
    print("\n  " + PINK + "bye ✦" + RST + "\n")


if __name__ == "__main__":
    main()
