"""Pengatur alur giliran, mode kampanye 3 level, dan mode bertahan tanpa batas (Normandy Endless)."""

import json
import math
from pathlib import Path
import random
from concurrent.futures import Future, ThreadPoolExecutor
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
from .entities import EfekEvent, Kapal, PeluruAnimasi, RiwayatLog, SuarAnimasi

FASE_GILIRAN_PEMAIN = "GILIRAN_PEMAIN"
FASE_ANIMASI_PEMAIN = "ANIMASI_PEMAIN"
FASE_ANIMASI_KAPAL = "ANIMASI_KAPAL"
FASE_MENANG_LEVEL = "MENANG_LEVEL"
FASE_MENANG_GAME = "MENANG_GAME"
FASE_KALAH = "KALAH"

_FILE_REKOR = Path(__file__).resolve().parent / ".highscore.json"


def _muat_rekor() -> int:
    try:
        if _FILE_REKOR.exists():
            data = json.loads(_FILE_REKOR.read_text(encoding="utf-8"))
            val = int(data.get("rekor", 0))
            return max(0, val)
    except Exception:
        pass
    return 0


def _simpan_rekor(rekor: int) -> None:
    try:
        _FILE_REKOR.write_text(json.dumps({"rekor": int(rekor)}), encoding="utf-8")
    except Exception:
        pass


