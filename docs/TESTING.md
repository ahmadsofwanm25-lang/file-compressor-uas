# Laporan Pengujian Aplikasi Kompresi & Dekompresi File

Dokumen ini berisi hasil pengujian **Black-Box** terhadap fungsionalitas antarmuka serta hasil eksekusi **Unit Test (`pytest`)** pada modul inti aplikasi.

---

## 1. Lingkungan Pengujian

- **Sistem Operasi:** Windows
- **Python:** `3.14.8` (Virtual Environment `venv/`)
- **Dependensi Utama:**
  - `streamlit==1.68.0`
  - `Pillow==13.0.0`
  - `pypdf==7.3.1`
  - `pytest==9.2.0`

---

## 2. Pengujian Black-Box

Tabel berikut merangkum skenario pengujian *black-box* untuk memverifikasi kesesuaian input, proses, dan output aplikasi:

| ID Uji | Fitur / Modul | Skenario Masukan (*Input*) | Hasil yang Diharapkan (*Expected Output*) | Hasil Pengamatan | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **BB-01** | Kompresi Arsip (`ZIP`) | Upload multi-file (`docs/readme.txt`, `data/nilai.csv`, `root.json`) dengan format `ZIP` level 6 | File `.zip` terbentuk, struktur folder terjaga, statistik ukuran awal/akhir/penghematan/rasio tampil, tombol download tersedia | Berfungsi sesuai spesifikasi (terverifikasi via modul & uji roundtrip) | Lulus |
| **BB-02** | Kompresi Arsip (`GZIP`) | Upload 1 file teks dengan format `GZIP` level 9 | File `.gz` terbentuk dengan header nama file asli tersimpan | Berfungsi sesuai spesifikasi | Lulus |
| **BB-03** | Validasi Multi-File `GZIP` | Memilih >1 file lalu menekan kompresi format `GZIP` | Aplikasi menolak dan menampilkan pesan error bahwa `GZIP` hanya mendukung 1 file | Validasi mengembalikan `ValueError` dengan pesan informatif | Lulus |
| **BB-04** | Kompresi Arsip (`TAR.GZ`) | Upload multi-file berstruktur subfolder dengan format `TAR.GZ` | File `.tar.gz` terbentuk dan ukuran berkurang pada data repetitif | Berfungsi sesuai spesifikasi | Lulus |
| **BB-05** | Ekstraksi Arsip | Upload arsip `.zip`, `.gz`, atau `.tar.gz` dengan deteksi format otomatis | Seluruh file berhasil diekstrak di memori, daftar file & tombol download per file (serta bundel `.zip`) tersedia | Berfungsi sesuai spesifikasi | Lulus |
| **BB-06** | Keamanan Path Traversal | Upload arsip ZIP berisi path berbahaya (`../../evil.txt`) | Ekstraksi dibatalkan dengan pesan keamanan *path* tidak aman (*Zip Slip protection*) | Ditolak dengan `ValueError` | Lulus |
| **BB-07** | Kompresi Gambar (`JPG/PNG/WEBP`) | Upload gambar dengan slider kualitas `10% – 95%` dan pilihan format output | Gambar terkompresi valid, kualitas rendah (`15%`) menghasilkan ukuran jauh lebih kecil dibanding kualitas tinggi (`95%`) pada `JPEG` | Berfungsi sesuai spesifikasi | Lulus |
| **BB-08** | Validasi Rentang Kualitas Gambar | Input kualitas di luar rentang (`5%` atau `99%`) | Sistem menolak input dan memunculkan pesan validasi rentang `10% – 95%` | Ditolak dengan `ValueError` | Lulus |
| **BB-09** | Kompresi PDF | Upload file PDF berisi halaman dan gambar tertanam, opsi optimasi gambar aktif | Menghasilkan file `_compressed.pdf` valid (`%PDF`), jumlah halaman tetap utuh, statistik & tombol download tersedia | Berfungsi sesuai spesifikasi | Lulus |
| **BB-10** | Penanganan File Rusak | Upload byte acak/korup ke fitur ekstraksi arsip, gambar, atau PDF | Aplikasi tidak crash dan menampilkan pesan error yang jelas | Menangani exception dengan aman | Lulus |
| **BB-11** | Server Web Lokal Streamlit | Menjalankan `streamlit run src/app.py` di localhost (`127.0.0.1:8501`) | Endpoint `/_stcore/health` merespons `ok` dan halaman utama `/` merespons HTTP `200` | Server aktif dan merespons HTTP `200` | Lulus |

