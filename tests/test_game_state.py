"""Uji headless untuk alur mode bertahan tanpa batas Meriam Pantai."""

import time

from game import config
from game.state import FASE_GILIRAN_PEMAIN, FASE_KALAH, GameState


def test_suar_cooldown_dan_pembaruan_angin() -> None:
    state = GameState(seed_awal=10)
    assert set(state.data_angin_suar.keys()) == {0.0, 80.0, 160.0}

    assert state.luncurkan_suar(40.0)
    assert 40.0 in state.data_angin_suar
    assert state.cooldown_suar > 0.0
    # Cooldown 4 detik mencegah spam suar.
    assert state.luncurkan_suar(40.0) is False

    state.update(4.1)
    assert state.luncurkan_suar(40.0)
    assert len(state.data_angin_suar) == 4


def test_tambah_sampel_mc_dan_pindah_meriam() -> None:
    state = GameState(seed_awal=10)
    assert state.jumlah_sampel_mc == 100
    assert state.uang == 60
    assert state.tambah_sampel_mc() is True
    assert state.jumlah_sampel_mc == 500
    assert state.uang == 20
    assert state.tambah_sampel_mc() is False  # dana tidak cukup untuk naik ke 2000 sampel
    state.uang = 100
    assert state.tambah_sampel_mc() is True
    assert state.jumlah_sampel_mc == 2000
    assert state.uang == 60

    pos_awal = state.x_meriam
    assert state.pindah_meriam() is True
    assert state.x_meriam != pos_awal
    assert state.pindah_meriam() is True  # ganti meriam instan & gratis
    assert state.x_meriam == pos_awal


def test_kapal_keluar_satu_per_satu_dari_kanan_secara_dinamis() -> None:
    state = GameState(seed_awal=10)
    # Mulai dengan tepat SATU kapal di tepi kanan (bukan sekaligus 3 di tengah laut).
    assert len(state.kapal_hidup) == 1
    assert state.kapal_hidup[0].x == config.X_SPAWN_KAPAL_M
    assert state.ambil_efek_baru() == []

    # Frame pertama: kapal pertama muncul dengan boom dan langsung maju mantap ke kiri.
    state.update(1 / 60)
    boom1 = [e for e in state.ambil_efek_baru() if e.tipe == "kapal_muncul"]
    assert len(boom1) == 1
    assert state.kapal_hidup[0].x < config.X_SPAWN_KAPAL_M

    # Setelah berjalan ~14 detik, kapal ke-2 keluar terpisah dari tepi kanan (satu per satu, berjarak).
    for _ in range(280):
        state.update(0.05)
    assert len(state.kapal_hidup) >= 2
    assert state.kapal_hidup[1].x > state.kapal_hidup[0].x + 20.0

    # Kapal yang sudah masuk jangkauan menembak otomatis memakai Gradient Descent.
    kapal = state.kapal_hidup[0]
    sudut_awal = kapal.sudut_rad
    kapal.cooldown_tembak = 0.1
    state.update(0.5)
    assert kapal.sudut_rad != sudut_awal

    # Angin berganti otomatis setelah 22 detik.
    state_angin = GameState(seed_awal=10)
    assert state_angin.data_angin_lama is False
    state_angin.update(22.0)
    assert state_angin.data_angin_lama is True


def test_kalah_bila_kapal_menembus_batas_pantai() -> None:
    state = GameState(seed_awal=10)
    state.kapal_hidup[0].x = config.BATAS_PANTAI_KALAH_M + 0.5
    state.update(1.0)
    assert state.fase == FASE_KALAH


def test_mode_endless_cooldown_ekonomi_dan_gelombang_tak_terbatas() -> None:
    state = GameState(seed_awal=42)
    assert state.gelombang == 1
    assert len(state.kapal_hidup) == 1

    # 1. Cooldown meriam per pos: tembak P1 -> P1 cooldown, lalu ganti ke P2 dan langsung bisa tembak!
    assert state.tembak_pemain() is True
    assert state.cooldown_meriam[0] > 0.0
    assert state.tembak_pemain() is False
    assert state.pindah_meriam() is True
    assert state.indeks_pos_meriam == 1
    assert state.tembak_pemain() is True
    assert len(state.peluru_aktif) == 2

    # 2. Dana perang ($): perbaiki benteng yang rusak & upgrade meriam saat benteng utuh.
    state.uang = 300
    state.ketahanan_benteng = 60
    assert state.perbaiki_benteng() is True
    assert state.ketahanan_benteng == 85
    assert state.uang == 225
    dmg_awal = state.damage_pemain_aktif
    cd_awal = state.cooldown_maks_meriam
    assert state.upgrade_meriam() is True
    assert state.level_meriam == 2
    assert state.damage_pemain_aktif > dmg_awal
    assert state.cooldown_maks_meriam < cd_awal

    # 3. Menenggelamkan kapal menaikkan gelombang tanpa batas (laju naik, interval spawn makin rapat).
    laju_w1 = state.kecepatan_maju_realtime
    iv_w1 = state.interval_spawn_endless
    for _ in range(3):
        state._naikkan_gelombang_endless()
    assert state.gelombang == 4
    assert state.kecepatan_maju_realtime > laju_w1
    assert state.interval_spawn_endless < iv_w1
    assert state.skor > 0
    assert state.fase == FASE_GILIRAN_PEMAIN


