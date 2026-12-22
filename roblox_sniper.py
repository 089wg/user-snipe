"""USER SNIPE, roblox username sniper.

Checks whether Roblox usernames are free using Roblox's public signup
username-validation endpoint. No login, no cookies, nothing to paste.

Run it with no options and you get a menu. Pick what to snipe, and press
Ctrl+C any time to stop and come back to the menu.

    python roblox_sniper.py                       menu
    python roblox_sniper.py --mode words          skip the menu, run once
    python roblox_sniper.py --mode tags --theme dark
    python roblox_sniper.py --mode swap           both swap types
    python roblox_sniper.py --mode random --patterns 4l 5l
    python roblox_sniper.py --mode verify         check your saved hits are still free
    python roblox_sniper.py --mode recheck        recheck old taken names
    python roblox_sniper.py --wordfile mine.txt   add your own words (one per line)

Pacing: it starts fast and speeds up on its own while Roblox keeps answering,
then slows down whenever Roblox says "too many requests", remembering roughly
where that happened. It waits as long as Roblox asks (with a countdown), and
after the first rate limit it learns how many checks it can do and takes a
short rest before reaching that point next time.
    --delay 0.7       starting pause between checks, in seconds
    --min-delay 0.3   fastest it's allowed to go (never below 0.25)
    --burst 0         checks before an automatic rest (0 = learns it)
    --rest 2          minutes to rest between bursts
    --fixed           no auto speed changes, always use --delay
    --quiet           no beep when a name is found

Name types:
    words       one aesthetic word                           (lunar, velvet)
    combos      two aesthetic words joined                   (lunarvelvet)
    tagged      a word with a tag                            (itsluna, lunacore, luna_xo)
    swapwords   one word with a letter swapped for a digit   (m1rage)
    swapcombos  two words with a swap                        (noprom1ses)
    3l 4l 5l 6l random letters                               (abcde)
    3c 4c 5c 6c random letters + digits, at least one digit  (a0bc1)

Word themes (press t in the menu, or --theme): all, soft, dark, nature, cosmic.
Add your own words with --wordfile.

Menu tools: v verify your hits, c recheck old taken names (older than 14 days),
h show hits, e export hits to hits.csv, t change word theme.

Optional: art.txt next to this script holds the start-screen text art.

Files next to this script:
    hits.txt      free names
    hits.csv      made by the export tool
    checked.txt   every name checked (with the time), so restarts never recheck one

Needs Python 3.9+ and nothing else.
"""

from __future__ import annotations

import argparse
import csv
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
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
HITS = HERE / "hits.txt"
HITS_CSV = HERE / "hits.csv"
CHECKED = HERE / "checked.txt"
ART = HERE / "art.txt"

URL = "https://auth.roblox.com/v1/usernames/validate"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0"
CONTACT = "dm 089wg on dc for help/question"

LETTERS = "abcdefghijklmnopqrstuvwxyz"
ALNUM = LETTERS + "0123456789"

# Roblox rules: 3-20 chars, letters/digits/one underscore, no leading or
# trailing underscore, can't be all digits.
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

DARK = """
ashen alchemy bane belladonna blight bloodmoon bone burial cadaver cathedral chalice cemetery chaos
coffin corvid crypt curse dagger decay demon dirge doom dread elegy eerie exile fallen fang fate
fiend gallows gargoyle gloom gothic grave grim grimoire haunt hex hymn inferno lament lethal
macabre mausoleum mourn necro nightfall noctis obsidian omen oracle pallor plague poison relic
requiem reaper rot ruin rune shroud sinister sorrow specter spine tomb torment vampire venom vex
vigil vow warlock wraith wither witch wolfsbane wrath zealot
""".split()

NATURE = """
acorn alder aspen bamboo bark basil bay birch blossom bluebell bramble brook bud bumble buttercup
canopy cedar cherry chestnut clementine cliff cove creek daisy dandelion dune elm fennel fig finch
fir fjord flax fleece foxglove garden glade grove harvest hawthorn heather hickory honeysuckle
hyacinth lake larch laurel lichen magnolia mallow maple marigold mint mulberry nettle oak orchard
pebble peony pine plum poppy pond prairie primrose reed river rosemary sequoia sorrel spruce
sprout stone sunflower thistle thyme tulip twig vine walnut wheat wildflower wisteria yarrow yew
zinnia
""".split()

