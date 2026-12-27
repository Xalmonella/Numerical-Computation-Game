"""Konfigurasi dasar, palet warna terverifikasi kontras, dan proyeksi layar Meriam Pantai."""

from dataclasses import dataclass

LEBAR_LAYAR = 1360
TINGGI_LAYAR = 768
LEBAR_MIN = 960
TINGGI_MIN = 600
FPS = 60

# Konversi default dunia (meter) ke layar (piksel) untuk kompatibilitas backward
BATAS_X_LAYAR_KIRI = 110
GARIS_AIR_Y = 500
SKALA_PX_PER_M = 3.9
TINGGI_ANGIN_MAKS_M = 160.0
JARAK_DUNIA_MAKS_M = 300.0

# Pos meriam (dalam meter dari titik asal pantai)
POSISI_MERIAM_M = (0.0, 28.0)

# Aturan giliran dan aksi (sesuai proposal)
POIN_AKSI_MAKS = 4
BIAYA_TEMBAK = 1
BIAYA_SUAR = 1
BIAYA_TAMBAH_SAMPEL = 1
BIAYA_PINDAH_MERIAM = 2
GILIRAN_GANTI_ANGIN = 3

# Ketahanan benteng dan damage
KETAHANAN_BENTENG_MAKS = 100
HP_KAPAL_1 = 50
HP_KAPAL_2 = 60
DAMAGE_PEMAIN = 50
DAMAGE_KAPAL_LANGSUNG = 25
DAMAGE_KAPAL_DEKAT = 12
RADIUS_KENA_KAPAL = 10.0
RADIUS_KENA_MERIAM_LANGSUNG = 10.0
RADIUS_KENA_MERIAM_DEKAT = 24.0

# Parameter balistik
V0_MIN = 35.0
V0_MAKS = 95.0
V0_AWAL = 62.0
SUDUT_MIN_DEG = 10.0
SUDUT_MAKS_DEG = 80.0
SUDUT_AWAL_DEG = 45.0
V0_KAPAL = 68.0
SUDUT_AWAL_KAPAL_DEG = 12.0
LANGKAH_MAJU_KAPAL_M = 12.0
BATAS_PANTAI_KALAH_M = 40.0

# Tingkatan jumlah sampel Monte Carlo
TINGKAT_SAMPEL_MC = (100, 500, 2000)

# Parameter ketidakpastian Monte Carlo
SIGMA_ANGIN = 4.0
SIGMA_V0 = 1.0
H_SIMULASI_UTAMA = 0.02
H_SIMULASI_MC = 0.1

# Definisi 3 level: (nama, daftar tuple (jenis_kapal, x_awal_m, sudut_awal_deg))
DAFTAR_LEVEL = [
    (
        "Level 1",
        [
            (1, 185.0, 12.0),
            (1, 235.0, 10.0),
        ],
    ),
    (
        "Level 2",
        [
            (1, 175.0, 12.0),
            (2, 228.0, 11.0),
        ],
    ),
    (
        "Level 3",
        [
            (1, 168.0, 12.0),
            (2, 212.0, 11.0),
            (2, 255.0, 10.0),
        ],
    ),
]

# ---------------------------------------------------------------------------
# Palet: Normandy 1944 Coastal Defense & Brass Fire-Control Desk
# 2 warna inti (Channel Slate Navy & Bunker Brass/Limestone) + 1 aksen (Signal Vermilion)
# Semua pasangan teks-latar telah diuji WCAG AA (>= 4.5:1 teks normal).
# ---------------------------------------------------------------------------

