"""Antarmuka web sederhana untuk kompresi dan ekstraksi file."""

from __future__ import annotations

import os
import sys
from datetime import datetime
from typing import Any

import streamlit as st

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
    page_title="File Compressor",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .block-container {
        max-width: 880px;
        padding-top: 2.2rem;
        padding-bottom: 3rem;
    }
    .app-header {
        margin-bottom: 1.25rem;
        padding-bottom: 0.9rem;
        border-bottom: 1px solid #E2E8F0;
    }
    .app-title {
        font-size: 1.65rem;
        font-weight: 700;
        color: #0F172A;
        margin: 0 0 0.25rem 0;
        letter-spacing: -0.02em;
    }
    .app-subtitle {
        font-size: 0.95rem;
        color: #475569;
        margin: 0;
    }
    div[data-testid="stMetric"] {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 0.7rem 0.9rem;
    }
    div[data-testid="stMetricLabel"] {
        font-size: 0.8rem;
        color: #64748B;
    }
    div[data-testid="stMetricValue"] {
        font-size: 1.2rem;
        color: #0F172A;
    }
    .stButton > button, .stDownloadButton > button {
        border-radius: 6px;
        font-weight: 500;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _init_session_state() -> None:
    defaults: dict[str, Any] = {
        "history": [],
        "archive_result": None,
        "extract_result": None,
        "image_results": None,
        "pdf_results": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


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
            "Nama File": target_name,
            "Jumlah": file_count,
            "Format": fmt,
            "Ukuran Awal": format_size(stats.original_size),
            "Ukuran Akhir": format_size(stats.compressed_size),
            "Penghematan": f"{stats.savings_percent:.2f}%",
            "Rasio": f"{stats.compression_ratio:.2f}x",
            "_original_bytes": stats.original_size,
            "_compressed_bytes": stats.compressed_size,
        },
    )


def _render_stats(stats: CompressionStats) -> None:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Ukuran Awal", format_size(stats.original_size))
    c2.metric("Ukuran Akhir", format_size(stats.compressed_size))
    delta_text = (
        f"-{format_size(stats.saved_bytes)}"
        if stats.saved_bytes >= 0
        else f"+{format_size(abs(stats.saved_bytes))}"
    )
    c3.metric("Penghematan", f"{stats.savings_percent:.2f}%", delta=delta_text)
    c4.metric("Rasio", f"{stats.compression_ratio:.2f}x")


def _render_archive_tab() -> None:
    input_mode = st.radio(
        "Sumber file",
        options=["Pilih File", "Pilih Folder"],
        horizontal=True,
        key="archive_upload_mode",
    )

    if input_mode == "Pilih Folder":
        try:
            uploaded_files = st.file_uploader(
                "Unggah folder untuk dikompresi",
                accept_multiple_files="directory",
                key="archive_dir_uploader",
            )
        except Exception:
            uploaded_files = st.file_uploader(
                "Unggah beberapa file",
                accept_multiple_files=True,
                key="archive_dir_fallback",
            )
    else:
        uploaded_files = st.file_uploader(
            "Seret file ke sini atau klik untuk memilih",
            accept_multiple_files=True,
            key="archive_multi_uploader",
        )

    col1, col2, col3 = st.columns([1, 1.2, 1.5])
    with col1:
        fmt_choice = st.selectbox("Format", options=["ZIP", "TAR.GZ", "GZIP"], index=0)
    with col2:
        compresslevel = st.slider("Level kompresi", min_value=1, max_value=9, value=6)
    with col3:
        ext = ".zip" if fmt_choice == "ZIP" else (".tar.gz" if fmt_choice == "TAR.GZ" else ".gz")
        default_name = (
            f"{uploaded_files[0].name}.gz"
            if (fmt_choice == "GZIP" and uploaded_files and len(uploaded_files) == 1)
            else f"archive{ext}"
        )
        output_name = st.text_input("Nama file hasil", value=default_name)

    if uploaded_files:
        total_bytes = sum(f.size for f in uploaded_files)
        st.caption(f"{len(uploaded_files)} file dipilih ({format_size(total_bytes)})")

        if st.button("Kompresi Arsip", type="primary", key="btn_compress_archive"):
            file_pairs = [(f.name, f.getvalue()) for f in uploaded_files]
            try:
                with st.spinner("Memproses arsip..."):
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
                st.error(str(exc))

    result = st.session_state.get("archive_result")
    if result is not None:
        st.divider()
        _render_stats(result.stats)
        mime_map = {
            "ZIP": "application/zip",
            "GZIP": "application/gzip",
            "TAR.GZ": "application/gzip",
        }
        st.download_button(
            label=f"Unduh {result.output_filename}",
            data=result.data,
            file_name=result.output_filename,
            mime=mime_map.get(result.format, "application/octet-stream"),
            type="primary",
        )