COSMIC = """
aether andromeda apollo astral asteroid atlas axis bolide cassiopeia celestial centauri cosmos
corona crater cygnus delta draco equinox exosphere flux galaxy gamma gemini gravity helios horizon
hyperion jupiter kepler komet lumina lunaris lyra magnetar mars meteor milkyway nadir neptune
neutron nexus oberon orion parsec perihelion photon pulsar quasar quantum radiant rigel saturn
sirius solaris spectra sputnik supernova taurus titan triton universe vega vector vortex zodiac
""".split()

THEMES = {"soft": AESTHETIC, "dark": DARK, "nature": NATURE, "cosmic": COSMIC}
THEME_ORDER = ("all", "soft", "dark", "nature", "cosmic")

PREFIXES = "its the xo not real just only hey mx".split()
SUFFIXES = "core xo era wav ish zone club hq world diary archive files".split()


def build_words(theme: str, extra: list[str]) -> list[str]:
    """The word pool for a theme ("all" mixes every theme), plus any words from --wordfile."""
    pool = [w for ws in THEMES.values() for w in ws] if theme == "all" else list(THEMES[theme])
    pool += extra
    return [w for w in dict.fromkeys(x.lower() for x in pool) if w.isalpha() and len(w) >= 3]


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


def read_history() -> dict[str, tuple[str, str | None]]:
    """name -> (last status, last time checked or None), from checked.txt."""
    out: dict[str, tuple[str, str | None]] = {}
    try:
        text = CHECKED.read_text(encoding="utf-8")
    except FileNotFoundError:
        return out
    for ln in text.splitlines():
        parts = [x.strip() for x in ln.split("\t")]
        if parts[0]:
            out[parts[0].lower()] = (parts[1] if len(parts) > 1 else "", parts[2] if len(parts) > 2 else None)
    return out


def read_hits() -> list[tuple[str, str, str]]:
    """(name, kind, time) for every hit in hits.txt, oldest first."""
    try:
        text = HITS.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    rows = []
    for ln in text.splitlines():
        parts = [x.strip() for x in ln.split("\t")]
        if parts[0]:
            rows.append((parts[0].lower(), parts[1] if len(parts) > 1 else "", parts[2] if len(parts) > 2 else ""))
    return rows


def old_taken(days: float) -> list[str]:
    """Names last seen as taken at least `days` ago (names with no saved time are skipped)."""
    cutoff = datetime.now() - timedelta(days=days)
    out = []
    for name, (status, stamp) in read_history().items():
        if status != "taken":
            continue
        try:
            when = datetime.fromisoformat(stamp) if stamp else None
        except ValueError:
            when = None
        if when is not None and when <= cutoff:
            out.append(name)
    random.shuffle(out)
    return out


def export_hits() -> int:
    rows = read_hits()
    with HITS_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "kind", "time"])
        w.writerows(rows)
    return len(rows)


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


def make_tagged(words: list[str], done: set[str], max_len: int):
    """A word with a tag: itsluna, the_luna, lunacore, luna.xo"""
    pool = [w for w in dict.fromkeys(words) if w.isalpha()]

    def nxt():
        for _ in range(500):
            w = random.choice(pool)
            sep = random.choice(("", "_"))
            name = random.choice(PREFIXES) + sep + w if random.random() < 0.5 else w + sep + random.choice(SUFFIXES)
            if len(name) <= max_len and name not in done and is_valid_shape(name):
                done.add(name)
                return name
        return None
    return nxt


