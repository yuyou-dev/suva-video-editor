"""Parametric ring solids. Camera-independent indexed geometry for rendering and OBJ."""

import itertools
from math import pi

import numpy as np
from media import check

# Linear reflectance for metal, enamel and crystal facets.
COLORS = {
    "gold": (1.0, 0.585, 0.207),
    "rose": (1.0, 0.418, 0.276),
    "silver": (0.81, 0.876, 0.98),
    "black": (0.062, 0.076, 0.105),
    "enamel": (0.008, 0.009, 0.016),
    "crystal": (0.935, 0.96, 1.0),
}
METALS = tuple(COLORS)[:4]
STYLES = {
    "fluted": ("波纹", 32),
    "pave": ("密镶", 40),
    "index": ("刻度", 20),
    "plain": ("素圈", 1),
}
DEFAULTS = [("fluted", "rose"), ("pave", "silver"), ("index", "gold")]


def number(x, low, high, field):
    check(
        type(x) in (int, float) and low <= x <= high,
        f"{field} 需为 {low} 至 {high} 之间的数",
    )
    return x


def normalize(items):
    check(isinstance(items, list) and 1 <= len(items) <= 3, "每组需要一到三枚戒指")
    result = []
    for i, item in enumerate(items):
        check(
            isinstance(item, dict)
            and not item.keys() - {"style", "metal", "width", "count", "label"},
            "核对戒指参数",
        )
        style = item.get("style", DEFAULTS[i][0])
        metal = item.get("metal", DEFAULTS[i][1])
        check(style in STYLES and metal in METALS, "未知戒型或金属")
        label = item.get("label", STYLES[style][0])
        check(
            isinstance(label, str)
            and len(label.strip()) > 0
            and len(label) <= 10
            and label.isprintable(),
            "款名请用 1 至 10 字",
        )
        width = number(item.get("width", 0.36), 0.22, 0.52, "指圈宽度")
        count = item.get("count", STYLES[style][1])
        check(
            type(count) is int and (count == 1 if style == "plain" else 8 <= count <= 48),
            "纹样数量异常",
        )
        result.append(
            {
                "style": style,
                "metal": metal,
                "width": width,
                "count": count,
                "label": label,
            }
        )
    return result


def unit(a):
    return a / np.maximum(1e-12, np.linalg.norm(a, axis=-1, keepdims=True))


