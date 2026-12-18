#!/usr/bin/env python3
"""
ggbimg.py — renderer LOKAL pengganti endpoint https://taraka.id/ggb/ggbimg.php

Membaca perintah GeoGebra (subset) dan parameter yang SAMA dengan versi server,
lalu menulis gambar PNG/JPG/WebP. Tidak butuh jaringan. Dependensi: numpy, matplotlib, Pillow.

Cara pakai (tiga gaya, boleh dicampur):
  python3 ggbimg.py "https://taraka.id/ggb/ggbimg.php?cmd=f(x)=x^2&w=400&h=300" -o out.png
  python3 ggbimg.py "cmd=f(x)=x^2;A=(1,1)&xmin=-3&xmax=3" -o out.png
  python3 ggbimg.py --cmd "f(x)=x^2;A=(1,1)" --xmin -3 --xmax 3 --w 400 --h 300 -o out.png

Hasil: file gambar + ringkasan JSON di stdout ({"output", "errors", "window", "size"}).
Kode keluar 0 walau ada perintah gagal (sama seperti server); periksa "errors".
"""
import sys, os, re, math, json, argparse, urllib.parse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Polygon as MplPolygon, Circle as MplCircle, FancyArrowPatch
from matplotlib import colors as mcolors

# ----------------------------------------------------------------------------- warna
COLOR_ALIASES = {
    "merah": "#d32f2f", "red": "#d32f2f", "biru": "#1565c0", "blue": "#1565c0",
    "hijau": "#2e7d32", "green": "#2e7d32", "kuning": "#f9a825", "yellow": "#f9a825",
    "hitam": "#000000", "black": "#000000", "putih": "#ffffff", "white": "#ffffff",
    "ungu": "#6a1b9a", "purple": "#6a1b9a", "violet": "#6a1b9a", "oranye": "#ef6c00",
    "jingga": "#ef6c00", "orange": "#ef6c00", "abu": "#757575", "abu-abu": "#757575",
    "gray": "#757575", "grey": "#757575", "coklat": "#6d4c41", "cokelat": "#6d4c41",
    "brown": "#6d4c41", "pink": "#d81b60", "merahmuda": "#d81b60", "magenta": "#c2185b",
    "cyan": "#00838f", "tosca": "#00897b", "navy": "#1a237e", "teal": "#00796b",
}
PALETTE = ["#1565c0", "#c62828", "#2e7d32", "#6a1b9a", "#ef6c00", "#00838f", "#5d4037", "#ad1457"]
POINT_COLOR = "#1a3e7a"


def to_color(s):
    if s is None:
        return None
    s = str(s).strip().strip('"').strip("'")
    k = s.lower().replace(" ", "")
    if k in COLOR_ALIASES:
        return COLOR_ALIASES[k]
    if re.fullmatch(r"#?[0-9a-fA-F]{6}", s):
        return "#" + s.lstrip("#")
    if re.fullmatch(r"#?[0-9a-fA-F]{3}", s):
        h = s.lstrip("#"); return "#" + "".join(c * 2 for c in h)
    if mcolors.is_color_like(k):
        return mcolors.to_hex(k)
    raise ValueError(f"warna '{s}' tidak dikenal")


# ----------------------------------------------------------------------------- ekspresi
def _cbrt(x): return np.cbrt(x)
def _nroot(x, n): return np.sign(x) * np.abs(x) ** (1.0 / n)
def _cot(x): return 1 / np.tan(x)
def _sec(x): return 1 / np.cos(x)
def _csc(x): return 1 / np.sin(x)

MATH_FUNCS = {
    "sin": np.sin, "cos": np.cos, "tan": np.tan, "cot": _cot, "sec": _sec, "csc": _csc,
    "asin": np.arcsin, "acos": np.arccos, "atan": np.arctan, "arcsin": np.arcsin,
    "arccos": np.arccos, "arctan": np.arctan, "sinh": np.sinh, "cosh": np.cosh, "tanh": np.tanh,
    "sqrt": np.sqrt, "cbrt": _cbrt, "abs": np.abs, "ln": np.log, "log": np.log,
    "lg": np.log10, "ld": np.log2, "exp": np.exp, "floor": np.floor, "ceil": np.ceil,
    "round": np.round, "sign": np.sign, "sgn": np.sign, "min": np.minimum, "max": np.maximum,
    "nroot": _nroot,
}
CONSTS = {"pi": math.pi, "π": math.pi, "e": math.e}

TOKEN_RE = re.compile(r"\s*(?:(\d+\.\d*|\.\d+|\d+)|([A-Za-z_α-ωΑ-Ωπ][A-Za-z_0-9α-ωΑ-Ωπ]*)|(\*\*|[+\-*/^(),|'²³]))")


class ExprError(Exception):
    pass


def tokenize(s):
    s = s.replace("·", "*").replace("×", "*").replace("−", "-").replace("÷", "/")
    pos, out = 0, []
    while pos < len(s):
        if s[pos].isspace():
            pos += 1; continue
        m = TOKEN_RE.match(s, pos)
        if not m or m.end() == pos:
            raise ExprError(f"karakter tidak dikenal '{s[pos]}' dalam '{s}'")
        num, name, op = m.groups()
        if num: out.append(("num", num))
        elif name: out.append(("name", name))
        else: out.append(("op", op))
        pos = m.end()
    return out