def make_list(names: list[str]):
    """Goes through a fixed list of names once, in order."""
    it = iter(names)

    def nxt():
        return next(it, None)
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
    ("tagged", "word + tag", "itsluna, lunacore, luna.xo"),
    ("swapwords", "one word + swap", "m1rage, l4vender"),
    ("swapcombos", "two words + swap", "noprom1ses"),
    ("3l", "random 3 letters", "abc"),
    ("4l", "random 4 letters", "abcd"),
    ("3c", "random 3 letters+digits", "a0b"),
    ("4c", "random 4 letters+digits", "a0bc"),
    ("5l", "random 5 letters", "abcde"),
    ("6l", "random 6 letters", "abcdef"),
    ("5c", "random 5 letters+digits", "a0bc1"),
    ("6c", "random 6 letters+digits", "a0bc1d"),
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

    hits = read_hits()
    old = len(old_taken(session["recheck_days"]))
    print()
    print("  " + BOLD + PINK + "tools" + RST)
    print(f"   {PINK} v{RST}  {'verify my hits':<26}{DIM}{GREY}{len(hits)} saved, check they're still free{RST}")
    print(f"   {PINK} c{RST}  {'recheck old names':<26}{DIM}{GREY}{old:,} taken names older than {session['recheck_days']:g} days{RST}")
    print(f"   {PINK} h{RST}  {'show my hits':<26}")
    print(f"   {PINK} e{RST}  {'export hits to hits.csv':<26}")
    print(f"   {PINK} t{RST}  {'word theme: ' + session['theme']:<26}{DIM}{GREY}press t to change ({', '.join(THEME_ORDER)}){RST}")

    past = len(read_names(CHECKED))
    print()
    print("  " + GREY + f"files saved in: {HERE}" + RST)
    if past or hits:
        print("  " + GREY + f"history: {past:,} names checked (never rechecked) · {len(hits)} hits saved" + RST)
    if session["runs"]:
        print("  " + GREY + f"this session: {session['checked']} checked · " + RST + GREEN + f"{len(session['hits'])} free" + RST)
        if session["hits"]:
            print("  " + GREEN + "  " + ", ".join(session["hits"][-8:]) + RST)


def show_hits() -> None:
    rows = read_hits()
    print()
    if not rows:
        print("  " + GREY + "no hits yet" + RST)
        return
    print("  " + BOLD + PINK + f"{len(rows)} hits" + RST + GREY + "  (newest last, all saved in hits.txt)" + RST)
    print()
    for name, kind, when in rows[-40:]:
        print(f"   {GREEN}{name:<24}{RST}{GREY}{kind:<12}{when.replace('T', ' ')}{RST}")
    if len(rows) > 40:
        print("  " + GREY + f"... and {len(rows) - 40} older ones in hits.txt" + RST)
    print()
    print("  " + GREY + "copy-friendly: " + RST + ", ".join(n for n, _, _ in rows[-40:]))


def ask_menu(session: dict) -> set[str] | None:
    """Shows the menu. Returns the picked name types, or None to quit. Tool keys are handled here."""
    note = ""
    while True:
        clear()
        show_banner()
        show_menu(session)
        if note:
            print("\n  " + note)
            note = ""
        try:
            raw = input("\n  " + CYAN + ">" + RST + " ").strip().lower().replace(" ", "")
        except (EOFError, KeyboardInterrupt):
            return None
        if raw in ("0", "q", "quit", "exit"):
            return None
        if raw in (str(EVERYTHING), "all", "a"):
            return {key for key, _, _ in MENU}
        if raw == "t":
            session["theme"] = THEME_ORDER[(THEME_ORDER.index(session["theme"]) + 1) % len(THEME_ORDER)]
            continue
        if raw == "h":
            show_hits()
            try:
                input("\n  " + GREY + "press enter to go back" + RST + " ")
            except (EOFError, KeyboardInterrupt):
                return None
            continue
        if raw == "e":
            note = GREEN + f"exported {export_hits()} hits to {HITS_CSV.name}" + RST
            continue
        if raw == "v":
            if not read_hits():
                note = YELLOW + "no hits saved yet, nothing to verify" + RST
                continue
            return {"verify"}
        if raw == "c":
            if not old_taken(session["recheck_days"]):
                note = YELLOW + f"no taken names older than {session['recheck_days']:g} days yet" + RST
                continue
            return {"recheck"}
        picks = set()
        for part in raw.split(","):
            if part.isdigit() and 1 <= int(part) <= len(MENU):
                picks.add(MENU[int(part) - 1][0])
            elif part:
                picks = set()
                break
        if picks:
            return picks
        note = RED + "x" + RST + f" type numbers from 1 to {EVERYTHING}, like 2 or 1,4,6 (or v, c, h, e, t, 0)"


