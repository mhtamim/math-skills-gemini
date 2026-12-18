---
name: latex-image
description: Merender rumus LaTeX atau teks bercampur rumus matematika menjadi gambar (PNG/JPG/WebP/GIF) secara lokal menggunakan scripts/latex_img.py (pdflatex/xelatex dengan cadangan matplotlib mathtext) tanpa internet atau API taraka.id. Gunakan saat pengguna meminta gambar rumus, persamaan, soal matematika, atau teks berformat LaTeX untuk LKS, modul, slide, DOCX, PDF, HTML, atau chat.
---

# LaTeX Image

Skill ini mengubah rumus LaTeX atau teks yang berisi rumus matematika menjadi file gambar (PNG/JPG/WebP/GIF) secara lokal menggunakan skrip `scripts/latex_img.py`. Tidak memerlukan koneksi internet maupun API `taraka.id`.

Mesin utamanya menggunakan `pdflatex` atau `xelatex` dengan `pdftocairo`. Jika LaTeX tidak tersedia di lingkungan eksekusi, skrip otomatis beralih ke cadangan `matplotlib` mathtext (dengan fitur terbatas).

Parameter, penanda rumus, dan perilakunya kompatibel dengan endpoint `https://taraka.id/ggb/latex.php`, sehingga query string atau URL lama tetap bisa dipakai.

## Kapan Digunakan

- Membuat gambar rumus matematika tunggal atau sistem persamaan untuk disisipkan ke DOCX, PPTX, HTML, atau chat.
- Merender teks soal atau penjelasan panjang yang bercampur dengan rumus sebaris (`$...$`) maupun rumus display (`$$...$$`).
- Menghasilkan aset gambar rumus mandiri tanpa bergantung pada KaTeX, MathJax, atau server eksternal.

Catatan: jika keluaran akhir berupa dokumen LaTeX langsung atau halaman web yang sudah memuat KaTeX/MathJax, tulis rumus LaTeX langsung di sana tanpa perlu merender gambar.

## 1. Cara Menjalankan di Lingkungan Gemini

1. Pastikan skrip `scripts/latex_img.py` sudah dimuat (ambil melalui `skills:get_skill_resources` jika belum tersedia di direktori kerja).
2. Jalankan langsung melalui lingkungan Python dengan memanggil fungsi `run(params, out_path)` atau `main(argv)`.

```python
import sys
sys.path.insert(0, "scripts")
from latex_img import run

res = run({
    "tex": r"Akar dari $x^2-5x+6=0$ adalah $x=2$ dan $x=3$.",
    "bg": "white",
    "wrap": "600",
    "format": "png",
}, "kalimat.png")

assert not res["errors"], res["errors"]
print(res)
```

Contoh untuk rumus tunggal atau menggunakan gaya CLI / URL lama lewat `main()`:

```python
from latex_img import main

main([
    "--tex", r"\frac{-b\pm\sqrt{b^2-4ac}}{2a}",
    "--size", "48",
    "--bg", "white",
    "-o", "rumus.png"
])
```

- Keluaran berupa file gambar serta dictionary/JSON: `{"output", "mode", "engine", "errors", "notes", "size"}`.
- Nilai `errors` kosong berarti render berhasil.
- `mode` menunjukkan `text` atau `math`; `engine` menunjukkan `pdflatex`, `xelatex`, atau `mathtext`.
- Format gambar otomatis mengikuti ekstensi output (`.png`, `.jpg`, `.webp`, `.gif`) atau parameter `format`.

## 2. Mode dan Penanda Rumus

Mode `auto` (bawaan) mendeteksi jenis masukan secara otomatis:

- **Teks (`text`):** aktif bila ada minimal satu penanda `$...$` yang tidak di-escape, `\(...\)`, `\[...\]`, atau `\begin{equation|align|gather|multline}`.
- **Rumus (`math`):** aktif bila tidak ada penanda sama sekali (seluruh masukan dianggap satu rumus utuh).
- Paksa mode tertentu dengan `"mode": "text"` atau `"mode": "math"`.

| Penanda | Hasil |
|---|---|
| `$...$` atau `\(...\)` | Rumus sebaris, tidak terpotong saat bungkus baris |
| `$$...$$` atau `\[...\]` | Rumus terpisah di baris sendiri, rata tengah |
| `\begin{equation}` / `equation*` | Rumus terpisah |
| `\begin{align*}` (`align`, `gather`, `multline`) | Multibaris, diratakan pada `&` |
| `\$` | Simbol dolar biasa (mis. `\$5`) |
| Tanpa penanda | Satu rumus utuh |

## 3. Daftar Parameter

