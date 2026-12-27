"""Konfigurasi dasar, palet Normandy 1944 (Gunmetal Olive & Aged Brass), dan proyeksi full-bleed."""

from dataclasses import dataclass

LEBAR_LAYAR = 1360
TINGGI_LAYAR = 768
LEBAR_MIN = 960
TINGGI_MIN = 600
FPS = 60

# Konversi default dunia (meter) ke layar (piksel) untuk kompatibilitas backward
BATAS_X_LAYAR_KIRI = 110
GARIS_AIR_Y = 540
SKALA_PX_PER_M = 3.9
TINGGI_ANGIN_MAKS_M = 160.0
JARAK_DUNIA_MAKS_M = 300.0

# Pos meriam (dalam meter dari titik asal pantai)
POSISI_MERIAM_M = (0.0, 28.0)

# Ketahanan benteng dan damage
KETAHANAN_BENTENG_MAKS = 100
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
BATAS_PANTAI_KALAH_M = 40.0
X_SPAWN_KAPAL_M = 286.0
JARAK_AMAN_SPAWN_M = 246.0

# Tingkatan jumlah sampel Monte Carlo
TINGKAT_SAMPEL_MC = (100, 500, 2000)

# Parameter ketidakpastian Monte Carlo
SIGMA_ANGIN = 4.0
SIGMA_V0 = 1.0
H_SIMULASI_UTAMA = 0.02
H_SIMULASI_MC = 0.1

# ---------------------------------------------------------------------------
# Palet: Normandy 1944 Field Command (Gunmetal Olive + Aged Parchment/Brass + Ordnance Crimson)
# Semua pasangan teks-latar telah diuji WCAG AA (>= 5.97:1 untuk teks normal).
# ---------------------------------------------------------------------------

# Atmosfer fajar badai Normandy 1944 (Selat Inggris)
WARNA_LANGIT_ATAS = (30, 43, 52)          # #1E2B34 langit badai tinggi
WARNA_LANGIT_TENGAH = (76, 95, 106)       # #4C5F6A awan kabut tengah
WARNA_LANGIT_BAWAH = (212, 200, 176)      # #D4C8B0 cahaya fajar rendah berkabut
WARNA_BUKIT_JAUH = (74, 86, 92)           # tebing Normandy jauh berkabut
WARNA_BUKIT_DEKAT = (58, 70, 68)          # tebing pesisir dekat
WARNA_AWAN = (168, 174, 170)              # puncak awan terkena fajar
WARNA_AWAN_BAYANG = (96, 108, 114)        # perut awan gelap

# Selat Inggris berlapis
WARNA_LAUT_BELAKANG = (27, 56, 70)        # ombak latar
WARNA_LAUT_ATAS = (20, 46, 60)            # ombak lapisan kapal
WARNA_LAUT_TENGAH = (15, 36, 48)          # gelombang depan
WARNA_LAUT_BAWAH = (10, 25, 34)           # kedalaman dekat konsol
WARNA_BUIH = (226, 232, 230)              # buih putih puncak ombak

# Pantai Normandy, beton Atlantic Wall, & Howitzer Olive-Drab
WARNA_PASIR = (174, 158, 124)             # pasir pantai atas
WARNA_PASIR_GELAP = (130, 120, 96)        # pasir basah pasang surut
WARNA_RUMPUT_TEBING = (78, 92, 68)        # rumput tebing pesisir
WARNA_BENTENG = (112, 114, 106)           # beton Atlantic Wall
WARNA_BENTENG_GELAP = (66, 70, 66)        # celah bayangan beton
WARNA_BENTENG_TERANG = (148, 148, 136)    # tepi beton tersorot fajar
WARNA_KARUNG_PASIR = (158, 142, 108)      # karung pasir pelindung
WARNA_BESI_MERIAM = (36, 40, 42)          # baja gelap
WARNA_BESI_TERANG = (82, 88, 86)

WARNA_HOWITZER_UTAMA = (64, 86, 56)       # #405638 hijau zaitun militer
WARNA_HOWITZER_TERANG = (96, 124, 84)     # sorotan baja zaitun
WARNA_HOWITZER_GELAP = (38, 52, 34)       # bayangan mekanisme
WARNA_BAN_KARET = (30, 34, 34)            # ban karet tebal berprofil
WARNA_PLAKAT_PERUNGGU = (152, 106, 74)    # pelat perunggu perisai

