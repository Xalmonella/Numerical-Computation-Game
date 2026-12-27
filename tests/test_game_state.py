"""Uji headless untuk alur giliran dan aturan game Meriam Pantai."""

import time

from game import config
from game.state import (
    FASE_GILIRAN_PEMAIN,
    FASE_KALAH,
    FASE_MENANG_LEVEL,
    GameState,
)


def test_poin_aksi_dan_suar() -> None:
    state = GameState(seed_awal=10)
    assert state.poin_aksi == 4
    assert set(state.data_angin_suar.keys()) == {0.0, 80.0, 160.0}

    assert state.luncurkan_suar(40.0)
    assert state.poin_aksi == 3
    assert 40.0 in state.data_angin_suar

    # Pengukuran ulang di ketinggian sama memperbarui nilai tanpa menambah node duplikat.
    assert state.luncurkan_suar(40.0)
    assert state.poin_aksi == 2
    assert len(state.data_angin_suar) == 4


def test_tambah_sampel_mc_dan_pindah_meriam() -> None:
    state = GameState(seed_awal=10)
    assert state.jumlah_sampel_mc == 100
    assert state.tambah_sampel_mc()
    assert state.jumlah_sampel_mc == 500
    assert state.poin_aksi == 3

    pos_awal = state.x_meriam
    assert state.pindah_meriam()
    assert state.x_meriam != pos_awal
    assert state.poin_aksi == 1

    # Tidak cukup AP untuk pindah lagi (butuh 2 AP).
    assert not state.pindah_meriam()


def test_ganti_angin_tiap_tiga_giliran_dan_sudut_kapal_berlanjut() -> None:
    state = GameState(seed_awal=10)
    kapal = state.kapal_list[0]
    sudut_awal = kapal.sudut_rad

    for _ in range(3):
        assert state.akhiri_giliran_pemain()
        while state.fase != FASE_GILIRAN_PEMAIN:
            state.update(0.1)

    assert state.giliran == 4
    assert state.data_angin_lama is True
    assert kapal.sudut_rad != sudut_awal


def test_kondisi_menang_level_dan_kalah_pantai() -> None:
    state = GameState(seed_awal=10)
    for k in state.kapal_list:
        k.hp = 0
    assert state.akhiri_giliran_pemain()
    assert state.fase == FASE_MENANG_LEVEL

    state_kalah = GameState(seed_awal=10)
    state_kalah.kapal_list[0].x = config.BATAS_PANTAI_KALAH_M + 1.0
    assert state_kalah.akhiri_giliran_pemain()
    while state_kalah.fase not in (FASE_GILIRAN_PEMAIN, FASE_KALAH):
        state_kalah.update(0.1)
    assert state_kalah.fase == FASE_KALAH


def test_mode_endless_gelombang_tak_terbatas_dan_kapal_mendekat_realtime() -> None:
    state = GameState(seed_awal=42, mode_endless=True)
    assert state.gelombang == 1
    assert len(state.kapal_hidup) >= 3

    # Kapal mendekati pantai secara real-time saat update(dt) berjalan (tidak diam di tempat).
    x_awal = state.kapal_hidup[0].x
    state.update(1.0)
    assert state.kapal_hidup[0].x < x_awal - 1.0

    # Selesaikan 4 gelombang berturut-turut untuk memastikan tidak dibatasi 3 level dan laju makin cepat.
    laju_w1 = state.kecepatan_maju_realtime
    for g in range(1, 5):
        assert state.gelombang == g
        for k in state.kapal_list:
            k.hp = 0
        assert state.akhiri_giliran_pemain()
        assert state.fase == FASE_GILIRAN_PEMAIN
    assert state.gelombang == 5
    assert state.kecepatan_maju_realtime > laju_w1
    assert state.skor > 0

    # Kapal yang menembus batas 40 m secara real-time memicu kalah.
    state.kapal_hidup[0].x = config.BATAS_PANTAI_KALAH_M + 0.5
    state.update(1.0)
    assert state.fase == FASE_KALAH


def test_monte_carlo_latar_tidak_memblokir_dan_ikut_posisi_target() -> None:
    state = GameState(seed_awal=10, mode_endless=True)
    state.update(1 / 60)
    tenggat = time.monotonic() + 3.0
    mc = state.ambil_monte_carlo()
    while mc is None and time.monotonic() < tenggat:
        time.sleep(0.005)
        state.update(1 / 60)
        mc = state.ambil_monte_carlo()
    assert mc is not None
    assert mc.n_sampel == 100

    # Menggeser target tidak perlu simulasi ulang; peluang dihitung ulang dari titik jatuh yang sama.
    target = state.target_aktif
    target.x = mc.titik_jatuh[0]
    mc_baru = state.ambil_monte_carlo()
    assert mc_baru is not None
    assert mc_baru.n_kena >= 1
    assert set(mc_baru.titik_jatuh) == set(mc.titik_jatuh)

    if state._mc_eksekutor is not None:
        state._mc_eksekutor.shutdown(wait=True)
