"""Uji penyimpanan rekor tertinggi, riwayat skor berbasis tanggal/jam, & modal UI."""

from datetime import datetime
import json

import pygame

import main
from game import scores
from game.renderer import Renderer
from game.state import FASE_KALAH, GameState


def test_muat_format_rekor_lama_tetap_kompatibel(monkeypatch, tmp_path) -> None:
    jalur = tmp_path / ".highscore.json"
    jalur.write_text(json.dumps({"rekor": 5770}), encoding="utf-8")
    monkeypatch.setattr(scores, "_jalur_rekor", lambda: jalur)

    data = scores.muat_data_skor()
    assert data.rekor == 5770
    assert data.riwayat == []


def test_catat_riwayat_urut_waktu_dan_top_skor(monkeypatch, tmp_path) -> None:
    jalur = tmp_path / ".highscore.json"
    monkeypatch.setattr(scores, "_jalur_rekor", lambda: jalur)

    _, e1 = scores.catat_sesi_skor(1200, 2, 4, 55, sekarang=datetime(2026, 12, 27, 21, 10))
    _, e2 = scores.catat_sesi_skor(3400, 4, 10, 72, sekarang=datetime(2026, 12, 28, 1, 15))
    data, e3 = scores.catat_sesi_skor(2100, 3, 7, 63, sekarang=datetime(2026, 12, 28, 1, 30))

    assert e1.rekor_baru is True
    assert e2.rekor_baru is True
    assert e3.rekor_baru is False
    assert data.rekor == 3400
    assert data.rekor_waktu == "2026-12-28 01:15"

    # Urutan terbaru berdasarkan tanggal & jam
    terbaru = data.terbaru(5)
    assert [e.skor for e in terbaru] == [2100, 3400, 1200]
    assert terbaru[0].waktu == "2026-12-28 01:30"

    # Urutan top skor berdasarkan nilai tertinggi
    top = data.top_tertinggi(5)
    assert [e.skor for e in top] == [3400, 2100, 1200]


def test_game_state_otomatis_mencatat_riwayat_saat_kalah_dan_reset(monkeypatch, tmp_path) -> None:
    jalur = tmp_path / ".highscore.json"
    monkeypatch.setattr(scores, "_jalur_rekor", lambda: jalur)

    state = GameState(seed_awal=42)
    state._tambah_skor(1850)
    state.kapal_tenggelam_total = 5
    state.tembakan_pemain = 10
    state.kena_pemain = 7

    assert state.rekor_tertinggi == 1850
    assert state.pecah_rekor_sesi is True

    # Paksa kapal menembus batas pantai -> FASE_KALAH dan sesi langsung tercatat 1x
    state.kapal_hidup[0].x = 40.5
    state.update(1.0)
    assert state.fase == FASE_KALAH
    assert len(state.data_skor.riwayat) == 1
    assert state.data_skor.riwayat[0].skor == 1850
    assert state.data_skor.riwayat[0].akurasi_pct == 70

    # Ulang game tidak boleh mencatat sesi yang sudah kalah untuk kedua kalinya
    state.ulang_game()
    assert len(state.data_skor.riwayat) == 1

    # Hapus riwayat membersihkan rekor & daftar riwayat
    state.reset_riwayat_skor()
    assert state.rekor_tertinggi == 0
    assert state.data_skor.riwayat == []

    if state._mc_eksekutor is not None:
        state._mc_eksekutor.shutdown(wait=True)


def test_modal_riwayat_skor_dan_aksi_tombol(monkeypatch, tmp_path) -> None:
    jalur = tmp_path / ".highscore.json"
    monkeypatch.setattr(scores, "_jalur_rekor", lambda: jalur)
    scores.catat_sesi_skor(4200, 4, 11, 75, sekarang=datetime(2026, 12, 28, 1, 20))

    state = GameState(seed_awal=42)
    renderer = Renderer(pygame.Surface((960, 600)))

    main.tangani_aksi_tombol(state, "riwayat_skor", renderer)
    assert renderer.tampil_riwayat is True

    renderer._gambar_modal_riwayat(state, (0, 0))
    assert {"tutup_riwayat", "hapus_riwayat"} <= renderer.tombol_rects.keys()

    main.tangani_aksi_tombol(state, "tutup_riwayat", renderer)
    assert renderer.tampil_riwayat is False

    if state._mc_eksekutor is not None:
        state._mc_eksekutor.shutdown(wait=True)