# ---------------------------------------------------------------- running


def run(chosen: set[str], words: list[str], args, session: dict) -> None:
    """Checks names until Ctrl+C, then returns."""
    done = read_names(CHECKED) | read_names(HITS)
    seen_run: set[str] = set()                  # every name sent for checking in this run
    external: set[str] = set()                  # names another window logged since we started
    hit_names = {n for n, _, _ in read_hits()}  # hits already saved
    loops = 0
    makers = {}
    if "verify" in chosen:
        makers["verify"] = make_list(list(dict.fromkeys(n for n, _, _ in read_hits())))
    if "recheck" in chosen:
        makers["recheck"] = make_list(old_taken(args.recheck_days))
    if "words" in chosen:
        makers["word"] = make_words(words, done)
    if "combos" in chosen:
        makers["combo"] = make_combos(words, done, args.max_len)
    if "tagged" in chosen:
        makers["tagged"] = make_tagged(words, done, args.max_len)
    if "swapwords" in chosen:
        makers["swap-word"] = make_swap_words(words, done)
    if "swapcombos" in chosen:
        makers["swap-combo"] = make_swap_combos(words, done, args.max_len)
    patterns = [p for p in ("3l", "4l", "3c", "4c", "5l", "6l", "5c", "6c") if p in chosen]
    if patterns:
        makers["+".join(patterns)] = make_random(patterns, done)

    kinds = list(makers)
    checked = free = 0
    found: list[str] = []
    last_hit = ""
    tries: dict[str, int] = {}
    backoff = 30
    delay = args.delay   # adapts: faster while all is well, slower after a rate limit
    learned = 0.0        # pace that got rate limited last time; we stay a bit slower than it
    bad_run = 0          # errors in a row (not counting dropped connections)
    burst = args.burst   # checks before a rest (0 = learns it after the first rate limit)
    since_rest = 0
    bell = "" if args.quiet else "\a"
    started = time.time()
    pending: tuple[str, str] | None = None  # a name being retried
    turn = 0

    def draw(note: str = "") -> None:
        """The live status line, always the last line on screen."""
        if not COLOR:
            return
        secs = max(time.time() - started, 0.01)
        clock = f"{int(secs) // 3600}:{int(secs) % 3600 // 60:02d}:{int(secs) % 60:02d}"
        segs = [("▸ ", PURPLE), ("searched ", GREY), (f"{checked:,}", BOLD), ("   hits ", GREY),
                (str(free), BOLD + GREEN), (f"   · ~{checked / (secs / 60):.0f}/min · {delay:.1f}s · {clock}", GREY)]
        if note:
            segs.append(("   " + note, YELLOW))
        elif last_hit:
            segs.append(("   last: " + last_hit, GREEN))
        room = shutil.get_terminal_size((80, 24)).columns - 8
        out, used = "", 0
        for text, color in segs:
            if used + len(text) > room:
                break
            out += color + text + RST
            used += len(text)
        sys.stdout.write("\r\033[K  " + out)
        sys.stdout.flush()

    def emit(msg: str) -> None:
        """Prints a line above the status line, then redraws the status line."""
        if COLOR:
            sys.stdout.write("\r\033[K")
        print(msg)
        draw()

    def pause(seconds: float, label: str) -> None:
        """Waits with a countdown on the status line. Ctrl+C still stops everything."""
        for left in range(int(seconds), 0, -1):
            draw(f"{label} {left // 60}:{left % 60:02d}")
            time.sleep(1)
        draw()

    print()
    print("  " + BOLD + PINK + "sniping" + RST + "  " + CYAN + ", ".join(kinds) + RST)
    extra = f" · rests {args.rest:g} min after every {burst} checks" if burst else ""
    print("  " + GREY + "ctrl+c to stop and go back to the menu" + extra + RST)
    print()
    draw()

    with HITS.open("a", encoding="utf-8") as hits, CHECKED.open("a", encoding="utf-8") as log:
        try:
            while kinds:
                loops += 1
                if loops % 25 == 0:  # pick up names that another window has checked meanwhile
                    external = read_names(CHECKED) | read_names(HITS)
                if pending:
                    kind, name = pending
                    pending = None
                else:
                    kind = kinds[turn % len(kinds)]
                    turn += 1
                    name = makers[kind]()
                    if name is None:
                        kinds.remove(kind)
                        emit("  " + GREY + f"ran out of {kind} names" + RST)
                        continue
                    if kind not in ("verify", "recheck"):
                        if name in seen_run or name in external:  # never check a name twice
                            continue
                        seen_run.add(name)

                status, detail = check(name)
                stamp = GREY + datetime.now().strftime("%H:%M:%S") + RST

                if status == "limited":
                    if not args.fixed:
                        learned = delay * 1.25
                        delay = min(max(delay * 1.5, delay + 0.3), 6.0)
                    if burst:
                        burst = max(15, int(burst * 0.7))
                    elif since_rest >= 30:  # learn: from now on rest a bit before the point that limited us
                        burst = int(since_rest * 0.8)
                    try:  # Roblox may say how long to wait
                        wait_for = min(max(float(detail), 5.0), 120.0)
                    except ValueError:
                        wait_for = backoff
                    emit(f"  {stamp}  {YELLOW}!{RST} {YELLOW}rate limited, waiting {wait_for:.0f}s, "
                         f"slower pace ({delay:.1f}s)" + (f", shorter bursts ({burst})" if burst else "") + RST)
                    pending = (kind, name)
                    pause(wait_for, "rate limited, resuming in")
                    backoff = min(backoff * 2, 600)
                    since_rest = 0
                    continue
                if status == "error":
                    if detail != "network":
                        bad_run += 1
                        if bad_run >= 5:  # something's wrong; ease off instead of hammering
                            emit(f"  {stamp}  {YELLOW}!{RST} {YELLOW}lots of errors in a row, pausing 1 minute{RST}")
                            delay = max(delay, 2.0)
                            bad_run = 0
                            pause(60, "errors, resuming in")
                    tries[name] = tries.get(name, 0) + 1
                    if tries[name] < 3:
                        pending = (kind, name)
                        again = f"try {tries[name]} of 3, retrying"
                    else:
                        again = "try 3 of 3, skipping it"
                    if not args.hits_only:
                        emit(f"  {stamp}  {YELLOW}?{RST} {YELLOW}{name:<20}{detail} · {again}{RST}")
                    time.sleep(10 if detail == "network" else delay)
                    continue

                backoff = 30
                bad_run = 0
                checked += 1
                since_rest += 1
                when = datetime.now().isoformat(timespec="seconds")
                log.write(f"{name}\t{status}\t{when}\n")
                log.flush()
                if kind == "verify":
                    if status == "free":
                        free += 1
                        emit(f"  {stamp}  {BOLD}{GREEN}✓ {name:<22}still free{RST}")
                    else:
                        emit(f"  {stamp}  {RED}✗ {name:<22}{status} now{RST}")
                elif status == "free" and name in hit_names:
                    emit(f"  {stamp}  {GREY}= {name:<22}free, already in hits.txt{RST}")
                elif status == "free":
                    hit_names.add(name)
                    free += 1
                    found.append(name)
                    last_hit = name
                    session["hits"].append(name)
                    hits.write(f"{name}\t{kind}\t{when}\n")
                    hits.flush()
                    emit(f"  {stamp}  {BOLD}{GREEN}★ {name:<22}FREE{RST}  {GREY}({kind}){RST}{bell}")
                elif not args.hits_only:
                    emit(f"  {stamp}  {DIM}{GREY}- {name:<20}{status}{RST}")
                draw()
                if not args.fixed:
                    learned *= 0.995  # slowly forget the old limit and probe a little faster again
                    delay = max(args.min_delay, learned, delay * 0.97)
                time.sleep(delay + random.uniform(0.0, 0.3))
                if burst and since_rest >= burst:
                    emit(f"  {stamp}  {PURPLE}~{RST} {GREY}{since_rest} checked, resting {args.rest:g} min "
                         f"to stay under the limit{RST}")
                    pause(args.rest * 60, "resting")
                    since_rest = 0
        except KeyboardInterrupt:
            pass

    if COLOR:
        sys.stdout.write("\r\033[K")
    session["checked"] += checked
    session["runs"] += 1
    print()
    minutes = max((time.time() - started) / 60, 0.01)
    label = "still free" if "verify" in chosen else "free"
    print("  " + PURPLE + "stopped" + RST + f"  {checked} checked · " + GREEN + f"{free} {label}" + RST
          + GREY + f" · ~{checked / minutes:.0f} per minute" + RST
          + (GREY + f" · saved in {HITS.name}" + RST if found else ""))
    if found:
        print("  " + GREEN + "found: " + ", ".join(found) + RST)
    time.sleep(1.5)