class GameState:
    def __init__(self, seed_awal: int = 101, mode_endless: bool = False) -> None:
        self.seed_awal = seed_awal
        self.seed_counter = seed_awal
        self.mode_endless = mode_endless
        self.level_indeks = 0
        self.gelombang = 1
        self.giliran = 1
        self.poin_aksi = config.POIN_AKSI_MAKS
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
        self.antrean_kapal: list[int] = []
        self.animasi_peluru: PeluruAnimasi | None = None
        self.animasi_suar: SuarAnimasi | None = None
        self.jejak_terakhir: list[tuple[float, float]] = []
        self.x_jatuh_terakhir: float | None = None
        self.titik_ledak: tuple[float, float, str] | None = None
        self.waktu_ledak = 0.0

        # Skor & progres gaya survival tanpa batas (Chrome Dino)
        self.skor = 0
        self.rekor_tertinggi = _muat_rekor()
        self.kapal_tenggelam_total = 0
        self.banner_gelombang = ""
        self.waktu_banner = 0.0

        # Statistik nyata selama sesi level/game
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
        self._mc_dasar: HasilMonteCarlo | None = None
        self._mc_kunci_dasar: tuple | None = None
        self._mc_future: Future | None = None
        self._mc_kunci_future: tuple | None = None
        self._mc_eksekutor: ThreadPoolExecutor | None = None
        self._mc_kunci_terlihat: tuple | None = None
        self._mc_stabil_dt = 10.0

        self.mulai_level(0)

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
    def nama_level(self) -> str:
        if self.mode_endless:
            return f"Gelombang {self.gelombang}"
        return config.DAFTAR_LEVEL[self.level_indeks][0]

    @property
    def total_level(self) -> int:
        return len(config.DAFTAR_LEVEL)

    @property
    def kecepatan_maju_realtime(self) -> float:
        """Laju kapal mendekati pantai secara real-time (m/s) pada mode Tanpa Batas."""
        if not self.mode_endless:
            return 0.0
        # Semakin tinggi gelombang semakin cepat, seperti pola akselerasi Chrome Dino
        return min(6.2, 1.9 + (self.gelombang - 1) * 0.42)

    @property
    def langkah_maju_giliran(self) -> float:
        if not self.mode_endless:
            return config.LANGKAH_MAJU_KAPAL_M
        return min(26.0, 14.0 + (self.gelombang - 1) * 1.6)

    @property
    def faktor_laju(self) -> float:
        if not self.mode_endless:
            return 1.0
        return round(self.kecepatan_maju_realtime / 1.9, 2)

    @property
    def sisa_giliran_angin(self) -> int:
        """Jumlah giliran tersisa sebelum profil angin berganti."""
        return config.GILIRAN_GANTI_ANGIN - ((self.giliran - 1) % config.GILIRAN_GANTI_ANGIN)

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
            _simpan_rekor(self.rekor_tertinggi)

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

    def _buat_armada_endless(self, nomor_gelombang: int) -> list[Kapal]:
        """Bangkitkan armada Normandy dengan tingkat kesulitan yang terus meningkat tanpa batas."""
        rng = random.Random(self.seed_awal * 97 + nomor_gelombang * 31)
        jumlah = min(5, 2 + (nomor_gelombang + 1) // 2)  # Wave 1: 3 kapal, Wave 3: 4 kapal, Wave 5+: 5 kapal
        # Jarak awal menyebar dari 165 m hingga 265 m agar kapal langsung menantang
        rentang_awal = max(148.0, 178.0 - nomor_gelombang * 3.0)
        jarak_antar = max(24.0, (268.0 - rentang_awal) / max(1, jumlah - 1))

        armada: list[Kapal] = []
        for idx in range(1, jumlah + 1):
            # Makin tinggi gelombang, proporsi Destroyer agresif (J2, alpha=0.03) meningkat
            peluang_j2 = min(0.75, 0.25 + (nomor_gelombang - 1) * 0.12)
            jenis = 2 if (idx > 1 and rng.random() < peluang_j2) else 1
            alpha = ALPHA_KAPAL_1 if jenis == 1 else ALPHA_KAPAL_2
            # HP meningkat bertahap agar tembakan pertama tidak langsung menyapu gelombang
            hp_dasar = 75 if jenis == 1 else 85
            bonus_hp = ((nomor_gelombang - 1) // 2) * 20
            hp = hp_dasar + bonus_hp

            x_awal = min(272.0, rentang_awal + (idx - 1) * jarak_antar + rng.uniform(-5.0, 5.0))
            sudut_deg = rng.uniform(10.0, 15.0)
            armada.append(
                Kapal(
                    id_kapal=idx,
                    jenis=jenis,
                    x=x_awal,
                    sudut_rad=math.radians(sudut_deg),
                    alpha=alpha,
                    hp=hp,
                    hp_maks=hp,
                    v0=config.V0_KAPAL,
                    riwayat_sudut_deg=[sudut_deg],
                    x_visual=min(288.0, x_awal + 18.0),  # Berlayar masuk dari cakrawala
                )
            )
        return armada

    def mulai_level(self, indeks_level: int) -> None:
        self.level_indeks = indeks_level
        self.gelombang = indeks_level + 1
        self.giliran = 1
        self.poin_aksi = config.POIN_AKSI_MAKS
        self.ketahanan_benteng = config.KETAHANAN_BENTENG_MAKS
        self.indeks_pos_meriam = 0
        self.indeks_sampel_mc = 0
        self.indeks_target_kapal = 0
        self.indeks_fase_angin = 0
        self.data_angin_lama = False
        self.alasan_kalah = ""
        self.animasi_peluru = None
        self.animasi_suar = None
        self.antrean_kapal = []
        self.jejak_terakhir = []
        self.x_jatuh_terakhir = None
        self.titik_ledak = None
        self.waktu_ledak = 0.0
        self.tembakan_pemain = 0
        self.kena_pemain = 0
        self.suar_diluncurkan = 0
        if indeks_level == 0:
            self.skor = 0
            self.kapal_tenggelam_total = 0
        self.efek_antrean.clear()

        self.angin_asli = buat_profil_angin_game(0, self.gelombang)
        self.data_angin_suar = {y: self.angin_asli(y) for y in KETINGGIAN_AWAL}

        if self.mode_endless:
            self.kapal_list = self._buat_armada_endless(self.gelombang)
            self.banner_gelombang = f"GELOMBANG {self.gelombang} - ARMADA MENDEKAT"
            self.waktu_banner = 2.4
        else:
            _, daftar_kapal = config.DAFTAR_LEVEL[indeks_level]
            self.kapal_list = []
            for idx, (jenis, x_awal, sudut_deg) in enumerate(daftar_kapal, start=1):
                alpha = ALPHA_KAPAL_1 if jenis == 1 else ALPHA_KAPAL_2
                hp = config.HP_KAPAL_1 if jenis == 1 else config.HP_KAPAL_2
                self.kapal_list.append(
                    Kapal(
                        id_kapal=idx,
                        jenis=jenis,
                        x=x_awal,
                        sudut_rad=math.radians(sudut_deg),
                        alpha=alpha,
                        hp=hp,
                        hp_maks=hp,
                        v0=config.V0_KAPAL,
                        riwayat_sudut_deg=[sudut_deg],
                    )
                )
            self.banner_gelombang = ""
            self.waktu_banner = 0.0

        self.fase = FASE_GILIRAN_PEMAIN
        self._invalidate_cache()
        self.log.tambah(f"{self.nama_level} dimulai. Data angin awal: 0, 80, 160 m.")

    def _mulai_gelombang_berikut_endless(self) -> None:
        """Transisi langsung ke gelombang berikutnya tanpa henti (gaya Chrome Dino)."""
        self._tambah_skor(400 + self.gelombang * 100)
        self.gelombang += 1
        self.poin_aksi = config.POIN_AKSI_MAKS
        self.indeks_sampel_mc = 0
        self.indeks_target_kapal = 0
        self.antrean_kapal = []
        self.animasi_peluru = None
        # Perbaikan benteng kecil sebagai hadiah bertahan melewati gelombang
        perbaikan = min(15, config.KETAHANAN_BENTENG_MAKS - self.ketahanan_benteng)
        self.ketahanan_benteng += perbaikan

        # Angin ikut berubah setiap gelombang baru agar pemain terus memanfaatkan suar Lagrange
        self.indeks_fase_angin += 1
        self.angin_asli = buat_profil_angin_game(self.indeks_fase_angin, self.gelombang)
        self.data_angin_lama = True

        self.kapal_list = self._buat_armada_endless(self.gelombang)
        self.fase = FASE_GILIRAN_PEMAIN
        self.banner_gelombang = f"GELOMBANG {self.gelombang} - LAJU {self.faktor_laju:.1f}x"
        self.waktu_banner = 2.8
        self._invalidate_cache()
        self._tambah_efek("menang", x=150.0, y=28.0, label=f"Gelombang {self.gelombang}!")
        ket_repair = f" Benteng +{perbaikan}." if perbaikan > 0 else ""
        self.log.tambah(
            f"Gelombang {self.gelombang} tiba ({len(self.kapal_list)} kapal, laju {self.faktor_laju:.1f}x).{ket_repair}"
        )

    def atur_mode(self, mode_endless: bool) -> None:
        self.mode_endless = mode_endless
        self.ulang_game()

    def ulang_level(self) -> None:
        if self.mode_endless:
            self.ulang_game()
        else:
            self.mulai_level(self.level_indeks)

    def ulang_game(self) -> None:
        self.seed_counter = self.seed_awal
        self.mulai_level(0)

    def lanjut_level_berikut(self) -> None:
        if self.fase == FASE_MENANG_LEVEL and self.level_indeks + 1 < len(config.DAFTAR_LEVEL):
            self.mulai_level(self.level_indeks + 1)

    def _invalidate_cache(self) -> None:
        self._cache_kunci_prediksi = None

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

    def pilih_target_id(self, id_kapal: int) -> bool:
        hidup = self.kapal_hidup
        for idx, k in enumerate(hidup):
            if k.id_kapal == id_kapal:
                if self.indeks_target_kapal != idx:
                    self.indeks_target_kapal = idx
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

    def _kunci_dasar_mc(self) -> tuple:
        """Kunci simulasi MC; posisi target tidak ikut karena hanya memengaruhi klasifikasi kena."""
        return (
            self.x_meriam,
            round(self.sudut_deg, 3),
            round(self.v0, 3),
            self.jumlah_sampel_mc,
            self._ambil_seed_mc(),
            tuple(sorted(self.data_angin_suar.items())),
        )

    def _proses_mc(self) -> None:
        kunci = self._kunci_dasar_mc()
        if self._mc_future is not None:
            if not self._mc_future.done():
                return
            future = self._mc_future
            kunci_future = self._mc_kunci_future
            self._mc_future = None
            self._mc_kunci_future = None
            try:
                hasil = future.result()
            except Exception:
                hasil = None
            if hasil is not None and kunci_future == kunci:
                self._mc_dasar = hasil
                self._mc_kunci_dasar = kunci_future
                return
        if self._mc_dasar is not None and self._mc_kunci_dasar == kunci:
            return
        # Tunda simulasi sampai sudut/kecepatan berhenti berubah agar drag tidak memicu hitung tiap frame.
        if self._mc_dasar is not None and self._mc_stabil_dt < 0.08:
            return
        if self._mc_eksekutor is None:
            self._mc_eksekutor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="mc-meriam")
        self._mc_kunci_future = kunci
        self._mc_future = self._mc_eksekutor.submit(
            simulasi_monte_carlo,
            self.v0,
            math.radians(self.sudut_deg),
            0.0,
            self.fungsi_angin_prediksi,
            n_sampel=self.jumlah_sampel_mc,
            seed=self._ambil_seed_mc(),
            sigma_w=config.SIGMA_ANGIN,
            sigma_v=config.SIGMA_V0,
            h=config.H_SIMULASI_MC,
            radius_kena=config.RADIUS_KENA_KAPAL,
            x_awal=self.x_meriam,
        )

    def ambil_monte_carlo(self) -> HasilMonteCarlo | None:
        target = self.target_aktif
        if target is None:
            return None
        self._proses_mc()
        dasar = self._mc_dasar
        if dasar is None:
            return None
        # Titik jatuh hanya bergantung pada tembakan/angin; posisi target cukup untuk menghitung kena.
        n_kena = sum(
            1
            for x_jatuh in dasar.titik_jatuh
            if abs(x_jatuh - target.x) <= config.RADIUS_KENA_KAPAL
        )
        n_sampel = dasar.n_sampel
        p_hat = n_kena / n_sampel
        return HasilMonteCarlo(
            peluang=p_hat,
            se=math.sqrt(p_hat * (1.0 - p_hat) / n_sampel),
            n_kena=n_kena,
            n_sampel=n_sampel,
            titik_jatuh=dasar.titik_jatuh,
            seed=dasar.seed,
        )

    def tembak_pemain(self) -> bool:
        if self.fase != FASE_GILIRAN_PEMAIN or self.poin_aksi < config.BIAYA_TEMBAK:
            return False

        self.poin_aksi -= config.BIAYA_TEMBAK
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
        self.animasi_peluru = PeluruAnimasi(
            pemilik="pemain",
            lintasan=hasil.lintasan,
            x_jatuh=hasil.x_jatuh,
            t_jatuh=hasil.t_jatuh,
            kecepatan_putar=2.2 if self.mode_endless else 1.8,
        )
        self._tambah_efek(
            "tembak_pemain",
            x=self.x_meriam,
            y=4.0,
            sudut_deg=self.sudut_deg,
        )
        self.fase = FASE_ANIMASI_PEMAIN
        return True

    def luncurkan_suar(self, ketinggian_m: float | None = None) -> bool:
        if self.fase != FASE_GILIRAN_PEMAIN or self.poin_aksi < config.BIAYA_SUAR:
            return False

        if ketinggian_m is None:
            ketinggian_m = self.ketinggian_suar_terpilih
        if ketinggian_m not in KETINGGIAN_SUAR:
            raise ValueError(f"Ketinggian suar tidak valid: {ketinggian_m}")

        self.poin_aksi -= config.BIAYA_SUAR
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
        if self.fase != FASE_GILIRAN_PEMAIN or self.poin_aksi < config.BIAYA_TAMBAH_SAMPEL:
            return False
        if self.indeks_sampel_mc >= len(config.TINGKAT_SAMPEL_MC) - 1:
            return False

        self.poin_aksi -= config.BIAYA_TAMBAH_SAMPEL
        self.indeks_sampel_mc += 1
        self.log.tambah(f"Sampel Monte Carlo naik ke N={self.jumlah_sampel_mc}.")
        return True

    def pindah_meriam(self) -> bool:
        if self.fase != FASE_GILIRAN_PEMAIN or self.poin_aksi < config.BIAYA_PINDAH_MERIAM:
            return False

        self.poin_aksi -= config.BIAYA_PINDAH_MERIAM
        self.indeks_pos_meriam = 1 - self.indeks_pos_meriam
        self._invalidate_cache()
        self._tambah_efek(
            "pindah",
            x=self.x_meriam,
            y=5.0,
            label=f"Pindah ke Pos {self.indeks_pos_meriam + 1}",
        )
        self.log.tambah(
            f"Meriam pindah ke Pos {self.indeks_pos_meriam + 1} (x={self.x_meriam:.0f} m)."
        )
        return True

    def akhiri_giliran_pemain(self) -> bool:
        if self.fase != FASE_GILIRAN_PEMAIN:
            return False
        self.antrean_kapal = [k.id_kapal for k in self.kapal_hidup]
        if not self.antrean_kapal:
            self._selesaikan_level()
            return True
        self._mulai_tembakan_kapal_berikut()
        return True

    def _selesaikan_level(self) -> None:
        if self.mode_endless:
            self._mulai_gelombang_berikut_endless()
            return

        if self.level_indeks + 1 >= len(config.DAFTAR_LEVEL):
            self.fase = FASE_MENANG_GAME
            self._tambah_efek("menang", label="Semua level selesai")
            self.log.tambah("Semua level selesai. Benteng aman.")
        else:
            self.fase = FASE_MENANG_LEVEL
            self._tambah_efek("menang", label=f"{self.nama_level} selesai")
            self.log.tambah(f"{self.nama_level} selesai. Lanjut ke level berikut.")

    def _cari_kapal(self, id_kapal: int) -> Kapal | None:
        for k in self.kapal_list:
            if k.id_kapal == id_kapal:
                return k
        return None

    def _mulai_tembakan_kapal_berikut(self) -> None:
        while self.antrean_kapal:
            id_kapal = self.antrean_kapal.pop(0)
            kapal = self._cari_kapal(id_kapal)
            if kapal is None or not kapal.hidup:
                continue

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
            hasil_tembak = simulasi_lintasan(
                v0=kapal.v0,
                theta_rad=kapal.sudut_rad,
                fungsi_angin=angin_kapal,
                h=config.H_SIMULASI_UTAMA,
                metode="rk4",
                x_awal=0.0,
                simpan_lintasan=True,
            )
            lintasan_dunia = [(kapal.x - lx, ly) for lx, ly in hasil_tembak.lintasan]
            x_jatuh_dunia = kapal.x - hasil_tembak.x_jatuh
            kapal.x_jatuh_terakhir = x_jatuh_dunia

            self.animasi_peluru = PeluruAnimasi(
                pemilik="kapal",
                lintasan=lintasan_dunia,
                x_jatuh=x_jatuh_dunia,
                t_jatuh=hasil_tembak.t_jatuh,
                kecepatan_putar=2.2 if self.mode_endless else 1.9,
                id_kapal=kapal.id_kapal,
            )
            self._tambah_efek(
                "tembak_kapal",
                x=kapal.x,
                y=4.0,
                sudut_deg=180.0 - math.degrees(kapal.sudut_rad),
            )
            self.fase = FASE_ANIMASI_KAPAL
            return

        self._majukan_kapal_dan_giliran_baru()

    def _selesaikan_tembakan_pemain(self, x_jatuh: float) -> None:
        self.jejak_terakhir = list(self.animasi_peluru.lintasan) if self.animasi_peluru else []
        self.x_jatuh_terakhir = x_jatuh
        kena_list = []
        for k in self.kapal_hidup:
            if abs(x_jatuh - k.x) <= config.RADIUS_KENA_KAPAL:
                k.hp = max(0, k.hp - config.DAMAGE_PEMAIN)
                kena_list.append(k)

        if kena_list:
            self.kena_pemain += 1
            self.titik_ledak = (x_jatuh, 0.0, "kena")
            tenggelam_kapal = [k for k in kena_list if not k.hidup]
            poin_dapat = 100 * len(kena_list)
            for kt in tenggelam_kapal:
                self.kapal_tenggelam_total += 1
                poin_dapat += 250 if kt.jenis == 1 else 350
            self._tambah_skor(poin_dapat)

            if tenggelam_kapal:
                self._tambah_efek("tenggelam", x=x_jatuh, y=2.0, label=f"TENGGELAM! +{poin_dapat}")
                self.log.tambah(f"Kena di {x_jatuh:.1f} m. {len(tenggelam_kapal)} kapal tenggelam (+{poin_dapat}).")
            else:
                self._tambah_efek("kena_kapal", x=x_jatuh, y=2.0, label=f"-{config.DAMAGE_PEMAIN} HP (+{poin_dapat})")
                self.log.tambah(f"Kena di {x_jatuh:.1f} m. Kapal rusak -{config.DAMAGE_PEMAIN} HP.")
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
            self._selesaikan_level()
            return

        self.fase = FASE_GILIRAN_PEMAIN

    def _selesaikan_tembakan_kapal(self, id_kapal: int | None, x_jatuh: float) -> None:
        selisih = abs(x_jatuh - self.x_meriam)
        if selisih <= config.RADIUS_KENA_MERIAM_LANGSUNG:
            self.ketahanan_benteng = max(0, self.ketahanan_benteng - config.DAMAGE_KAPAL_LANGSUNG)
            self.titik_ledak = (x_jatuh, 0.0, "kena")
            self._tambah_efek(
                "kena_benteng",
                x=x_jatuh,
                y=3.0,
                label=f"-{config.DAMAGE_KAPAL_LANGSUNG} Benteng",
            )
            self.log.tambah(
                f"Kapal {id_kapal} mengenai meriam (-{config.DAMAGE_KAPAL_LANGSUNG} benteng)."
            )
        elif selisih <= config.RADIUS_KENA_MERIAM_DEKAT:
            self.ketahanan_benteng = max(0, self.ketahanan_benteng - config.DAMAGE_KAPAL_DEKAT)
            self.titik_ledak = (x_jatuh, 0.0, "kena")
            self._tambah_efek(
                "kena_benteng",
                x=x_jatuh,
                y=3.0,
                label=f"-{config.DAMAGE_KAPAL_DEKAT} Benteng",
            )
            self.log.tambah(
                f"Kapal {id_kapal} dekat meriam ({selisih:.1f} m, -{config.DAMAGE_KAPAL_DEKAT} benteng)."
            )
        else:
            self.titik_ledak = (x_jatuh, 0.0, "laut")
            self._tambah_efek("laut", x=x_jatuh, y=0.0, label="")
            self.log.tambah(f"Tembakan kapal {id_kapal} jatuh di {x_jatuh:.1f} m.")
        self.waktu_ledak = 0.8

        if self.ketahanan_benteng <= 0:
            self.fase = FASE_KALAH
            self.alasan_kalah = "Ketahanan benteng habis."
            self._tambah_efek("kalah", label=self.alasan_kalah)
            return

        self._mulai_tembakan_kapal_berikut()

    def _majukan_kapal_dan_giliran_baru(self) -> None:
        langkah = self.langkah_maju_giliran
        for k in self.kapal_hidup:
            k.x_visual = k.x_tampil
            k.x = max(config.BATAS_PANTAI_KALAH_M, k.x - langkah)
            if k.x <= config.BATAS_PANTAI_KALAH_M:
                self.fase = FASE_KALAH
                self.alasan_kalah = f"Kapal {k.id_kapal} berhasil mendarat di pantai."
                self._tambah_efek("kalah", x=k.x, y=2.0, label=self.alasan_kalah)
                self.log.tambah(self.alasan_kalah)
                return

        if self.kapal_hidup:
            terdekat = min(self.kapal_hidup, key=lambda item: item.x)
            self._tambah_efek(
                "kapal_maju",
                x=terdekat.x,
                y=6.0,
                label=f"Armada maju (-{langkah:.0f}m)",
            )

        self.giliran += 1
        self.poin_aksi = config.POIN_AKSI_MAKS
        self.indeks_sampel_mc = 0

        if (self.giliran - 1) % config.GILIRAN_GANTI_ANGIN == 0:
            self.indeks_fase_angin += 1
            self.angin_asli = buat_profil_angin_game(self.indeks_fase_angin, self.gelombang)
            self.data_angin_lama = True
            self.log.tambah(f"Giliran {self.giliran}: angin berubah. Ukur ulang dengan suar.")
        else:
            self.log.tambah(f"Giliran {self.giliran} dimulai.")

        self.fase = FASE_GILIRAN_PEMAIN
        self._invalidate_cache()

    def update(self, dt: float, jeda_realtime: bool = False) -> None:
        kunci_mc = self._kunci_dasar_mc()
        if kunci_mc == self._mc_kunci_terlihat:
            self._mc_stabil_dt = min(1.0, self._mc_stabil_dt + dt)
        else:
            self._mc_kunci_terlihat = kunci_mc
            self._mc_stabil_dt = 0.0
        self._proses_mc()

        if self.waktu_banner > 0.0:
            self.waktu_banner = max(0.0, self.waktu_banner - dt)

        # Pada mode Tanpa Batas, armada terus merapat ke pantai Normandy secara real-time!
        if (
            self.mode_endless
            and not jeda_realtime
            and self.fase in (FASE_GILIRAN_PEMAIN, FASE_ANIMASI_PEMAIN)
        ):
            v_maju = self.kecepatan_maju_realtime
            for k in self.kapal_hidup:
                # Kapal Jenis 2 (Korvet/Destroyer) sedikit lebih gesit daripada LST berat
                v_kapal = v_maju * (1.15 if k.jenis == 2 else 0.95)
                k.x = max(config.BATAS_PANTAI_KALAH_M, k.x - v_kapal * dt)
                if k.x_visual is None:
                    k.x_visual = k.x
                elif k.x_visual > k.x:
                    k.x_visual = max(k.x, k.x_visual - max(v_kapal * 1.8, (k.x_visual - k.x) * 3.0) * dt)
                else:
                    k.x_visual = k.x

                if k.x <= config.BATAS_PANTAI_KALAH_M:
                    self.fase = FASE_KALAH
                    self.animasi_peluru = None
                    self.alasan_kalah = f"Kapal K{k.id_kapal} menembus rintangan pantai 40 m."
                    self._tambah_efek("kalah", x=k.x, y=2.0, label=self.alasan_kalah)
                    self.log.tambah(self.alasan_kalah)
                    return
        else:
            # Interpolasi posisi visual kapal saat jeda atau mode kampanye
            for k in self.kapal_list:
                if k.x_visual is None:
                    k.x_visual = k.x
                elif abs(k.x_visual - k.x) > 0.05:
                    k.x_visual += (k.x - k.x_visual) * min(1.0, dt * 2.8)
                else:
                    k.x_visual = k.x

        if self.waktu_ledak > 0.0:
            self.waktu_ledak = max(0.0, self.waktu_ledak - dt)
        if self.animasi_suar is not None:
            self.animasi_suar.waktu_sisa -= dt
            if self.animasi_suar.waktu_sisa <= 0.0:
                self.animasi_suar = None

        if self.animasi_peluru is None:
            return

        self.animasi_peluru.waktu_berjalan += dt
        if (
            self.animasi_peluru.waktu_berjalan * self.animasi_peluru.kecepatan_putar
            >= self.animasi_peluru.t_jatuh
        ):
            peluru = self.animasi_peluru
            self.animasi_peluru = None
            if peluru.pemilik == "pemain":
                self._selesaikan_tembakan_pemain(peluru.x_jatuh)
            else:
                self._selesaikan_tembakan_kapal(peluru.id_kapal, peluru.x_jatuh)
