---
name: geogebra-image
description: Membuat gambar grafik fungsi dan diagram geometri statis (PNG/JPG/WebP) dari perintah GeoGebra secara lokal menggunakan scripts/ggbimg.py tanpa internet atau API taraka.id. Gunakan saat pengguna meminta grafik fungsi, diagram sudut, segitiga, lingkaran, kurva, luas integral, atau ilustrasi matematika statis untuk soal, LKS, modul, slide, DOCX, PDF, atau HTML.
---

# GeoGebra Image

Skill ini menghasilkan gambar statis (PNG/JPG/WebP) untuk grafik fungsi dan diagram geometri dari perintah GeoGebra secara lokal menggunakan skrip `scripts/ggbimg.py`. Tidak memerlukan koneksi internet, `geogebra.org`, maupun API `taraka.id`.

Sintaks perintah dan nama parameternya kompatibel dengan endpoint `https://taraka.id/ggb/ggbimg.php`, sehingga parameter atau URL lama dapat langsung digunakan.

## Kapan Digunakan

- Membuat grafik fungsi aljabar, trigonometri, eksponen, logaritma, turunan, garis singgung, atau luas integral.
- Membuat diagram geometri statis: titik, ruas garis, sinar, vektor, poligon, lingkaran, dan busur sudut.
- Menyiapkan gambar matematika bersih (tanpa grid/sumbu) untuk soal ujian, LKS, modul, DOCX, PDF, atau HTML.

## 1. Cara Menjalankan di Lingkungan Gemini

1. Pastikan skrip `scripts/ggbimg.py` sudah dimuat (ambil melalui `skills:get_skill_resources` jika belum tersedia di direktori kerja).
2. Jalankan langsung melalui lingkungan Python (dependensi `numpy`, `matplotlib`, dan `Pillow` sudah tersedia secara bawaan) dengan memanggil fungsi `render(params, out_path)` atau `main(argv)`.

```python
import sys
sys.path.insert(0, "scripts")
from ggbimg import render

res = render({
    "cmd": "f(x)=x^2-2x-3;P=(1,-4);A=(-1,0);B=(3,0)",
    "xmin": -4,
    "xmax": 6,
    "w": 600,
    "h": 450,
    "color": "f:blue,P:red",
}, "grafik.png")

assert not res["errors"], res["errors"]
print(res)
```

Atau menggunakan gaya CLI / query string lama melalui `main()`:

```python
from ggbimg import main

main([
    "https://taraka.id/ggb/ggbimg.php?cmd=f(x)=sin(x)&w=700&h=280",
    "-o", "sin.png"
])
```

- Keluaran berupa file gambar serta objek/JSON `{"output": "...", "errors": [...], "window": [xmin, xmax, ymin, ymax], "size": [lebar_px, tinggi_px]}`.
- Nilai `errors` kosong menandakan seluruh perintah berhasil dirender.
- Format gambar otomatis mengikuti ekstensi output (`.png`, `.jpg`, `.webp`) atau parameter `format`.

## 2. Aturan Menulis Perintah

1. Pisahkan setiap perintah dengan titik koma `;` atau baris baru, misalnya `f(x)=x^2;A=(1,1);g:y=2x-1`.
2. Saat memanggil `render(params, out_path)` melalui dictionary Python, tidak perlu URL encoding. Tulis `#`, `&`, `"`, `+`, dan spasi apa adanya.
3. Jika memakai query string atau URL lama, encode `#` menjadi `%23`, `&` menjadi `%26`, `"` menjadi `%22`, dan spasi menjadi `%20`. Tanda `+` boleh ditulis langsung.
4. Nilai boolean: `1` = aktif, `0` = nonaktif.
5. Perkalian tersirat didukung (`2x`, `3(x+1)`, `x(x-1)`). Bila ragu, tulis eksplisit (`a*x^2`, `x*sin(x)`). Nama gabungan seperti `ax` otomatis dibaca `a*x` selama `a` sudah didefinisikan.
6. Gunakan `pi`/`π`, `sqrt(x)`, `abs(x)` atau `|x|`, `ln(x)` (log natural), `lg(x)` (basis 10), `ld(x)` (basis 2), `x²`, `x³`.

## 3. Daftar Parameter

| Parameter | Arti | Bawaan |
|---|---|---|
| `cmd` | Perintah GeoGebra (wajib) | - |
| `w`, `h` | Ukuran tampilan gambar dalam piksel (50 sampai 2000). Alias: `width`, `height` | `600`, `400` |
| `scale` | Faktor ketajaman (ukuran akhir `w*scale` x `h*scale` px) | `2` |
| `xmin`, `xmax`, `ymin`, `ymax` | Jendela tampilan. Jika sebagian kosong, dihitung otomatis agar skala x = skala y dan objek terpusat | `x: -10..10` |
| `grid`, `axes` | Tampilkan grid dan sumbu (`1`/`0`) | `1`, `1` |
| `color` | `nama:warna,nama:warna` (nama warna Inggris/Indonesia seperti `red`, `merah`, `biru`, `hijau`, `ungu`, atau hex `#ff0000`) | Palet otomatis |
| `hide` | Sembunyikan objek bantu, mis. `hide="A,B"` (tetap bisa dipakai perintah lain) | - |
| `labels` | `points` (titik saja), `all` (termasuk fungsi/segmen bernama), `none` | `points` |
| `lw`, `ps`, `fs` | Tebal garis, jari-jari titik, ukuran huruf | `2.5`, `4`, `10` |
| `bg` | Warna latar (hex atau nama warna) | `ffffff` |
| `format` | `png`, `jpg`, `webp` | Dari ekstensi output |
| `errors` | Set `0` agar pesan error tidak dicetak pada gambar (tetap ada di hasil JSON) | `1` |
| *nama slider* | Menimpa nilai `Slider`/konstanta, mis. `"a": 3` | - |

