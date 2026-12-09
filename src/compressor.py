"""Modul logika kompresi dan dekompresi file.

Mendukung:
1. Kompresi & ekstraksi arsip: ZIP, GZIP, TAR.GZ
2. Kompresi gambar: JPG/JPEG, PNG, WEBP dengan pengaturan kualitas 10% - 95%
3. Kompresi PDF: kompresi content stream, deduplikasi objek, dan optimasi gambar internal
4. Kalkulasi statistik ukuran awal, ukuran akhir, penghematan (%), dan compression ratio
"""

from __future__ import annotations

import gzip
import io
import os
import posixpath
import struct
import tarfile
import zipfile
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any, Sequence

from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

SUPPORTED_ARCHIVE_FORMATS = ("zip", "gzip", "tar.gz")
SUPPORTED_IMAGE_FORMATS = ("JPEG", "PNG", "WEBP")
MIN_QUALITY = 10
MAX_QUALITY = 95


@dataclass(frozen=True)
class CompressionStats:
    """Statistik hasil kompresi atau perbandingan arsip."""

    original_size: int
    compressed_size: int
    saved_bytes: int
    savings_percent: float
    compression_ratio: float


@dataclass(frozen=True)
class ArchiveEntry:
    """Representasi satu file hasil ekstraksi arsip."""

    filename: str
    data: bytes
    size: int


@dataclass(frozen=True)
class CompressionResult:
    """Hasil operasi kompresi."""

    data: bytes
    output_filename: str
    format: str
    stats: CompressionStats
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExtractionResult:
    """Hasil operasi ekstraksi/dekompresi arsip."""

    entries: list[ArchiveEntry]
    format: str
    archive_size: int
    extracted_total_size: int
    stats: CompressionStats


def calculate_compression_stats(
    original_size: int,
    compressed_size: int,
) -> CompressionStats:
    """Menghitung metrik ukuran awal, ukuran akhir, penghematan, dan rasio kompresi.

    Rumus:
    - saved_bytes = original_size - compressed_size
    - savings_percent = ((original_size - compressed_size) / original_size) * 100
    - compression_ratio = original_size / compressed_size
    """
    if original_size < 0 or compressed_size < 0:
        raise ValueError("Ukuran file tidak boleh bernilai negatif.")

    saved_bytes = original_size - compressed_size
    if original_size == 0:
        savings_percent = 0.0
    else:
        savings_percent = (saved_bytes / original_size) * 100.0

    if compressed_size == 0:
        compression_ratio = 0.0
    else:
        compression_ratio = original_size / compressed_size

    return CompressionStats(
        original_size=original_size,
        compressed_size=compressed_size,
        saved_bytes=saved_bytes,
        savings_percent=round(savings_percent, 2),
        compression_ratio=round(compression_ratio, 2),
    )


def format_size(size_bytes: int) -> str:
    """Mengonversi ukuran dalam byte menjadi string yang mudah dibaca."""
    negative = size_bytes < 0
    value = float(abs(size_bytes))
    units = ("B", "KB", "MB", "GB", "TB")
    unit_idx = 0
    while value >= 1024.0 and unit_idx < len(units) - 1:
        value /= 1024.0
        unit_idx += 1
    prefix = "-" if negative else ""
    if unit_idx == 0:
        return f"{prefix}{int(value)} B"
    return f"{prefix}{value:.2f} {units[unit_idx]}"


def _normalize_member_name(name: str) -> str:
    """Menormalisasi path anggota arsip ke format POSIX relatif yang aman."""
    cleaned = name.replace("\\", "/").strip()
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    cleaned = cleaned.lstrip("/")
    return posixpath.normpath(cleaned) if cleaned else ""


