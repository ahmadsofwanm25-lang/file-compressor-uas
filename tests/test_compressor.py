"""Unit test untuk modul kompresi dan dekompresi (src/compressor.py)."""

import io
import zipfile

import pytest
from PIL import Image, ImageDraw
from pypdf import PdfWriter

from src.compressor import (
    calculate_compression_stats,
    compress_archive,
    compress_gzip,
    compress_image,
    compress_pdf,
    compress_tar_gz,
    compress_zip,
    decompress_archive,
    decompress_gzip,
    decompress_tar_gz,
    decompress_zip,
    detect_archive_format,
    format_size,
)


def _make_sample_image(fmt: str = "PNG", size: tuple[int, int] = (240, 180), mode: str = "RGB") -> bytes:
    """Membuat gambar uji sintetis dengan pola gradien dan bentuk geometris."""
    img = Image.new(mode, size, (240, 240, 240) if mode == "RGB" else (240, 240, 240, 255))
    draw = ImageDraw.Draw(img)
    for y in range(0, size[1], 4):
        color = (y % 255, (y * 2) % 255, 160) if mode == "RGB" else (y % 255, (y * 2) % 255, 160, 255)
        draw.line([(0, y), (size[0], y)], fill=color, width=2)
    draw.rectangle([30, 30, 140, 130], fill=(20, 90, 200) if mode == "RGB" else (20, 90, 200, 200))
    buf = io.BytesIO()
    save_fmt = "JPEG" if fmt.upper() in ("JPG", "JPEG") else fmt.upper()
    img.save(buf, format=save_fmt)
    return buf.getvalue()