def band(radius, half, thickness, repeats=0, offset=0):
    # Rounded rectangle swept around the finger. The outer wall alone undulates.
    u = np.arange(max(160, repeats * 12))[:, None] * (2 * pi / max(160, repeats * 12))
    v = np.arange(32)[None, :] * (2 * pi / 32)

    def rounded(x):
        return np.sign(x) * np.abs(np.where(abs(x) < 1e-9, 0, x)) ** 0.58

    r = radius + thickness * rounded(np.cos(v))
    if repeats:
        r = r + 0.039 * np.cos(u * repeats + np.sin(v) * 1.12) * np.maximum(np.cos(v), 0) ** 0.8
    y = offset + half * rounded(np.sin(v)) + u * 0
    points = np.stack([np.sin(u) * r, y, np.cos(u) * r], axis=-1)

    def grad(axis):
        return np.roll(points, -1, axis) - np.roll(points, 1, axis)

    normals = unit(np.cross(grad(0), grad(1)))
    # Keep broad strokes continuous without averaging away the groove highlights.
    a = np.arange(points.size // 3).reshape(points.shape[:2])
    b = np.roll(a, -1, axis=0)
    c, d = np.roll(b, -1, axis=1), np.roll(a, -1, axis=1)
    faces = np.stack([a, b, c, a, c, d], axis=-1).reshape(-1, 3)
    return points.reshape(-1, 3), normals.reshape(-1, 3), faces


def repeat(points, normals, faces, count):
    # Local Z points outwards. Rotate every stone or inlay into its own seat.
    a = np.arange(count)[:, None] * (2 * pi / count)

    def rotate(p):
        x, y, z = p.T
        return np.stack(
            (np.cos(a) * x + np.sin(a) * z, y + 0 * a, np.cos(a) * z - np.sin(a) * x),
            -1,
        ).reshape(-1, 3)

    indices = faces[None, :, :] + np.arange(count)[:, None, None] * len(points)
    return rotate(points), rotate(normals), indices.reshape(-1, 3)


def inlays(half, count):
    a = np.arange(12) * (pi / 6)
    p = np.stack((0.019 * np.cos(a), (0.59 * half) * np.sin(a), np.full_like(a, 1.244)), axis=-1)
    points = np.vstack([p, p - [0, 0, 0.014], [[0, 0, 1.244], [0, 0, 1.210]]])
    faces = []
    for j in range(12):
        k = (j + 1) % 12
        faces.extend([(24, j, k), (j, j + 12, k), (k, j + 12, k + 12), (25, k + 12, j + 12)])
    return repeat(points, np.tile([0, 0, 1], (len(points), 1)), np.array(faces), count)


def stones(half, count):
    # Separate normals per facet for a flat table, kite crown and tapered pavilion.
    radius = min(half * 0.54, 3.62 / count)
    a = np.arange(12) * (pi / 6)
    rings = []
    for r, z, shift in [(0.50, 0.51, 0), (1.0, 0.04, pi / 12), (1.0, -0.025, pi / 12)]:
        rings.append(np.stack([r * np.cos(a + shift), r * np.sin(a + shift), a * 0 + z], 1))
    triangles = []
    for j in range(12):
        k = (j + 1) % 12
        triangles.append(([0, 0, 0.51], rings[0][j], rings[0][k]))
        for top, low in itertools.pairwise(rings):
            triangles.extend([(top[j], low[j], top[k]), (top[k], low[j], low[k])])
        triangles.append((rings[-1][k], rings[-1][j], [0, 0, -0.73]))
    t = np.asarray(triangles)
    n = unit(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]))
    p = t.reshape(-1, 3) * radius + [0, 0, 1.242]
    return repeat(p, np.repeat(n, 3, axis=0), np.arange(len(p)).reshape(-1, 3), count)


def model(spec):
    name, metal, count = spec["style"], spec["metal"], spec["count"]
    half = spec["width"] / 2
    pieces = [
        (
            metal,
            band(
                1.10 if name == "fluted" else 1.12,
                half,
                0.10 if name == "fluted" else 0.12,
                count if name == "fluted" else 0,
            ),
        )
    ]
    if name in ("index", "pave"):
        for side in (-1, 1):
            pieces.append((metal, band(1.213, 0.022, 0.026, offset=side * (half - 0.019))))
        if name == "pave":
            pieces.append(("crystal", stones(half, count)))
        else:
            pieces.append(("enamel", inlays(half, count)))
    parts = []
    for mat, (p, n, f) in pieces:
        parts.append((mat, p.astype("f"), n.astype("f"), f.astype("i")))
    return parts


def save(models, folder):
    with (folder / "metals.mtl").open("w", encoding="ascii") as out:
        for name, (r, g, b) in COLORS.items():
            out.write(f"newmtl {name}\nKd {r} {g} {b}\nKs 1 1 1\nNs 240\n\n")
    for index, parts in enumerate(models, 1):
        with (folder / f"ring-{index}.obj").open("w", encoding="ascii") as out:
            out.write(f"mtllib metals.mtl\no Ring_{index}\n")
            offset = 1
            for name, p, n, f in parts:
                out.write(f"usemtl {name}\n")
                np.savetxt(out, p, fmt="v %.7f %.7f %.7f")
                np.savetxt(out, n, fmt="vn %.7f %.7f %.7f")
                # OBJ vertices and normals share indices in this mesh.
                np.savetxt(out, np.repeat(f + offset, 2, axis=1), fmt="f %d//%d %d//%d %d//%d")
                offset += len(p)
