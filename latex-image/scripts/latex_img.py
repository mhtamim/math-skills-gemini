#!/usr/bin/env python3
"""
latex_img.py — renderer LOKAL pengganti endpoint https://taraka.id/ggb/latex.php

Mengubah rumus LaTeX atau teks bercampur rumus menjadi PNG/JPG/WebP/GIF tanpa jaringan.
Parameter dan penanda rumus SAMA dengan versi server (tex, mode, size, wrap, align, display,
color, bg, pad, w, h, fit, format, errors).

Mesin: pdflatex/xelatex + pdftocairo (kualitas cetak, mendukung align, cases, matriks, dll.).
Bila LaTeX tidak terpasang, otomatis memakai matplotlib mathtext (fitur terbatas).

Cara pakai:
  python3 latex_img.py "https://taraka.id/ggb/latex.php?tex=\\frac{a}{b}&size=48&bg=white" -o rumus.png
  python3 latex_img.py "tex=Akar%20dari%20$x^2-5x%2B6=0$%20adalah%20$x=2$&bg=white" -o kalimat.png
  python3 latex_img.py --tex 'Diketahui $f(x)=3x^2+2x$.' --wrap 600 --bg white -o soal.png
  python3 latex_img.py --tex-file soal.txt --wrap 600 --bg white -o soal.png

Keluaran: file gambar + JSON di stdout: {"output","mode","engine","errors","size","baseline"}.
"""
import sys, os, re, json, shutil, subprocess, tempfile, urllib.parse

from PIL import Image, ImageDraw, ImageFont

def to_rgb(s, default=None):
    if s is None or s == "":
        return default
    s = str(s).strip()
    if s.lower() in ("transparent", "none"):
        return None
    if re.fullmatch(r"#?[0-9a-fA-F]{6}", s):
        h = s.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    if re.fullmatch(r"#?[0-9a-fA-F]{3}", s):
        h = s.lstrip("#"); return tuple(int(c * 2, 16) for c in h)
    try:
        from matplotlib import colors as mc
        r, g, b = mc.to_rgb(s.lower())
        return (round(r * 255), round(g * 255), round(b * 255))
    except Exception:
        raise ValueError(f"warna '{s}' tidak dikenal")


# --------------------------------------------------------------------------- deteksi mode
MARKER_RE = re.compile(r"(?<!\\)\$|\\\(|\\\[|\\begin\{(equation|align|gather|multline)\*?\}")


def detect_mode(tex, mode):
    if mode in ("text", "math"):
        return mode
    return "text" if MARKER_RE.search(tex) else "math"


# --------------------------------------------------------------------------- konversi teks
def split_math(tex):
    """Pisahkan teks dan rumus. Hasil: list (jenis, isi) dengan jenis 'text' | 'inline' | 'display' | 'env'."""
    out, i, n, buf = [], 0, len(tex), ""
    env_re = re.compile(r"\\begin\{((?:equation|align|gather|multline)\*?)\}")
    while i < n:
        if tex.startswith("\\$", i):
            buf += "\\$"; i += 2; continue
        m = env_re.match(tex, i)
        if m:
            end = tex.find(f"\\end{{{m.group(1)}}}", m.end())
            if end < 0: raise ValueError(f"\\end{{{m.group(1)}}} tidak ditemukan")
            end += len(f"\\end{{{m.group(1)}}}")
            if buf: out.append(("text", buf)); buf = ""
            out.append(("env", tex[i:end])); i = end; continue
        if tex.startswith("$$", i):
            end = tex.find("$$", i + 2)
            if end < 0: raise ValueError("penutup $$ tidak ditemukan")
            if buf: out.append(("text", buf)); buf = ""
            out.append(("display", tex[i + 2:end])); i = end + 2; continue
        if tex.startswith("\\[", i):
            end = tex.find("\\]", i + 2)
            if end < 0: raise ValueError("penutup \\] tidak ditemukan")
            if buf: out.append(("text", buf)); buf = ""
            out.append(("display", tex[i + 2:end])); i = end + 2; continue
        if tex.startswith("\\(", i):
            end = tex.find("\\)", i + 2)
            if end < 0: raise ValueError("penutup \\) tidak ditemukan")
            if buf: out.append(("text", buf)); buf = ""
            out.append(("inline", tex[i + 2:end])); i = end + 2; continue
        if tex[i] == "$":
            j = i + 1
            while True:
                end = tex.find("$", j)
                if end < 0: raise ValueError("penutup $ tidak ditemukan")
                if tex[end - 1] != "\\": break
                j = end + 1
            if buf: out.append(("text", buf)); buf = ""
            out.append(("inline", tex[i + 1:end])); i = end + 1; continue
        buf += tex[i]; i += 1
    if buf: out.append(("text", buf))
    return out