def _is_safe_member_name(name: str) -> bool:
    """Memastikan path anggota arsip bebas dari path traversal (Zip/Tar Slip)."""
    if not name:
        return False
    posix_name = name.replace("\\", "/")
    if posix_name.startswith("/") or ":" in posix_name.split("/")[0]:
        return False
    normalized = posixpath.normpath(posix_name)
    if normalized in ("", ".", "..") or normalized.startswith("../"):
        return False
    parts = [part for part in normalized.split("/") if part]
    return ".." not in parts


def _validate_files_input(files: Sequence[tuple[str, bytes]]) -> list[tuple[str, bytes]]:
    """Memvalidasi daftar pasangan (nama_file, bytes_data)."""
    if not files:
        raise ValueError("Minimal satu file harus disediakan untuk dikompresi.")

    normalized_files: list[tuple[str, bytes]] = []
    seen_names: dict[str, int] = {}

    for raw_name, data in files:
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError(f"Data untuk '{raw_name}' harus bertipe bytes.")
        norm_name = _normalize_member_name(raw_name)
        if not _is_safe_member_name(norm_name):
            raise ValueError(f"Nama file atau path tidak valid: '{raw_name}'.")

        # Hindari duplikasi nama file persis sama di dalam arsip
        if norm_name in seen_names:
            seen_names[norm_name] += 1
            stem, ext = os.path.splitext(norm_name)
            norm_name = f"{stem}_{seen_names[norm_name]}{ext}"
        else:
            seen_names[norm_name] = 0

        normalized_files.append((norm_name, bytes(data)))

    return normalized_files


def _validate_compress_level(compresslevel: int, min_level: int = 0, max_level: int = 9) -> None:
    if not (min_level <= compresslevel <= max_level):
        raise ValueError(
            f"Level kompresi harus berada di antara {min_level} dan {max_level}."
        )


def _validate_quality(quality: int) -> None:
    if not (MIN_QUALITY <= quality <= MAX_QUALITY):
        raise ValueError(
            f"Kualitas kompresi harus berada di antara {MIN_QUALITY}% dan {MAX_QUALITY}%."
        )


def compress_zip(
    files: Sequence[tuple[str, bytes]],
    compresslevel: int = 6,
    output_filename: str = "compressed.zip",
) -> CompressionResult:
    """Mengompresi satu atau beberapa file/folder menjadi arsip ZIP (Deflate)."""
    _validate_compress_level(compresslevel, 0, 9)
    validated = _validate_files_input(files)
    original_size = sum(len(data) for _, data in validated)

    buffer = io.BytesIO()
    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=compresslevel,
    ) as zf:
        for rel_path, data in validated:
            zf.writestr(rel_path, data)

    compressed_bytes = buffer.getvalue()
    stats = calculate_compression_stats(original_size, len(compressed_bytes))
    final_name = output_filename if output_filename.lower().endswith(".zip") else f"{output_filename}.zip"

    return CompressionResult(
        data=compressed_bytes,
        output_filename=final_name,
        format="ZIP",
        stats=stats,
        details={"file_count": len(validated), "compresslevel": compresslevel},
    )


def decompress_zip(archive_bytes: bytes) -> ExtractionResult:
    """Mengekstrak seluruh file dari arsip ZIP secara aman di memori."""
    if not archive_bytes:
        raise ValueError("Data arsip ZIP kosong.")

    buffer = io.BytesIO(archive_bytes)
    try:
        with zipfile.ZipFile(buffer, mode="r") as zf:
            entries: list[ArchiveEntry] = []
            for info in zf.infolist():
                if info.is_dir():
                    continue
                if not _is_safe_member_name(info.filename):
                    raise ValueError(f"Path tidak aman di dalam arsip ZIP: '{info.filename}'.")
                norm_name = _normalize_member_name(info.filename)
                data = zf.read(info.filename)
                entries.append(ArchiveEntry(filename=norm_name, data=data, size=len(data)))
    except zipfile.BadZipFile as exc:
        raise ValueError("File ZIP tidak valid atau rusak.") from exc

    extracted_total = sum(entry.size for entry in entries)
    stats = calculate_compression_stats(extracted_total, len(archive_bytes))
    return ExtractionResult(
        entries=entries,
        format="ZIP",
        archive_size=len(archive_bytes),
        extracted_total_size=extracted_total,
        stats=stats,
    )