# HUD Gunmetal Olive-Charcoal (bukan biru SaaS!)
WARNA_PANEL = (27, 32, 28)                # #1B201C baja konsol utama
WARNA_PANEL_KARTU = (39, 47, 40)          # #272F28 tombol / pelat terangkat
WARNA_PANEL_GARIS = (79, 93, 78)          # #4F5D4E tepi logam paku keling
WARNA_PANEL_GARIS_BRASS = (168, 134, 70)  # bingkai kuningan militer
WARNA_PANEL_GELAP = (19, 23, 20)          # ceruk dial & track slider

# Teks (terverifikasi WCAG AA >= 6.04:1)
WARNA_TEKS = (239, 232, 214)              # #EFE8D6 parchment cream (13.53:1)
WARNA_TEKS_REDUP = (181, 191, 168)        # #B5BFA8 khaki redup (8.65:1)
WARNA_TEKS_GELAP = (27, 32, 28)           # #1B201C untuk di atas kuningan/krem
WARNA_TEKS_NONAKTIF = (156, 166, 152)     # #9CA698 di atas #212722 (6.04:1)

# Kuningan & Status
WARNA_BRASS = (223, 178, 86)              # #DFB256 kuningan tergosok (8.38:1)
WARNA_BRASS_TERANG = (242, 208, 128)      # sorotan kuningan
WARNA_BRASS_GELAP = (146, 114, 52)        # bayangan kuningan
WARNA_AKSEN = (134, 212, 168)             # #86D4A8 siap / aman (9.45:1)
WARNA_AKSEN_KUNING = WARNA_BRASS

# Aksen Tunggal: WWII Ordnance Crimson (Tembak & Bahaya)
WARNA_VERMILION = (181, 54, 36)           # #B53624 tombol tembak utama (5.97:1 dgn putih)
WARNA_VERMILION_HOVER = (201, 66, 46)     # hover
WARNA_VERMILION_TEKAN = (148, 41, 26)     # pressed
WARNA_BAHAYA = (245, 148, 130)            # #F59482 peringatan di atas gelap (7.43:1)

# Kapal perang Armada Normandy 1944 (4 kelas dengan palet baja angkatan laut autentik)
WARNA_KAPAL_1 = (74, 86, 92)              # LCT Pendarat: baja abu pendarat
WARNA_KAPAL_1_DEK = (128, 138, 140)
WARNA_KAPAL_2 = (66, 84, 98)              # DD Perusak: Admiralty slate-blue cepat
WARNA_KAPAL_2_DEK = (118, 134, 144)
WARNA_KAPAL_2_DAZZLE = (44, 56, 66)       # strip kamuflase dazzle gelap
WARNA_KAPAL_3 = (84, 90, 94)              # CA Penjelajah Berat: baja abu medium berlapis
WARNA_KAPAL_3_DEK = (138, 142, 138)
WARNA_KAPAL_4 = (64, 70, 76)              # BB Battleship Normandy: baja benteng gelap
WARNA_KAPAL_4_DEK = (120, 126, 128)
WARNA_KAPAL_4_MENARA = (92, 98, 102)      # menara pagoda & anjungan baja
WARNA_GARIS_AIR_MERAH = (122, 52, 46)     # cat lambung bawah anti-fouling merah oksida

# Tombol taktis & fokus keyboard
WARNA_TOMBOL = (39, 47, 40)               # #272F28
WARNA_TOMBOL_HOVER = (52, 63, 53)         # #343F35
WARNA_TOMBOL_TEKAN = (29, 36, 30)
WARNA_TOMBOL_NONAKTIF = (33, 39, 34)      # #212722
WARNA_FOKUS = (242, 208, 128)             # cincin fokus kuningan kontras tinggi


@dataclass(frozen=True)
class Viewport:
    """Pemetaan full-bleed antara koordinat dunia (meter) dan layar (piksel)."""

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
        # Full-bleed sky: tanpa navbar tebal di atas, hanya sudut aman HUD mengambang
        top_bar_h = 0
        hud_bawah_h = 122 if h >= 680 else 112
        area_dunia_h = h - hud_bawah_h
        # Laut berada di 81% tinggi area dunia, memberi ruang langit luas untuk kurva balistik & angin
        garis_air_y = int(area_dunia_h * 0.81)
        batas_x_kiri = max(76, int(w * 0.082))
        ruang_x = max(520, w - batas_x_kiri - 42)
        skala_x = ruang_x / 290.0
        # Sisakan ~64px di atas untuk klaster HUD sudut kiri/kanan
        ruang_langit = max(260, garis_air_y - 72)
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