class Scene:
    """Menyimpan objek yang sudah didefinisikan dan mengubah ekspresi GeoGebra ke Python."""

    def __init__(self, overrides):
        self.objs = {}          # nama -> dict(type=..., ...)
        self.order = []
        self.overrides = overrides
        self.auto_idx = {}

    # ---- nama otomatis
    def autoname(self, kind):
        pools = {"function": "fghpqrst", "conic": "cdekmn", "line": "abcdeghijklmnopqrstuvw",
                 "segment": "abcdeghijklmnopqrstuvw", "vector": "uvwabc", "polygon": ["poli", "q", "r"],
                 "point": "ABCDEFGHIJKLMNOPQRSTUVW", "text": ["teks"], "number": ["n"], "angle": "αβγδεζηθ"}
        pool = pools.get(kind, "obj")
        i = 0
        while True:
            base = pool[i % len(pool)]
            suffix = "" if i < len(pool) else str(i // len(pool))
            nm = f"{base}{suffix}"
            if nm not in self.objs:
                return nm
            i += 1

    def add(self, name, obj):
        if name is None:
            name = self.autoname(obj["type"] if obj["type"] != "implicit" else "conic")
            obj["auto"] = True
        obj["name"] = name
        if name not in self.objs:
            self.order.append(name)
        self.objs[name] = obj
        return name

    # ---- ekspresi -> kode python
    def is_func(self, name):
        o = self.objs.get(name)
        return o is not None and o["type"] == "function"

    def number(self, name):
        o = self.objs.get(name)
        return o is not None and o["type"] == "number"

    def translate(self, expr, variables=("x",)):
        toks = tokenize(expr)
        # pecah nama gabungan seperti 'ax' -> a*x bila semua hurufnya dikenal
        expanded = []
        for i, (t, v) in enumerate(toks):
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            if t == "name" and v not in MATH_FUNCS and v not in CONSTS and v not in variables \
                    and v not in self.objs and len(v) > 1 and re.fullmatch(r"[A-Za-z]+", v):
                parts = list(v)
                if all(p in variables or p in self.objs or p in CONSTS for p in parts):
                    for j, p in enumerate(parts):
                        if j: expanded.append(("op", "*"))
                        expanded.append(("name", p))
                    continue
            expanded.append((t, v))
        toks = expanded

        out, abs_open = [], 0
        prev = None  # tipe token sebelumnya untuk perkalian tersirat: 'val' | 'op' | None

        def emit(code, kind):
            nonlocal prev
            if kind == "val_start" and prev == "val":
                out.append("*")
            out.append(code)

        i = 0
        while i < len(toks):
            t, v = toks[i]
            nxt = toks[i + 1] if i + 1 < len(toks) else (None, None)
            if t == "num":
                emit(v, "val_start"); prev = "val"
            elif t == "name":
                if v in MATH_FUNCS and nxt[1] == "(":
                    emit(f"F['{v}']", "val_start"); prev = "func"
                elif self.is_func(v) and (nxt[1] == "(" or nxt[1] == "'"):
                    nd = 0; j = i + 1
                    while j < len(toks) and toks[j][1] == "'":
                        nd += 1; j += 1
                    emit(f"D(O['{v}']['f'],{nd})" if nd else f"O['{v}']['f']", "val_start")
                    prev = "func"; i = j; continue
                elif v in variables:
                    emit(v, "val_start"); prev = "val"
                elif v in CONSTS:
                    emit(repr(CONSTS[v]), "val_start"); prev = "val"
                elif self.number(v):
                    emit(f"O['{v}']['v']", "val_start"); prev = "val"
                elif v in self.objs and self.objs[v]["type"] == "point" and nxt[1] in ("x", "y"):
                    emit(f"O['{v}']['p']", "val_start"); prev = "val"
                elif self.is_func(v):
                    emit(f"O['{v}']['f'](x)", "val_start"); prev = "val"
                else:
                    raise ExprError(f"nama '{v}' belum didefinisikan")
            else:  # operator
                if v == "(":
                    if prev == "func":
                        out.append("(")
                    else:
                        emit("(", "val_start")
                    prev = "op"
                elif v == ")":
                    out.append(")"); prev = "val"
                elif v == "|":
                    if prev in (None, "op", "func"):
                        emit("F['abs'](", "val_start"); abs_open += 1; prev = "op"
                    else:
                        out.append(")"); abs_open -= 1; prev = "val"
                elif v in ("^", "**"):
                    out.append("**"); prev = "op"
                elif v in ("²", "³"):
                    out.append("**2" if v == "²" else "**3"); prev = "val"
                elif v == "'":
                    raise ExprError("tanda ' hanya untuk turunan fungsi, mis. f'(x)")
                else:
                    out.append(v); prev = "op"
            i += 1
        if abs_open:
            raise ExprError("tanda | (nilai mutlak) tidak berpasangan")
        code = "".join(out)
        if code.count("(") != code.count(")"):
            raise ExprError("tanda kurung tidak seimbang")
        return code

    def compile_fn(self, expr, variables=("x",)):
        code = self.translate(expr, variables)
        env = {"F": MATH_FUNCS, "O": self.objs, "D": derivative, "np": np}
        fn = eval(f"lambda {','.join(variables)}: ({code})", env)
        return fn

    def value(self, expr):
        """Nilai numerik (boleh memakai konstanta/slider/fungsi)."""
        expr = expr.strip()
        if re.fullmatch(r"[A-Za-z]\w*", expr) and expr in self.objs and self.objs[expr]["type"] == "number":
            return float(self.objs[expr]["v"])
        fn = self.compile_fn(expr, ())
        return float(fn())

    def point(self, expr):
        expr = expr.strip()
        if expr in self.objs:
            o = self.objs[expr]
            if o["type"] == "point":
                return o["p"]
            raise ExprError(f"'{expr}' bukan titik")
        m = re.fullmatch(r"\((.*)\)", expr)
        if m:
            parts = split_args(m.group(1))
            if len(parts) == 2:
                return (self.value(parts[0]), self.value(parts[1]))
        if re.fullmatch(r"\w+\(.*\)", expr):
            o = build_command(self, expr)
            if o and o["type"] == "point":
                return o["p"]
        raise ExprError(f"'{expr}' bukan titik yang valid")


def derivative(f, n=1, h=1e-4):
    if n == 0:
        return f
    g = derivative(f, n - 1, h)
    return lambda x: (g(x + h) - g(x - h)) / (2 * h)


def split_args(s):
    out, depth, cur, q = [], 0, "", False
    for ch in s:
        if ch == '"':
            q = not q
        if not q:
            if ch in "([{": depth += 1
            elif ch in ")]}": depth -= 1
            elif ch == "," and depth == 0:
                out.append(cur.strip()); cur = ""; continue
        cur += ch
    if cur.strip() or out:
        out.append(cur.strip())
    return out


def split_commands(cmd):
    out, cur, q, depth = [], "", False, 0
    for ch in cmd:
        if ch == '"': q = not q
        if not q:
            if ch == "(": depth += 1
            elif ch == ")": depth -= 1
            if ch in ";\n" and depth <= 0:
                if cur.strip(): out.append(cur.strip())
                cur = ""; continue
        cur += ch
    if cur.strip(): out.append(cur.strip())
    return out


# ----------------------------------------------------------------------------- perintah
def build_command(sc, rhs):
    m = re.fullmatch(r"([A-Za-z]+)\s*\((.*)\)", rhs.strip(), re.S)
    if not m:
        return None
    cmd, a = m.group(1), split_args(m.group(2))
    c = cmd.lower()
    P = sc.point

    if c == "point":
        if len(a) == 2: return {"type": "point", "p": (sc.value(a[0]), sc.value(a[1]))}
        if len(a) == 1: return {"type": "point", "p": P(a[0])}
    if c == "midpoint":
        if len(a) == 2:
            p, q = P(a[0]), P(a[1]); return {"type": "point", "p": ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)}
        o = sc.objs.get(a[0])
        if o and o["type"] == "segment":
            p, q = o["a"], o["b"]; return {"type": "point", "p": ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)}
    if c == "segment": return {"type": "segment", "a": P(a[0]), "b": P(a[1])}
    if c == "line":    return {"type": "line", "a": P(a[0]), "b": P(a[1])}
    if c == "ray":     return {"type": "ray", "a": P(a[0]), "b": P(a[1])}
    if c == "vector":
        if len(a) == 1:
            q = P(a[0]); return {"type": "vector", "a": (0.0, 0.0), "b": q}
        return {"type": "vector", "a": P(a[0]), "b": P(a[1])}
    if c == "polygon":
        pts = [P(x) for x in a]
        if len(pts) < 3: raise ExprError("Polygon butuh minimal 3 titik")
        return {"type": "polygon", "pts": pts}
    if c == "circle":
        o = P(a[0])
        if len(a) == 2:
            try:
                q = P(a[1]); r = math.hypot(q[0] - o[0], q[1] - o[1])
            except ExprError:
                r = sc.value(a[1])
            return {"type": "circle", "c": o, "r": r}
        if len(a) == 3:
            p1, p2, p3 = o, P(a[1]), P(a[2])
            ax_, ay = p1; bx, by = p2; cx, cy = p3
            d = 2 * (ax_ * (by - cy) + bx * (cy - ay) + cx * (ay - by))
            if abs(d) < 1e-12: raise ExprError("ketiga titik segaris; lingkaran luar tidak ada")
            ux = ((ax_**2 + ay**2) * (by - cy) + (bx**2 + by**2) * (cy - ay) + (cx**2 + cy**2) * (ay - by)) / d
            uy = ((ax_**2 + ay**2) * (cx - bx) + (bx**2 + by**2) * (ax_ - cx) + (cx**2 + cy**2) * (bx - ax_)) / d
            return {"type": "circle", "c": (ux, uy), "r": math.hypot(ax_ - ux, ay - uy)}
    if c == "function":
        f = sc.compile_fn(a[0]); lo, hi = sc.value(a[1]), sc.value(a[2])
        return {"type": "function", "f": f, "dom": (lo, hi), "expr": a[0]}
    if c == "derivative":
        o = sc.objs.get(a[0])
        if o and o["type"] == "function":
            n = int(sc.value(a[1])) if len(a) > 1 else 1
            return {"type": "function", "f": derivative(o["f"], n), "dom": o.get("dom")}
        f = sc.compile_fn(a[0]); return {"type": "function", "f": derivative(f, 1)}
    if c == "tangent":
        fo = sc.objs.get(a[1])
        if not fo or fo["type"] != "function": raise ExprError("Tangent: argumen kedua harus fungsi")
        try:
            x0 = P(a[0])[0]
        except ExprError:
            x0 = sc.value(a[0])
        f = fo["f"]; y0 = float(f(x0)); m_ = float(derivative(f)(x0))
        return {"type": "function", "f": (lambda x, y0=y0, m_=m_, x0=x0: y0 + m_ * (x - x0)), "tangent": True}
    if c == "integral":
        fo = sc.objs.get(a[0])
        if not fo or fo["type"] != "function": raise ExprError("Integral: argumen pertama harus fungsi")
        lo, hi = sc.value(a[1]), sc.value(a[2])
        xs = np.linspace(lo, hi, 4001); val = float(np.trapezoid(fo["f"](xs), xs)) if hasattr(np, "trapezoid") else float(np.trapz(fo["f"](xs), xs))
        return {"type": "area", "f": fo["f"], "g": None, "lo": lo, "hi": hi, "v": val, "of": a[0]}
    if c == "integralbetween":
        fo, go = sc.objs.get(a[0]), sc.objs.get(a[1])
        if not (fo and go and fo["type"] == go["type"] == "function"):
            raise ExprError("IntegralBetween: dua argumen pertama harus fungsi")
        lo, hi = sc.value(a[2]), sc.value(a[3])
        xs = np.linspace(lo, hi, 4001); ys = fo["f"](xs) - go["f"](xs)
        val = float(np.trapezoid(ys, xs)) if hasattr(np, "trapezoid") else float(np.trapz(ys, xs))
        return {"type": "area", "f": fo["f"], "g": go["f"], "lo": lo, "hi": hi, "v": val, "of": a[0]}
    if c == "text":
        s = a[0].strip()
        if s.startswith('"') and s.endswith('"'): s = s[1:-1]
        pos = P(a[1]) if len(a) > 1 else None
        return {"type": "text", "s": s, "p": pos}
    if c == "slider":
        lo = sc.value(a[0]); hi = sc.value(a[1]) if len(a) > 1 else lo
        return {"type": "number", "v": lo, "slider": (lo, hi)}
    if c == "angle":   # EKSTENSI lokal: Angle(A,B,C[, "label"]) sudut di B dari BA ke BC (berlawanan jarum jam)
        A_, B_, C_ = P(a[0]), P(a[1]), P(a[2])
        a1 = math.degrees(math.atan2(A_[1] - B_[1], A_[0] - B_[0]))
        a2 = math.degrees(math.atan2(C_[1] - B_[1], C_[0] - B_[0]))
        sweep = (a2 - a1) % 360
        lab = None
        if len(a) > 3:
            lab = a[3].strip().strip('"')
        return {"type": "angle", "v": sweep, "vertex": B_, "t1": a1, "t2": a1 + sweep, "label": lab}
    if c == "setcolor":
        return {"type": "_setcolor", "target": a[0], "color": ",".join(a[1:])}
    unsupported = {"intersect", "sequence", "reflect", "rotate", "translate", "locus", "if", "dilate",
                   "mean", "median", "histogram", "barchart"}
    if c in unsupported:
        raise ExprError(f"perintah {cmd} belum didukung")
    raise ExprError(f"perintah {cmd} belum didukung")