---

## 3. Hasil Eksekusi Unit Test (`pytest`)

Perintah yang dijalankan:
```powershell
.\venv\Scripts\python.exe -m pytest -v
```

Hasil eksekusi aktual:
```text
============================= test session starts =============================
platform win32 -- Python 3.14.8, pytest-9.2.0, pluggy-1.7.0 -- D:\file-compressor-uas\venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: D:\file-compressor-uas
plugins: anyio-4.16.0
collecting ... collected 20 items

tests/test_compressor.py::TestStatsAndHelpers::test_calculate_compression_stats_normal PASSED [  5%]
tests/test_compressor.py::TestStatsAndHelpers::test_calculate_compression_stats_zero_original PASSED [ 10%]
tests/test_compressor.py::TestStatsAndHelpers::test_calculate_compression_stats_negative_raises PASSED [ 15%]
tests/test_compressor.py::TestStatsAndHelpers::test_format_size PASSED   [ 20%]
tests/test_compressor.py::TestStatsAndHelpers::test_detect_archive_format PASSED [ 25%]
tests/test_compressor.py::TestArchiveCompression::test_zip_roundtrip_multi_file_and_folder_structure PASSED [ 30%]
tests/test_compressor.py::TestArchiveCompression::test_gzip_roundtrip_preserves_data_and_filename PASSED [ 35%]
tests/test_compressor.py::TestArchiveCompression::test_tar_gz_roundtrip_multi_file PASSED [ 40%]
tests/test_compressor.py::TestArchiveCompression::test_unified_archive_helpers PASSED [ 45%]
tests/test_compressor.py::TestArchiveCompression::test_gzip_multi_file_rejected PASSED [ 50%]
tests/test_compressor.py::TestArchiveCompression::test_zip_slip_path_traversal_rejected PASSED [ 55%]
tests/test_compressor.py::TestArchiveCompression::test_invalid_archive_bytes_raise_value_error PASSED [ 60%]
tests/test_compressor.py::TestImageCompression::test_compress_image_formats_valid[JPEG] PASSED [ 65%]
tests/test_compressor.py::TestImageCompression::test_compress_image_formats_valid[PNG] PASSED [ 70%]
tests/test_compressor.py::TestImageCompression::test_compress_image_formats_valid[WEBP] PASSED [ 75%]
tests/test_compressor.py::TestImageCompression::test_image_quality_affects_jpeg_size PASSED [ 80%]
tests/test_compressor.py::TestImageCompression::test_image_quality_bounds_validation PASSED [ 85%]
tests/test_compressor.py::TestImageCompression::test_invalid_image_raises_value_error PASSED [ 90%]
tests/test_compressor.py::TestPdfCompression::test_compress_pdf_valid PASSED [ 95%]
tests/test_compressor.py::TestPdfCompression::test_invalid_pdf_raises_value_error PASSED [100%]

============================= 20 passed in 0.90s ==============================
```

---

## 4. Verifikasi Startup Aplikasi Streamlit

Perintah uji startup pada localhost:
```powershell
.\venv\Scripts\streamlit.exe run src/app.py --server.headless true --browser.gatherUsageStats false --server.address 127.0.0.1 --server.port 8501
```

Hasil verifikasi HTTP lokal:
- `GET http://127.0.0.1:8501/_stcore/health` $\rightarrow$ Status `200`, Body: `ok`
- `GET http://127.0.0.1:8501/` $\rightarrow$ Status `200`, panjang konten HTML `7863` byte
