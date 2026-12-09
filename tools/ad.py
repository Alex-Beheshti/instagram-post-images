import sys, math, os, json
import engine

SPEC = json.load(open(os.environ["AD_SPEC"])) if os.environ.get("AD_SPEC") else {}
THEMES = {
    "violet": ((124, 58, 237), (236, 72, 153), (34, 211, 238)),
    "ocean": ((59, 130, 246), (34, 211, 238), (20, 184, 166)),
    "sunset": ((249, 115, 22), (236, 72, 153), (168, 85, 247)),
    "emerald": ((16, 185, 129), (34, 211, 238), (59, 130, 246)),
    "crimson": ((225, 29, 72), (236, 72, 153), (124, 58, 237)),
    "gold": ((234, 179, 8), (249, 115, 22), (168, 85, 247)),
}
_th = THEMES.get(SPEC.get("theme", "violet"), THEMES["violet"])
engine.VIOLET, engine.MAGENTA, engine.CYAN = _th

def _light(c, k=0.55):
    return tuple(int(v + (255 - v) * k) for v in c)

T = {
    "p_eye": "Every month…", "p_head": "Too Much for Your\nSubscriptions?", "p_meter": "Monthly spend", "p_adding": "Adding up…",
    "s_eye": "Meet GamsGo", "s_head": "There's a Smarter\nWay to Subscribe.", "s_tag": "The subscription marketplace",
    "sc_eye": "All in one place", "sc_head": "Your Favourite\nSubscriptions. For Less.",
    "sv_eye": "Smart spending", "sv_head": "Enjoy More.\nSpend Less.", "sv_badge": "Keep more of your money",
    "sv_note": "Same favourite services. A smarter way to pay.",
    "c_head": "Start Saving on Your\nSubscriptions Today!", "c_disc": "Discover", "c_btn": "EXPLORE DEALS",
}
T.update(SPEC.get("texts", {}))
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
from engine import *

URL = "https://www.gamsgo.com/showcase/64f2vthu"
CODE = "XQMKR"

init_tints()
BG = Background()

# ---------- shared sprites ----------
def fit_size(txt, fpath, size, maxw=960):
    while size > 30 and max(font(fpath, size).getlength(l) for l in txt.split("\n")) > maxw:
        size -= 2
    return size

def headline(txt, size=92):
    size = fit_size(txt, F_XB, size)
    return text_sprite(txt, F_XB, size, fill=WHITE, glow_col=_light(VIOLET, 0.35), glow_r=18, line_gap=1.1)

def eyebrow(txt, col=CYAN):
    return text_sprite(txt.upper(), F_SEMI, 30, fill=col, tracking=7)

WORDMARK = gradient_text_sprite("GamsGo", F_BLACK, 190, _light(VIOLET), _light(CYAN, 0.3), glow_r=22)

def sweep_sprite():
    w, h = 520, int(H * 1.6)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    arr = np.zeros((h, w, 4), np.uint8)
    xs = np.linspace(-1, 1, w)
    a = np.exp(-(xs / 0.32) ** 2)
    arr[..., 0] = 220; arr[..., 1] = 210; arr[..., 2] = 255
    arr[..., 3] = (a * 150)[None, :].astype(np.uint8)
    img = Image.fromarray(arr, "RGBA").rotate(-18, expand=True, resample=Image.BICUBIC)
    return Sprite(img)
SWEEP = sweep_sprite()


def float_y(t, ph, amp=10, sp=1.1):
    return amp * math.sin(t * sp + ph)