def _render_extract_tab() -> None:
    uploaded_archive = st.file_uploader(
        "Unggah arsip (.zip, .gz, .tar.gz, .tgz)",
        type=["zip", "gz", "tgz"],
        accept_multiple_files=False,
        key="extract_uploader",
    )

    manual_fmt = st.selectbox(
        "Format arsip",
        options=["Deteksi Otomatis", "ZIP", "TAR.GZ", "GZIP"],
        index=0,
    )

    if uploaded_archive is not None:
        st.caption(f"{uploaded_archive.name} ({format_size(uploaded_archive.size)})")
        if st.button("Ekstrak Arsip", type="primary", key="btn_extract_archive"):
            try:
                fmt_arg = None if manual_fmt == "Deteksi Otomatis" else manual_fmt.lower()
                if fmt_arg is None:
                    detect_archive_format(uploaded_archive.name)
                with st.spinner("Mengekstrak file..."):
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
                st.error(str(exc))

    extract_state = st.session_state.get("extract_result")
    if extract_state is not None:
        archive_name, extracted = extract_state
        st.divider()
        c1, c2, c3 = st.columns(3)
        c1.metric("Ukuran Arsip", format_size(extracted.archive_size))
        c2.metric("Ukuran Ekstrak", format_size(extracted.extracted_total_size))
        c3.metric("Jumlah File", len(extracted.entries))

        if len(extracted.entries) > 1:
            zip_bundle = compress_zip(
                [(e.filename, e.data) for e in extracted.entries],
                compresslevel=6,
                output_filename="extracted_files.zip",
            )
            st.download_button(
                label="Unduh Semua (.zip)",
                data=zip_bundle.data,
                file_name=zip_bundle.output_filename,
                mime="application/zip",
                type="primary",
            )

        st.markdown(f"**Isi arsip ({archive_name})**")
        for idx, entry in enumerate(extracted.entries):
            col_name, col_size, col_dl = st.columns([3.2, 1.2, 1.1])
            col_name.text(entry.filename)
            col_size.text(format_size(entry.size))
            col_dl.download_button(
                label="Unduh",
                data=entry.data,
                file_name=os.path.basename(entry.filename) or f"file_{idx}",
                mime="application/octet-stream",
                key=f"dl_extracted_{idx}_{entry.filename}",
            )


def _render_image_tab() -> None:
    uploaded_images = st.file_uploader(
        "Unggah gambar (JPG, JPEG, PNG, WEBP)",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
        key="image_uploader",
    )

    col_q, col_fmt = st.columns([1.8, 1.2])
    with col_q:
        quality = st.slider("Kualitas (%)", min_value=10, max_value=95, value=75, step=5)
    with col_fmt:
        target_fmt_choice = st.selectbox(
            "Format output",
            options=["Sesuai Asli", "JPEG", "PNG", "WEBP"],
            index=0,
        )

    if uploaded_images and st.button("Kompresi Gambar", type="primary", key="btn_compress_images"):
        results = []
        target_fmt = None if target_fmt_choice == "Sesuai Asli" else target_fmt_choice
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
                    st.error(f"{img_file.name}: {exc}")
        st.session_state["image_results"] = results

    image_results = st.session_state.get("image_results")
    if image_results:
        st.divider()
        total_orig = sum(r[2].stats.original_size for r in image_results)
        total_comp = sum(r[2].stats.compressed_size for r in image_results)
        _render_stats(calculate_compression_stats(total_orig, total_comp))

        if len(image_results) > 1:
            bundle = compress_zip(
                [(r[2].output_filename, r[2].data) for r in image_results],
                compresslevel=6,
                output_filename="compressed_images.zip",
            )
            st.download_button(
                label="Unduh Semua (.zip)",
                data=bundle.data,
                file_name=bundle.output_filename,
                mime="application/zip",
                type="primary",
            )

        for idx, (orig_name, orig_bytes, res) in enumerate(image_results):
            with st.expander(
                f"{orig_name} -> {res.output_filename} ({format_size(res.stats.original_size)} -> {format_size(res.stats.compressed_size)}, {res.stats.savings_percent:.2f}%)",
                expanded=(idx == 0),
            ):
                p1, p2 = st.columns(2)
                p1.image(orig_bytes, caption=f"Sebelum ({format_size(res.stats.original_size)})", width="stretch")
                p2.image(res.data, caption=f"Sesudah ({format_size(res.stats.compressed_size)})", width="stretch")
                st.download_button(
                    label=f"Unduh {res.output_filename}",
                    data=res.data,
                    file_name=res.output_filename,
                    mime=f"image/{res.format.lower()}",
                    key=f"dl_img_{idx}_{res.output_filename}",
                )


