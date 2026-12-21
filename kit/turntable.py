"""CPU scan conversion and studio lighting. No display, GPU, native build or browser."""

from math import cos, radians, sin

import media
import numpy as np
from PIL import Image, ImageDraw
from rings import COLORS, unit


def ranges(start, end):
    """Vectorized expansion of half-open integer spans, omitting empty intervals."""
    lengths = np.maximum(end - start, 0)
    ids = np.repeat(np.arange(len(start), dtype="i"), lengths)
    offset = np.cumsum(lengths, dtype="i") - lengths
    return ids, np.arange(len(ids), dtype="i") + (start - offset)[ids]


def raster(points, triangles, w, h):
    # One horizontal span per triangle per scan line. Only front faces are sampled.
    a, b, c = points[triangles].transpose(1, 2, 0)
    denom = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
    ids = np.flatnonzero(denom < -0.0001)
    p = points[triangles[ids], :2]
    order = np.argsort(p[:, :, 1], axis=1)
    s, m, e = p[np.arange(len(p))[:, None], order].transpose(1, 0, 2)
    rows, y = ranges(
        np.ceil(s[:, 1]).clip(0, h).astype("i"), np.ceil(e[:, 1]).clip(0, h).astype("i")
    )
    yf = y.astype("f")

    def along(lo, hi, r):
        return lo[r, 0] + (hi[r, 0] - lo[r, 0]) * (
            (yf - lo[r, 1]) / np.maximum(hi[r, 1] - lo[r, 1], 1e-8)
        )

    x0 = along(s, e, rows)
    x1 = np.where(yf < m[rows, 1], along(s, m, rows), along(m, e, rows))
    spans, x = ranges(
        np.ceil(np.minimum(x0, x1)).clip(0, w).astype("i"),
        np.ceil(np.maximum(x0, x1)).clip(0, w).astype("i"),
    )
    pix = y[spans] * w + x
    k = ids[rows[spans]]
    dx = x.astype("f") - a[0, k]
    dy = yf[spans] - a[1, k]
    u = (dx * (c[1, k] - a[1, k]) - dy * (c[0, k] - a[0, k])) / denom[k]
    v = (dy * (b[0, k] - a[0, k]) - dx * (b[1, k] - a[1, k])) / denom[k]
    z = a[2, k] * (1 - u - v) + b[2, k] * u + c[2, k] * v
    depth = np.full(w * h, -np.inf, dtype="f")
    np.maximum.at(depth, pix, z)
    visible = depth[pix] == z
    return pix[visible], k[visible], u[visible], v[visible]


def environment(x, y, z, light, soft):
    # Reflected vertical softboxes, dark flags, floor bounce and a moving kicker.
    cx, sx = cos(light), sin(light)
    p = np.arctan2(cx * x + sx * z, cx * z - sx * x)

    def panel(t, a, b, edge):
        return np.clip((t - a) / edge, 0, 1) * np.clip((b - t) / edge, 0, 1)

    power = 0.028 + 0.14 * (y + 1) + 0.52 * np.exp(-(((y + 0.54) * 5.4) ** 2))
    power *= 1 - 0.94 * panel(y, -0.10, 0.17, 0.035)
    power += panel(p, -1.55, -0.42, 0.035) * panel(y, -0.7, 0.94, 0.07) * (3.7 + 2.1 * p)
    power += panel(p, -1.85, -1.74, 0.029) * 4.6
    power += panel(p, 0.56, 0.92, 0.045) * panel(y, -0.94, 0.55, 0.065) * 3.6
    power += panel(p, 1.31, 2.28, 0.04) * panel(y, -0.45, 0.86, 0.035) * (2.44 * y + 1.33)
    power += panel(p, 2.49, 2.57, 0.017) * 5.2
    power += panel(p, -2.88, -2.27, 0.014) * panel(y, -0.46, 0.93, 0.04) * 1.75
    power += panel(y, -0.82, -0.75, 0.017) * 1.4 + panel(y, 0.63, 0.99, 0.11) * 1.95
    power += 13 * np.exp(-(((p + 0.71) * 9) ** 2) - ((y - 0.12) * 14) ** 2)
    return power if not soft else power * 0.72 + 0.26 + 0.65 * np.maximum(y, 0)


def shade(normals, mat, inside, light, soft):
    x, y, z = unit(normals).T
    z = np.clip(z, 0, 1)
    power = environment(2 * x * z, 2 * y * z, 2 * z * z - 1, light, soft)
    color = np.asarray(list(COLORS.values()), dtype="f")[mat]
    color += (1 - color) * (1 - z[:, None]) ** 5
    # A dark inner rim and a warm reflected band give depth to the inside wall.
    bounce = environment(-x, 2 * z * z - 1, y, light + 0.97, soft)
    power = np.where(inside, power * 0.36 + 0.13 * bounce, power * 0.85)
    gem = mat == list(COLORS).index("crystal")
    # Facets use a stylized optical response, not a gemological simulation.
    if gem.any():
        f = np.sin(x[gem] * 22 + y[gem] * 13 + light * 2.5)
        power[gem] = 0.031 + np.minimum(power[gem], 1.3) * 0.17 + 2.3 * f**6
        color[gem, 0] *= 1 + 0.15 * f
        color[gem, 2] *= 1 - 0.20 * f
    value = color * power[:, None]
    film = value * (2.51 * value + 0.03) / (value * (2.43 * value + 0.59) + 0.14)
    return np.rint(255 * np.clip(film, 0, 1) ** 0.4545).astype("uint8")


