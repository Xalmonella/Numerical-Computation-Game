"""Pengatur alur mode bertahan tanpa batas (Normandy Endless)."""

from concurrent.futures import Future, ThreadPoolExecutor
import math
import random
from typing import Callable

from numerik import (
    ALPHA_KAPAL_1,
    ALPHA_KAPAL_2,
    KETINGGIAN_AWAL,
    KETINGGIAN_SUAR,
    HasilMonteCarlo,
    buat_fungsi_angin_lagrange,
    buat_profil_angin_game,
    perbarui_sudut_kapal,
    simulasi_lintasan,
    simulasi_monte_carlo,
)

from . import config
from .entities import EfekEvent, Kapal, PeluruAnimasi, RiwayatLog, SpesifikasiKapal, SuarAnimasi
from .scores import (
    DataSkor,
    catat_sesi_skor,
    hapus_riwayat_skor,
    muat_data_skor,
    perbarui_rekor_langsung,
)

FASE_GILIRAN_PEMAIN = "GILIRAN_PEMAIN"
FASE_KALAH = "KALAH"

BIAYA_PERBAIKI_BENTENG = 75
JUMLAH_PERBAIKI_BENTENG = 25
BIAYA_SAMPEL_MC_ENDLESS = 40
COOLDOWN_SUAR_ENDLESS = 4.0
INTERVAL_GANTI_ANGIN_ENDLESS = 22.0
LEVEL_MERIAM_MAKS = 3

# 4 Kelas Kapal Perang Armada Normandy 1944 dengan kekuatan & peran taktis berbeda
SPESIFIKASI_KAPAL: dict[int, SpesifikasiKapal] = {
    1: SpesifikasiKapal(
        jenis=1,
        kode="LCT",
        nama="Pendarat LCT",
        hp_dasar=65,
        faktor_kecepatan=1.00,
        interval_tembak=7.6,
        alpha_gd=ALPHA_KAPAL_1,
        damage_langsung=18,
        damage_dekat=9,
        jumlah_salvo=1,
        radius_kena=10.0,
        hadiah_dana=85,
        hadiah_skor=240,
        v0=config.V0_KAPAL,
    ),
    2: SpesifikasiKapal(
        jenis=2,
        kode="DD",
        nama="Perusak",
        hp_dasar=85,
        faktor_kecepatan=1.24,
        interval_tembak=5.8,
        alpha_gd=ALPHA_KAPAL_2,
        damage_langsung=22,
        damage_dekat=11,
        jumlah_salvo=1,
        radius_kena=10.5,
        hadiah_dana=125,
        hadiah_skor=340,
        v0=config.V0_KAPAL + 1.5,
    ),
    3: SpesifikasiKapal(
        jenis=3,
        kode="CA",
        nama="Penjelajah",
        hp_dasar=135,
        faktor_kecepatan=0.86,
        interval_tembak=6.5,
        alpha_gd=0.012,
        damage_langsung=30,
        damage_dekat=15,
        jumlah_salvo=1,
        radius_kena=12.0,
        hadiah_dana=175,
        hadiah_skor=480,
        v0=config.V0_KAPAL + 2.5,
    ),
    4: SpesifikasiKapal(
        jenis=4,
        kode="BB",
        nama="Battleship",
        hp_dasar=210,
        faktor_kecepatan=0.68,
        interval_tembak=7.4,
        alpha_gd=0.022,
        damage_langsung=24,
        damage_dekat=12,
        jumlah_salvo=2,
        radius_kena=14.0,
        hadiah_dana=260,
        hadiah_skor=720,
        v0=config.V0_KAPAL + 3.5,
    ),
}


