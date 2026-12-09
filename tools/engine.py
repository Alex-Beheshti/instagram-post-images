"""Small 2D motion-graphics engine: PIL layers composited per frame, piped to ffmpeg."""
import math, subprocess, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
FD = "/usr/share/fonts/opentype/inter/"
F_BLACK = FD + "InterDisplay-Black.otf"
F_XB = FD + "InterDisplay-ExtraBold.otf"
F_BOLD = FD + "InterDisplay-Bold.otf"
F_SEMI = FD + "Inter-SemiBold.otf"
F_MED = FD + "Inter-Medium.otf"
F_REG = FD + "Inter-Regular.otf"

# palette
BG0 = (6, 6, 16)
VIOLET = (124, 58, 237)
MAGENTA = (236, 72, 153)
CYAN = (34, 211, 238)
WHITE = (255, 255, 255)
MUTED = (161, 161, 186)
YT_RED = (255, 30, 60)
AMBER = (251, 146, 60)
GREEN = (52, 211, 153)

BRANDS = {  # name -> accent colour (no logos; tasteful brand-tinted glow)
    "YouTube Premium": YT_RED,
    "Spotify Premium": (30, 215, 96),
    "Netflix": (229, 9, 20),
    "Disney+": (17, 140, 255),
    "HBO Max": (150, 90, 255),
    "Canva Pro": (0, 196, 204),
    "CapCut Pro": (240, 240, 250),
    "Deezer": (162, 56, 255),
    "AI Tools": (16, 185, 129),
}


@functools.lru_cache(None)
def font(path, size):
    return ImageFont.truetype(path, size)


# ---------- easing ----------
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x

def prog(t, start, dur):
    return clamp((t - start) / dur)

def ease_out(x):
    return 1 - (1 - x) ** 3

def ease_in_out(x):
    return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2

def ease_back(x):
    c1 = 1.4; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2

def lerp(a, b, x):
    return a + (b - a) * x


# ---------- sprites ----------
def with_alpha(img, a):
    if a >= 0.999:
        return img
    r, g, b, al = img.split()
    al = al.point(lambda v: int(v * a))
    return Image.merge("RGBA", (r, g, b, al))


class Sprite:
    def __init__(self, img):
        self.img = img
        self._scaled = {}

    @property
    def size(self):
        return self.img.size

    def get(self, scale):
        if abs(scale - 1) < 0.004:
            return self.img
        k = round(scale, 3)
        if k not in self._scaled:
            w, h = self.img.size
            self._scaled[k] = self.img.resize((max(1, int(w * k)), max(1, int(h * k))), Image.LANCZOS)
            if len(self._scaled) > 120:
                self._scaled.pop(next(iter(self._scaled)))
        return self._scaled[k]


def place(canvas, sprite, cx, cy, alpha=1.0, scale=1.0):
    """Composite sprite centred at (cx, cy)."""
    if alpha <= 0.003 or scale <= 0.01:
        return
    img = sprite.get(scale)
    img = with_alpha(img, alpha)
    w, h = img.size
    canvas.alpha_composite(img, (int(cx - w / 2), int(cy - h / 2))) if (
        cx - w / 2 >= 0 and cy - h / 2 >= 0 and cx + w / 2 <= W and cy + h / 2 <= H) else _safe(canvas, img, int(cx - w / 2), int(cy - h / 2))


def _safe(canvas, img, x, y):
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    layer.paste(img, (x, y), img)
    canvas.alpha_composite(layer)


def glow(img, radius, strength=1.0, pad=None):
    """Return image padded and with a blurred glow under it."""
    pad = pad if pad is not None else radius * 3
    w, h = img.size
    base = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    base.paste(img, (pad, pad), img)
    g = base.filter(ImageFilter.GaussianBlur(radius))
    if strength != 1.0:
        g = with_alpha(g, min(1, strength)) if strength < 1 else Image.alpha_composite(g, g)
    out = Image.alpha_composite(g, base)
    return out


def text_sprite(txt, fpath, size, fill=WHITE, glow_col=None, glow_r=0, tracking=0, align="center", line_gap=1.12):
    f = font(fpath, size)
    lines = txt.split("\n")
    widths = []
    for ln in lines:
        if tracking:
            widths.append(sum(f.getlength(c) + tracking for c in ln) - tracking)
        else:
            widths.append(f.getlength(ln))
    asc, desc = f.getmetrics()
    lh = int(size * line_gap)
    w = int(max(widths)) + 8
    h = lh * (len(lines) - 1) + asc + desc + 8
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        x = (w - widths[i]) / 2 if align == "center" else 4
        y = 4 + i * lh
        if tracking:
            for c in ln:
                d.text((x, y), c, font=f, fill=fill)
                x += f.getlength(c) + tracking
        else:
            d.text((x, y), ln, font=f, fill=fill)
    if glow_col is not None and glow_r:
        gl = Image.new("RGBA", img.size, glow_col + (0,))
        gl.putalpha(img.getchannel("A"))
        pad = glow_r * 3
        big = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        big.paste(gl, (pad, pad), gl)
        big = big.filter(ImageFilter.GaussianBlur(glow_r))
        big = with_alpha(big, 0.85)
        big.alpha_composite(img, (pad, pad))
        img = big
    return Sprite(img)


