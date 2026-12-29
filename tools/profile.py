"""Draws the images of the profile README and writes the README itself.

    python tools/profile.py                                    # assets/*.svg and README.md
    python tools/profile.py --activity dist --user Faichyer    # activity images (needs GITHUB_TOKEN)
    python tools/profile.py --activity dist --data cal.json    # same, from a saved GraphQL answer

Standard library only. Text is drawn as Archivo outlines (tools/archivo.json, SIL OFL), because GitHub
shows SVG files as images, which cannot load fonts. Each image has four versions: large and phone, light and dark.
"""
import argparse, datetime as dt, json, math, os, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT = json.loads((ROOT / "tools/archivo.json").read_text(encoding="utf8"))
LIGHT = dict(ground="#ffffff", ink="#111111", red="#c8281c", on="#ffffff", redtext="#c8281c", muted="#5c5c5c", line="#d1d9e0")
DARK = dict(ground="#0d1117", ink="#f2f2f2", red="#c8281c", on="#ffffff", redtext="#e8574b", muted="#a3a3a3", line="#3d444d")
W, WP = 846, 326          # README column on a desktop, on a phone
STEP = (W + 16) / 12      # one of twelve columns plus its gutter
GAP = 44                  # space above a section
X = lambda col: (col - 1) * STEP
span = lambda n: n * STEP - 16
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

TERRAINS = [("Web", "Nomyn and Zanly run in the browser, built with Next.js."),
            ("Mobile", "Zanly and Daichin run on Android, built with Flutter."),
            ("AI", "Ariadne directs coding agents: one does the work, another reviews it.")]
PROJECTS = [("Nomyn", "The study companion every student wishes they had. Notes become flashcards, flashcards become a study plan.", "Next.js, Supabase, Flutter"),
            ("Zanly", "A habit journal you fill in ten seconds, even offline. Friends can nudge you once a day. No points, no ranking.", "Next.js, Flutter, Convex"),
            ("Ariadne", "A local-first control room for coding agents. Plans become tasks, another agent reviews the work, decisions are kept.", "Electron, React, SQLite"),
            ("Daichin", "Training and dinner in one Android app. It logs every set, plans the week of meals and writes the shopping list.", "Flutter, Convex")]
STACK = dict(Web=["TypeScript", "React", "Next.js", "Tailwind", "Node.js"], Mobile=["Flutter", "Dart"], Desktop=["Electron"],
             Data=["Convex", "Supabase", "Firebase"])
# label, shorter label on a phone, address
LINKS = [("mikinam.com", "Website", "https://mikinam.com"), ("LinkedIn", "LinkedIn", "https://www.linkedin.com/in/mikinamsrai"),
         ("Email", "Email", "mailto:miki.namsrai@gmail.com"), ("Instagram", "Instagram", "https://instagram.com/miki_namsrai")]
BEFORE = [(2016, "Pong-en-C-Sharp", "C#"), (2020, "spotify-react", "TypeScript"), (2023, "Motdle", "TypeScript"), (2020, "Melyr", "Dart")]