class GameState:
    def __init__(self, seed_awal: int = 101) -> None:
        self.seed_awal = seed_awal
        self.seed_counter = seed_awal
        self.gelombang = 1
        self.ketahanan_benteng = config.KETAHANAN_BENTENG_MAKS
        self.indeks_pos_meriam = 0

        self.sudut_deg = config.SUDUT_AWAL_DEG
        self.v0 = config.V0_AWAL
        self.indeks_suar = 1  # Default 40 m
        self.indeks_sampel_mc = 0  # Default 100 sampel
        self.indeks_target_kapal = 0

        self.indeks_fase_angin = 0
        self.angin_asli: Callable[[float], float] = buat_profil_angin_game(0, 1)
        self.data_angin_suar: dict[float, float] = {}
        self.data_angin_lama = False

        self.kapal_list: list[Kapal] = []
        self.peluru_aktif: list[PeluruAnimasi] = []
        self.animasi_suar: SuarAnimasi | None = None
        self.jejak_terakhir: list[tuple[float, float]] = []
        self.x_jatuh_terakhir: float | None = None
        self.titik_ledak: tuple[float, float, str] | None = None
        self.waktu_ledak = 0.0

        # Mekanik real-time Endless: cooldown 2 meriam (P1/P2), suar, angin, spawn satu-per-satu, dana perbaikan & upgrade
        self.cooldown_meriam: list[float] = [0.0, 0.0]
        self.cooldown_suar: float = 0.0
        self.waktu_ganti_angin: float = INTERVAL_GANTI_ANGIN_ENDLESS
        self.waktu_spawn_kapal: float = 5.5
        self._id_kapal_berikut: int = 1
        self._jenis_terakhir: int = 0
        self._kapal_gelombang_ini: int = 0
        self.uang: int = 60
        self.level_meriam: int = 1

        # Skor, rekor tertinggi, & riwayat berbasis waktu
        self.skor = 0
        self.data_skor: DataSkor = muat_data_skor()
        self.rekor_tertinggi = self.data_skor.rekor
        self.rekor_waktu = self.data_skor.rekor_waktu
        self.pecah_rekor_sesi = False
        self._skor_sesi_tercatat = False
        self.kapal_tenggelam_total = 0
        self.banner_gelombang = ""
        self.waktu_banner = 0.0

        # Statistik nyata selama sesi
        self.tembakan_pemain = 0
        self.kena_pemain = 0
        self.suar_diluncurkan = 0
        self.efek_antrean: list[EfekEvent] = []

        self.fase = FASE_GILIRAN_PEMAIN
        self.alasan_kalah = ""
        self.log = RiwayatLog()

        self._cache_kunci_prediksi: tuple | None = None
        self._cache_prediksi: list[tuple[float, float]] = []
        self._cache_x_prediksi = 0.0
        self._cache_t_prediksi = 0.0
        self._cache_ypuncak_prediksi = 0.0
        self._cache_kunci_mc: tuple | None = None
        self._cache_mc: HasilMonteCarlo | None = None
        self._mc_eksekutor: ThreadPoolExecutor | None = None
        self._mc_future: Future[HasilMonteCarlo] | None = None
        self._mc_kunci_diproses: tuple | None = None

        self.mulai_gelombang_baru()

    @property
    def x_meriam(self) -> float:
        return config.POSISI_MERIAM_M[self.indeks_pos_meriam]

    @property
    def jumlah_sampel_mc(self) -> int:
        return config.TINGKAT_SAMPEL_MC[self.indeks_sampel_mc]

    @property
    def ketinggian_suar_terpilih(self) -> float:
        return KETINGGIAN_SUAR[self.indeks_suar]

    @property
    def cooldown_maks_meriam(self) -> float:
        """Durasi isi ulang/pendinginan laras per pos (berkurang saat meriam di-upgrade)."""
        return max(2.2, 4.6 - (self.level_meriam - 1) * 0.65)

    @property
    def cooldown_meriam_aktif(self) -> float:
        return self.cooldown_meriam[self.indeks_pos_meriam]

    @property
    def damage_pemain_aktif(self) -> int:
        return config.DAMAGE_PEMAIN + (self.level_meriam - 1) * 15

    @property
    def biaya_upgrade_meriam(self) -> int:
        return 120 + (self.level_meriam - 1) * 60

    @property
    def bisa_perbaiki(self) -> bool:
        return (
            self.fase == FASE_GILIRAN_PEMAIN
            and self.ketahanan_benteng < config.KETAHANAN_BENTENG_MAKS
            and self.uang >= BIAYA_PERBAIKI_BENTENG
        )

    @property
    def bisa_upgrade(self) -> bool:
        return (
            self.fase == FASE_GILIRAN_PEMAIN
            and self.level_meriam < LEVEL_MERIAM_MAKS
            and self.uang >= self.biaya_upgrade_meriam
        )

    @property
    def kecepatan_maju_realtime(self) -> float:
        """Laju tetap-dinamis kapal mendekati pantai dari kanan ke kiri (m/s)."""
        return min(7.5, 3.2 + (self.gelombang - 1) * 0.52)

    @property
    def interval_spawn_endless(self) -> float:
        """Jeda keluarnya kapal satu per satu dari tepi kanan (makin rapat di gelombang tinggi)."""
        return max(2.6, 5.8 - (self.gelombang - 1) * 0.40)

    @property
    def maks_kapal_di_layar(self) -> int:
        return min(5, 3 + (self.gelombang - 1) // 2)

    @property
    def faktor_laju(self) -> float:
        return round(self.kecepatan_maju_realtime / 3.2, 2)

    @property
    def kapal_hidup(self) -> list[Kapal]:
        return [k for k in self.kapal_list if k.hidup]

    @property
    def target_aktif(self) -> Kapal | None:
        hidup = self.kapal_hidup
        if not hidup:
            return None
        if self.indeks_target_kapal >= len(hidup):
            self.indeks_target_kapal = 0
        return hidup[self.indeks_target_kapal]

    @property
    def fungsi_angin_prediksi(self) -> Callable[[float], float]:
        return buat_fungsi_angin_lagrange(self.data_angin_suar)

    def _ambil_seed_mc(self) -> int:
        return self.seed_counter

    def _tambah_skor(self, poin: int) -> None:
        if poin <= 0:
            return
        self.skor += poin
        if self.skor > self.rekor_tertinggi:
            self.rekor_tertinggi = self.skor
            self.pecah_rekor_sesi = True
            self.data_skor = perbarui_rekor_langsung(self.rekor_tertinggi)
            self.rekor_waktu = self.data_skor.rekor_waktu

    def _catat_riwayat_sesi(self) -> None:
        """Simpan skor sesi aktif ke riwayat berbasis tanggal & jam (maks 1x per sesi)."""
        if self._skor_sesi_tercatat or self.skor <= 0:
            return
        self._skor_sesi_tercatat = True
        akurasi = int(round((self.kena_pemain / self.tembakan_pemain) * 100.0)) if self.tembakan_pemain > 0 else 0
        data, entri = catat_sesi_skor(
            skor=self.skor,
            gelombang=self.gelombang,
            kapal_tenggelam=self.kapal_tenggelam_total,
            akurasi_pct=akurasi,
        )
        self.data_skor = data
        self.rekor_tertinggi = data.rekor
        self.rekor_waktu = data.rekor_waktu
        if entri.rekor_baru:
            self.pecah_rekor_sesi = True

    def reset_riwayat_skor(self) -> None:
        """Hapus seluruh riwayat skor & reset rekor tertinggi."""
        self.data_skor = hapus_riwayat_skor()
        self.rekor_tertinggi = 0
        self.rekor_waktu = ""
        self.pecah_rekor_sesi = False

    def _tambah_efek(
        self,
        tipe: str,
        x: float = 0.0,
        y: float = 0.0,
        label: str = "",
        sudut_deg: float = 45.0,
    ) -> None:
        self.efek_antrean.append(EfekEvent(tipe=tipe, x=x, y=y, label=label, sudut_deg=sudut_deg))

    def ambil_efek_baru(self) -> list[EfekEvent]:
        if not self.efek_antrean:
            return []
        hasil = list(self.efek_antrean)
        self.efek_antrean.clear()
        return hasil

    def _pilih_jenis_kapal(self, id_baru: int, rng: random.Random) -> int:
        """Pilih kelas kapal perang Normandy dengan variasi alami & eskalasi gelombang."""
        # Pembukaan gelombang 1 memperkenalkan variasi armada sejak awal
        if id_baru == 1:
            return 2  # Perusak (DD) cepat membuka serangan
        if id_baru == 2:
            return 3  # Penjelajah Berat (CA)
        if id_baru == 3:
            return 4  # Battleship Normandy (BB) sebagai puncak gelombang 1

        if self.gelombang <= 1:
            bobot = [(1, 0.28), (2, 0.34), (3, 0.24), (4, 0.14)]
        elif self.gelombang == 2:
            bobot = [(1, 0.20), (2, 0.30), (3, 0.28), (4, 0.22)]
        else:
            bobot_bb = min(0.36, 0.24 + (self.gelombang - 3) * 0.04)
            sisa = 1.0 - bobot_bb
            bobot = [
                (1, sisa * 0.18),
                (2, sisa * 0.38),
                (3, sisa * 0.44),
                (4, bobot_bb),
            ]

        # Hindari 2 kelas identik berturut-turut bila memungkinkan agar armada selalu beragam
        kandidat = [(j, w) for j, w in bobot if j != self._jenis_terakhir]
        if not kandidat:
            kandidat = bobot
        total_w = sum(w for _, w in kandidat)
        r = rng.random() * total_w
        akum = 0.0
        for jenis, w in kandidat:
            akum += w
            if r <= akum:
                return jenis
        return kandidat[-1][0]

    def _spawn_satu_kapal(
        self,
        x_awal: float = config.X_SPAWN_KAPAL_M,
        jenis_paksa: int | None = None,
    ) -> Kapal:
        """Keluarkan tepat SATU kapal perang Normandy dari tepi kanan layar menuju pantai."""
        id_baru = self._id_kapal_berikut
        self._id_kapal_berikut += 1
        rng = random.Random(self.seed_awal * 131 + id_baru * 47 + self.gelombang * 19)

        jenis = jenis_paksa if jenis_paksa in SPESIFIKASI_KAPAL else self._pilih_jenis_kapal(id_baru, rng)
        self._jenis_terakhir = jenis
        spek = SPESIFIKASI_KAPAL[jenis]

        bonus_hp = ((self.gelombang - 1) // 2) * (15 if jenis <= 2 else 25)
        hp = spek.hp_dasar + bonus_hp

        interval = max(3.6, spek.interval_tembak - (self.gelombang - 1) * 0.28 + rng.uniform(-0.3, 0.4))
        cd_awal = max(2.4, interval * 0.55)
        sudut_deg = rng.uniform(10.0, 14.5)

        kapal = Kapal(
            id_kapal=id_baru,
            jenis=jenis,
            x=x_awal,
            sudut_rad=math.radians(sudut_deg),
            alpha=spek.alpha_gd,
            hp=hp,
            hp_maks=hp,
            v0=spek.v0,
            kode_kelas=spek.kode,
            nama_kelas=spek.nama,
            faktor_kecepatan=spek.faktor_kecepatan,
            damage_langsung=spek.damage_langsung,
            damage_dekat=spek.damage_dekat,
            jumlah_salvo=spek.jumlah_salvo,
            radius_kena=spek.radius_kena,
            hadiah_dana=spek.hadiah_dana,
            hadiah_skor=spek.hadiah_skor,
            riwayat_sudut_deg=[sudut_deg],
            cooldown_tembak=cd_awal,
            interval_tembak=interval,
            belum_muncul=True,
        )
        # Jaga list kapal tetap ringkas agar tidak menumpuk kapal yang sudah tenggelam
        if len(self.kapal_list) > 8:
            self.kapal_list = [k for k in self.kapal_list if k.hidup]
        self.kapal_list.append(kapal)
        return kapal

    def _naikkan_gelombang_endless(self) -> None:
        """Naikkan gelombang & tempo secara dinamis tanpa menjeda arus kapal."""
        self.gelombang += 1
        self._tambah_skor(300 + self.gelombang * 80)
        hadiah_dana = 100 + self.gelombang * 15
        self.uang += hadiah_dana
        self.banner_gelombang = f"GELOMBANG {self.gelombang} - LAJU {self.faktor_laju:.1f}x"
        self.waktu_banner = 2.4
        self._tambah_efek("menang", x=150.0, y=28.0, label=f"Gelombang {self.gelombang}! +${hadiah_dana}")
        self.log.tambah(
            f"Gelombang {self.gelombang} aktif (laju {self.faktor_laju:.1f}x, +${hadiah_dana})."
        )

    def mulai_gelombang_baru(self) -> None:
        self.gelombang = 1
        self.ketahanan_benteng = config.KETAHANAN_BENTENG_MAKS
        self.indeks_pos_meriam = 0
        self.indeks_sampel_mc = 0
        self.indeks_target_kapal = 0
        self.indeks_fase_angin = 0
        self.data_angin_lama = False
        self.alasan_kalah = ""
        self.peluru_aktif = []
        self.animasi_suar = None
        self.jejak_terakhir = []
        self.x_jatuh_terakhir = None
        self.titik_ledak = None
        self.waktu_ledak = 0.0
        self.tembakan_pemain = 0
        self.kena_pemain = 0
        self.suar_diluncurkan = 0
        self.cooldown_meriam = [0.0, 0.0]
        self.cooldown_suar = 0.0
        self.waktu_ganti_angin = INTERVAL_GANTI_ANGIN_ENDLESS
        self.waktu_spawn_kapal = self.interval_spawn_endless
        self._id_kapal_berikut = 1
        self._jenis_terakhir = 0
        self._kapal_gelombang_ini = 0
        self.skor = 0
        self.pecah_rekor_sesi = False
        self._skor_sesi_tercatat = False
        self.kapal_tenggelam_total = 0
        self.uang = 60
        self.level_meriam = 1
        self.efek_antrean.clear()

        self.angin_asli = buat_profil_angin_game(0, 1)
        self.data_angin_suar = {y: self.angin_asli(y) for y in KETINGGIAN_AWAL}

        # Mulai dengan tepat SATU kapal dari tepi kanan (keluar satu per satu, bukan sekaligus 3)
        self.kapal_list = []
        self._spawn_satu_kapal(x_awal=config.X_SPAWN_KAPAL_M)
        self.banner_gelombang = "GELOMBANG 1 - KAPAL PERTAMA MASUK"
        self.waktu_banner = 2.2
        self.log.tambah("Kapal masuk satu per satu dari kanan. Ganti P1/P2 saat isi ulang.")

        self.fase = FASE_GILIRAN_PEMAIN
        self._invalidate_cache()

    def ulang_game(self) -> None:
        # Catat skor sesi berjalan jika pemain mengulang di tengah pertempuran
        if self.skor > 0 and not self._skor_sesi_tercatat:
            self._catat_riwayat_sesi()
        self.seed_counter = self.seed_awal
        self.mulai_gelombang_baru()

    def _invalidate_cache(self) -> None:
        self._cache_kunci_prediksi = None
        self._cache_kunci_mc = None

    def set_sudut(self, sudut_deg: float) -> None:
        baru = max(config.SUDUT_MIN_DEG, min(config.SUDUT_MAKS_DEG, sudut_deg))
        if abs(baru - self.sudut_deg) > 1e-6:
            self.sudut_deg = baru
            self._invalidate_cache()

    def set_kecepatan(self, v0: float) -> None:
        baru = max(config.V0_MIN, min(config.V0_MAKS, v0))
        if abs(baru - self.v0) > 1e-6:
            self.v0 = baru
            self._invalidate_cache()

    def ubah_sudut(self, delta_deg: float) -> None:
        self.set_sudut(self.sudut_deg + delta_deg)

    def ubah_kecepatan(self, delta_v: float) -> None:
        self.set_kecepatan(self.v0 + delta_v)

    def pilih_ketinggian_suar(self, indeks: int) -> None:
        self.indeks_suar = indeks % len(KETINGGIAN_SUAR)

    def ganti_target(self) -> None:
        hidup = self.kapal_hidup
        if hidup:
            self.indeks_target_kapal = (self.indeks_target_kapal + 1) % len(hidup)
            self._cache_kunci_mc = None

    def pilih_target_id(self, id_kapal: int) -> bool:
        hidup = self.kapal_hidup
        for idx, k in enumerate(hidup):
            if k.id_kapal == id_kapal:
                if self.indeks_target_kapal != idx:
                    self.indeks_target_kapal = idx
                    self._cache_kunci_mc = None
                return True
        return False

    def pindah_ke_pos(self, indeks_pos: int) -> bool:
        if indeks_pos == self.indeks_pos_meriam:
            return False
        if indeks_pos not in (0, 1):
            return False
        return self.pindah_meriam()

    def ambil_info_prediksi(self) -> tuple[list[tuple[float, float]], float, float, float]:
        kunci = (
            self.x_meriam,
            round(self.sudut_deg, 3),
            round(self.v0, 3),
            tuple(sorted(self.data_angin_suar.items())),
        )
        if kunci != self._cache_kunci_prediksi:
            hasil = simulasi_lintasan(
                v0=self.v0,
                theta_rad=math.radians(self.sudut_deg),
                fungsi_angin=self.fungsi_angin_prediksi,
                h=config.H_SIMULASI_UTAMA,
                metode="rk4",
                x_awal=self.x_meriam,
                simpan_lintasan=True,
            )
            self._cache_prediksi = hasil.lintasan
            self._cache_x_prediksi = hasil.x_jatuh
            self._cache_t_prediksi = hasil.t_jatuh
            self._cache_ypuncak_prediksi = max((pt[1] for pt in hasil.lintasan), default=0.0)
            self._cache_kunci_prediksi = kunci
        return (
            self._cache_prediksi,
            self._cache_x_prediksi,
            self._cache_t_prediksi,
            self._cache_ypuncak_prediksi,
        )

    def ambil_prediksi(self) -> tuple[list[tuple[float, float]], float]:
        lintasan, x_pred, _, _ = self.ambil_info_prediksi()
        return (lintasan, x_pred)

    @staticmethod
    def _evaluasi_ulang_target(
        hasil: HasilMonteCarlo,
        pusat_kapal: float,
        radius_kena: float = config.RADIUS_KENA_KAPAL,
    ) -> HasilMonteCarlo:
        n_sampel = hasil.n_sampel
        n_kena = sum(1 for xj in hasil.titik_jatuh if abs(xj - pusat_kapal) <= radius_kena)
        p_hat = n_kena / n_sampel
        se = math.sqrt(p_hat * (1.0 - p_hat) / n_sampel)
        return HasilMonteCarlo(
            peluang=p_hat,
            se=se,
            n_kena=n_kena,
            n_sampel=n_sampel,
            titik_jatuh=hasil.titik_jatuh,
            seed=hasil.seed,
        )

    def ambil_monte_carlo(self) -> HasilMonteCarlo | None:
        target = self.target_aktif
        if target is None:
            return None

        # Kunci simulasi hanya bergantung pada parameter balistik & angin; posisi target dievaluasi ulang O(N).
        kunci_sim = (
            self.x_meriam,
            round(self.sudut_deg, 3),
            round(self.v0, 3),
            self.jumlah_sampel_mc,
            tuple(sorted(self.data_angin_suar.items())),
            self._ambil_seed_mc(),
        )

        # Ambil hasil background thread bila sudah selesai
        if self._mc_future is not None and self._mc_future.done():
            try:
                self._cache_mc = self._mc_future.result()
                self._cache_kunci_mc = self._mc_kunci_diproses
            except Exception:
                pass
            self._mc_future = None

        # Hanya kirim 1 tugas saat worker idle agar antrean tidak menumpuk & membekukan histogram saat drag
        if self._mc_future is None and kunci_sim != self._cache_kunci_mc:
            if self._mc_eksekutor is None:
                self._mc_eksekutor = ThreadPoolExecutor(max_workers=1)
            fungsi_angin = self.fungsi_angin_prediksi
            v0 = self.v0
            theta_rad = math.radians(self.sudut_deg)
            x_awal = self.x_meriam
            n_sampel = self.jumlah_sampel_mc
            seed = self._ambil_seed_mc()
            pusat = target.x

            self._mc_kunci_diproses = kunci_sim
            self._mc_future = self._mc_eksekutor.submit(
                simulasi_monte_carlo,
                v0=v0,
                theta_rad=theta_rad,
                pusat_kapal=pusat,
                fungsi_angin=fungsi_angin,
                n_sampel=n_sampel,
                seed=seed,
                sigma_w=config.SIGMA_ANGIN,
                sigma_v=config.SIGMA_V0,
                h=config.H_SIMULASI_MC,
                radius_kena=config.RADIUS_KENA_KAPAL,
                x_awal=x_awal,
            )

        if self._cache_mc is None:
            return None
        return self._evaluasi_ulang_target(self._cache_mc, target.x, target.radius_kena)

    def tembak_pemain(self) -> bool:
        if self.fase != FASE_GILIRAN_PEMAIN:
            return False
        if self.cooldown_meriam[self.indeks_pos_meriam] > 0.0:
            return False
        self.cooldown_meriam[self.indeks_pos_meriam] = self.cooldown_maks_meriam

        self.tembakan_pemain += 1
        # Peluru sungguhan memakai angin_asli, bukan angin_prediksi dari suar.
        hasil = simulasi_lintasan(
            v0=self.v0,
            theta_rad=math.radians(self.sudut_deg),
            fungsi_angin=self.angin_asli,
            h=config.H_SIMULASI_UTAMA,
            metode="rk4",
            x_awal=self.x_meriam,
            simpan_lintasan=True,
        )
        peluru = PeluruAnimasi(
            pemilik="pemain",
            lintasan=hasil.lintasan,
            x_jatuh=hasil.x_jatuh,
            t_jatuh=hasil.t_jatuh,
            kecepatan_putar=2.2,
        )
        self._tambah_efek(
            "tembak_pemain",
            x=self.x_meriam,
            y=4.0,
            sudut_deg=self.sudut_deg,
        )
        # Peluru terbang bersamaan secara real-time tanpa mengunci kendali pemain.
        self.peluru_aktif.append(peluru)
        return True

    def luncurkan_suar(self, ketinggian_m: float | None = None) -> bool:
        if self.fase != FASE_GILIRAN_PEMAIN:
            return False
        if self.cooldown_suar > 0.0:
            return False

        if ketinggian_m is None:
            ketinggian_m = self.ketinggian_suar_terpilih
        if ketinggian_m not in KETINGGIAN_SUAR:
            raise ValueError(f"Ketinggian suar tidak valid: {ketinggian_m}")

        self.cooldown_suar = COOLDOWN_SUAR_ENDLESS
        self.suar_diluncurkan += 1
        nilai_baru = self.angin_asli(ketinggian_m)
        self.data_angin_suar[float(ketinggian_m)] = nilai_baru
        if len(self.data_angin_suar) >= 5:
            self.data_angin_lama = False
        self.animasi_suar = SuarAnimasi(
            x=self.x_meriam + 18.0,
            ketinggian_target=ketinggian_m,
            kecepatan_angin=nilai_baru,
        )
        self.seed_counter += 1
        self._invalidate_cache()
        self._tambah_efek(
            "suar",
            x=self.x_meriam + 18.0,
            y=ketinggian_m,
            label=f"Suar {ketinggian_m:.0f}m: {nilai_baru:+.1f} m/s",
        )
        self.log.tambah(f"Suar {ketinggian_m:.0f} m mencatat angin {nilai_baru:+.1f} m/s.")
        return True

    def tambah_sampel_mc(self) -> bool:
        if self.fase != FASE_GILIRAN_PEMAIN:
            return False
        if self.indeks_sampel_mc >= len(config.TINGKAT_SAMPEL_MC) - 1:
            return False
        if self.uang < BIAYA_SAMPEL_MC_ENDLESS:
            return False

        self.uang -= BIAYA_SAMPEL_MC_ENDLESS
        self.indeks_sampel_mc += 1
        self._cache_kunci_mc = None
        self.log.tambah(f"Sampel Monte Carlo naik ke N={self.jumlah_sampel_mc}.")
        return True

    def pindah_meriam(self) -> bool:
        if self.fase != FASE_GILIRAN_PEMAIN:
            return False

        self.indeks_pos_meriam = 1 - self.indeks_pos_meriam
        self._invalidate_cache()
        self._tambah_efek(
            "pindah",
            x=self.x_meriam,
            y=5.0,
            label=f"Aktif: Pos P{self.indeks_pos_meriam + 1}",
        )
        self.log.tambah(
            f"Kendali pindah ke Meriam P{self.indeks_pos_meriam + 1} (x={self.x_meriam:.0f} m)."
        )
        return True

    def perbaiki_benteng(self) -> bool:
        """Gunakan dana perang ($) untuk memperbaiki kerusakan benteng pantai."""
        if not self.bisa_perbaiki:
            return False
        self.uang -= BIAYA_PERBAIKI_BENTENG
        tambahan = min(JUMLAH_PERBAIKI_BENTENG, config.KETAHANAN_BENTENG_MAKS - self.ketahanan_benteng)
        self.ketahanan_benteng += tambahan
        self._tambah_efek(
            "pindah",
            x=14.0,
            y=10.0,
            label=f"Perbaikan +{tambahan} Benteng",
        )
        self.log.tambah(f"Benteng diperbaiki +{tambahan} (biaya ${BIAYA_PERBAIKI_BENTENG}).")
        return True

    def upgrade_meriam(self) -> bool:
        """Gunakan dana perang ($) untuk menaikkan damage & mempercepat isi ulang kedua meriam."""
        if not self.bisa_upgrade:
            return False
        biaya = self.biaya_upgrade_meriam
        self.uang -= biaya
        self.level_meriam += 1
        self._tambah_efek(
            "pindah",
            x=self.x_meriam,
            y=14.0,
            label=f"Meriam Lv.{self.level_meriam}!",
        )
        self.log.tambah(
            f"Meriam naik ke Lv.{self.level_meriam}: damage {self.damage_pemain_aktif}, isi ulang {self.cooldown_maks_meriam:.1f}s."
        )
        return True

    def aksi_perbaiki_atau_upgrade(self) -> bool:
        if self.ketahanan_benteng < config.KETAHANAN_BENTENG_MAKS:
            return self.perbaiki_benteng()
        return self.upgrade_meriam()

    def _tembak_kapal_dengan_gd(self, kapal: Kapal) -> list[PeluruAnimasi]:
        """Jalankan 1 langkah Gradient Descent (Modul 10) lalu bangkitkan salvo peluru RK4 kapal."""
        jarak_d = abs(kapal.x - self.x_meriam)
        hasil_gd = perbarui_sudut_kapal(
            theta_rad=kapal.sudut_rad,
            jarak_target=jarak_d,
            v0=kapal.v0,
            fungsi_angin=self.angin_asli,
            alpha=kapal.alpha,
            h=config.H_SIMULASI_UTAMA,
            balik_angin=True,
        )
        kapal.sudut_rad = hasil_gd.theta_baru
        kapal.gradien_terakhir = hasil_gd.gradien
        kapal.meleset_terakhir = hasil_gd.jarak_meleset
        kapal.riwayat_sudut_deg.append(math.degrees(hasil_gd.theta_baru))
        kapal.riwayat_meleset.append(hasil_gd.jarak_meleset)

        angin_kapal = lambda y: -self.angin_asli(y)
        salvo_peluru: list[PeluruAnimasi] = []
        n_salvo = max(1, kapal.jumlah_salvo)

        for idx_s in range(n_salvo):
            # Battleship (salvo ganda): turet A presisi GD, turet B sedikit tersebar agar salvo realistis
            offset_theta = 0.0 if idx_s == 0 else 0.018
            offset_v0 = 0.0 if idx_s == 0 else -1.1
            offset_x = 0.0 if idx_s == 0 else 4.5
            hasil_tembak = simulasi_lintasan(
                v0=kapal.v0 + offset_v0,
                theta_rad=kapal.sudut_rad + offset_theta,
                fungsi_angin=angin_kapal,
                h=config.H_SIMULASI_UTAMA,
                metode="rk4",
                x_awal=0.0,
                simpan_lintasan=True,
            )
            asal_x = kapal.x + offset_x
            lintasan_dunia = [(asal_x - lx, ly) for lx, ly in hasil_tembak.lintasan]
            x_jatuh_dunia = asal_x - hasil_tembak.x_jatuh
            if idx_s == 0:
                kapal.x_jatuh_terakhir = x_jatuh_dunia

            salvo_peluru.append(
                PeluruAnimasi(
                    pemilik="kapal",
                    lintasan=lintasan_dunia,
                    x_jatuh=x_jatuh_dunia,
                    t_jatuh=hasil_tembak.t_jatuh,
                    kecepatan_putar=2.2 if idx_s == 0 else 2.04,
                    id_kapal=kapal.id_kapal,
                    damage_langsung=kapal.damage_langsung,
                    damage_dekat=kapal.damage_dekat,
                    nama_kapal=f"{kapal.kode_kelas} K{kapal.id_kapal}",
                )
            )

        self._tambah_efek(
            "tembak_kapal",
            x=kapal.x - (3.5 if kapal.jenis >= 3 else 1.5),
            y=6.5 if kapal.jenis == 4 else 4.5,
            sudut_deg=180.0 - math.degrees(kapal.sudut_rad),
            label="salvo" if n_salvo > 1 else "",
        )
        return salvo_peluru

    def _selesaikan_tembakan_pemain(self, x_jatuh: float, lintasan: list[tuple[float, float]] | None = None) -> None:
        if lintasan:
            self.jejak_terakhir = list(lintasan)
        self.x_jatuh_terakhir = x_jatuh

        dmg = self.damage_pemain_aktif
        kena_list = []
        for k in self.kapal_hidup:
            if abs(x_jatuh - k.x) <= k.radius_kena:
                k.hp = max(0, k.hp - dmg)
                kena_list.append(k)

        if kena_list:
            self.kena_pemain += 1
            self.titik_ledak = (x_jatuh, 0.0, "kena")
            tenggelam_kapal = [k for k in kena_list if not k.hidup]
            poin_dapat = 100 * len(kena_list)
            dana_dapat = 35 * len(kena_list)
            for kt in tenggelam_kapal:
                self.kapal_tenggelam_total += 1
                self._kapal_gelombang_ini += 1
                poin_dapat += kt.hadiah_skor
                dana_dapat += kt.hadiah_dana
            self._tambah_skor(poin_dapat)
            self.uang += dana_dapat
            while self._kapal_gelombang_ini >= 3:
                self._kapal_gelombang_ini -= 3
                self._naikkan_gelombang_endless()

            if tenggelam_kapal:
                nama_t = tenggelam_kapal[0].nama_kelas if len(tenggelam_kapal) == 1 else f"{len(tenggelam_kapal)} kapal"
                self._tambah_efek("tenggelam", x=x_jatuh, y=2.0, label=f"{nama_t.upper()} TENGGELAM! +${dana_dapat}")
                self.log.tambah(f"Kena di {x_jatuh:.1f} m. {nama_t} tenggelam (+${dana_dapat}).")
            else:
                self._tambah_efek("kena_kapal", x=x_jatuh, y=2.0, label=f"-{dmg} HP (+${dana_dapat})")
                self.log.tambah(f"Kena di {x_jatuh:.1f} m. {kena_list[0].nama_kelas} K{kena_list[0].id_kapal} -{dmg} HP (+${dana_dapat}).")
        else:
            self.titik_ledak = (x_jatuh, 0.0, "laut")
            target = self.target_aktif
            selisih_info = ""
            if target is not None:
                diff = x_jatuh - target.x
                arah = "jauh" if diff > 0 else "pendek"
                selisih_info = f" ({abs(diff):.1f}m {arah})"
            self._tambah_efek("laut", x=x_jatuh, y=0.0, label=f"Meleset{selisih_info}")
            self.log.tambah(f"Meleset di {x_jatuh:.1f} m{selisih_info}.")
        self.waktu_ledak = 1.0

        self._invalidate_cache()
        if not self.kapal_hidup:
            # Laut sempat bersih: percepat kedatangan kapal tunggal berikutnya dari kanan
            self.waktu_spawn_kapal = min(self.waktu_spawn_kapal, 0.5)

    def _selesaikan_tembakan_kapal(
        self,
        id_kapal: int | None,
        x_jatuh: float,
        damage_langsung: int = config.DAMAGE_KAPAL_LANGSUNG,
        damage_dekat: int = config.DAMAGE_KAPAL_DEKAT,
        nama_kapal: str = "",
    ) -> None:
        selisih = abs(x_jatuh - self.x_meriam)
        label_k = nama_kapal or f"Kapal {id_kapal}"
        if selisih <= config.RADIUS_KENA_MERIAM_LANGSUNG:
            self.ketahanan_benteng = max(0, self.ketahanan_benteng - damage_langsung)
            self.titik_ledak = (x_jatuh, 0.0, "kena")
            self._tambah_efek(
                "kena_benteng",
                x=x_jatuh,
                y=3.0,
                label=f"-{damage_langsung} Benteng",
            )
            self.log.tambah(
                f"{label_k} mengenai meriam (-{damage_langsung} benteng)."
            )
        elif selisih <= config.RADIUS_KENA_MERIAM_DEKAT:
            self.ketahanan_benteng = max(0, self.ketahanan_benteng - damage_dekat)
            self.titik_ledak = (x_jatuh, 0.0, "kena")
            self._tambah_efek(
                "kena_benteng",
                x=x_jatuh,
                y=3.0,
                label=f"-{damage_dekat} Benteng",
            )
            self.log.tambah(
                f"{label_k} dekat meriam ({selisih:.1f} m, -{damage_dekat} benteng)."
            )
        else:
            self.titik_ledak = (x_jatuh, 0.0, "laut")
            self._tambah_efek("laut", x=x_jatuh, y=0.0, label="")
            self.log.tambah(f"Tembakan {label_k} jatuh di {x_jatuh:.1f} m.")
        self.waktu_ledak = 0.8

        if self.ketahanan_benteng <= 0:
            self.fase = FASE_KALAH
            self.peluru_aktif.clear()
            self.alasan_kalah = "Ketahanan benteng habis."
            self._catat_riwayat_sesi()
            self._tambah_efek("kalah", label=self.alasan_kalah)

    def _update_realtime_endless(self, dt: float) -> None:
        """Loop real-time Tanpa Batas: cooldown 2 meriam, angin otomatis, kapal maju & menembak sendiri."""
        for i in range(2):
            if self.cooldown_meriam[i] > 0.0:
                self.cooldown_meriam[i] = max(0.0, self.cooldown_meriam[i] - dt)
        if self.cooldown_suar > 0.0:
            self.cooldown_suar = max(0.0, self.cooldown_suar - dt)

        # Pergantian angin otomatis secara berkala
        self.waktu_ganti_angin -= dt
        if self.waktu_ganti_angin <= 0.0:
            self.waktu_ganti_angin = INTERVAL_GANTI_ANGIN_ENDLESS
            self.indeks_fase_angin += 1
            self.angin_asli = buat_profil_angin_game(self.indeks_fase_angin, self.gelombang)
            self.data_angin_lama = True
            self._invalidate_cache()
            self.log.tambah("Angin pantai berubah! Luncurkan suar untuk perbarui Lagrange.")

        # Aliran dinamis SATU PER SATU dari tepi kanan (gaya ritme Chrome Dino)
        hidup_skrg = self.kapal_hidup
        if len(hidup_skrg) < self.maks_kapal_di_layar:
            self.waktu_spawn_kapal -= dt
            if not hidup_skrg:
                self.waktu_spawn_kapal = min(self.waktu_spawn_kapal, 0.5)
            jarak_aman_kanan = all(k.x <= config.JARAK_AMAN_SPAWN_M for k in hidup_skrg)
            if self.waktu_spawn_kapal <= 0.0 and jarak_aman_kanan:
                self._spawn_satu_kapal(x_awal=config.X_SPAWN_KAPAL_M)
                rng_iv = random.Random(self.seed_awal * 53 + self._id_kapal_berikut * 17)
                self.waktu_spawn_kapal = max(2.2, self.interval_spawn_endless + rng_iv.uniform(-0.5, 0.5))

        # Setiap kapal melaju mantap dari kanan ke pantai tanpa berhenti di tengah
        v_maju = self.kecepatan_maju_realtime
        for k in self.kapal_hidup:
            if k.belum_muncul and k.x <= config.X_SPAWN_KAPAL_M:
                k.belum_muncul = False
                self._tambah_efek(
                    "kapal_muncul",
                    x=min(k.x, config.X_SPAWN_KAPAL_M),
                    y=5.0,
                )

            v_kapal = v_maju * k.faktor_kecepatan
            k.x = max(config.BATAS_PANTAI_KALAH_M, k.x - v_kapal * dt)

            if k.x <= config.BATAS_PANTAI_KALAH_M:
                self.fase = FASE_KALAH
                self.peluru_aktif.clear()
                self.alasan_kalah = f"{k.nama_kelas} K{k.id_kapal} menembus rintangan pantai 40 m."
                self._catat_riwayat_sesi()
                self._tambah_efek("kalah", x=k.x, y=2.0, label=self.alasan_kalah)
                self.log.tambah(self.alasan_kalah)
                return

            # Kapal otomatis menembak saat berada dalam jarak tembak (x <= 265 m)
            if k.x <= 265.0:
                k.cooldown_tembak -= dt
                if k.cooldown_tembak <= 0.0:
                    k.cooldown_tembak = k.interval_tembak
                    peluru_salvo = self._tembak_kapal_dengan_gd(k)
                    self.peluru_aktif.extend(peluru_salvo)

        # Perbarui semua peluru pemain & musuh yang sedang mengudara secara simultan
        masih_terbang: list[PeluruAnimasi] = []
        selesai_list: list[PeluruAnimasi] = []
        for pel in self.peluru_aktif:
            pel.waktu_berjalan += dt
            if pel.waktu_berjalan * pel.kecepatan_putar >= pel.t_jatuh:
                selesai_list.append(pel)
            else:
                masih_terbang.append(pel)
        self.peluru_aktif = masih_terbang

        for pel in selesai_list:
            if self.fase != FASE_GILIRAN_PEMAIN:
                break
            if pel.pemilik == "pemain":
                self._selesaikan_tembakan_pemain(pel.x_jatuh, lintasan=pel.lintasan)
            else:
                self._selesaikan_tembakan_kapal(
                    pel.id_kapal,
                    pel.x_jatuh,
                    damage_langsung=pel.damage_langsung,
                    damage_dekat=pel.damage_dekat,
                    nama_kapal=pel.nama_kapal,
                )

    def update(self, dt: float, jeda_realtime: bool = False) -> None:
        if self.waktu_banner > 0.0:
            self.waktu_banner = max(0.0, self.waktu_banner - dt)
        if self.waktu_ledak > 0.0:
            self.waktu_ledak = max(0.0, self.waktu_ledak - dt)
        if self.animasi_suar is not None:
            self.animasi_suar.waktu_sisa -= dt
            if self.animasi_suar.waktu_sisa <= 0.0:
                self.animasi_suar = None

        if not jeda_realtime and self.fase == FASE_GILIRAN_PEMAIN:
            self._update_realtime_endless(dt)
