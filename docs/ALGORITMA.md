# Penjelasan Teknis Algoritma Kompresi & Metrik Evaluasi

Dokumen ini menjelaskan konsep dan mekanisme teknis di balik fitur kompresi dan dekompresi pada aplikasi **File Compressor & Extractor**.

---

## 1. Algoritma Deflate (LZ77 + Huffman Coding)

Format arsip **ZIP**, **GZIP**, **TAR.GZ**, serta stream data pada **PNG** dan **PDF (`FlateDecode`)** menggunakan algoritma **Deflate** (didefinisikan dalam **RFC 1951**). Deflate adalah algoritma kompresi *lossless* dua tahap yang menggabungkan **LZ77** dan **Huffman Coding**.

### 1.1 Tahap 1: LZ77 (Sliding Window Compression)

LZ77 (Lempel–Ziv 1977) mengurangi redundansi data dengan mengganti kemunculan string yang berulang menggunakan referensi ke kemunculan sebelumnya di dalam *sliding window* (umumnya berukuran 32 KB pada Deflate).

*Sliding window* dibagi menjadi dua bagian:
1. **Search Buffer (Dictionary):** Data yang baru saja diproses dan berfungsi sebagai kamus dinamis.
2. **Look-Ahead Buffer:** Data berikutnya yang akan dikompresi.

Setiap kecocokan terpanjang (*longest match*) direpresentasikan sebagai pasangan `(distance, length)`:
- `distance` (offset): Jarak mundur dari posisi saat ini menuju awal string yang cocok di *search buffer* (`1` hingga `32.768` byte).
- `length`: Panjang byte yang cocok (`3` hingga `258` byte).
- Jika tidak ditemukan kecocokan minimal 3 byte, byte dicatat apa adanya sebagai *literal*.

**Contoh Konseptual:**
```text
Input  : "KOMPRESI_DATA_KOMPRESI"
Proses : "KOMPRESI_DATA_" -> literal
         "KOMPRESI"       -> match pada distance=14, length=8 -> <14, 8>
Output : "KOMPRESI_DATA_<14,8>"
```

### 1.2 Tahap 2: Huffman Coding (Entropy Coding)

Setelah LZ77 menghasilkan aliran simbol (gabungan *literal*, *length*, dan *distance*), **Huffman Coding** mengodekan simbol-simbol tersebut menjadi kode biner dengan panjang variabel (*variable-length prefix-free codes*):
- Simbol yang **sering muncul** diberi kode bit **lebih pendek**.
- Simbol yang **jarang muncul** diberi kode bit **lebih panjang**.

Pada spesifikasi Deflate, blok data dapat dikodekan dalam tiga mode:
1. **Uncompressed (`BTYPE=00`):** Data disimpan mentah jika data sudah acak/terkompresi sebelumnya (mencegah pembengkakan ukuran).
2. **Fixed Huffman (`BTYPE=01`):** Menggunakan tabel kode Huffman standar yang telah ditentukan sebelumnya (cepat untuk blok kecil).
3. **Dynamic Huffman (`BTYPE=10`):** Membangun pohon Huffman optimal khusus untuk karakteristik distribusi simbol pada blok data tersebut (rasio kompresi terbaik).

### 1.3 Perbedaan Kontainer Arsip: ZIP, GZIP, dan TAR.GZ

| Aspek | ZIP | GZIP (`.gz`) | TAR.GZ (`.tar.gz` / `.tgz`) |
| :--- | :--- | :--- | :--- |
| **Algoritma** | Umumnya Deflate | Deflate (RFC 1952) | TAR + GZIP (Deflate) |
| **Multi-file & Folder** | Ya (tiap file dikompresi terpisah) | Tidak (hanya 1 stream file) | Ya (digabung dulu oleh TAR, lalu dikompresi sebagai 1 stream) |
| **Akses Acak File** | Cepat (memiliki *Central Directory*) | Hanya 1 file | Harus membaca/mendekompresi stream dari awal |
| **Efisiensi Multi-file Sejenis** | Sedang | — | Tinggi (*solid compression* memanfaatkan redundansi lintas file) |

---

## 2. Kompresi Gambar: Lossy vs Lossless

### 2.1 Perbandingan Konseptual

- **Lossless Compression:** Tidak ada informasi piksel yang dibuang. Gambar hasil dekompresi identik bit-per-bit dengan gambar sebelum dikompresi. Cocok untuk logo, teks, diagram, screenshot, dan aset dengan transparansi.
- **Lossy Compression:** Membuang detail visual yang kurang sensitif bagi penglihatan manusia (terutama frekuensi spasial tinggi dan variasi warna halus) untuk memperoleh pengurangan ukuran yang jauh lebih besar.

### 2.2 JPEG (Lossy, Kualitas 10% – 95%)

