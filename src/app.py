"""Antarmuka web lokal (Streamlit) untuk aplikasi kompresi dan dekompresi file."""

from __future__ import annotations

import os
import sys
from datetime import datetime
from typing import Any

import streamlit as st

# Pastikan root proyek berada di sys.path agar import 'src.compressor' selalu berhasil
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.compressor import (  # noqa: E402
    CompressionStats,
    calculate_compression_stats,
    compress_archive,
    compress_image,
    compress_pdf,
    compress_zip,
    decompress_archive,
    detect_archive_format,
    format_size,
)

st.set_page_config(
    page_title="File Compressor & Extractor",
    page_icon="🗜️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    div[data-testid="stMetric"] {
        background-color: rgba(128, 128, 128, 0.08);
        border: 1px solid rgba(128, 128, 128, 0.18);
        border-radius: 10px;
        padding: 0.75rem 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _init_session_state() -> None:
    if "history" not in st.session_state:
        st.session_state["history"] = []
    if "archive_result" not in st.session_state:
        st.session_state["archive_result"] = None
    if "extract_result" not in st.session_state:
        st.session_state["extract_result"] = None
    if "image_results" not in st.session_state:
        st.session_state["image_results"] = None
    if "pdf_results" not in st.session_state:
        st.session_state["pdf_results"] = None


def _add_history(
    operation: str,
    target_name: str,
    fmt: str,
    stats: CompressionStats,
    file_count: int = 1,
) -> None:
    st.session_state["history"].insert(
        0,
        {
            "Waktu": datetime.now().strftime("%H:%M:%S"),
            "Operasi": operation,
            "Nama File / Arsip": target_name,
            "Jumlah File": file_count,
            "Format": fmt,
            "Ukuran Awal": format_size(stats.original_size),
            "Ukuran Akhir": format_size(stats.compressed_size),
            "Penghematan (%)": f"{stats.savings_percent:.2f}%",
            "Rasio": f"{stats.compression_ratio:.2f}x",
            "_original_bytes": stats.original_size,
            "_compressed_bytes": stats.compressed_size,
        },
    )


def _render_stats_metrics(stats: CompressionStats) -> None:
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Ukuran Awal", format_size(stats.original_size))
    col2.metric("Ukuran Akhir", format_size(stats.compressed_size))
    delta_label = f"{format_size(stats.saved_bytes)} dihemat" if stats.saved_bytes >= 0 else f"+{format_size(abs(stats.saved_bytes))} bertambah"
    col3.metric("Penghematan", f"{stats.savings_percent:.2f}%", delta=delta_label)
    col4.metric("Rasio Kompresi", f"{stats.compression_ratio:.2f}x")


def _render_sidebar() -> None:
    with st.sidebar:
        st.title("🗜️ Compressor UAS")
        st.caption("Aplikasi Kompresi & Dekompresi File Lokal")
        st.divider()

        history: list[dict[str, Any]] = st.session_state.get("history", [])
        st.subheader("📊 Ringkasan Sesi")
        total_ops = len(history)
        total_orig = sum(item["_original_bytes"] for item in history)
        total_comp = sum(item["_compressed_bytes"] for item in history)
        session_stats = calculate_compression_stats(total_orig, total_comp)

        st.metric("Total Operasi", total_ops)
        st.metric("Total Data Diproses", format_size(total_orig))
        st.metric(
            "Rata-rata Penghematan",
            f"{session_stats.savings_percent:.2f}%",
            delta=format_size(session_stats.saved_bytes) if total_orig > 0 else None,
        )

        st.divider()
        st.subheader("📌 Format Didukung")
        st.markdown(
            """
            - **Arsip:** `ZIP`, `GZIP (.gz)`, `TAR.GZ`
            - **Gambar:** `JPG/JPEG`, `PNG`, `WEBP` (`10%–95%`)
            - **Dokumen:** `PDF` (Stream & Gambar)
            """
        )


def _render_archive_compression_tab() -> None:
    st.subheader("Kompresi Multi-File & Folder ke Arsip")
    st.write(
        "Seret dan lepas (*drag & drop*) beberapa file sekaligus atau pilih satu folder untuk dikompresi ke format **ZIP**, **TAR.GZ**, atau **GZIP**."
    )

    upload_mode = st.radio(
        "Mode Input",
        options=["Multi-File (Drag & Drop)", "Folder / Direktori"],
        horizontal=True,
        key="archive_upload_mode",
    )

    uploaded_files = None
    if upload_mode == "Folder / Direktori":
        try:
            uploaded_files = st.file_uploader(
                "Pilih folder untuk dikompresi",
                accept_multiple_files="directory",
                key="archive_dir_uploader",
            )
        except Exception:
            st.warning(
                "Versi Streamlit saat ini tidak mendukung pemilihan direktori langsung; beralih ke upload multi-file."
            )
            uploaded_files = st.file_uploader(
                "Pilih atau drag-and-drop file",
                accept_multiple_files=True,
                key="archive_dir_fallback_uploader",
            )
    else:
        uploaded_files = st.file_uploader(
            "Drag & drop satu atau banyak file di sini",
            accept_multiple_files=True,
            key="archive_multi_uploader",
        )

    col_fmt, col_lvl, col_name = st.columns([1.2, 1.3, 1.5])
    with col_fmt:
        fmt_choice = st.selectbox(
            "Format Output",
            options=["ZIP", "TAR.GZ", "GZIP"],
            index=0,
        )
    with col_lvl:
        compresslevel = st.slider(
            "Level Kompresi Deflate",
            min_value=1,
            max_value=9,
            value=6,
            help="Level 1 paling cepat; Level 9 menghasilkan rasio kompresi tertinggi.",
        )
    with col_name:
        default_ext = ".zip" if fmt_choice == "ZIP" else (".tar.gz" if fmt_choice == "TAR.GZ" else ".gz")
        default_name = (
            f"{uploaded_files[0].name}.gz"
            if (fmt_choice == "GZIP" and uploaded_files and len(uploaded_files) == 1)
            else f"arsip_terkompresi{default_ext}"
        )
        output_name = st.text_input("Nama File Output", value=default_name)

    if uploaded_files:
        total_input_size = sum(f.size for f in uploaded_files)
        st.info(
            f"Terpilih **{len(uploaded_files)} file** dengan total ukuran **{format_size(total_input_size)}**."
        )

        with st.expander("Lihat daftar file terpilih", expanded=False):
            preview_rows = [
                {"Nama / Path": f.name, "Ukuran": format_size(f.size)} for f in uploaded_files
            ]
            st.dataframe(preview_rows, width="stretch", hide_index=True)

        if st.button("🚀 Kompresi Sekarang", type="primary", key="btn_compress_archive"):
            file_pairs = [(f.name, f.getvalue()) for f in uploaded_files]
            try:
                with st.spinner("Sedang mengompresi file..."):
                    result = compress_archive(
                        file_pairs,
                        fmt=fmt_choice.lower(),
                        compresslevel=compresslevel,
                        output_filename=output_name.strip() or None,
                    )
                st.session_state["archive_result"] = result
                _add_history(
                    operation="Kompresi Arsip",
                    target_name=result.output_filename,
                    fmt=result.format,
                    stats=result.stats,
                    file_count=len(file_pairs),
                )
            except Exception as exc:
                st.error(f"Gagal mengompresi arsip: {exc}")

    result = st.session_state.get("archive_result")
    if result is not None:
        st.success(f"Kompresi selesai: **{result.output_filename}**")
        _render_stats_metrics(result.stats)
        mime_map = {
            "ZIP": "application/zip",
            "GZIP": "application/gzip",
            "TAR.GZ": "application/gzip",
        }
        st.download_button(
            label=f"⬇️ Download {result.output_filename}",
            data=result.data,
            file_name=result.output_filename,
            mime=mime_map.get(result.format, "application/octet-stream"),
            type="primary",
        )


def _render_archive_extraction_tab() -> None:
    st.subheader("Ekstraksi (Dekompresi) Arsip")
    st.write("Unggah file arsip `.zip`, `.gz`, `.tar.gz`, atau `.tgz` untuk mengekstrak seluruh isinya.")

    uploaded_archive = st.file_uploader(
        "Drag & drop file arsip di sini",
        type=["zip", "gz", "tgz"],
        accept_multiple_files=False,
        key="extract_uploader",
    )

    col_det, _ = st.columns([1.5, 2.5])
    with col_det:
        manual_fmt = st.selectbox(
            "Format Arsip",
            options=["Deteksi Otomatis", "ZIP", "TAR.GZ", "GZIP"],
            index=0,
        )

    if uploaded_archive is not None:
        st.info(
            f"Arsip dipilih: **{uploaded_archive.name}** ({format_size(uploaded_archive.size)})"
        )
        if st.button("📂 Ekstrak Arsip", type="primary", key="btn_extract_archive"):
            try:
                fmt_arg = None if manual_fmt == "Deteksi Otomatis" else manual_fmt.lower()
                if fmt_arg is None:
                    detect_archive_format(uploaded_archive.name)
                with st.spinner("Sedang mengekstrak arsip..."):
                    extracted = decompress_archive(
                        uploaded_archive.getvalue(),
                        fmt=fmt_arg,
                        filename=uploaded_archive.name,
                    )
                st.session_state["extract_result"] = (uploaded_archive.name, extracted)
                _add_history(
                    operation="Ekstraksi Arsip",
                    target_name=uploaded_archive.name,
                    fmt=extracted.format,
                    stats=extracted.stats,
                    file_count=len(extracted.entries),
                )
            except Exception as exc:
                st.error(f"Gagal mengekstrak arsip: {exc}")

    extract_state = st.session_state.get("extract_result")
    if extract_state is not None:
        archive_name, extracted = extract_state
        st.success(
            f"Berhasil mengekstrak **{len(extracted.entries)} file** dari **{archive_name}** (Format: {extracted.format})."
        )
        col1, col2, col3 = st.columns(3)
        col1.metric("Ukuran Arsip", format_size(extracted.archive_size))
        col2.metric("Total Ukuran Terbuka", format_size(extracted.extracted_total_size))
        col3.metric("Jumlah File", len(extracted.entries))

        if len(extracted.entries) > 1:
            zip_bundle = compress_zip(
                [(e.filename, e.data) for e in extracted.entries],
                compresslevel=6,
                output_filename="hasil_ekstraksi.zip",
            )
            st.download_button(
                label="⬇️ Download Semua File Hasil Ekstraksi (.zip)",
                data=zip_bundle.data,
                file_name=zip_bundle.output_filename,
                mime="application/zip",
                type="primary",
            )

        st.markdown("#### Daftar File Hasil Ekstraksi")
        for idx, entry in enumerate(extracted.entries):
            c1, c2, c3 = st.columns([3, 1.2, 1.3])
            c1.write(f"`{entry.filename}`")
            c2.write(format_size(entry.size))
            c3.download_button(
                label="Download",
                data=entry.data,
                file_name=os.path.basename(entry.filename) or f"file_{idx}",
                mime="application/octet-stream",
                key=f"dl_extracted_{idx}_{entry.filename}",
            )


def _render_image_compression_tab() -> None:
    st.subheader("Kompresi Gambar (JPG / PNG / WEBP)")
    st.write(
        "Unggah satu atau banyak gambar sekaligus, lalu atur tingkat kualitas (**10% – 95%**) dan format output."
    )

    uploaded_images = st.file_uploader(
        "Drag & drop gambar JPG, JPEG, PNG, atau WEBP",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
        key="image_uploader",
    )

    col_q, col_fmt = st.columns([2, 1.5])
    with col_q:
        quality = st.slider(
            "Kualitas Kompresi (%)",
            min_value=10,
            max_value=95,
            value=75,
            step=5,
            help="Nilai lebih kecil menghasilkan ukuran lebih ringan; nilai lebih tinggi menjaga ketajaman visual.",
        )
    with col_fmt:
        target_fmt_choice = st.selectbox(
            "Format Output Gambar",
            options=["Pertahankan Format Asli", "JPEG", "PNG", "WEBP"],
            index=0,
        )

    if uploaded_images:
        if st.button("🖼️ Kompresi Gambar", type="primary", key="btn_compress_images"):
            results = []
            errors = []
            target_fmt = None if target_fmt_choice == "Pertahankan Format Asli" else target_fmt_choice
            with st.spinner("Mengompresi gambar..."):
                for img_file in uploaded_images:
                    raw_bytes = img_file.getvalue()
                    try:
                        res = compress_image(
                            raw_bytes,
                            quality=quality,
                            output_format=target_fmt,
                            filename=img_file.name,
                        )
                        results.append((img_file.name, raw_bytes, res))
                        _add_history(
                            operation="Kompresi Gambar",
                            target_name=res.output_filename,
                            fmt=res.format,
                            stats=res.stats,
                            file_count=1,
                        )
                    except Exception as exc:
                        errors.append(f"{img_file.name}: {exc}")

            if errors:
                for err in errors:
                    st.error(err)
            st.session_state["image_results"] = results

    image_results = st.session_state.get("image_results")
    if image_results:
        total_orig = sum(r[2].stats.original_size for r in image_results)
        total_comp = sum(r[2].stats.compressed_size for r in image_results)
        agg_stats = calculate_compression_stats(total_orig, total_comp)
        st.success(f"Selesai mengompresi **{len(image_results)} gambar**.")
        _render_stats_metrics(agg_stats)

        if len(image_results) > 1:
            bundle = compress_zip(
                [(r[2].output_filename, r[2].data) for r in image_results],
                compresslevel=6,
                output_filename="gambar_terkompresi.zip",
            )
            st.download_button(
                label="⬇️ Download Semua Gambar (.zip)",
                data=bundle.data,
                file_name=bundle.output_filename,
                mime="application/zip",
                type="primary",
            )

        for idx, (orig_name, orig_bytes, res) in enumerate(image_results):
            with st.expander(
                f"{orig_name} → {res.output_filename} | Penghematan: {res.stats.savings_percent:.2f}% ({format_size(res.stats.original_size)} → {format_size(res.stats.compressed_size)})",
                expanded=(idx == 0),
            ):
                _render_stats_metrics(res.stats)
                st.caption(
                    f"Dimensi: `{res.details.get('dimensions')}` | Kualitas: `{res.details.get('quality')}%` | Mode: `{res.details.get('mode')}`"
                )
                prev_col1, prev_col2 = st.columns(2)
                prev_col1.image(orig_bytes, caption=f"Sebelum ({format_size(res.stats.original_size)})", width="stretch")
                prev_col2.image(res.data, caption=f"Sesudah ({format_size(res.stats.compressed_size)})", width="stretch")
                st.download_button(
                    label=f"⬇️ Download {res.output_filename}",
                    data=res.data,
                    file_name=res.output_filename,
                    mime=f"image/{res.format.lower()}",
                    key=f"dl_img_{idx}_{res.output_filename}",
                )


def _render_pdf_compression_tab() -> None:
    st.subheader("Kompresi Dokumen PDF")
    st.write(
        "Mengompresi content stream PDF, menghapus objek duplikat, dan mengoptimalkan gambar di dalam dokumen."
    )

    uploaded_pdfs = st.file_uploader(
        "Drag & drop satu atau banyak file PDF",
        type=["pdf"],
        accept_multiple_files=True,
        key="pdf_uploader",
    )

    col_opt, col_q = st.columns([1.5, 2])
    with col_opt:
        optimize_images = st.checkbox(
            "Kompresi gambar tertanam di PDF",
            value=True,
        )
    with col_q:
        pdf_img_quality = st.slider(
            "Kualitas Gambar PDF (%)",
            min_value=10,
            max_value=95,
            value=75,
            step=5,
            disabled=not optimize_images,
        )

    if uploaded_pdfs:
        if st.button("📄 Kompresi PDF", type="primary", key="btn_compress_pdf"):
            results = []
            with st.spinner("Mengompresi dokumen PDF..."):
                for pdf_file in uploaded_pdfs:
                    try:
                        res = compress_pdf(
                            pdf_file.getvalue(),
                            compress_images=optimize_images,
                            image_quality=pdf_img_quality,
                            filename=pdf_file.name,
                        )
                        results.append((pdf_file.name, res))
                        _add_history(
                            operation="Kompresi PDF",
                            target_name=res.output_filename,
                            fmt="PDF",
                            stats=res.stats,
                            file_count=1,
                        )
                    except Exception as exc:
                        st.error(f"Gagal memproses {pdf_file.name}: {exc}")
            st.session_state["pdf_results"] = results

    pdf_results = st.session_state.get("pdf_results")
    if pdf_results:
        total_orig = sum(r[1].stats.original_size for r in pdf_results)
        total_comp = sum(r[1].stats.compressed_size for r in pdf_results)
        agg_stats = calculate_compression_stats(total_orig, total_comp)
        st.success(f"Selesai memproses **{len(pdf_results)} dokumen PDF**.")
        _render_stats_metrics(agg_stats)

        if len(pdf_results) > 1:
            bundle = compress_zip(
                [(r[1].output_filename, r[1].data) for r in pdf_results],
                compresslevel=6,
                output_filename="pdf_terkompresi.zip",
            )
            st.download_button(
                label="⬇️ Download Semua PDF (.zip)",
                data=bundle.data,
                file_name=bundle.output_filename,
                mime="application/zip",
                type="primary",
            )

        for idx, (orig_name, res) in enumerate(pdf_results):
            with st.expander(
                f"{orig_name} → {res.output_filename} | Penghematan: {res.stats.savings_percent:.2f}%",
                expanded=True,
            ):
                _render_stats_metrics(res.stats)
                st.caption(
                    f"Halaman: `{res.details.get('page_count')}` | Gambar dioptimalkan: `{res.details.get('compressed_images')}`"
                )
                st.download_button(
                    label=f"⬇️ Download {res.output_filename}",
                    data=res.data,
                    file_name=res.output_filename,
                    mime="application/pdf",
                    key=f"dl_pdf_{idx}_{res.output_filename}",
                )


def _render_history_tab() -> None:
    st.subheader("Riwayat Kompresi & Ekstraksi (Sesi Saat Ini)")
    history: list[dict[str, Any]] = st.session_state.get("history", [])
    if not history:
        st.info("Belum ada operasi kompresi atau ekstraksi pada sesi ini.")
        return

    col_info, col_btn = st.columns([3, 1])
    col_info.write(f"Menampilkan **{len(history)}** aktivitas terakhir dalam sesi ini.")
    if col_btn.button("🗑️ Bersihkan Riwayat", key="btn_clear_history"):
        st.session_state["history"] = []
        st.rerun()

    display_rows = [
        {k: v for k, v in row.items() if not k.startswith("_")} for row in history
    ]
    st.dataframe(display_rows, width="stretch", hide_index=True)


def main() -> None:
    _init_session_state()
    _render_sidebar()

    st.title("🗜️ Aplikasi Kompresi & Dekompresi File")
    st.caption(
        "Kompresi arsip (ZIP, GZIP, TAR.GZ), ekstraksi arsip, optimasi gambar (JPG/PNG/WEBP), dan kompresi dokumen PDF berbasis web lokal."
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "📦 Kompresi Arsip",
            "📂 Ekstraksi Arsip",
            "🖼️ Kompresi Gambar",
            "📄 Kompresi PDF",
            "🕘 Riwayat Sesi",
        ]
    )

    with tab1:
        _render_archive_compression_tab()
    with tab2:
        _render_archive_extraction_tab()
    with tab3:
        _render_image_compression_tab()
    with tab4:
        _render_pdf_compression_tab()
    with tab5:
        _render_history_tab()


if __name__ == "__main__":
    main()