## 4. Perintah yang Didukung

| Jenis | Sintaks |
|---|---|
| Fungsi | `f(x)=x^2-1`, `y=2x+1`, `g:y=3-x`, `x^3-x` |
| Fungsi berdomain | `f=Function(x^2,0,3)` |
| Turunan | `Derivative(f)`, `Derivative(f,2)`, `f'(x)`, `f''(x)` |
| Konstanta / Slider | `a=2`, `a=Slider(1,5)` |
| Persamaan implisit | `x^2+y^2=9`, `x^2/9+y^2/4=1`, `2x+3y=6`, `x*y=2`, `c: x^2-y^2=1` |
| Garis tegak | `x=3` |
| Titik | `A=(1,2)`, `(1,2)`, `M=Midpoint(A,B)`, `Midpoint(s)`, `P=Point(1,2)` |
| Ruas, garis, sinar, vektor | `Segment(A,B)`, `Line(A,B)`, `Ray(A,B)`, `Vector(A,B)`, `Vector((3,2))` |
| Poligon | `Polygon(A,B,C)`, `Polygon((0,0),(4,0),(0,3))` |
| Lingkaran | `Circle(A,3)`, `Circle(A,B)`, `Circle(A,B,C)` |
| Garis singgung | `Tangent(2,f)`, `Tangent(A,f)` |
| Luas integral | `Integral(f,0,2)`, `L=Integral(f,0,2)`, `IntegralBetween(f,g,0,1)` |
| Teks | `Text("Puncak",(1,-4))`, `Text("40°",A)` (mendukung mathtext `$\alpha$`) |
| Warna | `SetColor(f,"red")`, `SetColor(A,"#2e7d32")` |
| Sudut (ekstensi lokal) | `Angle(A,B,C)` (busur di B dari BA ke BC berlawanan jarum jam; 90 derajat jadi tanda siku; `Angle(A,B,C,"x")` untuk label kustom; `Angle(A,B,C,"")` tanpa label) |

Fungsi matematika yang didukung: `sin`, `cos`, `tan`, `cot`, `sec`, `csc`, `asin`, `acos`, `atan`, `sinh`, `cosh`, `tanh`, `sqrt`, `cbrt`, `abs`, `ln`, `log`, `lg`, `ld`, `exp`, `floor`, `ceil`, `round`, `sign`, `min`, `max`, `nroot`.

Perintah yang **tidak didukung**: `Intersect`, `Sequence`, `Reflect`, `Rotate`, `Translate`, `Locus`, daftar `{...}`, pertidaksamaan, objek 3D, `If`, dan fungsi statistik. Hitung koordinat titik potong, puncak, atau hasil transformasi terlebih dahulu di Python, lalu gambar sebagai titik, segmen, dan teks.

## 5. Alur Kerja

1. **Pahami permintaan:** tentukan fungsi/objek geometri dan rentang koordinatnya.
2. **Hitung titik penting:** hitung puncak, akar, titik potong, atau koordinat sudut menggunakan trigonometri `(r*cos(theta), r*sin(theta))` agar gambar proporsional.
3. **Atur jendela tampilan:** untuk geometri murni, gunakan `"grid": 0, "axes": 0` dan isi `xmin`/`xmax` saja agar lingkaran tidak lonjong.
4. **Render dan verifikasi:** jalankan `render()`, lalu periksa `res["errors"]`. Jika ada error, perbaiki perintah dan jalankan ulang.
5. **Sematkan hasil sesuai kebutuhan:**
   - **DOCX:** sisipkan file PNG menggunakan `python-docx` (`add_picture`).
   - **PDF / LaTeX:** gunakan `\includegraphics[width=0.45\linewidth]{grafik.png}` atau masukkan ke generator PDF.
   - **HTML / Web Canvas:** ubah PNG menjadi data URI base64 (`<img src="data:image/png;base64,...">`) agar tampil mandiri tanpa server.
   - **Chat:** tampilkan atau sediakan file PNG hasil render langsung kepada pengguna. Jangan menautkan URL `taraka.id` kecuali pengguna secara eksplisit meminta URL langsung.

## 6. Pemecahan Masalah (Gotchas)

- **`nama 'ax' belum didefinisikan`:** definisikan `a=2` terlebih dahulu atau tulis eksplisit `a*x`.
- **Lingkaran tampak lonjong:** isi `xmin` dan `xmax` saja, biarkan `ymin` dan `ymax` dihitung otomatis oleh skrip.
- **Label bertumpuk atau terpotong:** geser koordinat `Text(...)`, lebarkan jendela `xmin`/`xmax`, gunakan `hide` untuk menyembunyikan titik bantu, atau set `"labels": "none"`.
- **Objek di luar tampilan:** sesuaikan `xmin`, `xmax`, `ymin`, `ymax` agar mencakup seluruh koordinat objek dengan sedikit ruang tepi.