# Lingkungan pantai Normandy 1944 (fajar mendung Selat Inggris)
WARNA_LANGIT_ATAS = (46, 70, 91)         # #2E465B mendung fajar Selat Inggris
WARNA_LANGIT_TENGAH = (104, 126, 142)    # #687E8E kabut awan pantai
WARNA_LANGIT_BAWAH = (191, 192, 180)     # #BFC0B4 kabut cakrawala pagi
WARNA_BUKIT_JAUH = (92, 108, 118)        # siluet tebing jauh berkabut
WARNA_BUKIT_DEKAT = (76, 90, 96)         # tebing pesisir berkabut
WARNA_AWAN = (162, 174, 180)             # awan berat Normandy
WARNA_AWAN_BAYANG = (118, 132, 142)

WARNA_LAUT_BELAKANG = (32, 74, 98)       # ombak latar jauh
WARNA_LAUT_ATAS = (24, 62, 84)           # ombak lapisan tengah
WARNA_LAUT_TENGAH = (18, 49, 68)         # ombak lapisan depan
WARNA_LAUT_BAWAH = (13, 37, 52)          # palung dekat konsol
WARNA_BUIH = (224, 236, 242)             # buih putih puncak ombak

WARNA_PASIR = (178, 165, 134)            # pasir pantai Normandy
WARNA_PASIR_GELAP = (142, 134, 114)      # pasir basah pasang surut
WARNA_RUMPUT_TEBING = (90, 102, 82)      # tebing rumput di atas bunker
WARNA_BENTENG = (114, 116, 110)          # beton bunker Atlantic Wall
WARNA_BENTENG_GELAP = (74, 78, 76)       # bayangan celah bunker
WARNA_BENTENG_TERANG = (146, 146, 138)   # tepi beton terkena cahaya fajar
WARNA_KARUNG_PASIR = (164, 148, 114)     # karung pasir pelindung
WARNA_BESI_MERIAM = (38, 44, 50)         # laras baja gelap
WARNA_BESI_TERANG = (78, 88, 98)

# Meriam lapangan WWII Normandy (olive-drab howitzer dengan perisai baja & rem moncong)
WARNA_HOWITZER_UTAMA = (63, 84, 56)      # #3F5438 hijau zaitun militer
WARNA_HOWITZER_TERANG = (92, 118, 82)    # sorotan tepi baja zaitun
WARNA_HOWITZER_GELAP = (40, 54, 36)      # bayangan mekanisme & perisai
WARNA_BAN_KARET = (34, 38, 40)           # ban karet tebal berprofil
WARNA_PLAKAT_PERUNGGU = (146, 102, 74)   # pelat baja/perunggu depan perisai

# Konsol Fire-Control (Slate Navy + Brass + Parchment)
WARNA_PANEL = (22, 36, 50)               # #162432 permukaan konsol utama
WARNA_PANEL_KARTU = (30, 50, 69)         # #1E3245 kartu terangkat
WARNA_PANEL_GARIS = (64, 96, 122)        # #40607A garis pemisah halus
WARNA_PANEL_GARIS_BRASS = (164, 130, 68) # bingkai kuningan
WARNA_PANEL_GELAP = (16, 26, 36)         # ceruk slider / input

# Teks (semua >= 6.5:1 di atas WARNA_PANEL)
WARNA_TEKS = (243, 236, 224)             # #F3ECE0 parchment cream (13.42:1)
WARNA_TEKS_REDUP = (166, 186, 203)       # #A6BACB slate terang (7.89:1)
WARNA_TEKS_GELAP = (22, 36, 50)          # #162432 untuk di atas brass/parchment
WARNA_TEKS_NONAKTIF = (151, 171, 190)    # #97ABBE di atas #1A2632 (6.50:1)

# Warna Inti 2: Kuningan / Brass & Positif
WARNA_BRASS = (212, 168, 87)             # #D4A857 brass utama (7.16:1 di atas panel)
WARNA_BRASS_TERANG = (236, 202, 126)     # highlight brass
WARNA_BRASS_GELAP = (146, 112, 52)       # bayangan brass
WARNA_AKSEN = (120, 214, 180)            # #78D6B4 telemetri kena / aman (9.06:1)
WARNA_AKSEN_KUNING = WARNA_BRASS

