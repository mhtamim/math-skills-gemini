---
name: latex-image
description: Merender rumus, persamaan, dan ekspresi matematika LaTeX menjadi gambar (PNG/JPG/WebP/GIF) secara lokal menggunakan scripts/latex_img.py (pdflatex/xelatex dengan cadangan matplotlib mathtext) tanpa internet atau API taraka.id. Gunakan saat pengguna meminta gambar rumus matematika untuk disisipkan ke dalam dokumen HTML, DOCX, slide, LKS, modul, atau chat, dengan prinsip merender bagian rumusnya saja sementara teks narasi tetap ditulis secara native di dokumen tujuan.
---

# LaTeX Image

Skill ini mengubah rumus, persamaan, atau ekspresi matematika LaTeX menjadi file gambar (PNG/JPG/WebP/GIF) secara lokal menggunakan skrip `scripts/latex_img.py`. Tidak memerlukan koneksi internet maupun API `taraka.id`.

Mesin utamanya menggunakan `pdflatex` atau `xelatex` dengan `pdftocairo`. Jika LaTeX tidak tersedia di lingkungan eksekusi, skrip otomatis beralih ke cadangan `matplotlib` mathtext (dengan fitur terbatas).

Parameter, penanda rumus, dan perilakunya kompatibel dengan endpoint `https://taraka.id/ggb/latex.php`, sehingga query string atau URL lama tetap bisa dipakai.

## Prinsip Utama: Render Rumus Saja, Teks Narasi Tetap Native

Untuk dokumen **HTML, DOCX, PPTX, LKS, atau modul**, tulis seluruh teks narasi soal dan pembahasan secara **native** (teks asli dokumen) agar teks tetap dapat diseleksi, diedit, dan mengikuti tipografi dokumen.

- Gunakan `scripts/latex_img.py` dengan `"mode": "math"` **khusus untuk bagian rumus/persamaan/ekspresi matematikanya saja** (tanpa tanda `$`).
- Bedakan antara **rumus sebaris (*inline*)** (`"display": "0"`, `"size": "20"` sampai `"22"`) dan **rumus blok (*display*)** (`"display": "1"`, `"size": "32"` sampai `"40"`).
- Hanya gunakan `"mode": "text"` (teks bercampur rumus dalam satu gambar) jika pengguna secara eksplisit meminta seluruh kalimat/kartu soal dijadikan satu file gambar utuh (misalnya untuk dikirim langsung ke chat atau media sosial).

## Kapan Digunakan

- Membuat gambar rumus matematika sebaris (*inline*) atau rumus blok (*display*) untuk disisipkan ke DOCX, PPTX, HTML, atau chat.
- Menghasilkan aset gambar rumus mandiri tanpa bergantung pada KaTeX, MathJax, atau server eksternal.

Catatan: jika keluaran akhir berupa dokumen LaTeX langsung atau halaman web yang sudah memuat KaTeX/MathJax, tulis rumus LaTeX langsung di sana tanpa perlu merender gambar.

## 1. Cara Menjalankan di Lingkungan Gemini

1. Pastikan skrip `scripts/latex_img.py` sudah dimuat (ambil melalui `skills:get_skill_resources` jika belum tersedia di direktori kerja).
2. Jalankan langsung melalui lingkungan Python dengan memanggil fungsi `run(params, out_path)` atau `main(argv)`.

Contoh merender **rumus blok (*display*)** dan **rumus sebaris (*inline*)**:

```python
import sys
sys.path.insert(0, "scripts")
from latex_img import run

# 1. Rumus blok (berdiri sendiri, rata tengah)
res_blok = run({
    "tex": r"x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}",
    "mode": "math",
    "display": "1",
    "size": "34",
    "bg": "white",
    "format": "png",
}, "rumus_blok.png")
assert not res_blok["errors"], res_blok["errors"]

# 2. Rumus sebaris (disisipkan di tengah kalimat)
res_inline = run({
    "tex": r"f(x) = x^2 - 2x - 3",
    "mode": "math",
    "display": "0",
    "size": "20",
    "bg": "white",
    "format": "png",
}, "rumus_inline.png")
assert not res_inline["errors"], res_inline["errors"]
```

- Keluaran berupa file gambar serta dictionary/JSON: `{"output", "mode", "engine", "errors", "notes", "size"}`.
- Nilai `errors` kosong berarti render berhasil.
- `mode` menunjukkan `math` atau `text`; `engine` menunjukkan `pdflatex`, `xelatex`, atau `mathtext`.
- Format gambar otomatis mengikuti ekstensi output (`.png`, `.jpg`, `.webp`, `.gif`) atau parameter `format`.

## 2. Mode dan Penanda Rumus

- **Mode `math` (disarankan sebagai default):** seluruh masukan dianggap satu ekspresi matematika utuh tanpa perlu membungkus dengan `$`.
- **Mode `text` (opsional, hanya bila diminta satu gambar utuh):** aktif otomatis di mode `auto` bila terdapat penanda `$...$`, `\(...\)`, `\[...\]`, atau `\begin{equation|align|gather|multline}`.

| Penanda (khusus mode `text`) | Hasil |
|---|---|
| `$...$` atau `\(...\)` | Rumus sebaris, tidak terpotong saat bungkus baris |
| `$$...$$` atau `\[...\]` | Rumus terpisah di baris sendiri, rata tengah |
| `\begin{equation}` / `equation*` | Rumus terpisah |
| `\begin{align*}` (`align`, `gather`, `multline`) | Multibaris, diratakan pada `&` |
| `\$` | Simbol dolar biasa (mis. `\$5`) |

## 3. Daftar Parameter