Pipeline kompresi JPEG bekerja melalui tahapan berikut:
1. **Konversi Ruang Warna (`RGB` $\rightarrow$ `YCbCr`):** Memisahkan komponen kecerahan (*Luminance*, `Y`) dari informasi warna (*Chrominance*, `Cb` dan `Cr`), karena mata manusia jauh lebih peka terhadap perubahan kecerahan daripada perubahan warna.
2. **Chroma Subsampling:** Resolusi `Cb` dan `Cr` umumnya diturunkan (misalnya `4:2:0`).
3. **Discrete Cosine Transform (DCT):** Gambar dibagi menjadi blok $8 \times 8$ piksel dan diubah dari domain spasial ke domain frekuensi.
4. **Kuantisasi (*Quantization*):** Koefisien frekuensi dibagi dengan *quantization table* dan dibulatkan. **Parameter `quality` (10% – 95%)** mengatur skala tabel kuantisasi ini—semakin rendah kualitas, semakin banyak koefisien frekuensi tinggi yang menjadi nol.
5. **Entropy Coding:** Pembacaan blok secara *zig-zag*, *Run-Length Encoding (RLE)* untuk deretan nol, dan *Huffman Coding*.

> **Catatan implementasi:** Karena JPEG tidak mendukung transparansi (*alpha channel*), gambar `RGBA` pada aplikasi ini digabungkan ke latar belakang putih terlebih dahulu sebelum disimpan sebagai JPEG.

### 2.3 WEBP (Lossy, Kualitas 10% – 95%)

WEBP (dikembangkan Google berbasis VP8 *keyframe encoding*) mendukung mode *lossy* sekaligus transparansi (`RGBA`):
1. **Block Prediction (*Intra-frame Prediction*):** Memprediksi nilai piksel blok menggunakan piksel di atas dan di sebelah kirinya, lalu hanya mengodekan selisih (*residual*).
2. **Transformasi & Kuantisasi:** Menggunakan transformasi blok dan kuantisasi adaptif sesuai nilai `quality` (10% – 95%).
3. **Arithmetic / Entropy Coding:** Menghasilkan ukuran file rata-rata 25%–35% lebih kecil dibandingkan JPEG pada kualitas visual setara.

### 2.4 PNG (Lossless Deflate & Adaptive Quantization)

Format PNG selalu menggunakan kompresi **Deflate** dengan tahap **Pre-Compression Filtering** per baris piksel (`None`, `Sub`, `Up`, `Average`, `Paeth`) untuk memprediksi nilai piksel tetangga dan menurunkan entropi sebelum dikompresi LZ77 + Huffman.

Pada aplikasi ini:
- **Kualitas $\ge 85\%$:** Menggunakan mode **Lossless Deflate** penuh (`optimize=True`, `compress_level=9`).
- **Kualitas $< 85\%$:** Menggunakan **Adaptive Color Quantization** (`FASTOCTREE` untuk RGBA / `MEDIANCUT` untuk RGB, memetakan rentang kualitas ke jumlah warna palet $16$–$256$) diikuti kompresi **Deflate** maksimal, sehingga penghematan ukuran jauh lebih signifikan untuk gambar fotografis PNG.

---

## 3. Kompresi PDF

Pada aplikasi ini, kompresi PDF menggunakan library `pypdf` dengan tiga strategi terpadu:
1. **Content Stream Compression:** Menerapkan filter `FlateDecode` (Deflate) pada *content stream* halaman PDF (`page.compress_content_streams()`).
2. **Deduplikasi Objek:** Menghapus objek duplikat dan objek tak terpakai (*orphan objects*) menggunakan `compress_identical_objects()`.
3. **Optimasi Gambar Tertanam (Opsional):** Gambar internal di dalam halaman PDF diekstrak, dikompresi ulang ke JPEG dengan kualitas pilihan pengguna (`10% - 95%`), dan diganti hanya jika ukuran barunya lebih kecil dari ukuran awal.

---

## 4. Rumus Matematis Evaluasi Kompresi

Misalkan:
- $S_{\text{awal}}$ = Ukuran data sebelum kompresi (dalam byte)
- $S_{\text{akhir}}$ = Ukuran data setelah kompresi (dalam byte)

### 4.1 Selisih Ukuran (*Saved Bytes*)

$$\Delta S = S_{\text{awal}} - S_{\text{akhir}}$$

Jika $\Delta S > 0$, ukuran file berkurang. Jika $\Delta S < 0$, ukuran file sedikit membesar (dapat terjadi pada file berukuran sangat kecil atau data yang sudah terkompresi sebelumnya karena tambahan *header* format).

### 4.2 Persentase Penghematan (*Space Savings*)

$$\text{Space Savings (\%)} = \left(\frac{S_{\text{awal}} - S_{\text{akhir}}}{S_{\text{awal}}}\right) \times 100\% = \left(1 - \frac{S_{\text{akhir}}}{S_{\text{awal}}}\right) \times 100\%$$

*(Jika $S_{\text{awal}} = 0$, nilai didefinisikan sebagai $0\%$.)*

### 4.3 Rasio Kompresi (*Compression Ratio*)

$$\text{Compression Ratio} = \frac{S_{\text{awal}}}{S_{\text{akhir}}}$$

*(Jika $S_{\text{akhir}} = 0$, nilai didefinisikan sebagai $0$.)*

### 4.4 Contoh Perhitungan

Diketahui sebuah file teks berukuran $S_{\text{awal}} = 100.000\text{ byte}$ dikompresi menjadi $S_{\text{akhir}} = 25.000\text{ byte}$:
- **Selisih Ukuran:** $100.000 - 25.000 = 75.000\text{ byte}$
- **Persentase Penghematan:** $\frac{75.000}{100.000} \times 100\% = 75{,}00\%$
- **Rasio Kompresi:** $\frac{100.000}{25.000} = 4{,}00\times$ (atau $4:1$)