def compress_gzip(
    data: bytes,
    original_filename: str = "file",
    compresslevel: int = 6,
    output_filename: str | None = None,
) -> CompressionResult:
    """Mengompresi satu file menjadi format GZIP (.gz)."""
    if not isinstance(data, (bytes, bytearray)):
        raise TypeError("Data input untuk GZIP harus bertipe bytes.")
    _validate_compress_level(compresslevel, 0, 9)

    raw_bytes = bytes(data)
    safe_name = PurePosixPath(_normalize_member_name(original_filename) or "file").name
    buffer = io.BytesIO()
    with gzip.GzipFile(
        filename=safe_name,
        mode="wb",
        fileobj=buffer,
        compresslevel=compresslevel,
    ) as gz:
        gz.write(raw_bytes)

    compressed_bytes = buffer.getvalue()
    stats = calculate_compression_stats(len(raw_bytes), len(compressed_bytes))
    if output_filename:
        final_name = (
            output_filename
            if output_filename.lower().endswith(".gz")
            else f"{output_filename}.gz"
        )
    else:
        final_name = f"{safe_name}.gz"

    return CompressionResult(
        data=compressed_bytes,
        output_filename=final_name,
        format="GZIP",
        stats=stats,
        details={"file_count": 1, "compresslevel": compresslevel},
    )


def _extract_gzip_fname(gz_bytes: bytes) -> str | None:
    """Membaca field FNAME dari header GZIP (RFC 1952) jika tersedia."""
    if len(gz_bytes) < 10:
        return None
    id1, id2, cm, flg = struct.unpack("<BBBB", gz_bytes[:4])
    if id1 != 0x1F or id2 != 0x8B or cm != 8:
        return None

    pos = 10
    if flg & 0x04:  # FEXTRA
        if pos + 2 > len(gz_bytes):
            return None
        xlen = struct.unpack("<H", gz_bytes[pos : pos + 2])[0]
        pos += 2 + xlen

    if flg & 0x08:  # FNAME
        end = gz_bytes.find(b"\x00", pos)
        if end != -1:
            raw_name = gz_bytes[pos:end].decode("latin-1", errors="ignore").strip()
            norm_name = _normalize_member_name(raw_name)
            if _is_safe_member_name(norm_name):
                return PurePosixPath(norm_name).name
    return None


def decompress_gzip(
    archive_bytes: bytes,
    fallback_name: str = "extracted_file",
) -> ExtractionResult:
    """Mendekompresi file format GZIP (.gz)."""
    if not archive_bytes:
        raise ValueError("Data arsip GZIP kosong.")

    try:
        decompressed = gzip.decompress(archive_bytes)
    except (OSError, EOFError, gzip.BadGzipFile) as exc:
        raise ValueError("File GZIP tidak valid atau rusak.") from exc

    detected_name = _extract_gzip_fname(archive_bytes)
    if not detected_name:
        cleaned_fallback = _normalize_member_name(fallback_name) or "extracted_file"
        if cleaned_fallback.lower().endswith(".gz"):
            cleaned_fallback = cleaned_fallback[:-3] or "extracted_file"
        detected_name = PurePosixPath(cleaned_fallback).name

    entry = ArchiveEntry(filename=detected_name, data=decompressed, size=len(decompressed))
    stats = calculate_compression_stats(entry.size, len(archive_bytes))
    return ExtractionResult(
        entries=[entry],
        format="GZIP",
        archive_size=len(archive_bytes),
        extracted_total_size=entry.size,
        stats=stats,
    )