# ================= Scene 1: the problem =================
class Problem:
    def __init__(self, services, dur, yt_focus=False):
        self.dur = dur
        self.eye = eyebrow(T["p_eye"], AMBER)
        self.h = headline(T["p_head"], 96)
        self.cards = []
        for i, s in enumerate(services):
            spr = self._bill(s, featured=(yt_focus and i == 0))
            self.cards.append(spr)
        self.meter_lbl = text_sprite(T["p_meter"], F_SEMI, 34, fill=MUTED)
        self.adding = text_sprite(T["p_adding"], F_BOLD, 40, fill=(255, 140, 120))
        self.yt = yt_focus

    def _bill(self, name, featured=False):
        acc = BRANDS[name]
        w, h = 820, 132
        img = glass_card(w, h, r=34, accent=acc, glow_r=22, accent_strength=0.35 if not featured else 0.6)
        pad = 66
        d = ImageDraw.Draw(img)
        r = 26
        cx, cy = pad + 64, pad + h // 2
        draw_orb(img, cx, cy, r, acc)
        d.text((cx + 54, cy - 38), name, font=font(F_BOLD, 40), fill=WHITE)
        d.text((cx + 54, cy + 10), "Renews monthly", font=font(F_MED, 26), fill=MUTED)
        # right side: charge tag
        tag = "Charged"
        f = font(F_SEMI, 28)
        tw = f.getlength(tag)
        x1 = pad + w - 40 - tw - 44
        d.rounded_rectangle([x1, cy - 26, pad + w - 40, cy + 26], radius=26, fill=(255, 70, 90, 50), outline=(255, 90, 110, 160), width=2)
        d.text((x1 + 22, cy - 18), tag, font=f, fill=(255, 170, 180))
        return Sprite(img)

    def draw(self, c, t):
        D = self.dur
        place(c, self.eye, W / 2, 300 - 20 * (1 - ease_out(prog(t, 0.1, .6))), ease_out(prog(t, 0.1, .6)))
        p = ease_out(prog(t, 0.2, .8))
        place(c, self.h, W / 2, 440 + 40 * (1 - p), p)
        n = len(self.cards)
        span = max(0.35, (D - 1.9) / n)
        y0 = 700
        gap = 150
        for i, spr in enumerate(self.cards):
            st = 0.7 + i * span
            q = prog(t, st, .55)
            if q <= 0:
                continue
            e = ease_back(q)
            x = W / 2 + (1 - e) * 700
            # older cards nudge back slightly as new ones arrive
            place(c, spr, x, y0 + i * gap + float_y(t, i, 4), clamp(q * 1.6))
        # meter
        mt = prog(t, 0.9, D - 1.1)
        if mt > 0:
            my = y0 + n * gap + 70
            a = clamp(mt * 4)
            place(c, self.meter_lbl, W / 2 - 250, my - 50, a)
            d = ImageDraw.Draw(c)
            bx0, bx1 = 140, W - 140
            d.rounded_rectangle([bx0, my, bx1, my + 26], radius=13, fill=(255, 255, 255, int(30 * a)))
            fillw = (bx1 - bx0) * ease_in_out(mt)
            if fillw > 20:
                seg = Image.new("RGBA", (int(fillw), 26), (0, 0, 0, 0))
                arr = np.zeros((26, int(fillw), 4), np.uint8)
                xs = np.linspace(0, 1, int(fillw))[None, :] * mt
                arr[..., 0] = (251 + (255 - 251) * xs).astype(np.uint8)
                arr[..., 1] = (191 - 140 * xs).astype(np.uint8)
                arr[..., 2] = (36 + 40 * xs).astype(np.uint8)
                arr[..., 3] = 255
                seg = Image.fromarray(arr, "RGBA")
                m = Image.new("L", seg.size, 0)
                ImageDraw.Draw(m).rounded_rectangle([0, 0, seg.size[0] - 1, 25], radius=13, fill=255)
                seg.putalpha(m)
                c.alpha_composite(glow(seg, 12), (bx0 - 36, my - 36))
            if mt > 0.55:
                place(c, self.adding, W / 2 + 250, my - 50, clamp((mt - .55) * 5) * (0.75 + 0.25 * math.sin(t * 8)))

    tint = "amber"