PATTERNS = ("3l", "4l", "3c", "4c", "5l", "6l", "5c", "6c")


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
    ap.add_argument("--mode", choices=("all", "words", "combos", "tags", "swap", "random", "verify", "recheck"),
                    default="all")
    ap.add_argument("--patterns", nargs="+", choices=PATTERNS, default=list(PATTERNS),
                    help="random names to try (default: all)")
    ap.add_argument("--theme", choices=THEME_ORDER, default="all", help="which word list to use (default: all)")
    ap.add_argument("--wordfile", help="extra words, one per line (added to the built-in lists)")
    ap.add_argument("--max-len", type=int, default=14, help="longest two-word combo (default 14, max 20)")
    ap.add_argument("--delay", type=float, default=0.7, help="starting seconds between checks (default 0.7)")
    ap.add_argument("--min-delay", type=float, default=0.3, help="fastest allowed pause (default 0.3, minimum 0.25)")
    ap.add_argument("--fixed", action="store_true", help="don't change speed automatically")
    ap.add_argument("--burst", type=int, default=0,
                    help="checks before an automatic rest (default 0 = it learns a safe number after the first rate limit)")
    ap.add_argument("--rest", type=float, default=2.0, help="minutes to rest between bursts (default 2)")
    ap.add_argument("--recheck-days", type=float, default=14.0,
                    help="recheck taken names older than this many days (default 14)")
    ap.add_argument("--hits-only", action="store_true", help="only print free names")
    ap.add_argument("--quiet", action="store_true", help="no beep when a name is found")
    args = ap.parse_args()
    args.max_len = max(6, min(20, args.max_len))
    args.delay = max(0.3, args.delay)
    args.min_delay = max(0.25, min(args.min_delay, args.delay))
    args.burst = max(0, args.burst)
    args.rest = max(0.5, args.rest)

    extra_words: list[str] = []
    if args.wordfile:
        path = Path(args.wordfile)
        if not path.exists():
            sys.exit(f"  x can't find {args.wordfile}")
        extra_words = [w for w in (ln.strip().lower() for ln in path.read_text(encoding="utf-8").splitlines()) if w]

    session = {"checked": 0, "hits": [], "runs": 0, "theme": args.theme, "recheck_days": args.recheck_days}

    # --mode or --patterns given: run once and exit. Otherwise: menu, and back to it after every stop.
    if "--mode" in sys.argv or "--patterns" in sys.argv:
        chosen = set()
        if args.mode in ("all", "words"):
            chosen.add("words")
        if args.mode in ("all", "combos"):
            chosen.add("combos")
        if args.mode in ("all", "tags"):
            chosen.add("tagged")
        if args.mode in ("all", "swap"):
            chosen.update(("swapwords", "swapcombos"))
        if args.mode in ("all", "random"):
            chosen.update(args.patterns)
        if args.mode == "verify":
            chosen = {"verify"}
        if args.mode == "recheck":
            chosen = {"recheck"}
        show_banner()
        run(chosen, build_words(args.theme, extra_words), args, session)
        return

    try:
        splash()
        while True:
            chosen = ask_menu(session)
            if chosen is None:
                break
            run(chosen, build_words(session["theme"], extra_words), args, session)
    except KeyboardInterrupt:
        pass
    print("\n  " + PINK + "bye ✦" + RST + "\n")


if __name__ == "__main__":
    main()