def compress_tar_gz(
    files: Sequence[tuple[str, bytes]],
    compresslevel: int = 6,
    output_filename: str = "compressed.tar.gz",
) -> CompressionResult:
    """Mengompresi satu atau beberapa file/folder menjadi arsip TAR.GZ."""
    _validate_compress_level(compresslevel, 0, 9)
    validated = _validate_files_input(files)
    original_size = sum(len(data) for _, data in validated)

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz", compresslevel=compresslevel) as tf:
        for rel_path, data in validated:
            info = tarfile.TarInfo(name=rel_path)
            info.size = len(data)
            info.mode = 0o644
            tf.addfile(info, io.BytesIO(data))

    compressed_bytes = buffer.getvalue()
    stats = calculate_compression_stats(original_size, len(compressed_bytes))
    lower_name = output_filename.lower()
    if lower_name.endswith(".tar.gz") or lower_name.endswith(".tgz"):
        final_name = output_filename
    else:
        final_name = f"{output_filename}.tar.gz"

    return CompressionResult(
        data=compressed_bytes,
        output_filename=final_name,
        format="TAR.GZ",
        stats=stats,
        details={"file_count": len(validated), "compresslevel": compresslevel},
    )


def decompress_tar_gz(archive_bytes: bytes) -> ExtractionResult:
    """Mengekstrak seluruh file dari arsip TAR.GZ secara aman di memori."""
    if not archive_bytes:
        raise ValueError("Data arsip TAR.GZ kosong.")

    buffer = io.BytesIO(archive_bytes)
    entries: list[ArchiveEntry] = []
    try:
        with tarfile.open(fileobj=buffer, mode="r:gz") as tf:
            for member in tf.getmembers():
                if not member.isfile():
                    continue
                if not _is_safe_member_name(member.name):
                    raise ValueError(
                        f"Path tidak aman di dalam arsip TAR.GZ: '{member.name}'."
                    )
                extracted_file = tf.extractfile(member)
                if extracted_file is None:
                    continue
                data = extracted_file.read()
                norm_name = _normalize_member_name(member.name)
                entries.append(ArchiveEntry(filename=norm_name, data=data, size=len(data)))
    except (tarfile.TarError, EOFError, OSError) as exc:
        raise ValueError("File TAR.GZ tidak valid atau rusak.") from exc

    extracted_total = sum(entry.size for entry in entries)
    stats = calculate_compression_stats(extracted_total, len(archive_bytes))
    return ExtractionResult(
        entries=entries,
        format="TAR.GZ",
        archive_size=len(archive_bytes),
        extracted_total_size=extracted_total,
        stats=stats,
    )


def detect_archive_format(filename: str) -> str:
    """Mendeteksi format arsip berdasarkan ekstensi nama file."""
    lower = filename.lower().strip()
    if lower.endswith(".tar.gz") or lower.endswith(".tgz"):
        return "tar.gz"
    if lower.endswith(".zip"):
        return "zip"
    if lower.endswith(".gz"):
        return "gzip"
    raise ValueError(f"Format arsip tidak dikenali dari nama file: '{filename}'.")


def compress_archive(
    files: Sequence[tuple[str, bytes]],
    fmt: str,
    compresslevel: int = 6,
    output_filename: str | None = None,
) -> CompressionResult:
    """Antarmuka terpadu untuk mengompresi file ke ZIP, GZIP, atau TAR.GZ."""
    normalized_fmt = fmt.lower().strip()
    if normalized_fmt == "zip":
        return compress_zip(
            files,
            compresslevel=compresslevel,
            output_filename=output_filename or "compressed.zip",
        )
    if normalized_fmt in ("tar.gz", "tgz"):
        return compress_tar_gz(
            files,
            compresslevel=compresslevel,
            output_filename=output_filename or "compressed.tar.gz",
        )
    if normalized_fmt in ("gzip", "gz"):
        if len(files) != 1:
            raise ValueError(
                "Format GZIP hanya mendukung kompresi 1 file. Gunakan ZIP atau TAR.GZ untuk multi-file atau folder."
            )
        name, data = files[0]
        return compress_gzip(
            data,
            original_filename=name,
            compresslevel=compresslevel,
            output_filename=output_filename,
        )
    raise ValueError(f"Format kompresi arsip tidak didukung: '{fmt}'.")