# ------------------------------------------------------------------------------------------------ drawing
def n(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def advances(s, size, weight, ls=0):
    """x of every character, then the total width (letter spacing included, like CSS)"""
    f, x, out = FONT[str(weight)], 0, []
    for i, c in enumerate(s):
        out.append(x)
        x += f["glyphs"][c][0] + f["kern"].get(s[i:i + 2], 0) + ls * 1000
    return [v * size / 1000 for v in out], x * size / 1000


def width(s, size, weight, ls=0):
    return advances(s, size, weight, ls)[1]


class Art:
    """One image. Text positions follow CSS: y is the top of a line box."""

    def __init__(self, theme, w):
        self.t, self.w, self.body, self.used = theme, w, [], set()

    def rect(self, x, y, w, h, c):
        self.body.append(f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="{self.t[c]}"/>')

    def box(self, x, y, w, h, c="ink"):
        self.body.append(f'<rect x="{n(x + 1)}" y="{n(y + 1)}" width="{n(w - 2)}" height="{n(h - 2)}" fill="none" stroke="{self.t[c]}" stroke-width="2"/>')

    def base(self, x, y, s, size, weight=400, c="ink", ls=0, anchor="start"):
        """text on a baseline"""
        s = str(s)
        xs, w = advances(s, size, weight, ls)
        x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
        k = size / 1000
        uses = ""
        for ch, cx in zip(s, xs):
            if ch != " ":
                self.used.add((weight, ch))
                uses += f'<use href="#g{weight}-{ord(ch)}" x="{n(cx / k)}"/>'
        self.body.append(f'<g fill="{self.t[c]}" transform="translate({n(x)} {n(y)}) scale({k:g})">{uses}</g>')
        return w

    def text(self, x, y, s, size, lh, weight=400, c="ink", ls=0, anchor="start"):
        up, down = round(.878 * size), round(.21 * size)
        b = y + (lh - up - down) / 2 + up
        self.base(x, b, s, size, weight, c, ls, anchor)
        return b

    def word(self, x, y, s, size, lh, ls):
        """a large word whose first letter starts exactly on x"""
        self.text(x - FONT["600"]["glyphs"][s[0]][2] * size / 1000, y, s, size, lh, 600, ls=ls)

    def para(self, x, y, s, size, lh, w, weight=400, c="ink", ls=0):
        """wrapped text, returns the y below it"""
        for line in wrap(s, size, w, weight, ls):
            self.text(x, y, line, size, lh, weight, c, ls)
            y += lh
        return y

    def link(self, x, y, s, size, lh):
        b = self.text(x, y, s, size, lh, 500)
        xs, w = advances(s, size, 500)
        start = x                               # the underline skips descenders
        for i, ch in enumerate(s):
            if ch in "gjpqy":
                end = xs[i + 1] if i + 1 < len(s) else w
                if x + xs[i] - start > 1:
                    self.rect(start, b + 4, x + xs[i] - start, 1, "ink")
                start = x + end
        if x + w - start > 1:
            self.rect(start, b + 4, x + w - start, 1, "ink")
        return b

    def head(self, label):
        """section rule and title, returns the y below the title"""
        self.rect(0, GAP, self.w, 2, "ink")
        self.text(0, GAP + 16, label, 18, 26, 600)
        return GAP + 42

    def svg(self, h, solid=False):
        defs = "".join(f'<path id="g{w}-{ord(c)}" d="{FONT[str(w)]["glyphs"][c][1]}"/>' for w, c in sorted(self.used))
        back = f'<rect width="{n(self.w)}" height="{n(h)}" fill="{self.t["ground"]}"/>' if solid else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{n(self.w)}" height="{n(h)}" viewBox="0 0 {n(self.w)} {n(h)}">'
                f'<defs>{defs}</defs>{back}{"".join(self.body)}</svg>\n')


def wrap(s, size, w, weight=400, ls=0):
    def fill(limit):
        lines = []
        for word in s.split():
            if lines and width(f"{lines[-1]} {word}", size, weight, ls) <= limit:
                lines[-1] += f" {word}"
            else:
                lines.append(word)
        return lines

    best = lines = fill(w)
    limit = w
    while len(best) > 1 and " " not in best[-1] and limit > w * .7:      # no word alone on the last line
        limit -= 4
        best = fill(limit)
    return best if len(best) == len(lines) else lines


# ------------------------------------------------------------------------------------------------ blocks
# Each block draws on `a` for a desktop (m False) or a phone (m True) and returns the image height.
def header(a, m):
    if m:
        for i, s in enumerate(("Miki", "Namsrai")):
            a.word(0, -6 + 74 * i, s, 88, 74, -.055)
        a.rect(0, 154, WP, 166, "red")
        for i, s in enumerate(("Developer", "Web, mobile and AI", "since 2016")):
            a.text(16, 168 + 26 * i, s, 20, 26, 500, "on")
        for i, s in enumerate(("AKAtech SA", "Ecublens, Switzerland")):
            a.text(16, 258 + 24 * i, s, 18, 24, 500, "on")
        return 340
    for i, s in enumerate(("Miki", "Namsrai")):
        a.word(0, -11 + 132 * i, s, 156, 132, -.055)
    for i, s in enumerate(("AKAtech SA", "Ecublens, Switzerland")):
        a.text(359, 11 + 28 * i, s, 20, 28, 500)
    a.rect(X(10), 0, span(3), 239, "red")
    a.text(X(10) + 16, 11, "Developer", 20, 28, 500, "on")
    for i, s in enumerate(("Web, mobile", "and AI", "since 2016")):
        a.text(X(10) + 16, 144 + 28 * i, s, 20, 28, 500, "on")
    return 267


def header_link(i):
    def draw(a, m):
        gut = 8 if m else 16
        full = WP if m else W
        x = i * gut / 4                         # the four slices are equal, the gutters are inside them
        a.rect(x, 0, (full - 3 * gut) / 4, 2, "ink")
        a.link(x, 12 if m else 16, LINKS[i][1 if m else 0], 16 if m else 18, 26)
        return 44 if m else 48
    return draw


def profile(a, m):
    y = a.head("Profile")
    if m:
        y += 14
        for i, (w, s) in enumerate(TERRAINS):
            if i:
                a.rect(0, y, WP, 1, "ink")
                y += 13
            a.word(0, y, w, 48, 48, -.045)
            if w == "AI":
                x = width(w, 48, 600, -.045) + 14
                a.rect(x, y, WP - x, 48, "red")
            y = a.para(0, y + 58, s, 18, 27, WP) + 20
        return y - 20
    y = GAP + 16
    for i, (w, s) in enumerate(TERRAINS):
        if w == "AI":
            a.rect(0, y, span(3), 75, "red")
        if i:
            a.rect(X(4), y, span(9), 1, "ink")
            y += 13
        a.word(X(4), y, w, 64, 62, -.045)
        a.para(X(8), y + 5, s, 18, 27, span(5))
        y += 80
    return y - 18


def sketch(a, name, x0, y0, w):
    """a 7-column diagram, 212 high"""
    g, rh = 8, 30
    cw = (w - 6 * g) / 7
    px, py, h = cw + g, rh + g, 182
    label = lambda x, y, s, c, weight=600, anchor="start": a.base(x0 + x, y0 + y, s, 16, weight, c, 0, anchor)
    if name == "Nomyn":                         # notes, a flashcard, a week of study
        for i, k in enumerate((7, 6, 7, 4)):
            a.rect(x0, y0 + i * 16, k * px - g, 8, "ink")
        half = (w - g) / 2
        a.rect(x0, y0 + 72, half, 64, "ink")
        label(9, 109.5, "Question", "ground")
        a.box(x0 + half + g, y0 + 72, half, 64)
        label(half + 17, 109.5, "Answer", "ink")
        for i, on in enumerate((1, 0, 1, 1, 0, 1, 0)):
            (a.rect if on else a.box)(x0 + i * px, y0 + 152, cw, rh, "ink")
            label(i * px + cw / 2, h + 24, "MTWTFSS"[i], "muted", 400, "middle")
    elif name == "Zanly":                       # five habits over a week, today just ticked
        for r, line in enumerate(("111111", "110111", "111101", "011111", "111011")):
            for i in range(7):
                x, y = x0 + i * px, y0 + r * py
                if i == 6 and r == 0:
                    a.rect(x, y, cw, rh, "red")
                elif i < 6 and line[i] == "1":
                    a.rect(x, y, cw, rh, "ink")
                else:
                    a.box(x, y, cw, rh)
        label(0, h + 24, "Monday", "muted", 400)
        label(w, h + 24, "Today", "redtext", 600, "end")
    elif name == "Ariadne":                     # five steps, the review in red
        sh = (h + 30 - 4 * g) / 5
        for i, s in enumerate(("Plan", "Task", "Work", "Review", "Decision")):
            red = s == "Review"
            a.rect(x0 + i * px, y0 + i * (sh + g), 3 * px - g, sh, "red" if red else "ink")
            label(i * px + 9, i * (sh + g) + sh / 2 + 5.5, s, "on" if red else "ground")
    return y0 + h + 30


def projects(a, m):
    top = a.head("Projects") + 20
    *main, (name, s, tech) = PROJECTS
    y, bottom = top, 0
    for i, p in enumerate(main):
        x, w = (0, WP) if m else (X(1 + 4 * i), 255)
        y = sketch(a, p[0], x, y if m else top, w) + 20
        a.word(x, y, p[0], 64, 62, -.045)
        y = a.para(x, y + 74, p[1], 18, 27, w + .5) + 12
        y = a.para(x, y, p[2], 18, 27, w + .5, c="muted") + (44 if m else 0)
        bottom = max(bottom, y)
    y = bottom - (44 if m else 0) + 32
    a.rect(0, y, a.w, 1, "ink")
    a.word(0, y + 19, name, 40, 40, -.03)
    x, y, w = (0, y + 71, WP) if m else (X(5), y + 19, span(8))
    y = a.para(x, y, s, 18, 27, w) + (12 if m else 6)
    return a.para(x, y, tech, 18, 27, w, c="muted")


def stack(a, m):
    y = a.head("Stack") + (14 if m else 22)

    def group(x, y, label):
        a.text(x, y, label, 18, 26, 400, "muted")
        for i, s in enumerate(STACK[label]):
            a.text(x, y + 30 + 38 * i, s, 30, 38, 500, ls=-.015)

    second = 171 if m else X(4)
    group(0, y, "Web")
    group(second, y, "Mobile")
    group(second, y + 152, "Desktop")
    if m:
        y += 248
        group(0, y, "Data")
        a.rect(second, y, 155, 156, "red")
        a.text(second + 12, y + 106, "AI agents", 30, 38, 500, "on", -.015)
        return y + 156
    group(X(7), y, "Data")
    a.rect(X(10), GAP, span(3), 302, "red")
    a.text(X(10) + 18, GAP + 246, "AI agents", 30, 38, 500, "on", -.015)
    return GAP + 302


# ------------------------------------------------------------------------------------------------ timeline
def cells(year):
    return year - 2016 + 1


def slices(year):
    """width of the three name columns, as shares of the README: 2016, 2020, 2023"""
    k = cells(year)
    return 4 / k, 3 / k, (k - 7) / k


def axis(year):
    def draw(a, m):
        y, cw = a.head("Before") + 14, a.w / cells(year)
        used = {b[0] for b in BEFORE}
        for i in range(cells(year)):
            yr, x = 2016 + i, i * cw
            now = yr == year
            if now or yr in used:
                a.rect(x, y, cw, 14, "red" if now else "ink")
            a.rect(x, y, 1, 14, "ink")
            if now:
                late = x + width("Now", 15, 600) > a.w      # on a phone the last label lines up on the right edge
                a.text(a.w if late else x, y + 22, "Now", 15, 22, 600, "redtext", anchor="end" if late else "start")
            elif yr in used or not m:
                a.text(x, y + 22, yr, 15, 22, 600 if yr in used else 400, "ink" if yr in used else "muted")
        a.rect(0, y + 14, a.w, 2, "ink")
        return y + 44
    return draw


def before(i, year):
    yr, name, tech = BEFORE[i]

    def draw(a, m):
        last = name == "Melyr"
        if not m:
            y = 4 if last else 8
            k = min(1, W * slices(year)[1] / 200)   # the columns get narrower every year
            b = a.link(0, y, name, 18 * k, 26)
            a.base(width(name, 18 * k, 500) + 10 * k, b, tech, 16 * k, 400, "muted")
            return y + 28
        share = slices(year)
        size = 15 * min([1] + [WP * share[k] / (width(BEFORE[k][1], 15, 500) + 1) for k in (0, 1)])
        y = 0 if last else 8
        if name == "spotify-react":             # one step lower than its neighbours, tied to its year by a line
            a.rect(0, 0, 1, 58, "ink")
            y = 64
        a.link(0, y, name, size, 22)
        a.text(0, y + 24, tech, size, 20, 400, "muted")
        return 48 if last else 116
    return draw


# ------------------------------------------------------------------------------------------------ activity
def fetch(user, token):
    query = f'{{ user(login:"{user}") {{ contributionsCollection {{ contributionCalendar {{ weeks {{ contributionDays {{ date contributionCount }} }} }} }} }} }}'
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": query}).encode(),
                                 {"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def read_days(answer):
    if answer.get("errors"):
        raise SystemExit(f"GraphQL: {answer['errors']}")
    weeks = answer["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = sorted((d["date"], d["contributionCount"]) for w in weeks for d in w["contributionDays"])
    if not days:
        raise SystemExit("GraphQL: no contribution days")
    return days


def activity(days):
    total, active, best = sum(d[1] for d in days), sum(d[1] > 0 for d in days), max(days, key=lambda d: d[1])
    today = days[-1]                                            # the calendar ends on the day of the run
    top = max(best[1], 1)
    months = {}
    for d in days:
        months.setdefault(d[0][:7], []).append(d)
    side = lambda v, big: max(2, big * math.sqrt(v / top))      # the area of a square follows the count
    marks = (1, 5, 10, 15, 20, 25, 30)

    def draw(a, m):
        big = 13 if m else 18

        def day(d, cx, cy):
            if d == today:                      # red means now, as in the timeline; drawn even at zero
                s = max(5, side(d[1], big))
                a.rect(cx - s / 2, cy - s / 2, s, s, "red")
            elif d[1]:
                s = side(d[1], big)
                a.rect(cx - s / 2, cy - s / 2, s, s, "ink")

        y = a.head("Activity")
        size, lh = (22, 30) if m else (30, 38)
        x, y = (0, y + 14) if m else (X(4), GAP + 16)
        for s in (f"{total:,} contributions in one year,", f"{active} active days"):
            a.text(x, y, s, size, lh, 500, ls=-.015)
            y += lh
        y += 14 if m else 24
        if m:                                   # months in columns
            x0, rh, cw = 28, 15, (WP - 28) / len(months)
            for i, (k, ds) in enumerate(months.items()):
                cx, at = x0 + cw * (i + .5), lambda d: y + 26 + rh * (int(d[0][8:]) - .5)
                a.base(cx, y + 15, MONTHS[int(k[5:]) - 1][0], 15, 400, "muted", 0, "middle")
                a.rect(cx - .5, at(ds[0]) - rh / 2, 1, rh * len(ds), "line")
                for d in ds:
                    day(d, cx, at(d))
            for q in marks:
                a.base(18, y + 26 + rh * (q - .5) + 5, q, 15, 400, "muted", 0, "end")
            y += 26 + rh * 31 + 14
        else:                                   # months in rows, with their totals
            rh, cw = 24, (W - X(4)) / 31
            for i, (k, ds) in enumerate(months.items()):
                cy, at = y + rh * (i + .5), lambda d: X(4) + cw * (int(d[0][8:]) - .5)
                year = f" {k[:4]}" if i == 0 or k[5:] == "01" else ""
                a.base(0, cy + 6, MONTHS[int(k[5:]) - 1] + year, 18)
                a.base(X(4) - 24, cy + 6, f"{sum(d[1] for d in ds):,}", 18, 600, "ink", 0, "end")
                a.rect(at(ds[0]) - cw / 2, cy - .5, cw * len(ds), 1, "line")
                for d in ds:
                    day(d, at(d), cy)
            y += rh * len(months)
            for q in marks:
                a.base(X(4) + cw * (q - .5), y + 20, q, 15, 400, "muted", 0, "middle")
            y += 50
        # key: the same scale as the chart
        room = top * .45
        ten = 10 ** int(math.log10(max(room, 1)))
        ref = max([k * ten for k in (1, 2, 5) if k * ten <= room] or [0])
        key = [(v, "ink", f"{v:,}", "muted", 400) for v in (ref // 10, ref) if v]
        on = lambda d: f"{d[1]:,} on {MONTHS[int(d[0][5:7]) - 1]} {int(d[0][8:])}"
        if best[1] and best != today:
            key.append((best[1], "ink", on(best), "muted", 400))
        key.append((today[1], "red", on(today), "redtext", 600))
        x = 0 if m else X(4)
        for v, c, s, tc, weight in key:
            q = max(5, side(v, big)) if c == "red" else side(v, big)
            w = q + 8 + width(s, 16, weight)
            if x and x + w > a.w:
                x, y = 0, y + 28
            a.rect(x, y + 12 - q / 2, q, q, c)
            a.text(x + q + 8, y, s, 16, 24, weight, tc)
            x += w + (20 if m else 28)
        return y + 24
    return draw


# ------------------------------------------------------------------------------------------------ files
def save(folder, name, draw, share=1):
    """four versions of one image; `share` is the part of the README width it covers"""
    folder.mkdir(parents=True, exist_ok=True)
    for theme, dark in ((LIGHT, ""), (DARK, "-dark")):
        for m in (False, True):
            a = Art(theme, (WP if m else W) * share)
            h = draw(a, m)
            # Phone images are opaque: see `picture`.
            (folder / f"{name}{'-phone' if m else ''}{dark}.svg").write_text(a.svg(h, solid=m), encoding="utf8", newline="\n")


# The README column is as narrow as a phone again just above 768 px, where the profile sidebar appears.
NARROW = ("(max-width: 543px)", "(min-width: 768px) and (max-width: 900px)")


def picture(base, name, alt, share="100%"):
    """When a visitor forces a theme, GitHub rewrites every source whose media reads "prefers-color-scheme: dark" (with
    the space) and drops its width condition. The phone source is written without the space, so it is left alone and
    follows the system theme; its image is opaque so that it stays readable if the two differ."""
    dark = ", ".join(f"(prefers-color-scheme:dark) and {q}" for q in NARROW)
    # Line breaks go inside the tags: between them they would show as spaces.
    return (f'<picture><source\n  media="{dark}" srcset="{base}/{name}-phone-dark.svg"><source\n'
            f'  media="{", ".join(NARROW)}" srcset="{base}/{name}-phone.svg"><source\n'
            f'  media="(prefers-color-scheme: dark)" srcset="{base}/{name}-dark.svg"><img\n'
            f'  src="{base}/{name}.svg" width="{share}" align="top" alt="{alt}"></picture\n>')


def readme(year):
    A, OUT = "./assets", "https://raw.githubusercontent.com/Faichyer/Faichyer/output"
    pc = [f"{math.floor(s * 10000) / 100:g}%" for s in slices(year)]
    link = lambda href, pic: f'<a href="{href}">{pic}</a\n>'
    repo = lambda i, share: link(f"https://github.com/Faichyer/{BEFORE[i][1]}", picture(A, BEFORE[i][1].lower(), f"{BEFORE[i][1]}, {BEFORE[i][2]}, {BEFORE[i][0]}", share))
    parts = [
        picture(A, "header", "Miki Namsrai. Developer: web, mobile and AI since 2016. AKAtech SA, Ecublens, Switzerland."),
        *(link(href, picture(A, f"link-{phone.lower()}", label, "25%")) for label, phone, href in LINKS),
        picture(A, "profile", "Profile. I build web and mobile products, and the AI features inside them. " + " ".join(f"{w}: {s}" for w, s in TERRAINS)),
        picture(A, "projects", "Projects. " + " ".join(f"{p}: {s} {t}." for p, s, t in PROJECTS)),
        picture(A, "stack", "Stack. " + ". ".join(f"{k}: {', '.join(v)}" for k, v in STACK.items()) + ". AI agents."),
        picture(OUT, "activity", "Activity: my GitHub contributions over the last year, one square per day."),
        picture(A, "before", "Before: earlier public projects, from 2016 to now."),
        repo(0, pc[0]), repo(1, pc[1]), repo(2, pc[2]),
        f'<picture><img src="{A}/blank.svg" width="{pc[0]}" align="top" alt=""></picture\n>', repo(3, pc[1])]
    # No space between two tags: the images of a row fill exactly the whole width.
    return "<!-- Written by tools/profile.py: change the texts there, then run it. -->\n<p>" + "".join(parts) + "</p>\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--activity", type=Path, help="write only the activity images, to this folder")
    ap.add_argument("--user", default="Faichyer")
    ap.add_argument("--data", type=Path, help="saved GraphQL answer, instead of calling the API")
    ap.add_argument("--year", type=int, default=dt.date.today().year, help="last year of the timeline")
    o = ap.parse_args()
    if o.activity:
        answer = json.loads(o.data.read_text(encoding="utf8")) if o.data else fetch(o.user, os.environ["GITHUB_TOKEN"])
        return save(o.activity, "activity", activity(read_days(answer)))
    out = ROOT / "assets"
    for name, draw in (("header", header), ("profile", profile), ("projects", projects), ("stack", stack), ("before", axis(o.year))):
        save(out, name, draw)
    for i, (_, phone, _) in enumerate(LINKS):
        save(out, f"link-{phone.lower()}", header_link(i), 1 / 4)
    s = slices(o.year)
    for i, (_, name, _) in enumerate(BEFORE):
        save(out, name.lower(), before(i, o.year), (s[0], s[1], s[2], s[1])[i])
    (out / "blank.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="1" viewBox="0 0 100 1"/>\n', encoding="utf8", newline="\n")
    (ROOT / "README.md").write_text(readme(o.year), encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