ENV_MAP = {"align": "aligned", "align*": "aligned", "gather": "gathered", "gather*": "gathered",
           "multline": "gathered", "multline*": "gathered", "equation": None, "equation*": None}


def env_to_inner(s):
    """\\begin{align*}..\\end{align*} -> isi aligned (agar lebar gambar mengikuti isi)."""
    m = re.fullmatch(r"\\begin\{(\w+\*?)\}(.*)\\end\{\1\}", s.strip(), re.S)
    if not m:
        return s
    inner = ENV_MAP.get(m.group(1))
    body = m.group(2)
    return body if inner is None else f"\\begin{{{inner}}}{body}\\end{{{inner}}}"


def display_block(s):
    return "\\dispblock{" + s + "}"


def text_to_latex(tex):
    parts = split_math(tex)
    body = []
    for kind, s in parts:
        if kind == "text":
            s = s.replace("\r\n", "\n")
            s = re.sub(r"\n[ \t]*\n+", "\x00PARA\x00", s)   # baris kosong -> paragraf baru
            s = s.replace("\n", "\x00LINE\x00")             # baris baru -> pindah baris
            s = s.replace("\x00PARA\x00", "\\par\\vspace{0.45em}\\noindent ")
            s = s.replace("\x00LINE\x00", "\\par\\noindent ")
            body.append(s)
        elif kind == "inline":
            body.append(f"\\mbox{{${s}$}}")          # rumus sebaris tidak dipotong saat bungkus baris
        elif kind == "display":
            body.append(display_block(s))
        else:
            body.append(display_block(env_to_inner(s)))
    return "".join(body)


PREAMBLE = r"""\documentclass[border=3pt,varwidth=%(width)s]{standalone}
%(engine_pkgs)s
\usepackage{amsmath,amssymb,mathtools,gensymb,xcolor,bm}
\providecommand{\degree}{^\circ}
\definecolor{fg}{RGB}{%(fg)s}
%(dispdef)s
\setlength{\parindent}{0pt}
\setlength{\parskip}{0.25em}
\begin{document}
\color{fg}%(align)s
%(body)s
\end{document}
"""


def build_doc(content, mode, display, width_pt, align, fg, engine, center_disp=True):
    if mode == "math":
        body = f"$\\displaystyle {content}$" if display else f"${content}$"
        if re.match(r"\s*\\begin\{(align|gather|multline|equation)\*?\}", content):
            body = f"$\\displaystyle {env_to_inner(content)}$"
    else:
        body = text_to_latex(content)
    al = {"left": "\\raggedright", "center": "\\centering", "right": "\\raggedleft"}.get(align, "\\raggedright")
    if engine == "xelatex":
        pkgs = "\\usepackage{fontspec}\n\\setmainfont{Latin Modern Roman}"
    else:
        pkgs = "\\usepackage[utf8]{inputenc}\n\\usepackage[T1]{fontenc}\n\\usepackage{lmodern}"
    if center_disp:
        dispdef = r"\newcommand{\dispblock}[1]{\par\vspace{0.35em}{\centering$\displaystyle #1$\par}\vspace{0.35em}\noindent}"
    else:
        dispdef = r"\newcommand{\dispblock}[1]{\par\vspace{0.35em}\noindent$\displaystyle #1$\par\vspace{0.35em}\noindent}"
    return PREAMBLE % dict(width=f"{width_pt:.1f}pt", engine_pkgs=pkgs, fg=",".join(map(str, fg)),
                           align=al, body=body, dispdef=dispdef)