def decompress_archive(
    archive_bytes: bytes,
    fmt: str | None = None,
    filename: str = "",
) -> ExtractionResult:
    """Antarmuka terpadu untuk mengekstrak arsip ZIP, GZIP, atau TAR.GZ."""
    resolved_fmt = fmt.lower().strip() if fmt else detect_archive_format(filename)
    if resolved_fmt == "zip":
        return decompress_zip(archive_bytes)
    if resolved_fmt in ("tar.gz", "tgz"):
        return decompress_tar_gz(archive_bytes)
    if resolved_fmt in ("gzip", "gz"):
        fallback = filename[:-3] if filename.lower().endswith(".gz") else "extracted_file"
        return decompress_gzip(archive_bytes, fallback_name=fallback or "extracted_file")
    raise ValueError(f"Format ekstraksi arsip tidak didukung: '{resolved_fmt}'.")


def _resolve_image_format(pil_format: str | None, output_format: str | None, filename: str) -> str:
    """Menentukan format output gambar target (JPEG, PNG, atau WEBP)."""
    if output_format:
        fmt = output_format.upper().strip()
        if fmt == "JPG":
            fmt = "JPEG"
        if fmt not in SUPPORTED_IMAGE_FORMATS:
            raise ValueError(
                f"Format gambar '{output_format}' tidak didukung. Gunakan JPG, PNG, atau WEBP."
            )
        return fmt

    if pil_format:
        fmt = pil_format.upper()
        if fmt == "JPG":
            fmt = "JPEG"
        if fmt in SUPPORTED_IMAGE_FORMATS:
            return fmt

    ext = os.path.splitext(filename)[1].lower()
    ext_map = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}
    if ext in ext_map:
        return ext_map[ext]
    raise ValueError("Format gambar tidak didukung. Gunakan JPG, PNG, atau WEBP.")