| Parameter | Fungsi | Bawaan |
|---|---|---|
| `tex` | Isi ekspresi rumus (alias: `latex`, `q`, `eq`, `text`). Maks. 20.000 karakter | Wajib |
| `mode` | `math` (rekomendasi), `auto`, `text` | `auto` |
| `size` | Ukuran huruf dalam piksel per em (8 sampai 300) | `40` (rumus), `28` (teks) |
| `display` | Mode rumus: `1` gaya display (blok), `0` gaya sebaris (*inline*) | `1` |
| `wrap` | Lebar baris maksimum dalam piksel (khusus mode `text`) | Tanpa batas |
| `align` | `left`, `center`, `right` (khusus mode `text`) | `left` |
| `color` | Warna huruf: nama warna (`navy`, `red`, dll.) atau hex (`#1f4e9c`) | Hitam |
| `bg` | Warna latar: nama/hex; kosong = transparan (putih untuk JPG). Gunakan `white` agar aman di tema gelap | Transparan |
| `pad` | Jarak tepi (px) | `0.25 * size` |
| `w`, `h` | Kanvas tetap (px) | Menyesuaikan |
| `fit` | Set `1` bersama `w`/`h` agar konten diperbesar memenuhi kanvas | `0` |
| `format` | `png`, `jpg`, `webp`, `gif` | Dari ekstensi output |
| `errors` | Set `0` agar pesan error tidak dicetak di gambar (tetap ada di JSON) | `1` |

Saat memanggil `run(params, out)` lewat dictionary Python, tidak perlu URL encoding. Gunakan raw string Python (`r"..."`) agar backslash LaTeX (`\frac`, `\sqrt`, `\\`) tidak berubah menjadi escape character.

## 4. Sintaks yang Didukung

- **Mode matematika:** pecahan (`\frac`, `\dfrac`, `\tfrac`, `\cfrac`), `\binom`, `\sqrt[n]{x}`, operator (`\sum`, `\prod`, `\int`, `\lim`), kurung dinamis (`\left( \right)`), matriks dan `cases` (`pmatrix`, `bmatrix`, `cases`, `aligned`, `array`), aksen (`\hat`, `\vec`, `\overline`, `\underbrace`), simbol matematika standar, font (`\mathbb`, `\mathbf`, `\mathcal`, `\bm`), `\text{..}`, `\boxed{..}`.
- **Unicode:** simbol seperti `α`, `β`, `θ`, `π`, `≤`, `≥`, `≠`, `±`, `×`, `°`, `∠`, `⊥`, `∞` otomatis dikonversi ke perintah LaTeX yang setara.
- **Tidak didukung:** TikZ, `chemfig`, `siunitx`, `\newcommand`/`\def`, `\section`, `itemize`/`enumerate`, `tabular`, `\includegraphics`, `\cite`/`\ref`. Untuk diagram geometri atau grafik fungsi, gunakan skill **geogebra-image**.
- **Catatan cadangan `mathtext`:** jika hasil JSON menunjukkan `"engine": "mathtext"`, fitur seperti `align`, `cases`, matriks, `\text`, `\textbf`, dan `\left...\right` multibaris tidak didukung. Sederhanakan rumus atau pecah menjadi beberapa gambar.

## 5. Alur Kerja

1. **Pisahkan teks narasi dan rumus:** identifikasi bagian mana yang merupakan teks biasa (tetap ditulis native di dokumen) dan bagian mana yang merupakan ekspresi/persamaan matematika.
2. **Render ekspresi matematika saja (`mode: "math"`):**
   - Gunakan `"display": "0"` dan `"size": "20"` sampai `"22"` untuk rumus sebaris (*inline*).
   - Gunakan `"display": "1"` dan `"size": "32"` sampai `"40"` untuk rumus blok (*display*).
   - Selalu gunakan `"bg": "white"` (atau sesuaikan warna latar kotak dokumen), kecuali pengguna meminta latar transparan.
3. **Verifikasi hasil:** periksa `res["errors"]` dan `res["engine"]`. Jika ada error, perbaiki sintaks LaTeX dan render ulang.
4. **Gabungkan dengan teks native di dokumen tujuan:**
   - **HTML:** tulis narasi di `<p>`, sisipkan gambar inline dengan `<img src="data:image/png;base64,..." alt="..." style="height:1.15em; vertical-align:middle;">`, dan gambar blok di `<div style="text-align:center;">...</div>`.
   - **DOCX (`python-docx`):** tulis teks narasi dengan `p.add_run("...")`, lalu sisipkan gambar inline di paragraf yang sama memakai `p.add_run().add_picture("rumus_inline.png", height=Pt(14))`. Untuk rumus blok, buat paragraf rata tengah tersendiri.
   - **Chat:** tampilkan atau sediakan file gambar langsung kepada pengguna. Jangan menautkan URL `taraka.id` kecuali diminta secara eksplisit.

## 6. Pemecahan Masalah (Gotchas)

- **Seluruh kalimat ikut terender jadi gambar:** jangan kirim teks narasi ke `latex_img.py`. Pisahkan narasi sebagai teks native dan kirim ekspresi matematikanya saja dengan `"mode": "math"`.
- **Ukuran rumus inline tidak sejajar dengan teks:** atur `vertical-align: middle` dan `height` berbasis `em` di HTML, atau gunakan `height=Pt(13)` sampai `Pt(15)` di `python-docx`.
- **Tidak terbaca di tema gelap:** latar masih transparan. Set `"bg": "white"`.
- **`engine: mathtext` dan rumus kompleks gagal:** lingkungan tidak memiliki `pdflatex`/`xelatex`. Sederhanakan sintaks rumus atau pecah menjadi beberapa bagian.