def gradient_text_sprite(txt, fpath, size, c1, c2, glow_r=0, line_gap=1.08):
    s = text_sprite(txt, fpath, size, fill=WHITE, line_gap=line_gap)
    m = s.img.getchannel("A")
    w, h = s.img.size
    grad = np.zeros((h, w, 3), np.float32)
    xs = np.linspace(0, 1, w)[None, :, None]
    ys = np.linspace(0, 1, h)[:, None, None]
    tt = clamp_arr(0.75 * xs + 0.25 * ys)
    grad = np.array(c1)[None, None, :] * (1 - tt) + np.array(c2)[None, None, :] * tt
    img = Image.fromarray(grad.astype(np.uint8), "RGB").convert("RGBA")
    img.putalpha(m)
    if glow_r:
        img = glow(img, glow_r)
        img = with_alpha(img, 1.0)
    return Sprite(img)


def clamp_arr(a):
    return np.clip(a, 0, 1)


def rounded(w, h, r, fill, outline=None, width=0):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=fill, outline=outline, width=width)
    return img


def glass_card(w, h, r=36, accent=VIOLET, glow_r=28, fill_a=150, border_a=90, accent_strength=0.55):
    """Dark glass card with accent glow behind and a thin gradient border."""
    pad = glow_r * 3
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    g = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle([pad + 10, pad + 10, pad + w - 10, pad + h - 10], radius=r,
                                        fill=accent + (int(255 * accent_strength),))
    g = g.filter(ImageFilter.GaussianBlur(glow_r))
    out.alpha_composite(g)
    body = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    # vertical gradient fill
    arr = np.zeros((h, w, 4), np.uint8)
    top = np.array([28, 26, 48]); bot = np.array([14, 13, 28])
    ys = np.linspace(0, 1, h)[:, None]
    arr[..., :3] = (top * (1 - ys)[..., None] + bot * ys[..., None]).astype(np.uint8)
    arr[..., 3] = fill_a
    body = Image.fromarray(arr, "RGBA")
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    body.putalpha(Image.fromarray((np.array(mask) * (fill_a / 255)).astype(np.uint8)))
    # accent sheen on top edge
    sheen = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sheen)
    sd.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, outline=(255, 255, 255, border_a), width=2)
    sd.rounded_rectangle([2, 2, w - 3, h - 3], radius=r - 2, outline=accent + (110,), width=2)
    body.alpha_composite(sheen)
    out.alpha_composite(body, (pad, pad))
    return out