def _render_pdf_tab() -> None:
    uploaded_pdfs = st.file_uploader(
        "Unggah dokumen PDF",
        type=["pdf"],
        accept_multiple_files=True,
        key="pdf_uploader",
    )

    col_opt, col_q = st.columns([1.2, 1.8])
    with col_opt:
        optimize_images = st.checkbox("Optimasi gambar di dalam PDF", value=True)
    with col_q:
        pdf_img_quality = st.slider(
            "Kualitas gambar (%)",
            min_value=10,
            max_value=95,
            value=75,
            step=5,
            disabled=not optimize_images,
        )

    if uploaded_pdfs and st.button("Kompresi PDF", type="primary", key="btn_compress_pdf"):
        results = []
        with st.spinner("Mengompresi PDF..."):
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
                    st.error(f"{pdf_file.name}: {exc}")
        st.session_state["pdf_results"] = results

    pdf_results = st.session_state.get("pdf_results")
    if pdf_results:
        st.divider()
        total_orig = sum(r[1].stats.original_size for r in pdf_results)
        total_comp = sum(r[1].stats.compressed_size for r in pdf_results)
        _render_stats(calculate_compression_stats(total_orig, total_comp))

        if len(pdf_results) > 1:
            bundle = compress_zip(
                [(r[1].output_filename, r[1].data) for r in pdf_results],
                compresslevel=6,
                output_filename="compressed_pdfs.zip",
            )
            st.download_button(
                label="Unduh Semua (.zip)",
                data=bundle.data,
                file_name=bundle.output_filename,
                mime="application/zip",
                type="primary",
            )

        for idx, (orig_name, res) in enumerate(pdf_results):
            c_info, c_btn = st.columns([3, 1.2])
            c_info.write(
                f"**{orig_name}** — {format_size(res.stats.original_size)} → {format_size(res.stats.compressed_size)} ({res.stats.savings_percent:.2f}%)"
            )
            c_btn.download_button(
                label="Unduh PDF",
                data=res.data,
                file_name=res.output_filename,
                mime="application/pdf",
                key=f"dl_pdf_{idx}_{res.output_filename}",
            )


def _render_history_tab() -> None:
    history: list[dict[str, Any]] = st.session_state.get("history", [])
    if not history:
        st.info("Belum ada riwayat kompresi atau ekstraksi pada sesi ini.")
        return

    col_left, col_right = st.columns([3, 1])
    total_orig = sum(item["_original_bytes"] for item in history)
    total_comp = sum(item["_compressed_bytes"] for item in history)
    summary = calculate_compression_stats(total_orig, total_comp)
    col_left.caption(
        f"{len(history)} aktivitas | Total diproses: {format_size(total_orig)} | Rata-rata penghematan: {summary.savings_percent:.2f}%"
    )
    if col_right.button("Hapus Riwayat", key="btn_clear_history"):
        st.session_state["history"] = []
        st.rerun()

    display_rows = [{k: v for k, v in row.items() if not k.startswith("_")} for row in history]
    st.dataframe(display_rows, width="stretch", hide_index=True)


def main() -> None:
    _init_session_state()

    st.markdown(
        """
        <div class="app-header">
            <h1 class="app-title">File Compressor</h1>
            <p class="app-subtitle">Kompresi dan ekstraksi arsip (ZIP, GZIP, TAR.GZ), gambar (JPG, PNG, WEBP), serta PDF.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        ["Kompresi Arsip", "Ekstrak Arsip", "Kompresi Gambar", "Kompresi PDF", "Riwayat"]
    )

    with tab1:
        _render_archive_tab()
    with tab2:
        _render_extract_tab()
    with tab3:
        _render_image_tab()
    with tab4:
        _render_pdf_tab()
    with tab5:
        _render_history_tab()


if __name__ == "__main__":
    main()
