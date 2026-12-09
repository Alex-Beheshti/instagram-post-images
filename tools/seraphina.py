"""15s story Reel starring Seraphina (episode stills in SAKURA_DIR/s1-3.png) (3 reusable character stills) + GamsGo end card.
Usage: AD_SPEC=spec.json python3 sakura.py out.mp4 [stills_prefix times]
spec extras: "story": {"l1": "...", "l2": "...", "l3": "...", "l4": "..."}, "order": [2,1,3]
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from ad import *  # noqa  (theme, texts, CTA, BG, engine helpers)

HERE = os.path.dirname(os.path.abspath(__file__))
IMG_DIR = os.environ.get("SAKURA_DIR", os.path.join(os.path.dirname(HERE), "character"))
story = {"l1": "Every month…\nthe bills pile up.", "l2": "Time to cut\nthem down.",
         "l3": "Sakura subscribes\nsmarter.", "l4": ""}
story.update(SPEC.get("story", {}))
order = SPEC.get("order", [2, 1, 3])
TITLE = SPEC.get("title")


def load_cover(path):
    im = Image.open(path).convert("RGB")
    sc = max(W / im.width, H / im.height)
    return im.resize((int(im.width * sc) + 1, int(im.height * sc) + 1), Image.LANCZOS)


PICS = [load_cover(os.path.join(IMG_DIR, f"s{i}.png")) for i in order]

# readability gradient (dark top & bottom)
_g = np.zeros((H, W, 4), np.uint8)
ys = np.linspace(0, 1, H)
a = np.clip((ys - 0.55) / 0.45, 0, 1) ** 1.3 * 235 + np.clip((0.22 - ys) / 0.22, 0, 1) * 150
_g[..., 3] = a[:, None].astype(np.uint8)
_g[..., :3] = (4, 3, 12)
SHADE = Image.fromarray(_g, "RGBA")


def kenburns(img, t, dur, z0, z1, dx=0, dy=0):
    p = ease_in_out(clamp(t / dur))
    z = lerp(z0, z1, p)
    cw = img.width / z
    ch = cw * H / W
    mx, my = (img.width - cw) / 2, (img.height - ch) / 2
    cx = img.width / 2 + max(-mx, min(mx, dx * p * img.width * 0.08))
    cy = img.height / 2 + max(-my, min(my, dy * p * img.height * 0.08))
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return img.transform((W, H), Image.EXTENT, box, Image.BILINEAR).convert("RGBA")


def story_text(txt, size=86):
    size = fit_size(txt, F_XB, size)
    return text_sprite(txt, F_XB, size, fill=WHITE, glow_col=(0, 0, 0), glow_r=14, line_gap=1.1)


BILL_NAMES = ["YouTube Premium", "Netflix", "Spotify Premium", "Disney+", "Canva Pro", "HBO Max", "AI Tools", "CapCut Pro"]


def mini_bill(name):
    acc = BRANDS[name]
    w, h = 470, 96
    img = glass_card(w, h, r=26, accent=acc, glow_r=16, accent_strength=0.55, fill_a=200)
    pad = 48
    d = ImageDraw.Draw(img)
    draw_orb(img, pad + 46, pad + h // 2, 18, acc)
    d.text((pad + 82, pad + 18), name, font=font(F_BOLD, 30), fill=WHITE)
    d.text((pad + 82, pad + 56), "Charged monthly", font=font(F_MED, 20), fill=(255, 170, 180))
    return Sprite(img)


BILLS = [mini_bill(n) for n in BILL_NAMES]
rng = np.random.default_rng(SPEC.get("seed", 7))
BILL_PATHS = [((rng.uniform(205, 245), rng.uniform(-0.15, 0.85), 0, 0.8) if i % 3 != 2 else (rng.uniform(860, 880), rng.uniform(0.55, 0.85), 0, 0.68)) for i, _ in enumerate(BILLS)]


class StoryScene:
    tint = None

    def __init__(self, idx, dur, txt, z0, z1, dx, dy, kind):
        self.idx, self.dur, self.kind = idx, dur, kind
        self.txt = story_text(txt) if txt else None
        self.z = (z0, z1, dx, dy)

    def draw(self, c, t):
        z0, z1, dx, dy = self.z
        bg = kenburns(PICS[self.idx], max(0, t), self.dur, z0, z1, dx, dy)
        fa = clamp((t + 0.3) / 0.45) if self.idx > 0 else 1.0
        c.alpha_composite(with_alpha(bg, fa) if fa < 1 else bg)
        c.alpha_composite(SHADE)
        if self.kind == "bills":
            for i, (spr, (x, y0, rot, sc)) in enumerate(zip(BILLS, BILL_PATHS)):
                st = 0.15 + i * 0.28
                q = prog(t, st, 0.5)
                if q <= 0:
                    continue
                y = H * (y0 * 0.6 + 0.12) + (t - st) * 90 + float_y(t, i, 12)
                place(c, spr, x, y, clamp(q * 1.5) * 0.95, sc)
        if self.kind == "slash":
            # bills flying apart after the cut
            for i, (spr, (x, y0, rot, sc)) in enumerate(zip(BILLS, BILL_PATHS)):
                q = ease_out(prog(t, 0.0, 0.9))
                cx, cy = x, H * (y0 * 0.6 + 0.12) + 140
                ang = math.atan2(cy - H * 0.45, cx - W / 2)
                place(c, spr, cx + math.cos(ang) * 600 * q, cy + math.sin(ang) * 600 * q, (1 - q) * 0.9, sc * (1 - 0.3 * q))
            # blade streak
            s = prog(t, 0.05, 0.35)
            if 0 < s < 1:
                d = ImageDraw.Draw(c)
                x0, y0p, x1, y1 = -100, H * 0.70, W + 100, H * 0.18
                px, py = lerp(x0, x1, s), lerp(y0p, y1, s)
                streak = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                sd = ImageDraw.Draw(streak)
                sd.line([x0, y0p, px, py], fill=(255, 230, 255, 230), width=14)
                streak = streak.filter(ImageFilter.GaussianBlur(6))
                sd2 = ImageDraw.Draw(streak)
                sd2.line([x0, y0p, px, py], fill=(255, 255, 255, 255), width=4)
                c.alpha_composite(streak)
            # flash
            f = math.exp(-((t - 0.3) / 0.12) ** 2)
            if f > 0.02:
                c.alpha_composite(Image.new("RGBA", (W, H), (255, 240, 255, int(170 * f))))
        if self.kind == "reveal":
            q = ease_out(prog(t, 0.5, 0.8))
            place(c, WORDMARK, W / 2, 1420, q, 0.75 + 0.1 * q)
        if self.idx == 0 and TITLE:
            q = ease_out(prog(t, 0.1, 0.6)) * (1 - prog(t, 3.0, 0.5))
            if not hasattr(self, "_title"):
                self._title = text_sprite(TITLE, F_SEMI, 40, fill=(255, 215, 215), glow_col=(0, 0, 0), glow_r=10, line_gap=1.1)
            place(c, self._title, W / 2, 150, q)
        if self.txt is not None:
            p = ease_out(prog(t, 0.25, 0.6))
            ty = 1640 if self.kind != "reveal" else 1640
            place(c, self.txt, W / 2, ty + 30 * (1 - p), p)


class EndCard:
    tint = "violet"

    def __init__(self, dur):
        self.dur = dur
        self.cta = CTA(dur)
        bg = load_cover(os.path.join(IMG_DIR, f"s{order[0]}.png")).resize((W, H)).filter(ImageFilter.GaussianBlur(18))
        dark = Image.new("RGBA", (W, H), (6, 5, 16, 200))
        bg = bg.convert("RGBA"); bg.alpha_composite(dark)
        self.bg = bg

    def draw(self, c, t):
        fa = clamp((t + 0.3) / 0.45)
        c.alpha_composite(with_alpha(self.bg, fa) if fa < 1 else self.bg)
        self.cta.draw(c, t)


def build():
    S = [
        (0.0, 3.6, StoryScene(0, 3.6, story["l1"], 1.0, 1.12, 0.3, -0.4, "bills")),
        (3.6, 6.4, StoryScene(1, 2.8, story["l2"], 1.15, 1.0, -0.2, 0.2, "slash")),
        (6.4, 10.2, StoryScene(2, 3.8, story["l3"], 1.02, 1.14, 0.0, -0.6, "reveal")),
        (10.2, 15.0, EndCard(4.8)),
    ]
    return S, 15.0


if __name__ == "__main__":
    S, d = build()
    out = sys.argv[1]
    if len(sys.argv) > 2:
        for tt in [float(x) for x in sys.argv[2].split(",")]:
            frame(S, tt).convert("RGB").save(f"{out}_{tt:05.2f}.jpg", quality=85)
        sys.exit(0)
    render(S, out, d)