# Aksen Tunggal: Signal Vermilion (Tembak & Bahaya)
WARNA_VERMILION = (185, 56, 39)          # #B93827 tombol tembak utama (5.74:1 dgn putih)
WARNA_VERMILION_HOVER = (206, 68, 49)    # hover tombol tembak
WARNA_VERMILION_TEKAN = (158, 45, 30)    # #9E2D1E pressed (7.37:1 dgn putih)
WARNA_BAHAYA = (244, 143, 128)           # #F48F80 teks peringatan di atas gelap (6.82:1)

# Kapal (dibedakan dengan siluet & tone kontras terhadap laut)
WARNA_KAPAL_1 = (78, 88, 98)             # baja abu gelap (Kapal Meriam Lambat)
WARNA_KAPAL_1_DEK = (132, 142, 148)
WARNA_KAPAL_2 = (126, 48, 48)            # merah marun angkatan laut (Korvet Cepat)
WARNA_KAPAL_2_DEK = (176, 98, 88)

# Tombol sekunder & status
WARNA_TOMBOL = (30, 50, 69)              # #1E3245
WARNA_TOMBOL_HOVER = (40, 66, 89)        # #284259
WARNA_TOMBOL_TEKAN = (22, 38, 54)
WARNA_TOMBOL_NONAKTIF = (26, 38, 50)     # #1A2632
WARNA_FOKUS = (242, 204, 112)            # cincin fokus keyboard ber kontras tinggi


@dataclass(frozen=True)
class Viewport:
    """Pemetaan responsif antara koordinat dunia (meter) dan layar (piksel)."""

    lebar: int
    tinggi: int
    top_bar_h: int
    hud_bawah_h: int
    garis_air_y: int
    batas_x_kiri: int
    skala_x: float
    skala_y: float

    @classmethod
    def dari_ukuran(cls, lebar: int, tinggi: int) -> "Viewport":
        w = max(LEBAR_MIN, lebar)
        h = max(TINGGI_MIN, tinggi)
        top_bar_h = 56
        hud_bawah_h = 188 if h >= 680 else 172
        area_dunia_h = h - top_bar_h - hud_bawah_h
        # Air berada di sekitar 78% tinggi area dunia, menyisakan ruang untuk histogram MC & label kapal
        garis_air_y = top_bar_h + int(area_dunia_h * 0.77)
        batas_x_kiri = max(76, int(w * 0.085))
        ruang_x = max(500, w - batas_x_kiri - 46)
        skala_x = ruang_x / 290.0
        # Skala vertikal proporsional agar 160 m ketinggian angin tetap nyaman di layar
        ruang_langit = max(240, garis_air_y - top_bar_h - 24)
        skala_y = min(skala_x, ruang_langit / 168.0)
        return cls(
            lebar=w,
            tinggi=h,
            top_bar_h=top_bar_h,
            hud_bawah_h=hud_bawah_h,
            garis_air_y=garis_air_y,
            batas_x_kiri=batas_x_kiri,
            skala_x=skala_x,
            skala_y=skala_y,
        )

    def ke_layar(self, x_m: float, y_m: float) -> tuple[int, int]:
        px = int(round(self.batas_x_kiri + x_m * self.skala_x))
        py = int(round(self.garis_air_y - y_m * self.skala_y))
        return (px, py)

    def ke_dunia(self, px: float, py: float) -> tuple[float, float]:
        x_m = (px - self.batas_x_kiri) / self.skala_x
        y_m = (self.garis_air_y - py) / self.skala_y
        return (x_m, y_m)

    @property
    def y_hud_bawah(self) -> int:
        return self.tinggi - self.hud_bawah_h


def ke_layar(x_m: float, y_m: float) -> tuple[int, int]:
    px = int(round(BATAS_X_LAYAR_KIRI + x_m * SKALA_PX_PER_M))
    py = int(round(GARIS_AIR_Y - y_m * SKALA_PX_PER_M))
    return (px, py)