def _make_sample_pdf(with_image: bool = True) -> bytes:
    """Membuat dokumen PDF uji menggunakan pypdf (dengan teks/stream dan opsional gambar)."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=400, height=400)
    if with_image:
        img_bytes = _make_sample_image("PNG", size=(200, 200), mode="RGB")
        # Sisipkan halaman PDF kedua dari gambar via Pillow agar ada objek stream & gambar nyata
        img = Image.open(io.BytesIO(img_bytes))
        img_pdf_buf = io.BytesIO()
        img.save(img_pdf_buf, format="PDF")
        from pypdf import PdfReader

        img_reader = PdfReader(io.BytesIO(img_pdf_buf.getvalue()))
        writer.add_page(img_reader.pages[0])
    else:
        _ = page

    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


class TestStatsAndHelpers:
    def test_calculate_compression_stats_normal(self):
        stats = calculate_compression_stats(1000, 400)
        assert stats.original_size == 1000
        assert stats.compressed_size == 400
        assert stats.saved_bytes == 600
        assert stats.savings_percent == 60.0
        assert stats.compression_ratio == 2.5

    def test_calculate_compression_stats_zero_original(self):
        stats = calculate_compression_stats(0, 0)
        assert stats.saved_bytes == 0
        assert stats.savings_percent == 0.0
        assert stats.compression_ratio == 0.0

    def test_calculate_compression_stats_negative_raises(self):
        with pytest.raises(ValueError):
            calculate_compression_stats(-1, 10)

    def test_format_size(self):
        assert format_size(512) == "512 B"
        assert format_size(2048) == "2.00 KB"
        assert format_size(1024 * 1024) == "1.00 MB"

    def test_detect_archive_format(self):
        assert detect_archive_format("backup.zip") == "zip"
        assert detect_archive_format("logs.tar.gz") == "tar.gz"
        assert detect_archive_format("archive.tgz") == "tar.gz"
        assert detect_archive_format("data.txt.gz") == "gzip"
        with pytest.raises(ValueError):
            detect_archive_format("document.pdf")


class TestArchiveCompression:
    def test_zip_roundtrip_multi_file_and_folder_structure(self):
        files = [
            ("docs/readme.txt", ("Halo Dunia! " * 50).encode("utf-8")),
            ("data/nilai.csv", ("id,nama,skor\n1,Budi,95\n" * 40).encode("utf-8")),
            ("root.json", b'{"status": "ok"}'),
        ]
        result = compress_zip(files, compresslevel=6, output_filename="proyek")
        assert result.output_filename == "proyek.zip"
        assert result.format == "ZIP"
        assert result.stats.compressed_size < result.stats.original_size
        assert result.stats.savings_percent > 0

        extracted = decompress_zip(result.data)
        assert extracted.format == "ZIP"
        assert len(extracted.entries) == 3
        extracted_map = {e.filename: e.data for e in extracted.entries}
        assert extracted_map["docs/readme.txt"] == files[0][1]
        assert extracted_map["data/nilai.csv"] == files[1][1]
        assert extracted_map["root.json"] == files[2][1]

    def test_gzip_roundtrip_preserves_data_and_filename(self):
        raw = ("Kompresi GZIP pada teks berulang. " * 100).encode("utf-8")
        result = compress_gzip(raw, original_filename="laporan.txt", compresslevel=9)
        assert result.output_filename == "laporan.txt.gz"
        assert result.format == "GZIP"
        assert result.stats.compressed_size < len(raw)

        extracted = decompress_gzip(result.data)
        assert len(extracted.entries) == 1
        assert extracted.entries[0].filename == "laporan.txt"
        assert extracted.entries[0].data == raw

    def test_tar_gz_roundtrip_multi_file(self):
        files = [
            ("folder_a/satu.txt", ("Baris satu\n" * 80).encode("utf-8")),
            ("folder_b/dua.txt", ("Baris dua\n" * 80).encode("utf-8")),
        ]
        result = compress_tar_gz(files, compresslevel=6, output_filename="arsip")
        assert result.output_filename == "arsip.tar.gz"
        assert result.format == "TAR.GZ"
        assert result.stats.compressed_size < result.stats.original_size

        extracted = decompress_tar_gz(result.data)
        assert extracted.format == "TAR.GZ"
        assert len(extracted.entries) == 2
        extracted_map = {e.filename: e.data for e in extracted.entries}
        assert extracted_map["folder_a/satu.txt"] == files[0][1]
        assert extracted_map["folder_b/dua.txt"] == files[1][1]

    def test_unified_archive_helpers(self):
        files = [("a.txt", b"hello " * 50)]
        res_zip = compress_archive(files, fmt="zip")
        ext_zip = decompress_archive(res_zip.data, filename=res_zip.output_filename)
        assert ext_zip.entries[0].data == files[0][1]

        res_tgz = compress_archive(files, fmt="tar.gz")
        ext_tgz = decompress_archive(res_tgz.data, filename=res_tgz.output_filename)
        assert ext_tgz.entries[0].data == files[0][1]

        res_gz = compress_archive(files, fmt="gzip")
        ext_gz = decompress_archive(res_gz.data, filename=res_gz.output_filename)
        assert ext_gz.entries[0].data == files[0][1]

    def test_gzip_multi_file_rejected(self):
        with pytest.raises(ValueError):
            compress_archive([("a.txt", b"1"), ("b.txt", b"2")], fmt="gzip")

    def test_zip_slip_path_traversal_rejected(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("../../evil.txt", b"malicious")
        with pytest.raises(ValueError, match="Path tidak aman"):
            decompress_zip(buf.getvalue())

    def test_invalid_archive_bytes_raise_value_error(self):
        with pytest.raises(ValueError):
            decompress_zip(b"not a zip")
        with pytest.raises(ValueError):
            decompress_gzip(b"not a gzip")
        with pytest.raises(ValueError):
            decompress_tar_gz(b"not a tar.gz")


class TestImageCompression:
    @pytest.mark.parametrize("target_fmt", ["JPEG", "PNG", "WEBP"])
    def test_compress_image_formats_valid(self, target_fmt):
        src_bytes = _make_sample_image("PNG", size=(300, 200), mode="RGBA")
        result = compress_image(
            src_bytes,
            quality=60,
            output_format=target_fmt,
            filename="foto_uji.png",
        )
        assert result.format == target_fmt
        assert len(result.data) > 0
        with Image.open(io.BytesIO(result.data)) as out_img:
            assert out_img.size == (300, 200)
            assert out_img.format == target_fmt

    def test_image_quality_affects_jpeg_size(self):
        src_bytes = _make_sample_image("PNG", size=(400, 300), mode="RGB")
        low_q = compress_image(src_bytes, quality=15, output_format="JPEG", filename="sample.png")
        high_q = compress_image(src_bytes, quality=95, output_format="JPEG", filename="sample.png")
        assert len(low_q.data) < len(high_q.data)

    def test_image_quality_bounds_validation(self):
        src_bytes = _make_sample_image("PNG")
        with pytest.raises(ValueError):
            compress_image(src_bytes, quality=5)
        with pytest.raises(ValueError):
            compress_image(src_bytes, quality=99)

    def test_invalid_image_raises_value_error(self):
        with pytest.raises(ValueError):
            compress_image(b"bukan file gambar", quality=75, filename="rusak.jpg")


class TestPdfCompression:
    def test_compress_pdf_valid(self):
        pdf_bytes = _make_sample_pdf(with_image=True)
        result = compress_pdf(
            pdf_bytes,
            compress_images=True,
            image_quality=50,
            filename="dokumen_uji.pdf",
        )
        assert result.format == "PDF"
        assert result.output_filename == "dokumen_uji_compressed.pdf"
        assert result.data.startswith(b"%PDF")
        assert result.details["page_count"] == 2
        assert result.stats.original_size == len(pdf_bytes)
        assert result.stats.compressed_size == len(result.data)

    def test_invalid_pdf_raises_value_error(self):
        with pytest.raises(ValueError):
            compress_pdf(b"bukan pdf", filename="rusak.pdf")