def parse_line(sc, line, colors_cmd):
    line = line.strip()
    if not line:
        return
    name = None
    # nama dengan ':' (persamaan bernama), mis. g:y=3-x  atau c: x^2+y^2=9
    m = re.match(r"^([A-Za-z]\w*)\s*:\s*(.+)$", line, re.S)
    if m:
        name, line = m.group(1), m.group(2)
    # fungsi f(x)=...
    m = re.match(r"^([A-Za-z]\w*)\s*\(\s*x\s*\)\s*=\s*(.+)$", line, re.S)
    if m and name is None:
        name, rhs = m.group(1), m.group(2)
        sc.add(name, {"type": "function", "f": sc.compile_fn(rhs), "expr": rhs}); return
    # nama = sesuatu   (hindari salah tangkap 'y=...' dan 'x=...')
    m = re.match(r"^([A-Za-z]\w*)\s*=\s*(.+)$", line, re.S)
    if m and name is None and m.group(1) not in ("x", "y"):
        name, line = m.group(1), m.group(2)
    rhs = line.strip()

    # perintah
    if re.match(r"^[A-Za-z]+\s*\(", rhs) and not re.match(r"^[A-Za-z]+\s*\(.*\)\s*[=+\-*/^]", rhs, re.S):
        head = re.match(r"^([A-Za-z]+)", rhs).group(1)
        if head not in MATH_FUNCS and head not in sc.objs:
            o = build_command(sc, rhs)
            if o["type"] == "_setcolor":
                colors_cmd.append((o["target"], o["color"])); return
            if o["type"] == "number" and name in sc.overrides:
                o["v"] = float(sc.overrides[name])
            sc.add(name, o); return
    # titik (a,b)
    if re.fullmatch(r"\(.*\)", rhs, re.S):
        parts = split_args(rhs[1:-1])
        if len(parts) == 2:
            sc.add(name if name else sc.autoname("point"), {"type": "point", "p": sc.point(rhs)})
            return
    # persamaan
    if "=" in rhs:
        lhs, r = rhs.split("=", 1)
        lhs_s, r_s = lhs.strip(), r.strip()
        if lhs_s == "y" and "y" not in r_s:
            sc.add(name, {"type": "function", "f": sc.compile_fn(r_s), "expr": r_s}); return
        if lhs_s == "x" and not re.search(r"[xy]", r_s):
            sc.add(name, {"type": "vline", "x": sc.value(r_s)}); return
        F = sc.compile_fn(f"({lhs_s})-({r_s})", ("x", "y"))
        sc.add(name, {"type": "implicit", "F": F}); return
    # angka / konstanta
    try:
        if name is not None and not re.search(r"\bx\b", rhs):
            v = sc.value(rhs)
            if name in sc.overrides:
                v = float(sc.overrides[name])
            sc.add(name, {"type": "number", "v": v}); return
    except ExprError:
        pass
    # fungsi tanpa nama, mis. x^3-x
    sc.add(name, {"type": "function", "f": sc.compile_fn(rhs), "expr": rhs})