def _flatten_alpha_to_white(img: Image.Image) -> Image.Image:
    """Menggabungkan channel alpha ke latar belakang putih untuk format JPEG."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.split()[3])
        return background
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def compress_image(
    image_bytes: bytes,
    quality: int = 75,
    output_format: str | None = None,
    filename: str = "image",
) -> CompressionResult:
    """Mengompresi gambar JPG/PNG/WEBP dengan kualitas 10% - 95%.

    - JPG & WEBP: kompresi lossy menggunakan parameter quality (10-95).
    - PNG: kompresi lossless Deflate (optimize=True, compress_level=9) untuk kualitas >= 85,
      serta kuantisasi warna adaptif + Deflate untuk kualitas < 85 agar penghematan lebih signifikan.
    """
    if not image_bytes:
        raise ValueError("Data gambar kosong.")
    _validate_quality(quality)

    try:
        with Image.open(io.BytesIO(image_bytes)) as opened:
            source_format = opened.format
            img = ImageOps.exif_transpose(opened)
            img.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("File bukan gambar yang valid atau rusak.") from exc

    target_fmt = _resolve_image_format(source_format, output_format, filename)
    output_buffer = io.BytesIO()
    mode_used = "lossy"

    if target_fmt == "JPEG":
        rgb_img = _flatten_alpha_to_white(img)
        rgb_img.save(
            output_buffer,
            format="JPEG",
            quality=quality,
            optimize=True,
            progressive=True,
        )
        ext = ".jpg"
    elif target_fmt == "WEBP":
        webp_img = img.convert("RGBA") if img.mode == "P" else img
        webp_img.save(
            output_buffer,
            format="WEBP",
            quality=quality,
            method=6,
        )
        ext = ".webp"
    else:  # PNG
        if quality < 85:
            colors = max(16, min(256, int(16 + (quality / 85.0) * 240)))
            quantize_src = img.convert("RGBA") if "A" in img.getbands() else img.convert("RGB")
            method = Image.Quantize.FASTOCTREE if quantize_src.mode == "RGBA" else Image.Quantize.MEDIANCUT
            quantized = quantize_src.quantize(colors=colors, method=method)
            quantized.save(
                output_buffer,
                format="PNG",
                optimize=True,
                compress_level=9,
            )
            mode_used = f"quantized-lossy ({colors} colors) + deflate"
        else:
            img.save(
                output_buffer,
                format="PNG",
                optimize=True,
                compress_level=9,
            )
            mode_used = "lossless-deflate"
        ext = ".png"

    compressed_bytes = output_buffer.getvalue()
    stats = calculate_compression_stats(len(image_bytes), len(compressed_bytes))
    base_name = os.path.splitext(os.path.basename(filename))[0] or "image"
    out_name = f"{base_name}_compressed{ext}"

    return CompressionResult(
        data=compressed_bytes,
        output_filename=out_name,
        format=target_fmt,
        stats=stats,
        details={
            "quality": quality,
            "dimensions": f"{img.width}x{img.height}",
            "mode": mode_used,
        },
    )


def compress_pdf(
    pdf_bytes: bytes,
    compress_images: bool = True,
    image_quality: int = 75,
    filename: str = "document.pdf",
) -> CompressionResult:
    """Mengompresi file PDF melalui kompresi content stream, deduplikasi objek, dan optimasi gambar."""
    if not pdf_bytes:
        raise ValueError("Data PDF kosong.")
    if compress_images:
        _validate_quality(image_quality)

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        if reader.is_encrypted:
            try:
                decrypt_status = reader.decrypt("")
                if decrypt_status == 0:
                    raise ValueError("PDF terenkripsi dengan password dan tidak dapat dikompresi.")
            except Exception as exc:
                raise ValueError("PDF terenkripsi dengan password dan tidak dapat dikompresi.") from exc
    except PdfReadError as exc:
        raise ValueError("File PDF tidak valid atau rusak.") from exc

    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)

    if reader.metadata:
        clean_meta = {
            k: str(v) for k, v in reader.metadata.items() if isinstance(k, str) and v is not None
        }
        if clean_meta:
            writer.add_metadata(clean_meta)

    compressed_image_count = 0
    for page in writer.pages:
        if compress_images:
            try:
                for image_file in page.images:
                    try:
                        with Image.open(io.BytesIO(image_file.data)) as pil_img:
                            if pil_img.mode in ("RGBA", "LA"):
                                continue
                            rgb_img = _flatten_alpha_to_white(pil_img)
                            test_buf = io.BytesIO()
                            rgb_img.save(test_buf, format="JPEG", quality=image_quality, optimize=True)
                            if test_buf.tell() < len(image_file.data):
                                test_buf.seek(0)
                                with Image.open(test_buf) as optimized_img:
                                    optimized_img.load()
                                    image_file.replace(optimized_img, quality=image_quality)
                                    compressed_image_count += 1
                    except Exception:
                        # Lewati gambar dengan color space/filter khusus agar dokumen tetap utuh
                        continue
            except Exception:
                pass

        try:
            page.compress_content_streams()
        except Exception:
            pass

    if hasattr(writer, "compress_identical_objects"):
        try:
            writer.compress_identical_objects(remove_identicals=True, remove_orphans=True)
        except Exception:
            pass

    output_buffer = io.BytesIO()
    writer.write(output_buffer)
    compressed_bytes = output_buffer.getvalue()

    stats = calculate_compression_stats(len(pdf_bytes), len(compressed_bytes))
    base_name = os.path.splitext(os.path.basename(filename))[0] or "document"
    out_name = f"{base_name}_compressed.pdf"

    return CompressionResult(
        data=compressed_bytes,
        output_filename=out_name,
        format="PDF",
        stats=stats,
        details={
            "page_count": len(writer.pages),
            "compressed_images": compressed_image_count,
            "image_quality": image_quality if compress_images else None,
        },
    )
