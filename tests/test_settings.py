"""Uji sistem pengaturan keybind lengkap (13 aksi), tukar otomatis, penyimpanan, & modal UI."""

import json
from types import SimpleNamespace

import pygame
import pytest

import main
from game import settings
from game.renderer import Renderer


def test_default_bindings_lengkap_dan_unik() -> None:
    assert len(settings.DAFTAR_KONTROL) == 13
    assert settings.DEFAULT_BINDINGS["ganti_meriam"] == pygame.K_q
    assert settings.DEFAULT_BINDINGS["tembak"] == pygame.K_SPACE
    assert settings.DEFAULT_BINDINGS["sudut_turun"] == pygame.K_LEFT
    # Tidak boleh ada tombol default yang bentrok
    assert len(set(settings.DEFAULT_BINDINGS.values())) == len(settings.DEFAULT_BINDINGS)


def test_full_bindings_round_trip_to_user_settings_file(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(settings, "_jalur_pengaturan", lambda: tmp_path / "settings.json")

    custom = settings.salin_default_bindings()
    ok, _, _ = settings.terapkan_binding(custom, "ganti_meriam", pygame.K_p)
    assert ok
    ok2, _, _ = settings.terapkan_binding(custom, "tembak", pygame.K_j)
    assert ok2
    settings.simpan_bindings(custom)

    dimuat, notice = settings.muat_bindings()
    assert notice is None
    assert dimuat["ganti_meriam"] == pygame.K_p
    assert dimuat["tembak"] == pygame.K_j
    assert dimuat["suar"] == pygame.K_f


def test_missing_settings_file_uses_defaults(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(settings, "_jalur_pengaturan", lambda: tmp_path / "missing.json")

    bindings, notice = settings.muat_bindings()
    assert notice is None
    assert bindings == settings.DEFAULT_BINDINGS


def test_invalid_saved_binding_falls_back_with_notice(monkeypatch, tmp_path) -> None:
    jalur = tmp_path / "settings.json"
    jalur.write_text(json.dumps({"bindings": {"ganti_meriam": pygame.K_ESCAPE}}), encoding="utf-8")
    monkeypatch.setattr(settings, "_jalur_pengaturan", lambda: jalur)

    bindings, notice = settings.muat_bindings()
    assert bindings["ganti_meriam"] == pygame.K_q
    assert notice is not None


def test_conflict_rebind_automatically_swaps_keys() -> None:
    bindings = settings.salin_default_bindings()
    # Default: tembak=Space, suar=F -> ubah tembak ke F harus otomatis tukar suar jadi Space
    ok, bentrok, pesan = settings.terapkan_binding(bindings, "tembak", pygame.K_f)
    assert ok
    assert bentrok == "suar"
    assert bindings["tembak"] == pygame.K_f
    assert bindings["suar"] == pygame.K_SPACE
    assert "ditukar" in pesan


def test_reserved_system_keys_cannot_be_bound_or_saved() -> None:
    bindings = settings.salin_default_bindings()
    for key_tetap in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_F6, pygame.K_1):
        ok, _, _ = settings.terapkan_binding(bindings, "tembak", key_tetap)
        assert ok is False

    bindings["tembak"] = pygame.K_ESCAPE
    with pytest.raises(ValueError):
        settings.simpan_bindings(bindings)


def test_settings_actions_capture_swap_cancel_and_reset(monkeypatch) -> None:
    tersimpan: list[dict[str, int]] = []
    monkeypatch.setattr(main, "simpan_bindings", lambda b: tersimpan.append(dict(b)))

    renderer = SimpleNamespace(
        tampil_pengaturan=False,
        tampil_inspector=True,
        aksi_menunggu_binding=None,
        bindings=settings.salin_default_bindings(),
        indeks_fokus=3,
        pesan_pengaturan="",
    )

    main.tangani_aksi_tombol(None, "pengaturan", renderer)
    assert renderer.tampil_pengaturan
    assert not renderer.tampil_inspector

    # Ubah tombol tembak ke 'J'
    main.tangani_aksi_tombol(None, "ubah_bind_tembak", renderer)
    assert renderer.aksi_menunggu_binding == "tembak"
    assert main._tangani_key_pengaturan(pygame.K_j, renderer)
    assert renderer.bindings["tembak"] == pygame.K_j
    assert renderer.aksi_menunggu_binding is None
    assert len(tersimpan) == 1

    # Tombol sistem ditolak, Esc membatalkan
    main.tangani_aksi_tombol(None, "ubah_bind_suar", renderer)
    main._tangani_key_pengaturan(pygame.K_F6, renderer)
    assert renderer.aksi_menunggu_binding == "suar"
    main._tangani_key_pengaturan(pygame.K_ESCAPE, renderer)
    assert renderer.aksi_menunggu_binding is None
    assert renderer.bindings["suar"] == pygame.K_f

    # Reset semua ke default
    main.tangani_aksi_tombol(None, "reset_semua_binding", renderer)
    assert renderer.bindings == settings.DEFAULT_BINDINGS
    assert len(tersimpan) == 2


def test_settings_modal_renders_all_13_rebind_controls() -> None:
    renderer = Renderer(pygame.Surface((960, 600)))
    renderer._gambar_modal_pengaturan((0, 0))

    diharapkan = {f"ubah_bind_{d.aksi}" for d in settings.DAFTAR_KONTROL}
    diharapkan |= {"tutup_pengaturan", "reset_semua_binding"}
    assert diharapkan <= renderer.tombol_rects.keys()