# ----------------------------------------------------------------------------- render
def nice_step(span, target=10):
    raw = span / target
    mag = 10 ** math.floor(math.log10(raw))
    for k in (1, 2, 5, 10):
        if raw <= k * mag:
            return k * mag
    return 10 * mag


def auto_center_y(sc, xmin, xmax, span):
    """Pusat vertikal otomatis: 0 bila semua objek muat; jika tidak, geser agar objek terlihat."""
    ys = []
    for o in sc.objs.values():
        t = o["type"]
        if t == "point": ys.append(o["p"][1])
        elif t in ("segment", "vector", "line", "ray"): ys += [o["a"][1], o["b"][1]]
        elif t == "polygon": ys += [p[1] for p in o["pts"]]
        elif t == "circle": ys += [o["c"][1] - o["r"], o["c"][1] + o["r"]]
        elif t == "text" and o["p"]: ys.append(o["p"][1])
    if not ys:
        lows, highs = [], []
        for o in sc.objs.values():
            if o["type"] == "function":
                xx = np.linspace(xmin, xmax, 400)
                with np.errstate(all="ignore"):
                    yy = np.asarray(o["f"](xx), dtype=float)
                yy = yy[np.isfinite(yy)] if yy.shape else np.array([float(yy)])
                if yy.size:
                    lows.append(float(np.min(yy))); highs.append(float(np.max(yy)))
        if not lows:
            return 0.0
        pad = span * 0.08
        fmin, fmax = min(lows), max(highs)
        if fmin > span / 2 - 2 * pad:      # seluruh grafik terlalu tinggi: titik terendah di dekat tepi bawah
            return fmin - pad + span / 2
        if fmax < -span / 2 + 2 * pad:     # seluruh grafik terlalu rendah
            return fmax + pad - span / 2
        return 0.0
    if not ys:
        return 0.0
    lo, hi = min(ys), max(ys)
    if -span / 2 <= lo and hi <= span / 2:
        return 0.0
    pad = span * 0.08
    if hi - lo + 2 * pad <= span:
        if lo < -span / 2 + pad: return lo - pad + span / 2
        if hi > span / 2 - pad: return hi + pad - span / 2
    return (lo + hi) / 2


