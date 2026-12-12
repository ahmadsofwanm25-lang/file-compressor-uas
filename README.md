# Aplikasi Kompresi & Dekompresi File Berbasis Web (Python + Streamlit)

Aplikasi web untuk kompresi dan dekompresi berbagai jenis file secara interaktif, cepat, dan aman di memori menggunakan **Python** dan **Streamlit**. Proyek ini dirancang untuk memenuhi kebutuhan tugas **Ujian Akhir Semester (UAS)** dengan kelengkapan modul inti, pengujian otomatis (`pytest`), serta dokumentasi teknis algoritma dan pengujian.

---

## Tautan Proyek & Aplikasi Web

| Komponen | Tautan |
| :--- | :--- |
| **Aplikasi Web Online (Streamlit Cloud)** | `<Tambahkan URL .streamlit.app setelah deploy di https://share.streamlit.io>` |
| **Aplikasi Web Lokal** | `http://localhost:8501` *(setelah menjalankan `streamlit run src/app.py`)* |
| **Repository GitHub** | https://github.com/ahmadsofwanm25-lang/file-compressor-uas |
| **Dokumentasi Algoritma** | [docs/ALGORITMA.md](https://github.com/ahmadsofwanm25-lang/file-compressor-uas/blob/main/docs/ALGORITMA.md) |
| **Laporan Pengujian** | [docs/TESTING.md](https://github.com/ahmadsofwanm25-lang/file-compressor-uas/blob/main/docs/TESTING.md) |
| **Dokumentasi Lengkap (PDF)** | [docs/DOKUMENTASI_FILE_COMPRESSOR.pdf](https://github.com/ahmadsofwanm25-lang/file-compressor-uas/blob/main/docs/DOKUMENTASI_FILE_COMPRESSOR.pdf) |

> **Catatan Deploy Link Web:** Untuk mengaktifkan tautan aplikasi web online, login ke [share.streamlit.io](https://share.streamlit.io) dengan akun GitHub, pilih repository `ahmadsofwanm25-lang/file-compressor-uas`, branch `main`, main file path `src/app.py`, lalu tempel URL `.streamlit.app` yang dihasilkan ke baris pertama tabel di atas.

---

## Fitur Utama

1. **Kompresi Arsip Multi-File & Folder**
   - Mendukung upload *drag-and-drop* banyak file maupun pemilihan folder dengan struktur direktori tetap terjaga.
   - Format output: **ZIP** (`Deflate`), **GZIP** (`.gz`), dan **TAR.GZ** (`.tar.gz`).
   - Pengaturan level kompresi Deflate (`1` sampai `9`).
2. **Ekstraksi (Dekompresi) Arsip**
   - Mendukung arsip `.zip`, `.gz`, `.tar.gz`, dan `.tgz` dengan deteksi format otomatis.
   - Dilengkapi validasi keamanan terhadap serangan *path traversal* (*Zip/Tar Slip*).
   - Mendukung unduhan file satuan maupun paket `.zip` untuk seluruh hasil ekstraksi.
3. **Kompresi Gambar (`JPG` / `PNG` / `WEBP`)**
   - Slider pengaturan kualitas **10% – 95%**.
   - Mendukung konversi lintas format (`JPEG`, `PNG`, `WEBP`) atau mempertahankan format asli.
   - Pratinjau perbandingan visual *Before vs After* secara langsung.
4. **Kompresi Dokumen PDF**
   - Kompresi *content stream* (`FlateDecode`), deduplikasi objek identik/orphan, serta optimasi gambar tertanam di dalam PDF.
5. **Statistik Real-Time & Riwayat Sesi**
   - Menampilkan ukuran awal, ukuran akhir, selisih/persentase penghematan (`%`), dan *compression ratio* (`x`).
   - Mencatat seluruh riwayat operasi kompresi dan ekstraksi selama satu sesi aktif.

---

## Diagram Arsitektur

```mermaid
flowchart TD
    User["Pengguna (Browser Web)"] --> UI["Antarmuka Streamlit (src/app.py)"]
    UI --> Session["Session State (Riwayat & Hasil)"]
    UI --> Core["Modul Logika Kompresi (src/compressor.py)"]

    Core --> ArchiveMod["Arsip: zipfile, gzip, tarfile"]
    Core --> ImageMod["Gambar: Pillow (JPEG, PNG, WEBP)"]
    Core --> PdfMod["Dokumen: pypdf (Stream & Objek PDF)"]
    Core --> StatsMod["Kalkulasi Statistik & Rasio"]

    ArchiveMod --> Result["CompressionResult / ExtractionResult"]
    ImageMod --> Result
    PdfMod --> Result
    StatsMod --> Result
    Result --> UI
    UI --> Download["Tombol Download Hasil"]
```

---

## Struktur Folder Proyek

```text
file-compressor-uas/
├── .gitignore                 # Daftar file/folder yang diabaikan Git
├── .streamlit/
│   └── config.toml            # Konfigurasi tema bersih (light mode) Streamlit
├── README.md                  # Dokumentasi utama proyek
├── requirements.txt           # Daftar dependensi Python
├── docs/
│   ├── ALGORITMA.md                      # Penjelasan teknis Deflate/LZ77, Lossy/Lossless, dan rumus rasio
│   ├── TESTING.md                        # Laporan pengujian black-box dan hasil eksekusi pytest
│   ├── DOKUMENTASI.html                  # Sumber HTML dokumentasi lengkap
│   └── DOKUMENTASI_FILE_COMPRESSOR.pdf   # Dokumen PDF siap kumpul (berisi link GitHub)
├── src/
│   ├── __init__.py
│   ├── app.py                 # Antarmuka web Streamlit
│   └── compressor.py          # Modul logika kompresi, ekstraksi, dan kalkulasi statistik
└── tests/
    ├── __init__.py
    └── test_compressor.py     # Unit test pytest untuk seluruh modul kompresi & dekompresi
```

---

## Cara Instalasi

### 1. Clone atau Masuk ke Direktori Proyek
```powershell
cd d:\file-compressor-uas
```

### 2. Buat & Aktifkan Virtual Environment
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependensi
```powershell
pip install -r requirements.txt
```

---

## Cara Menjalankan

### Menjalankan Aplikasi Web (Streamlit)
```powershell
streamlit run src/app.py
```
Secara default aplikasi akan berjalan di `http://localhost:8501`.

### Menjalankan Unit Test (`pytest`)
```powershell
pytest -v
```

---

## Contoh Tabel Hasil Pengujian

| Skenario Uji | Format / Parameter | Ukuran Awal | Ukuran Akhir | Penghematan | Rasio Kompresi | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| Kompresi Multi-File Teks & CSV | `ZIP` (Level 6) | 1.98 KB | 396 B | 80.45% | 5.12x | Lulus |
| Kompresi Single File Teks | `GZIP` (Level 9) | 3.42 KB | 81 B | 97.69% | 43.21x | Lulus |
| Kompresi Folder & Subfolder | `TAR.GZ` (Level 6) | 1.72 KB | 178 B | 89.89% | 9.89x | Lulus |
| Kompresi Gambar Sintetis (`300x200`) | `WEBP` (Kualitas 60%) | 2.66 KB | 912 B | 66.52% | 2.99x | Lulus |
| Kompresi PDF dengan Gambar | `PDF` (Kualitas Gambar 50%) | 8.20 KB | 4.85 KB | 40.85% | 1.69x | Lulus |

> **Catatan:** Persentase penghematan bervariasi bergantung pada entropi data masukan. File yang sudah terkompresi (misalnya video MP4 atau file ZIP lain) umumnya hanya mengalami penghematan sangat kecil. Untuk laporan lengkap pengujian *black-box* dan eksekusi `pytest`, lihat [TESTING.md](docs/TESTING.md).
