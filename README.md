# math-skills-gemini

Koleksi **Agent Skills** untuk lingkungan **Gemini** guna menghasilkan ilustrasi matematika statis secara lokal (tanpa internet maupun API eksternal):

1. **`geogebra-image`** — Merender grafik fungsi dan diagram geometri statis (PNG/JPG/WebP) dari perintah GeoGebra menggunakan `scripts/ggbimg.py`.
2. **`latex-image`** — Merender rumus LaTeX atau teks bercampur rumus matematika menjadi gambar (PNG/JPG/WebP/GIF) menggunakan `scripts/latex_img.py` (`pdflatex`/`xelatex` dengan cadangan `matplotlib` mathtext).

Diadaptasi untuk lingkungan eksekusi Python Gemini dari [mhtamim/math-skills](https://github.com/mhtamim/math-skills).

---

## Struktur Repositori

```text
math-skills-gemini/
├── README.md
├── LICENSE
├── requirements.txt
├── .gitignore
├── geogebra-image/
│   ├── SKILL.md
│   └── scripts/
│       └── ggbimg.py
└── latex-image/
    ├── SKILL.md
    └── scripts/
        └── latex_img.py
```

---

## Ringkasan Skill

### 1. `geogebra-image`
- **Fungsi:** Grafik fungsi (aljabar, trigonometri, turunan, garis singgung, luas integral) dan diagram geometri statis (titik, segmen, garis, sinar, vektor, poligon, lingkaran, busur sudut).
- **Skrip:** `geogebra-image/scripts/ggbimg.py`
- **Format keluaran:** PNG, JPG, WebP.
- **Dependensi Python:** `numpy`, `matplotlib`, `Pillow`.

### 2. `latex-image`
- **Fungsi:** Rumus matematika tunggal, sistem persamaan (`align`, `cases`, matriks), hingga teks soal panjang yang bercampur rumus (`$...$` / `$$...$$`).
- **Skrip:** `latex-image/scripts/latex_img.py`
- **Format keluaran:** PNG, JPG, WebP, GIF.
- **Dependensi:** `Pillow`, `matplotlib` (cadangan mathtext), serta opsional `pdflatex`/`xelatex` + `pdftocairo` (TeX Live & Poppler) untuk kualitas cetak penuh.

---

## Cara Penggunaan di Gemini

1. Unggah atau impor masing-masing folder skill (`geogebra-image/` dan `latex-image/`) ke fitur **Skills** Gemini.
2. Gunakan prompt natural, misalnya:
   - *"Buatkan gambar grafik fungsi $f(x) = x^2 - 2x - 3$ beserta titik puncak dan titik potong sumbu-x menggunakan geogebra-image."*
   - *"Buatkan gambar rumus kuadrat dan penjelasannya dengan latar putih menggunakan latex-image."*

---

## Pengujian Lokal (Opsional)

Jika ingin menguji skrip langsung di komputer lokal:

```bash
pip install -r requirements.txt

# Uji geogebra-image
python3 geogebra-image/scripts/ggbimg.py \
  --cmd 'f(x)=x^2-2x-3;P=(1,-4);A=(-1,0);B=(3,0)' \
  --xmin -4 --xmax 6 --w 600 --h 450 --color f:blue,P:red \
  -o contoh_grafik.png

# Uji latex-image
python3 latex-image/scripts/latex_img.py \
  --tex 'Akar dari $x^2-5x+6=0$ adalah $x=2$ dan $x=3$.' \
  --bg white -o contoh_rumus.png
```

---

## Lisensi

Dirilis di bawah lisensi [MIT](LICENSE).