def render(params, out_path):
    p = params
    W = int(float(p.get("w", p.get("width", 600)))); H = int(float(p.get("h", p.get("height", 400))))
    W = max(50, min(2000, W)); H = max(50, min(2000, H))
    scale = float(p.get("scale", 2))
    grid = str(p.get("grid", "1")) == "1"; axes = str(p.get("axes", "1")) == "1"
    labels_mode = p.get("labels", "points")
    lw = float(p.get("lw", 2.5)); ps = float(p.get("ps", 4)); fs = float(p.get("fs", 10))
    bg = to_color(p.get("bg", "ffffff"))
    fmt = p.get("format", "png").lower()
    show_err = str(p.get("errors", "1")) != "0"
    hide = set(x.strip() for x in p.get("hide", "").split(",") if x.strip())
    reserved = {"w", "h", "width", "height", "cmd", "xmin", "xmax", "ymin", "ymax", "grid", "axes", "color",
                "hide", "labels", "lw", "ps", "fs", "bg", "format", "dl", "title", "errors", "scale", "o", "output"}
    overrides = {k: v for k, v in p.items() if k not in reserved}

    sc = Scene(overrides)
    errors, setcolors = [], []
    for line in split_commands(p.get("cmd", "")):
        try:
            parse_line(sc, line, setcolors)
        except ExprError as e:
            errors.append(f"{line}: {e}")
        except Exception as e:  # noqa
            errors.append(f"{line}: {type(e).__name__}: {e}")

    # warna: palet -> SetColor -> parameter color
    colors = {}
    for nm in sc.order:
        o = sc.objs[nm]
        if o["type"] in ("function", "implicit", "vline", "circle", "line", "ray", "segment", "vector", "polygon", "area", "angle"):
            colors[nm] = None
    pal_i = 0
    for nm in sc.order:
        t = sc.objs[nm]["type"]
        if t in ("function", "implicit", "vline", "circle"):
            colors[nm] = PALETTE[pal_i % len(PALETTE)]; pal_i += 1
        elif t in ("segment", "line", "ray", "polygon"):
            colors[nm] = "#37474f" if t != "polygon" else "#8e24aa"
        elif t == "vector":
            colors[nm] = "#424242"
        elif t == "area":
            of = sc.objs[nm].get("of")
            colors[nm] = colors.get(of) or "#1565c0"
        elif t == "angle":
            colors[nm] = "#2e7d32"
        elif t == "point":
            colors[nm] = POINT_COLOR
        elif t == "text":
            colors[nm] = "#000000"
    for tgt, col in setcolors:
        try: colors[tgt] = to_color(col)
        except ValueError as e: errors.append(str(e))
    for item in filter(None, p.get("color", "").split(",")):
        if ":" in item:
            k, v = item.split(":", 1)
            try: colors[k.strip()] = to_color(v)
            except ValueError as e: errors.append(str(e))

    # jendela
    def fget(k):
        v = p.get(k)
        return None if v in (None, "") else float(v)
    xmin, xmax, ymin, ymax = fget("xmin"), fget("xmax"), fget("ymin"), fget("ymax")
    if xmin is None and xmax is None and (ymin is None or ymax is None):
        xmin, xmax = -10.0, 10.0
    if xmin is None or xmax is None:
        if ymin is not None and ymax is not None:
            span = (ymax - ymin) * W / H
            c = (xmin + span / 2) if xmin is not None else ((xmax - span / 2) if xmax is not None else 0.0)
            xmin, xmax = c - span / 2, c + span / 2
        else:
            xmin = -10.0 if xmin is None else xmin; xmax = 10.0 if xmax is None else xmax
    if ymin is None or ymax is None:
        span = (xmax - xmin) * H / W
        if ymin is not None: ymax = ymin + span
        elif ymax is not None: ymin = ymax - span
        else:
            cy = auto_center_y(sc, xmin, xmax, span)
            ymin, ymax = cy - span / 2, cy + span / 2

    dpi = 100 * scale
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=dpi, facecolor=bg)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_facecolor(bg)
    ax.set_xlim(xmin, xmax); ax.set_ylim(ymin, ymax)
    LW = lw * 0.72; MS = 2 * ps * 0.72; FS = fs * 1.05
    px_x = (xmax - xmin) / W; px_y = (ymax - ymin) / H  # satuan per piksel

    # grid & sumbu
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_xticks([]); ax.set_yticks([])
    sx = nice_step(xmax - xmin, max(4, W // 60)); sy = nice_step(ymax - ymin, max(4, H // 60))
    if grid:
        for gx in np.arange(math.ceil(xmin / sx) * sx, xmax + 1e-9, sx):
            ax.axvline(gx, color="#d9d9d9", lw=0.6, zorder=0)
        for gy in np.arange(math.ceil(ymin / sy) * sy, ymax + 1e-9, sy):
            ax.axhline(gy, color="#d9d9d9", lw=0.6, zorder=0)
    if axes:
        ax.annotate("", xy=(xmax, 0), xytext=(xmin, 0), arrowprops=dict(arrowstyle="-|>", color="#444", lw=0.9), zorder=1)
        ax.annotate("", xy=(0, ymax), xytext=(0, ymin), arrowprops=dict(arrowstyle="-|>", color="#444", lw=0.9), zorder=1)
        tfs = max(6, FS * 0.8)
        if ymin < 0 < ymax:
            for gx in np.arange(math.ceil(xmin / sx) * sx, xmax - sx * 0.3, sx):
                if abs(gx) < 1e-9: continue
                ax.plot([gx, gx], [-3 * px_y, 3 * px_y], color="#444", lw=0.8, zorder=1)
                ax.text(gx, -5 * px_y, f"{gx:g}", ha="center", va="top", fontsize=tfs, color="#444", zorder=1)
        if xmin < 0 < xmax:
            for gy in np.arange(math.ceil(ymin / sy) * sy, ymax - sy * 0.3, sy):
                if abs(gy) < 1e-9: continue
                ax.plot([-3 * px_x, 3 * px_x], [gy, gy], color="#444", lw=0.8, zorder=1)
                ax.text(-6 * px_x, gy, f"{gy:g}", ha="right", va="center", fontsize=tfs, color="#444", zorder=1)
        if xmin < 0 < xmax and ymin < 0 < ymax:
            ax.text(-5 * px_x, -5 * px_y, "0", ha="right", va="top", fontsize=tfs, color="#444")
        ax.text(xmax - 4 * px_x, 6 * px_y, "x", ha="right", va="bottom", fontsize=FS, style="italic", color="#444")
        ax.text(6 * px_x, ymax - 4 * px_y, "y", ha="left", va="top", fontsize=FS, style="italic", color="#444")

    label_all = labels_mode == "all"; label_pts = labels_mode in ("points", "all")
    xs = np.linspace(xmin, xmax, 3000)
    big = 50 * (ymax - ymin)

    def safe_eval(f, xv):
        with np.errstate(all="ignore"):
            y = np.asarray(f(xv), dtype=float)
            if y.shape == ():
                y = np.full_like(xv, float(y))
        y = np.where(np.isfinite(y), y, np.nan)
        y[np.abs(y) > big] = np.nan
        jump = np.abs(np.diff(y)) > (ymax - ymin) * 0.9
        y[1:][jump] = np.nan
        return y

    def line_label(nm, x, y):
        if label_all and not sc.objs[nm].get("auto_hide_label"):
            ax.text(x, y, nm, fontsize=FS, color=colors.get(nm) or "#000", ha="left", va="bottom", zorder=8)

    for nm in sc.order:
        o = sc.objs[nm]
        if nm in hide: continue
        col = colors.get(nm)
        t = o["type"]
        try:
            if t == "area":
                lo, hi = o["lo"], o["hi"]; xx = np.linspace(lo, hi, 800)
                yf = safe_eval(o["f"], xx); yg = np.zeros_like(xx) if o["g"] is None else safe_eval(o["g"], xx)
                ax.fill_between(xx, yf, yg, color=col, alpha=0.3, lw=0, zorder=2)
                if not o.get("auto"):
                    mx = (lo + hi) / 2; my = (np.nanmean(yf) + np.nanmean(yg)) / 2
                    ax.text(mx, my, f"{nm} = {o['v']:.2f}".replace(".", ","), ha="center", va="center",
                            fontsize=FS, color="#000", zorder=8,
                            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.7))
            elif t == "function":
                xx = xs
                if o.get("dom"):
                    lo, hi = o["dom"]; xx = np.linspace(max(lo, xmin), min(hi, xmax), 2000)
                yy = safe_eval(o["f"], xx)
                ax.plot(xx, yy, color=col, lw=LW, zorder=3, ls="-")
                if label_all and not o.get("auto"):
                    idx = np.where(np.isfinite(yy) & (yy > ymin) & (yy < ymax))[0]
                    if len(idx):
                        k = idx[int(len(idx) * 0.85)]
                        ax.text(xx[k], yy[k] + 6 * px_y, nm, color=col, fontsize=FS, ha="left", va="bottom", zorder=8)
            elif t == "implicit":
                gx = np.linspace(xmin, xmax, 500); gy = np.linspace(ymin, ymax, int(500 * H / W) + 2)
                X, Y = np.meshgrid(gx, gy)
                with np.errstate(all="ignore"):
                    Z = np.asarray(o["F"](X, Y), dtype=float)
                if Z.shape == ():
                    raise ExprError("persamaan tidak memuat x atau y")
                ax.contour(X, Y, Z, levels=[0], colors=[col], linewidths=LW, zorder=3)
            elif t == "vline":
                ax.axvline(o["x"], color=col, lw=LW, zorder=3)
            elif t in ("segment", "line", "ray"):
                (x1, y1), (x2, y2) = o["a"], o["b"]
                if t == "segment":
                    X1, Y1, X2, Y2 = x1, y1, x2, y2
                else:
                    dx, dy = x2 - x1, y2 - y1; L = 1e4
                    X2, Y2 = x1 + L * dx, y1 + L * dy
                    X1, Y1 = (x1 - L * dx, y1 - L * dy) if t == "line" else (x1, y1)
                ax.plot([X1, X2], [Y1, Y2], color=col, lw=LW, zorder=3, solid_capstyle="round")
                if not o.get("auto"): line_label(nm, (x1 + x2) / 2, (y1 + y2) / 2)
            elif t == "vector":
                ax.add_patch(FancyArrowPatch(o["a"], o["b"], arrowstyle="-|>", mutation_scale=10 + LW * 4,
                                             color=col, lw=LW, zorder=4, shrinkA=0, shrinkB=0))
                if not o.get("auto"):
                    line_label(nm, (o["a"][0] + o["b"][0]) / 2, (o["a"][1] + o["b"][1]) / 2)
            elif t == "polygon":
                ax.add_patch(MplPolygon(o["pts"], closed=True, fc=col, alpha=0.18, ec="none", zorder=2))
                ax.add_patch(MplPolygon(o["pts"], closed=True, fill=False, ec=col, lw=LW, zorder=3, joinstyle="round"))
            elif t == "circle":
                ax.add_patch(MplCircle(o["c"], o["r"], fill=False, ec=col, lw=LW, zorder=3))
            elif t == "angle":
                v = o["vertex"]; r = 22 * px_x
                if abs(o["v"] - 90) < 1e-6:
                    a1 = math.radians(o["t1"]); a2 = math.radians(o["t2"]); s_ = 14 * px_x
                    p1 = (v[0] + s_ * math.cos(a1), v[1] + s_ * math.sin(a1) * px_y / px_x)
                    p3 = (v[0] + s_ * math.cos(a2), v[1] + s_ * math.sin(a2) * px_y / px_x)
                    p2 = (p1[0] + p3[0] - v[0], p1[1] + p3[1] - v[1])
                    ax.add_patch(MplPolygon([v, p1, p2, p3], closed=True, fc=col, alpha=0.25, ec=col, lw=LW * 0.6, zorder=4))
                else:
                    ax.add_patch(matplotlib.patches.Wedge(v, r, o["t1"], o["t2"], fc=col, alpha=0.25, ec="none", zorder=4))
                    ax.add_patch(Arc(v, 2 * r, 2 * r * px_y / px_x, theta1=o["t1"], theta2=o["t2"], color=col, lw=LW * 0.6, zorder=4))
                is_right = abs(o["v"] - 90) < 1e-6
                lab = o["label"] if o["label"] is not None else ("" if is_right else f"{o['v']:.0f}°")
                if lab:
                    sweep = max(o["v"], 1.0)
                    rr = (34 + 3.2 * len(lab) * fs / 10 + (40 if sweep < 35 else 0)) * px_x
                    mid = math.radians((o["t1"] + o["t2"]) / 2)
                    ax.text(v[0] + rr * math.cos(mid), v[1] + rr * math.sin(mid) * px_y / px_x, lab,
                            ha="center", va="center", fontsize=FS, color=col if col != "#2e7d32" else "#1b5e20", zorder=8)
            elif t == "text":
                pos = o["p"] or (xmin + 0.05 * (xmax - xmin), ymax - 0.08 * (ymax - ymin))
                ax.text(pos[0], pos[1], o["s"], fontsize=FS * 1.05, color=col or "#000", ha="left", va="bottom", zorder=9)
        except Exception as e:  # noqa
            errors.append(f"{nm}: gagal digambar ({e})")

    for nm in sc.order:  # titik digambar paling atas
        o = sc.objs[nm]
        if o["type"] != "point" or nm in hide: continue
        x, y = o["p"]
        ax.plot([x], [y], "o", ms=MS, color=colors.get(nm, POINT_COLOR), mec="white", mew=0.6, zorder=10)
        if label_pts and not o.get("auto"):
            ax.text(x + (ps + 3) * px_x, y + (ps + 2) * px_y, nm, fontsize=FS * 1.1, color=colors.get(nm, POINT_COLOR),
                    ha="left", va="bottom", zorder=11, fontweight="bold")

    if errors and show_err:
        ax.text(xmin + 4 * px_x, ymin + 4 * px_y, "\n".join(errors[:6]), color="#c62828", fontsize=max(6, FS * 0.85),
                ha="left", va="bottom", zorder=20, bbox=dict(fc="white", ec="#c62828", alpha=0.9, boxstyle="round,pad=0.3"))
    ax.set_xlim(xmin, xmax); ax.set_ylim(ymin, ymax)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    tmp = out_path if fmt == "png" else out_path + ".tmp.png"
    fig.savefig(tmp, dpi=dpi, facecolor=bg); plt.close(fig)
    if fmt != "png":
        from PIL import Image
        im = Image.open(tmp).convert("RGB")
        im.save(out_path, "JPEG" if fmt in ("jpg", "jpeg") else fmt.upper(), quality=92)
        os.remove(tmp)
    return {"output": out_path, "errors": errors, "window": [xmin, xmax, ymin, ymax],
            "size": [int(W * scale), int(H * scale)]}


# ----------------------------------------------------------------------------- CLI
def parse_query(q):
    """Seperti server: '+' dibaca sebagai tanda tambah (bukan spasi)."""
    if "?" in q and q.lower().startswith("http"):
        q = q.split("?", 1)[1]
    q = q.split("#", 1)[0]
    out = {}
    for part in q.split("&"):
        if not part: continue
        k, _, v = part.partition("=")
        out[urllib.parse.unquote(k)] = urllib.parse.unquote(v)
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__); return 0
    params, out, i = {}, "ggb.png", 0
    while i < len(argv):
        tok = argv[i]
        if tok in ("-o", "--output"):
            out = argv[i + 1]; i += 2
        elif tok.startswith("--"):
            k = tok[2:]
            if "=" in k and not k.startswith("cmd"):
                k, v = k.split("=", 1); i += 1
            elif k.startswith("cmd="):
                k, v = "cmd", k[4:]; i += 1
            else:
                v = argv[i + 1] if i + 1 < len(argv) else "1"; i += 2
            params[k] = v
        else:
            params.update(parse_query(tok)); i += 1
    if "cmd" not in params:
        print("galat: parameter cmd wajib diisi", file=sys.stderr); return 2
    fmt = params.get("format")
    if not fmt:
        ext = os.path.splitext(out)[1].lower().lstrip(".")
        params["format"] = ext if ext in ("png", "jpg", "jpeg", "webp") else "png"
    res = render(params, out)
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