def latex_errors(log):
    errs = []
    lines = log.splitlines()
    for k, ln in enumerate(lines):
        if ln.startswith("! "):
            msg = ln[2:].strip()
            ctx = ""
            for j in range(k + 1, min(k + 4, len(lines))):
                if lines[j].startswith("l."):
                    ctx = lines[j].split(" ", 1)[-1].strip(); break
            if "Emergency stop" in msg or "==> Fatal" in msg:
                continue
            errs.append(f"{msg} {('[' + ctx + ']') if ctx else ''}".strip())
    return errs


UNI = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "varepsilon", "ζ": "zeta", "η": "eta",
       "θ": "theta", "ι": "iota", "κ": "kappa", "λ": "lambda", "μ": "mu", "ν": "nu", "ξ": "xi", "π": "pi",
       "ρ": "rho", "σ": "sigma", "τ": "tau", "υ": "upsilon", "φ": "varphi", "χ": "chi", "ψ": "psi",
       "ω": "omega", "Γ": "Gamma", "Δ": "Delta", "Θ": "Theta", "Λ": "Lambda", "Ξ": "Xi", "Π": "Pi",
       "Σ": "Sigma", "Φ": "Phi", "Ψ": "Psi", "Ω": "Omega", "≤": "le", "≥": "ge", "≠": "ne", "±": "pm",
       "×": "times", "÷": "div", "∞": "infty", "≈": "approx", "→": "to", "⇒": "Rightarrow", "⇔": "iff",
       "∠": "angle", "⊥": "perp", "∥": "parallel", "∈": "in", "∉": "notin", "∪": "cup", "∩": "cap",
       "⊂": "subset", "∑": "sum", "∫": "int", "√": "surd", "·": "cdot", "∴": "therefore", "°": "degree",
       "−": "-"}


def normalize_unicode(tex):
    out = []
    for ch in tex:
        cmd = UNI.get(ch)
        if cmd is None:
            out.append(ch)
        elif cmd == "-":
            out.append("-")
        else:
            out.append("\\ensuremath{\\" + cmd + "}")
    return "".join(out)


def pick_engine(tex):
    has_pdf = shutil.which("pdflatex"); has_xe = shutil.which("xelatex")
    needs_unicode = any(ord(c) > 0x24F and c not in "−–—’‘“”…°" for c in tex)
    if needs_unicode and has_xe: return "xelatex"
    if has_pdf: return "pdflatex"
    if has_xe: return "xelatex"
    return None


def _compile(doc, engine, dpi):
    work = tempfile.mkdtemp(prefix="lximg_")
    try:
        with open(os.path.join(work, "d.tex"), "w", encoding="utf-8") as f:
            f.write(doc)
        r = subprocess.run([engine, "-interaction=nonstopmode", "d.tex"], cwd=work,
                           capture_output=True, text=True, timeout=120)
        logp = os.path.join(work, "d.log")
        log = open(logp, encoding="utf-8", errors="replace").read() if os.path.exists(logp) else r.stdout
        errs = latex_errors(log)
        if not os.path.exists(os.path.join(work, "d.pdf")):
            return None, errs or ["LaTeX gagal menghasilkan PDF"]
        subprocess.run(["pdftocairo", "-png", "-r", f"{dpi:.2f}", "-transp", "-singlefile", "d.pdf", "out"],
                       cwd=work, check=True, capture_output=True)
        im = Image.open(os.path.join(work, "out.png")).convert("RGBA")
        im.load()
        return im, errs
    finally:
        shutil.rmtree(work, ignore_errors=True)