# ================= Scene 2: the solution =================
class Solution:
    tint = "violet"

    def __init__(self, dur, rows):
        self.dur = dur
        self.eye = eyebrow(T["s_eye"])
        self.h = headline(T["s_head"], 92)
        self.tag = text_sprite(T["s_tag"], F_MED, 36, fill=MUTED)
        # marketplace UI panel
        pw, ph = 820, 640
        panel = glass_card(pw, ph, r=48, accent=VIOLET, glow_r=34, accent_strength=0.5, fill_a=185)
        pad = 102
        d = ImageDraw.Draw(panel)
        d.rounded_rectangle([pad + 40, pad + 40, pad + pw - 40, pad + 130], radius=45, fill=(255, 255, 255, 18), outline=(255, 255, 255, 50), width=2)
        d.ellipse([pad + 72, pad + 68, pad + 104, pad + 100], outline=(200, 200, 230, 200), width=4)
        d.line([pad + 100, pad + 96, pad + 114, pad + 110], fill=(200, 200, 230, 200), width=4)
        d.text((pad + 132, pad + 64), "Search subscriptions", font=font(F_MED, 32), fill=(170, 170, 200))
        self.panel = Sprite(panel)
        self.rows = []
        for name in rows:
            acc = BRANDS[name]
            rw, rh = 740, 120
            img = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
            rd = ImageDraw.Draw(img)
            rd.rounded_rectangle([0, 0, rw - 1, rh - 1], radius=30, fill=(255, 255, 255, 14), outline=(255, 255, 255, 34), width=2)
            draw_orb(img, 58, 60, 28, acc)
            rd.text((110, 38), name, font=font(F_BOLD, 38), fill=WHITE)
            btxt = "View deal"
            bf = font(F_SEMI, 28)
            bw = bf.getlength(btxt) + 48
            rd.rounded_rectangle([rw - 30 - bw, 33, rw - 30, 87], radius=27, fill=VIOLET + (255,))
            rd.text((rw - 30 - bw + 24, 42), btxt, font=bf, fill=WHITE)
            self.rows.append(Sprite(img))

    def draw(self, c, t):
        D = self.dur
        p = ease_out(prog(t, 0.05, .7))
        place(c, self.eye, W / 2, 270, p)
        place(c, self.h, W / 2, 400 + 40 * (1 - p), p)
        q = ease_out(prog(t, 0.35, .9))
        place(c, WORDMARK, W / 2, 680, q, 0.85 + 0.15 * q)
        place(c, self.tag, W / 2, 800, ease_out(prog(t, .6, .6)))
        r = ease_out(prog(t, 0.7, .9))
        py = 1240 + 120 * (1 - r)
        place(c, self.panel, W / 2, py + float_y(t, 0, 6, .9), r)
        for i, s in enumerate(self.rows):
            rr = ease_out(prog(t, 1.0 + i * 0.22, .6))
            place(c, s, W / 2 + 60 * (1 - rr), py - 115 + i * 148 + float_y(t, 0, 6, .9), rr)


# ================= Scene 3: showcase =================
class Showcase:
    tint = "violet"

    def __init__(self, dur, featured, others, yt_spotlight=False):
        self.dur = dur
        self.h = headline(T["sc_head"], 84)
        self.eye = eyebrow(T["sc_eye"])
        self.spot = yt_spotlight
        if yt_spotlight:
            w, h = 900, 560
            sp = SPEC.get("spotlight", {})
            sname = sp.get("name", "YouTube Premium")
            acc = BRANDS.get(sname, YT_RED)
            img = glass_card(w, h, r=56, accent=acc, glow_r=46, accent_strength=0.75, fill_a=190)
            pad = 138
            d = ImageDraw.Draw(img)
            cx, cy = pad + 120, pad + 120
            draw_orb(img, cx, cy, 52, acc)
            d.text((cx + 90, cy - 62), sname, font=font(F_XB, fit_size(sname, F_XB, 58, 600)), fill=WHITE)
            d.text((cx + 92, cy + 12), sp.get("tagline", "The one worth having"), font=font(F_MED, 32), fill=_light(acc, 0.6))
            feats = sp.get("features", ["Ad-free videos", "Background play", "Downloads for offline", "YouTube Music Premium"])[:4]
            for i, ft in enumerate(feats):
                y = pad + 240 + i * 72
                d.ellipse([pad + 70, y + 8, pad + 106, y + 44], fill=acc + (255,))
                d.line([pad + 79, y + 26, pad + 86, y + 34], fill=WHITE, width=5)
                d.line([pad + 86, y + 34, pad + 98, y + 18], fill=WHITE, width=5)
                d.text((pad + 132, y + 2), ft, font=font(F_SEMI, fit_size(ft, F_SEMI, 38, 640)), fill=WHITE)
            self.feat = Sprite(img)
        else:
            self.feat = service_chip(featured, w=880, h=190, big=True, sub=SPEC.get("spotlight", {}).get("sub", "Ad-free · Background play · Offline"))
        self.chips = [service_chip(n, w=420, h=128) for n in others]

    def draw(self, c, t):
        p = ease_out(prog(t, 0.05, .7))
        place(c, self.eye, W / 2, 250, p)
        place(c, self.h, W / 2, 380 + 40 * (1 - p), p)
        q = ease_back(prog(t, 0.35, .7))
        fy = 760 if not self.spot else 860
        place(c, self.feat, W / 2, fy + float_y(t, 0, 8, 1.2), clamp(prog(t, .35, .4)), 0.8 + 0.2 * q)
        n = len(self.chips)
        span = max(0.12, min(0.3, (self.dur - 1.8) / max(1, n)))
        for i, s in enumerate(self.chips):
            col, row = i % 2, i // 2
            x = W / 2 + (-235 if col == 0 else 235)
            y = (1010 if not self.spot else 1330) + row * 165
            st = 0.75 + i * span
            e = ease_back(prog(t, st, .5))
            place(c, s, x, y + float_y(t, i * 1.3, 9, 1.4), clamp(prog(t, st, .3)), 0.6 + 0.4 * e)