def backdrop(w, h, view):
    base = np.array(media.color(view["background"]), "f")
    x = np.linspace(-0.5, 0.5, w, dtype="f")[None, :]
    y = np.linspace(0.5, -0.5, h, dtype="f")[:, None]
    value = 1 + y * 0.22 - x * x * 0.37
    if view["kind"] != "detail":
        value -= 0.32 * np.exp(
            -((x * 3.8) ** 2) - ((y + 0.273 * min(1.0, w * 1.78 / h)) * h / w * 22) ** 2
        )
    img = Image.fromarray((base * value[:, :, None]).clip(0, 255).astype("uint8"))
    if view["text"]:
        font = media.font(400, True)
        bbox = font.getbbox(view["text"])
        mask = Image.new("L", (bbox[2] - bbox[0], bbox[3] - bbox[1]))
        ImageDraw.Draw(mask).text((-bbox[0], -bbox[1]), view["text"], fill=255, font=font)
        box_w = int(min(0.83 * w, 0.31 * h * mask.width / mask.height * 1.35))
        box_h = round(min(0.31 * h, box_w * mask.height / mask.width * 1.45))
        mask = mask.resize((box_w, box_h), Image.Resampling.LANCZOS)
        ink = media.color(view["ink"])
        img.paste(
            ink,
            (
                (w - box_w) // 2,
                round(0.265 * h - 0.5 * box_h),
                (w + box_w) // 2,
                round(0.265 * h - 0.5 * box_h) + box_h,
            ),
            mask,
        )
    return np.asarray(img)


class Stage:
    def __init__(self, models, settings, view, size):
        self.view = view
        self.size = size
        self.soft = settings["lighting"] == "soft"
        self.light = settings["light"]
        self.w, self.h = (int(x * settings["samples"]) for x in size)
        self.background = backdrop(self.w, self.h, view)
        indices = [view["ring"]] if view["kind"] != "group" else list(range(len(models)))
        widths = [settings["rings"][i]["width"] + 0.018 for i in indices]
        y = -sum(widths) / 2
        points, normals, faces, colors, inner, centers = [], [], [], [], [], []
        count = 0
        for i, width in zip(indices, widths):
            for mat, p, n, f in models[i]:
                points.append(p)
                normals.append(n)
                faces.append(f + count)
                colors.append(np.full(len(f), list(COLORS).index(mat), "i"))
                inner.append(np.sum(p * n, axis=1) < -0.1)
                centers.append(np.full(len(p), y + width / 2, "f"))
                count += len(p)
            y += width
        self.p, self.n, self.f, self.m, self.inner, self.y = map(
            np.concatenate, (points, normals, faces, colors, inner, centers)
        )

    def draw(self, t):
        shot = self.view
        smooth = t * t * (3 - 2 * t)
        ease = (
            0.16 * t + 0.84 * (1 - (1 - t) ** 3)
            if shot["ease"] == "snap"
            else 0.34 * t + 0.66 * smooth
        )
        az, tilt, roll, width = [a + (b - a) * ease for a, b in zip(shot["start"], shot["end"])]
        a, b, c = map(radians, (az, tilt, roll))
        front = np.array([sin(a) * cos(b), sin(b), cos(a)])
        east = np.array([cos(a), 0, -sin(a)])
        up = np.cross(front, east)
        camera = np.array(
            [cos(c) * east + sin(c) * up, cos(c) * up - sin(c) * east, front], dtype="f"
        )
        p = self.p.copy()
        p[:, 1] += self.y * (1 + shot["spread"] * (1 - ease))
        if shot["kind"] == "detail":
            p[:, 2] -= 1.175
        # Orthographic projection and actual indexed triangle visibility.
        w, h = self.w, self.h
        scale = min(w, h * 1.18) / width
        q = np.einsum("ij,kj->ik", p, camera)
        q[:, 0] = q[:, 0] * scale + w / 2 - 0.5
        q[:, 1] = -q[:, 1] * scale + h * shot["center"] - 0.5
        pix, k, u, v = raster(q, self.f, w, h)
        ia, ib, ic = self.f[k].T
        n = np.einsum("ij,kj->ik", self.n, camera)
        normal = n[ia] * (1 - u - v)[:, None] + n[ib] * u[:, None] + n[ic] * v[:, None]
        light = self.light + shot["sweep"] * ease
        result = self.background.copy()
        result.reshape(-1, 3)[pix] = shade(normal, self.m[k], self.inner[ia], light, self.soft)
        im = Image.fromarray(result)
        if im.size != self.size:
            im = im.resize(self.size, Image.Resampling.LANCZOS)
        return im