def render_latex(tex, mode, display, size, wrap_px, align, fg, engine):
    dpi = size * 72.27 / 10.0            # 10pt (1em dokumen) = size piksel
    has_disp = mode == "text" and bool(re.search(r"\$\$|\\\[|\\begin\{(equation|align|gather|multline)", tex))
    if wrap_px:
        width_pt = wrap_px * 72.27 / dpi
    elif has_disp or align in ("center", "right"):
        # tahap 1: ukur lebar alami tanpa pemusatan
        im0, _ = _compile(build_doc(tex, mode, display, 2000.0, "left", fg, engine, center_disp=False), engine, dpi)
        bb = im0.getchannel("A").getbbox() if im0 is not None else None
        width_pt = ((bb[2] - bb[0]) * 72.27 / dpi + 4.0) if bb else 2000.0
    else:
        width_pt = 2000.0
    im, errs = _compile(build_doc(tex, mode, display, width_pt, align, fg, engine), engine, dpi)
    if im is None:
        return None, errs
    bbox = im.getchannel("A").getbbox()
    if bbox:
        if wrap_px or width_pt < 2000.0:   # pertahankan perataan: potong vertikal saja + tepi kiri/kanan kotak
            im = im.crop((bbox[0], bbox[1], bbox[2], bbox[3]))
        else:
            im = im.crop(bbox)
    return im, errs