def test_monte_carlo_latar_tidak_memblokir_dan_ikut_posisi_target() -> None:
    state = GameState(seed_awal=10)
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


def test_monte_carlo_tidak_membeku_saat_drag_cepat_n500() -> None:
    """Regresi: mengubah bidikan 60x cepat di N=500 tidak boleh menumpuk antrean dan membekukan histogram."""
    state = GameState(seed_awal=10)
    state.indeks_sampel_mc = 1  # N = 500

    # Simulasikan 60 frame drag cepat sudut/kecepatan berturut-turut
    for i in range(60):
        state.set_sudut(25.0 + i * 0.5)
        state.set_kecepatan(50.0 + i * 0.4)
        state.ambil_monte_carlo()

    _, x_pred_akhir = state.ambil_prediksi()
    tenggat = time.monotonic() + 1.5
    mc = state.ambil_monte_carlo()
    while time.monotonic() < tenggat:
        mc = state.ambil_monte_carlo()
        if mc is not None and state._mc_future is None:
            rata = sum(mc.titik_jatuh) / len(mc.titik_jatuh)
            if abs(rata - x_pred_akhir) < 15.0:
                break
        time.sleep(0.01)

    assert mc is not None
    rata = sum(mc.titik_jatuh) / len(mc.titik_jatuh)
    assert abs(rata - x_pred_akhir) < 15.0

    if state._mc_eksekutor is not None:
        state._mc_eksekutor.shutdown(wait=True)


def test_empat_varian_kapal_normandy_berbeda_kekuatan_dan_salvo_battleship() -> None:
    """Memastikan 4 kelas kapal (LCT, DD, CA, BB) punya statistik, kecepatan, salvo, & hadiah berbeda."""
    state = GameState(seed_awal=77)
    state.kapal_list.clear()

    lct = state._spawn_satu_kapal(x_awal=240.0, jenis_paksa=1)
    dd = state._spawn_satu_kapal(x_awal=220.0, jenis_paksa=2)
    ca = state._spawn_satu_kapal(x_awal=200.0, jenis_paksa=3)
    bb = state._spawn_satu_kapal(x_awal=180.0, jenis_paksa=4)

    assert (lct.kode_kelas, dd.kode_kelas, ca.kode_kelas, bb.kode_kelas) == ("LCT", "DD", "CA", "BB")
    # Armor / HP meningkat dari LCT -> DD -> CA -> Battleship
    assert lct.hp < dd.hp < ca.hp < bb.hp
    # Perusak tercepat, Battleship paling berat & lambat
    assert dd.faktor_kecepatan > lct.faktor_kecepatan > ca.faktor_kecepatan > bb.faktor_kecepatan
    # Hadiah dana & skor meningkat sesuai kelas ancaman
    assert lct.hadiah_dana < dd.hadiah_dana < ca.hadiah_dana < bb.hadiah_dana
    assert lct.radius_kena < ca.radius_kena < bb.radius_kena

    # Battleship menembakkan salvo ganda (2 peluru simultan) lewat Modul 10 GD
    salvo_bb = state._tembak_kapal_dengan_gd(bb)
    salvo_lct = state._tembak_kapal_dengan_gd(lct)
    assert len(salvo_bb) == 2
    assert len(salvo_lct) == 1
    assert salvo_bb[0].damage_langsung == bb.damage_langsung
    assert salvo_lct[0].damage_langsung == lct.damage_langsung

    # Damage ke benteng mengikuti kekuatan kapal penembak
    hp_awal = state.ketahanan_benteng
    state._selesaikan_tembakan_kapal(
        ca.id_kapal,
        state.x_meriam,
        damage_langsung=ca.damage_langsung,
        damage_dekat=ca.damage_dekat,
        nama_kapal=f"{ca.kode_kelas} K{ca.id_kapal}",
    )
    assert state.ketahanan_benteng == hp_awal - ca.damage_langsung

    if state._mc_eksekutor is not None:
        state._mc_eksekutor.shutdown(wait=True)