| Parameter | Fungsi | Bawaan |
|---|---|---|
| `tex` | Isi teks atau rumus (alias: `latex`, `q`, `eq`, `text`). Maks. 20.000 karakter | Wajib |
| `mode` | `auto`, `text`, `math` | `auto` |
| `size` | Ukuran huruf dalam piksel per em (8 sampai 300) | `28` (teks), `40` (rumus) |
| `wrap` | Lebar baris maksimum dalam piksel (mode teks); turun baris otomatis | Tanpa batas |
| `align` | `left`, `center`, `right` (rumus display tetap rata tengah) | `left` |
| `display` | Mode rumus: `1` gaya display, `0` gaya sebaris | `1` |
| `color` | Warna huruf: nama warna (`navy`, `red`, dll.) atau hex (`#1f4e9c`) | Hitam |
| `bg` | Warna latar: nama/hex; kosong = transparan (putih untuk JPG). Gunakan `white` agar aman di tema gelap | Transparan |
| `pad` | Jarak tepi (px) | `0.25 * size` |
| `w`, `h` | Kanvas tetap (px). Di mode teks, `w` menjadi batas bungkus (`w - 2*pad`) | Menyesuaikan |
| `fit` | Set `1` bersama `w`/`h` agar konten diperbesar memenuhi kanvas | `0` |
| `format` | `png`, `jpg`, `webp`, `gif` | Dari ekstensi output |
| `errors` | Set `0` agar pesan error tidak dicetak di gambar (tetap ada di JSON) | `1` |

Saat memanggil `run(params, out)` lewat dictionary Python, tidak perlu URL encoding. Gunakan raw string Python (`r"..."`) agar backslash LaTeX (`\frac`, `\sqrt`, `\\`) tidak berubah menjadi escape character.

## 4. Sintaks yang Didukung

- **Mode teks:** pindah baris dengan newline, `\\`, atau `\newline`; paragraf dengan baris kosong atau `\par`; gaya `\textbf`, `\textit`, `\emph`, `\texttt`, `\textsf`, `\underline`, `\textcolor{red}{..}`; karakter khusus `\%`, `\&`, `\#`, `\_`, `\{`, `\}`.
- **Mode matematika:** pecahan (`\frac`, `\dfrac`, `\tfrac`, `\cfrac`), `\binom`, `\sqrt[n]{x}`, operator (`\sum`, `\prod`, `\int`, `\lim`), kurung dinamis (`\left( \right)`), matriks dan `cases` (`pmatrix`, `bmatrix`, `cases`, `aligned`, `array`), aksen (`\hat`, `\vec`, `\overline`, `\underbrace`), simbol matematika standar, font (`\mathbb`, `\mathbf`, `\mathcal`, `\bm`), `\text{..}`, `\boxed{..}`.
- **Unicode:** simbol seperti `α`, `β`, `θ`, `π`, `≤`, `≥`, `≠`, `±`, `×`, `°`, `∠`, `⊥`, `∞` otomatis dikonversi ke perintah LaTeX yang setara.
- **Tidak didukung:** TikZ, `chemfig`, `siunitx`, `\newcommand`/`\def`, `\section`, `itemize`/`enumerate`, `tabular`, `\includegraphics`, `\cite`/`\ref`. Untuk diagram geometri atau grafik fungsi, gunakan skill **geogebra-image**.
- **Catatan cadangan `mathtext`:** jika hasil JSON menunjukkan `"engine": "mathtext"`, fitur seperti `align`, `cases`, matriks, `\text`, `\textbf`, dan `\left...\right` multibaris tidak didukung. Sederhanakan rumus atau pecah menjadi beberapa gambar.

## 5. Alur Kerja

1. **Tentukan konten:** siapkan teks + rumus (bungkus rumus dengan `$...$` / `$$...$$`) atau rumus tunggal (tanpa `$`).
2. **Atur keterbacaan:**
   - Selalu gunakan `"bg": "white"`, kecuali pengguna meminta latar transparan.
   - Untuk soal atau penjelasan panjang, set `"wrap": "600"` (atau sesuai lebar dokumen tujuan).
   - Untuk rumus yang disisipkan di tengah baris teks, gunakan `"display": "0"` dan `"size": "22"`.
3. **Render dan verifikasi:** panggil `run()`, lalu periksa `res["errors"]` dan `res["engine"]`. Jika ada error, perbaiki sintaks LaTeX dan render ulang.
4. **Sematkan hasil sesuai kebutuhan:**
   - **DOCX:** sisipkan PNG dengan `python-docx` (`add_picture`).
   - **HTML / Web Canvas:** sematkan sebagai data URI base64 (`<img src="data:image/png;base64,..." alt="...">`).
   - **Chat:** tampilkan atau sediakan file gambar langsung kepada pengguna. Jangan menautkan URL `taraka.id` kecuali diminta secara eksplisit.

## 6. Pemecahan Masalah (Gotchas)

- **Seluruh kalimat miring dan spasi hilang:** tidak ada penanda `$` sehingga terbaca sebagai mode `math`. Bungkus rumus dengan `$...$` atau set `"mode": "text"`.
- **`penutup $ tidak ditemukan`:** jumlah tanda `$` ganjil. Pasangkan setiap `$` dan tulis `\$` untuk simbol dolar biasa.
- **Gambar terlalu lebar:** teks panjang tanpa batas lebar. Tambahkan `"wrap": "600"` atau `"w"`.
- **Tidak terbaca di tema gelap:** latar masih transparan. Set `"bg": "white"`.
- **`engine: mathtext` dan rumus kompleks gagal:** lingkungan tidak memiliki `pdflatex`/`xelatex`. Sederhanakan sintaks rumus atau pecah menjadi beberapa bagian.