def render_mathtext(tex, mode, display, size, wrap_px, align, fg):
    """Cadangan tanpa LaTeX: matplotlib mathtext (tanpa align/cases/matriks)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    if mode == "math":
        s = f"${tex}$"
    else:
        s = re.sub(r"\$\$(.+?)\$\$", r"\n$\1$\n", tex, flags=re.S)
        s = re.sub(r"\\\[(.+?)\\\]", r"\n$\1$\n", s, flags=re.S)
        s = re.sub(r"\\textbf\{([^}]*)\}", r"\1", s)
    fig = plt.figure(dpi=100)
    t = fig.text(0, 0, s, fontsize=size * 0.75, color=tuple(c / 255 for c in fg),
                 ha={"center": "center", "right": "right"}.get(align, "left"), wrap=False, math_fontfamily="cm")
    tmp = tempfile.mktemp(suffix=".png")
    errs = []
    try:
        fig.savefig(tmp, dpi=100, transparent=True, bbox_inches="tight", pad_inches=0.02)
    except Exception as e:
        errs.append(f"mathtext: {e}")
        plt.close(fig); return None, errs
    plt.close(fig)
    im = Image.open(tmp).convert("RGBA"); os.remove(tmp)
    bb = im.getchannel("A").getbbox()
    return (im.crop(bb) if bb else im), errs


def compose(im, params, size, bg, show_err, errs):
    pad = params.get("pad")
    pad = int(round(float(pad))) if pad not in (None, "") else int(round(0.25 * size))
    W = params.get("w"); H = params.get("h"); fit = str(params.get("fit", "0")) == "1"
    W = int(float(W)) if W not in (None, "") else None
    H = int(float(H)) if H not in (None, "") else None
    if W or H:
        cw = (W or im.width + 2 * pad) - 2 * pad; ch = (H or im.height + 2 * pad) - 2 * pad
        k = min(cw / im.width, ch / im.height)
        if k < 1 or fit:
            im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        canvas_w, canvas_h = W or im.width + 2 * pad, H or im.height + 2 * pad
    else:
        canvas_w, canvas_h = im.width + 2 * pad, im.height + 2 * pad
    err_lines = errs if (show_err and errs) else []
    font = None; err_h = 0
    if err_lines:
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", max(11, int(size * 0.45)), layout_engine=ImageFont.Layout.BASIC)
        except Exception:
            font = ImageFont.load_default()
        err_h = (max(11, int(size * 0.45)) + 4) * len(err_lines) + pad
        canvas_w = max(canvas_w, max(int(font.getlength(e)) for e in err_lines) + 2 * pad)
    canvas = Image.new("RGBA", (canvas_w, canvas_h + err_h), (bg + (255,)) if bg else (0, 0, 0, 0))
    ox = (canvas_w - im.width) // 2 if (W or err_lines) else pad
    al = params.get("align", "left")
    if not W and err_lines:
        ox = pad if al == "left" else ((canvas_w - im.width) // 2 if al == "center" else canvas_w - pad - im.width)
    oy = (canvas_h - im.height) // 2
    canvas.alpha_composite(im, (max(0, ox), max(0, oy)))
    if err_lines:
        d = ImageDraw.Draw(canvas); y = canvas_h
        for e in err_lines:
            d.text((pad, y), e, fill=(198, 40, 40, 255), font=font); y += max(11, int(size * 0.45)) + 4
    return canvas, oy


def save(canvas, out, fmt, bg):
    fmt = fmt.lower()
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    if fmt in ("jpg", "jpeg"):
        base = Image.new("RGB", canvas.size, bg or (255, 255, 255))
        base.paste(canvas, mask=canvas.getchannel("A")); base.save(out, "JPEG", quality=94)
    elif fmt == "gif":
        if bg:
            base = Image.new("RGB", canvas.size, bg); base.paste(canvas, mask=canvas.getchannel("A"))
            base.convert("P", palette=Image.ADAPTIVE).save(out, "GIF")
        else:
            canvas.save(out, "GIF", transparency=0)
    elif fmt == "webp":
        canvas.save(out, "WEBP", quality=94, lossless=True)
    else:
        canvas.save(out, "PNG")


def run(params, out):
    tex = None
    for k in ("tex", "latex", "q", "eq", "text"):
        if params.get(k):
            tex = params[k]; break
    if tex is None:
        raise SystemExit("galat: parameter tex wajib diisi")
    if len(tex) > 20000:
        raise SystemExit("galat: tex melebihi 20.000 karakter")
    mode = detect_mode(tex, params.get("mode", "auto"))
    size = max(8.0, min(300.0, float(params.get("size") or (28 if mode == "text" else 40))))
    display = str(params.get("display", "1")) != "0"
    wrap = params.get("wrap")
    wrap = float(wrap) if wrap not in (None, "") else None
    pad_v = params.get("pad"); pad_px = float(pad_v) if pad_v not in (None, "") else 0.25 * size
    if wrap is None and params.get("w") and mode == "text":
        wrap = float(params["w"]) - 2 * pad_px
    fg = to_rgb(params.get("color"), (0, 0, 0))
    fmt = (params.get("format") or "png").lower()
    bg = to_rgb(params.get("bg"), None)
    if bg is None and fmt in ("jpg", "jpeg"):
        bg = (255, 255, 255)
    show_err = str(params.get("errors", "1")) != "0"
    align = params.get("align", "left")

    errs, notes = [], []
    try:
        if mode == "text":
            split_math(tex)  # validasi penanda lebih awal
    except ValueError as e:
        errs.append(str(e))
        mode = "text"; tex = tex.replace("$", "\\$")

    tex = normalize_unicode(tex)
    engine = pick_engine(tex)
    im = None
    if engine:
        im, e2 = render_latex(tex, mode, display, size, wrap, align, fg, engine)
        errs += e2
    else:
        im, e3 = render_mathtext(tex, mode, display, size, wrap, align, fg)
        errs += e3; engine = "mathtext"
        notes.append("LaTeX tidak terpasang: memakai mesin cadangan matplotlib mathtext (tanpa align/cases/matriks)")
    if im is None:
        im = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    canvas, oy = compose(im, params, size, bg, show_err, errs)
    save(canvas, out, fmt, bg)
    return {"output": out, "mode": mode, "engine": engine, "errors": errs, "notes": notes,
            "size": list(canvas.size)}


def parse_query(q):
    if q.lower().startswith("http") and "?" in q:
        q = q.split("?", 1)[1]
    out = {}
    for part in q.split("&"):
        if not part: continue
        k, _, v = part.partition("=")
        out[urllib.parse.unquote(k)] = urllib.parse.unquote(v)   # '+' tetap tanda tambah
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__); return 0
    params, out, i = {}, "latex.png", 0
    while i < len(argv):
        t = argv[i]
        if t in ("-o", "--output"):
            out = argv[i + 1]; i += 2
        elif t == "--tex-file":
            params["tex"] = open(argv[i + 1], encoding="utf-8").read().rstrip("\n"); i += 2
        elif t.startswith("--"):
            k = t[2:]
            if "=" in k and not k.startswith("tex"):
                k, v = k.split("=", 1); i += 1
            else:
                v = argv[i + 1] if i + 1 < len(argv) else "1"; i += 2
            params[k] = v
        else:
            params.update(parse_query(t)); i += 1
    if not params.get("format"):
        ext = os.path.splitext(out)[1].lower().lstrip(".")
        params["format"] = ext if ext in ("png", "jpg", "jpeg", "webp", "gif") else "png"
    res = run(params, out)
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
