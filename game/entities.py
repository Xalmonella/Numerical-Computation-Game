"""Entitas state untuk game Meriam Pantai."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class SpesifikasiKapal:
    """Profil taktis tiap kelas kapal perang Armada Normandy 1944."""

    jenis: int
    kode: str
    nama: str
    hp_dasar: int
    faktor_kecepatan: float
    interval_tembak: float
    alpha_gd: float
    damage_langsung: int
    damage_dekat: int
    jumlah_salvo: int
    radius_kena: float
    hadiah_dana: int
    hadiah_skor: int
    v0: float = 68.0


@dataclass
class Kapal:
    id_kapal: int
    jenis: int
    x: float
    sudut_rad: float
    alpha: float
    hp: int
    hp_maks: int
    v0: float
    kode_kelas: str = "LCT"
    nama_kelas: str = "Pendarat"
    faktor_kecepatan: float = 1.0
    damage_langsung: int = 25
    damage_dekat: int = 12
    jumlah_salvo: int = 1
    radius_kena: float = 10.0
    hadiah_dana: int = 90
    hadiah_skor: int = 250
    gradien_terakhir: float = 0.0
    meleset_terakhir: float | None = None
    riwayat_sudut_deg: list[float] = field(default_factory=list)
    riwayat_meleset: list[float] = field(default_factory=list)
    x_jatuh_terakhir: float | None = None
    cooldown_tembak: float = 6.5
    interval_tembak: float = 7.5
    belum_muncul: bool = True

    @property
    def hidup(self) -> bool:
        return self.hp > 0

    @property
    def terkunci_bahaya(self) -> bool:
        """True jika tembakan GD terakhir sudah sangat dekat dengan meriam."""
        return self.meleset_terakhir is not None and abs(self.meleset_terakhir) <= 24.0


@dataclass
class PeluruAnimasi:
    pemilik: str  # "pemain" atau "kapal"
    lintasan: list[tuple[float, float]]
    x_jatuh: float
    t_jatuh: float
    waktu_berjalan: float = 0.0
    kecepatan_putar: float = 1.6
    selesai: bool = False
    id_kapal: int | None = None
    damage_langsung: int = 25
    damage_dekat: int = 12
    nama_kapal: str = ""

    def progres(self) -> float:
        return min(1.0, (self.waktu_berjalan * self.kecepatan_putar) / max(self.t_jatuh, 0.05))

    def posisi_saat_ini(self) -> tuple[float, float]:
        if not self.lintasan:
            return (self.x_jatuh, 0.0)
        indeks = int(self.progres() * (len(self.lintasan) - 1))
        return self.lintasan[indeks]

    def jejak_sejauh_ini(self) -> list[tuple[float, float]]:
        if not self.lintasan:
            return []
        indeks = max(1, int(self.progres() * (len(self.lintasan) - 1)))
        return self.lintasan[: indeks + 1]


@dataclass
class SuarAnimasi:
    x: float
    ketinggian_target: float
    kecepatan_angin: float
    waktu_sisa: float = 2.2
    durasi_total: float = 2.2

    @property
    def progres_naik(self) -> float:
        terlalu = self.durasi_total - self.waktu_sisa
        return min(1.0, max(0.0, terlalu / 0.45))


@dataclass
class EfekEvent:
    """Sinyal ringan dari GameState ke renderer/audio tanpa mengikat state ke Pygame."""

    tipe: str  # "tembak_pemain", "tembak_kapal", "kena_kapal", "tenggelam", "laut", "kena_benteng", "suar", "pindah", "menang", "kalah", "kapal_muncul"
    x: float = 0.0
    y: float = 0.0
    label: str = ""
    sudut_deg: float = 45.0


@dataclass
class RiwayatLog:
    baris: list[str] = field(default_factory=list)
    maks_baris: int = 12

    def tambah(self, teks: str) -> None:
        self.baris.append(teks)
        if len(self.baris) > self.maks_baris:
            self.baris = self.baris[-self.maks_baris :]