# ================= Scene 4: savings =================
class Savings:
    tint = "green"

    def __init__(self, dur):
        self.dur = dur
        self.eye = eyebrow(T["sv_eye"], GREEN)
        self.h = headline(T["sv_head"], 110)
        self.l1 = text_sprite("Standard\npricing", F_SEMI, 36, fill=MUTED)
        self.l2 = text_sprite("With\nGamsGo", F_BOLD, 38, fill=WHITE)
        self.badge = pill(T["sv_badge"], F_BOLD, fit_size(T["sv_badge"], F_BOLD, 40, 860), (6, 30, 22), GREEN + (255,), glow_col=GREEN, glow_r=22)
        self.note = text_sprite(T["sv_note"], F_MED, fit_size(T["sv_note"], F_MED, 32), fill=MUTED)

    def _bar(self, h, c1, c2, glow_col, alpha=255):
        w = 230
        h = max(2, int(h))
        arr = np.zeros((h, w, 4), np.uint8)
        ys = np.linspace(0, 1, h)[:, None]
        for k in range(3):
            arr[..., k] = (c1[k] * (1 - ys) + c2[k] * ys).astype(np.uint8)
        arr[..., 3] = alpha
        img = Image.fromarray(arr, "RGBA")
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=min(40, h // 2), fill=255)
        img.putalpha(Image.fromarray((np.array(m) * (alpha / 255)).astype(np.uint8)))
        return glow(img, 20) if glow_col else img

    def draw(self, c, t):
        p = ease_out(prog(t, 0.05, .7))
        place(c, self.eye, W / 2, 270, p)
        place(c, self.h, W / 2, 420 + 40 * (1 - p), p)
        base = 1330
        g1 = ease_out(prog(t, 0.4, 1.0)); g2 = ease_out(prog(t, 0.9, 1.0))
        h1 = 560 * g1
        # the GamsGo bar rises then settles lower than the standard bar
        h2 = 300 * g2
        if h1 > 4:
            b = self._bar(h1, (120, 110, 150), (60, 55, 85), None, 210)
            c.alpha_composite(b, (W // 2 - 300 - 115, int(base - h1)))
        if h2 > 4:
            b = self._bar(h2, _light(VIOLET, 0.35), CYAN, True)
            c.alpha_composite(b, (W // 2 + 140 - 115 - 60, int(base - h2) - 60))
        place(c, self.l1, W / 2 - 300, base + 70, g1)
        place(c, self.l2, W / 2 + 140, base + 70, g2)
        # downward arrow between
        a = ease_out(prog(t, 1.4, .6))
        if a > 0:
            d = ImageDraw.Draw(c)
            ax = W / 2 + 340; ay = base - 520
            col = GREEN + (int(255 * a),)
            d.line([ax, ay, ax, ay + 200 * a], fill=col, width=10)
            d.polygon([(ax - 34, ay + 200 * a - 10), (ax + 34, ay + 200 * a - 10), (ax, ay + 200 * a + 40)], fill=col)
        bb = ease_back(prog(t, 1.6, .6))
        place(c, self.badge, W / 2, 1600, clamp(prog(t, 1.6, .3)), 0.7 + 0.3 * bb)
        place(c, self.note, W / 2, 1730, ease_out(prog(t, 2.0, .6)))


# ================= Scene 5: CTA =================
class CTA:
    tint = "violet"

    def __init__(self, dur):
        self.dur = dur
        self.h = headline(T["c_head"], 84)
        self.disc = text_sprite(T["c_disc"], F_SEMI, 44, fill=MUTED)
        self.url = pill(URL, F_SEMI, 34, WHITE, (255, 255, 255, 22), padx=36, pady=30,
                        outline=(255, 255, 255, 120), width=3)
        # gradient button
        bw, bh = 640, 150
        arr = np.zeros((bh, bw, 4), np.uint8)
        xs = np.linspace(0, 1, bw)[None, :]
        for k, (a, b) in enumerate(zip(VIOLET, MAGENTA)):
            arr[..., k] = (a * (1 - xs) + b * xs).astype(np.uint8)
        arr[..., 3] = 255
        btn = Image.fromarray(arr, "RGBA")
        m = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, bw - 1, bh - 1], radius=bh // 2, fill=255)
        btn.putalpha(m)
        bd = ImageDraw.Draw(btn)
        f = font(F_BLACK, 50)
        txt = T["c_btn"]
        tw = sum(f.getlength(ch) + 5 for ch in txt) - 5
        x = (bw - tw) / 2 - 22
        for ch in txt:
            bd.text((x, bh / 2 - 31), ch, font=f, fill=WHITE); x += f.getlength(ch) + 5
        bd.polygon([(x + 22, bh / 2 - 16), (x + 22, bh / 2 + 16), (x + 48, bh / 2)], fill=WHITE)
        self.btn = Sprite(glow(btn, 30))
        self.code = pill(f"Promo code  {CODE}", F_BOLD, 42, (20, 12, 40), (255, 255, 255, 255), padx=46, pady=24)
        self.code_lbl = text_sprite("for an extra discount at checkout", F_MED, 32, fill=MUTED)
        self.aff = text_sprite("Affiliate link", F_REG, 24, fill=(120, 120, 150))

    def draw(self, c, t):
        p = ease_out(prog(t, 0.05, .7))
        place(c, self.h, W / 2, 330 + 40 * (1 - p), p)
        q = ease_out(prog(t, 0.4, .8))
        place(c, self.disc, W / 2, 590, q)
        place(c, WORDMARK, W / 2, 730, q, 0.88 + 0.12 * q)
        u = ease_out(prog(t, 0.8, .7))
        place(c, self.url, W / 2, 960 + 30 * (1 - u), u)
        b = ease_back(prog(t, 1.1, .7))
        pulse = 1 + 0.035 * math.sin(max(0, t - 1.8) * 4.2) if t > 1.8 else 1
        place(c, self.btn, W / 2, 1200, clamp(prog(t, 1.1, .3)), (0.7 + 0.3 * b) * pulse)
        k = ease_out(prog(t, 1.5, .7))
        place(c, self.code, W / 2, 1450 + 30 * (1 - k), k)
        place(c, self.code_lbl, W / 2, 1550, k)
        place(c, self.aff, W / 2, 1800, k * 0.9)


# ================= timeline =================
XF = 0.35

def frame(scenes, t):
    tint, ta = None, 0
    for st, en, sc in scenes:
        if st - 0.01 <= t < en:
            tint = sc.tint; ta = clamp((t - st) / 0.6) * clamp((en - t) / 0.4 + 0.2)
    c = BG.render(t, tint, ta * 0.9)
    for i, (st, en, sc) in enumerate(scenes):
        last = i == len(scenes) - 1
        if t < st or t >= en + (0 if last else XF):
            continue
        lt = t - st
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sc.draw(layer, lt - (0.3 if i > 0 else 0))
        a = 1.0
        if not last and t >= en:
            o = (t - en) / XF
            a = 1 - ease_in_out(o)
            sh = int(-90 * ease_in_out(o))
            if sh:
                layer = layer.transform(layer.size, Image.AFFINE, (1, 0, 0, 0, 1, -sh))
        if a < 0.999:
            layer = with_alpha(layer, a)
        c.alpha_composite(layer)
        if i > 0 and lt < 0.7:
            x = lerp(-300, W + 300, ease_in_out(lt / 0.7))
            place(c, SWEEP, x, H / 2, 0.55 * math.sin(math.pi * lt / 0.7))
    return c


def render(scenes, out, duration):
    wr = Writer(out, duration)
    N = int(duration * FPS)
    for f in range(N):
        wr.write(frame(scenes, f / FPS))
        if f % 90 == 0:
            print(f"{out}: {f}/{N}", flush=True)
    wr.close()


def version_a():
    S = [
        (0.0, 3.3, Problem(["YouTube Premium", "Netflix", "Spotify Premium", "Disney+"], 3.3, yt_focus=True)),
        (3.3, 6.3, Solution(3.0, ["YouTube Premium", "Netflix", "Spotify Premium"])),
        (6.3, 9.6, Showcase(3.3, "YouTube Premium", ["Netflix", "Spotify Premium", "Disney+", "AI Tools"], yt_spotlight=True)),
        (9.6, 12.0, Savings(2.4)),
        (12.0, 15.0, CTA(3.0)),
    ]
    return S, 15.0


def version_b():
    S = [
        (0.0, 4.6, Problem(["YouTube Premium", "Netflix", "Spotify Premium", "Canva Pro", "Disney+"], 4.6)),
        (4.6, 8.6, Solution(4.0, ["YouTube Premium", "Spotify Premium", "Canva Pro"])),
        (8.6, 14.2, Showcase(5.6, "YouTube Premium",
                             ["Netflix", "Spotify Premium", "Disney+", "HBO Max", "Canva Pro", "CapCut Pro", "Deezer", "AI Tools"])),
        (14.2, 18.6, Savings(4.4)),
        (18.6, 25.0, CTA(6.4)),
    ]
    return S, 25.0


def version_spec():
    """Driven by SPEC: mode 'short' (15s, spotlight) or 'long' (25s, full showcase)."""
    ps = SPEC.get("problem_services", ["YouTube Premium", "Netflix", "Spotify Premium", "Disney+"])
    rows = SPEC.get("solution_rows", ["YouTube Premium", "Spotify Premium", "Canva Pro"])
    sh = SPEC.get("showcase_services", ["Netflix", "Spotify Premium", "Disney+", "AI Tools"])
    feat = SPEC.get("spotlight", {}).get("name", "YouTube Premium")
    if SPEC.get("mode", "short") == "short":
        S = [(0.0, 3.3, Problem(ps[:4], 3.3, yt_focus=True)),
             (3.3, 6.3, Solution(3.0, rows[:3])),
             (6.3, 9.6, Showcase(3.3, feat, sh[:4], yt_spotlight=True)),
             (9.6, 12.0, Savings(2.4)),
             (12.0, 15.0, CTA(3.0))]
        return S, 15.0
    S = [(0.0, 4.6, Problem(ps[:5], 4.6)),
         (4.6, 8.6, Solution(4.0, rows[:3])),
         (8.6, 14.2, Showcase(5.6, feat, sh[:8])),
         (14.2, 18.6, Savings(4.4)),
         (18.6, 25.0, CTA(6.4))]
    return S, 25.0


if __name__ == "__main__":
    which = sys.argv[1]
    out = sys.argv[2]
    S, d = {"a": version_a, "b": version_b}.get(which, version_spec)()
    if len(sys.argv) > 3:
        for tt in [float(x) for x in sys.argv[3].split(",")]:
            frame(S, tt).convert("RGB").save(f"{out}_{tt:05.2f}.jpg", quality=85)
        sys.exit(0)
    render(S, out, d)