def service_chip(name, w=440, h=150, big=False, sub=None):
    acc = BRANDS.get(name, VIOLET)
    img = glass_card(w, h, r=int(h * 0.28), accent=acc, glow_r=26, accent_strength=0.45)
    pad = 26 * 3
    d = ImageDraw.Draw(img)
    # accent orb on left (abstract, not a logo)
    oc = (pad + int(h * 0.5), pad + h // 2)
    rr = int(h * 0.22)
    draw_orb(img, oc[0], oc[1], rr, acc)
    fs = int(h * (0.27 if not big else 0.25))
    f = font(F_BOLD, fs)
    tx = pad + int(h * 0.5) + rr + 30
    if sub:
        d.text((tx, pad + h // 2 - fs - 2), name, font=f, fill=WHITE)
        d.text((tx, pad + h // 2 + 8), sub, font=font(F_MED, int(fs * 0.62)), fill=MUTED)
    else:
        d.text((tx, pad + h // 2 - fs * 0.62), name, font=f, fill=WHITE)
    return Sprite(img)


def pill(txt, fpath, size, fg, bg, padx=48, pady=26, outline=None, glow_col=None, glow_r=0, width=2):
    f = font(fpath, size)
    tw = f.getlength(txt)
    asc, desc = f.getmetrics()
    w = int(tw + padx * 2); h = int(asc + pady * 2)
    img = rounded(w, h, h // 2, bg, outline=outline, width=width)
    ImageDraw.Draw(img).text(((w - tw) / 2, pady - 2), txt, font=f, fill=fg)
    if glow_col:
        gl = rounded(w, h, h // 2, glow_col + (255,))
        pad = glow_r * 3
        big = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        big.paste(gl, (pad, pad), gl)
        big = with_alpha(big.filter(ImageFilter.GaussianBlur(glow_r)), 0.8)
        big.alpha_composite(img, (pad, pad))
        img = big
    return Sprite(img)


def orb_sprite(r, col, a=1.0):
    s = r * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse([r, r, 3 * r, 3 * r], fill=col + (int(255 * a),))
    return Sprite(img.filter(ImageFilter.GaussianBlur(r * 0.55)))


# ---------- background ----------
class Background:
    def __init__(self, seed=3, blobs=None):
        rng = np.random.default_rng(seed)
        ys = np.linspace(0, 1, H)[:, None]
        base = np.zeros((H, W, 3), np.float32)
        top = np.array([10, 8, 24]); bot = np.array([4, 4, 10])
        base[:] = (top * (1 - ys) + bot * ys)[:, None, :].reshape(H, 1, 3)
        # vignette
        yy, xx = np.mgrid[0:H, 0:W]
        dist = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.7)) ** 2)
        base *= np.clip(1.15 - 0.55 * dist, 0.35, 1)[..., None]
        self.base = Image.fromarray(base.astype(np.uint8), "RGB").convert("RGBA")
        # subtle perspective grid
        grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grid)
        hor = int(H * 0.62)
        for i in range(-12, 13):
            gd.line([(W / 2 + i * 30, hor), (W / 2 + i * 260, H)], fill=(140, 120, 255, 34), width=2)
        for k in range(1, 14):
            y = hor + (H - hor) * (k / 13) ** 1.9
            gd.line([(0, y), (W, y)], fill=(140, 120, 255, int(10 + 30 * k / 13)), width=2)
        fade = np.linspace(0, 1, H)[:, None]
        ga = np.array(grid.getchannel("A")).astype(np.float32) * np.clip((fade - 0.6) * 3, 0, 1)
        grid.putalpha(Image.fromarray(ga.astype(np.uint8)))
        self.grid = grid
        self.blobs = blobs or [
            (orb_sprite(260, VIOLET, 0.55), 0.18, 0.22, 0.11, 0.05, 0.0),
            (orb_sprite(230, MAGENTA, 0.38), 0.85, 0.42, 0.08, 0.06, 1.7),
            (orb_sprite(210, CYAN, 0.25), 0.30, 0.78, 0.10, 0.04, 3.1),
        ]
        self.particles = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1.2, 3.0),
                           rng.uniform(8, 30), rng.uniform(0, 6.28)) for _ in range(42)]
        self.tint = None

    def render(self, t, tint=None, tint_a=0.0, grid_a=1.0):
        c = self.base.copy()
        for spr, bx, by, ax, ay, ph in self.blobs:
            place(c, spr, W * (bx + ax * math.sin(t * 0.35 + ph)), H * (by + ay * math.cos(t * 0.28 + ph)), 1.0)
        if tint is not None and tint_a > 0.01:
            place(c, TINTS[tint], W * 0.5, H * 0.42, tint_a)
        if grid_a > 0.01:
            g = self.grid if grid_a > 0.99 else with_alpha(self.grid, grid_a)
            c.alpha_composite(g, (0, int(18 * math.sin(t * 0.6))))
        d = ImageDraw.Draw(c)
        for x, y, r, sp, ph in self.particles:
            yy = (y - t * sp) % H
            a = int(45 + 40 * math.sin(t * 1.3 + ph))
            d.ellipse([x - r, yy - r, x + r, yy + r], fill=(200, 190, 255, a))
        return c


TINTS = {}

def init_tints():
    TINTS["red"] = orb_sprite(420, YT_RED, 0.32)
    TINTS["amber"] = orb_sprite(420, AMBER, 0.22)
    TINTS["green"] = orb_sprite(420, GREEN, 0.22)
    TINTS["violet"] = orb_sprite(440, VIOLET, 0.35)


# ---------- output ----------
class Writer:
    def __init__(self, path, duration):
        self.p = subprocess.Popen([
            "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-f", "lavfi", "-t", str(duration), "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-movflags", "+faststart", "-c:a", "aac", "-b:a", "128k", "-shortest", path],
            stdin=subprocess.PIPE)

    def write(self, img):
        self.p.stdin.write(img.convert("RGB").tobytes())

    def close(self):
        self.p.stdin.close(); self.p.wait()


def draw_orb(img, cx, cy, r, col):
    """Glossy 3D-looking sphere composited onto img (RGBA)."""
    s = int(r * 2 + 4)
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    dx, dy = (xx - s / 2) / r, (yy - s / 2) / r
    d = np.sqrt(dx ** 2 + dy ** 2)
    inside = np.clip((1 - d) * r, 0, 1)
    hl = np.exp(-(((dx + 0.35) ** 2 + (dy + 0.4) ** 2) / 0.18))
    shade = 0.55 + 0.45 * (1 - np.clip(d, 0, 1) ** 2)
    rgb = np.array(col, np.float32)[None, None, :] * shade[..., None]
    rgb = rgb + (255 - rgb) * (hl[..., None] * 0.75)
    arr = np.zeros((s, s, 4), np.uint8)
    arr[..., :3] = np.clip(rgb, 0, 255)
    arr[..., 3] = (inside * 255).astype(np.uint8)
    orb = Image.fromarray(arr, "RGBA")
    g = Image.new("RGBA", (s * 2, s * 2), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse([s / 2, s / 2, s * 1.5, s * 1.5], fill=col + (150,))
    g = g.filter(ImageFilter.GaussianBlur(r * 0.45))
    img.alpha_composite(g, (int(cx - s), int(cy - s)))
    img.alpha_composite(orb, (int(cx - s / 2), int(cy - s / 2)))
