"""Entitas state untuk game Meriam Pantai."""

from dataclasses import dataclass, field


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
    gradien_terakhir: float = 0.0
    meleset_terakhir: float | None = None
    riwayat_sudut_deg: list[float] = field(default_factory=list)
    riwayat_meleset: list[float] = field(default_factory=list)
    x_jatuh_terakhir: float | None = None
    x_visual: float | None = None

    def __post_init__(self) -> None:
        if self.x_visual is None:
            self.x_visual = self.x

    @property
    def x_tampil(self) -> float:
        return self.x if self.x_visual is None else self.x_visual

    @property
    def sedang_maju(self) -> bool:
        return self.x_visual is not None and abs(self.x_visual - self.x) > 0.35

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

    tipe: str  # "tembak_pemain", "tembak_kapal", "kena_kapal", "tenggelam", "laut", "kena_benteng", "suar", "pindah", "menang", "kalah"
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
