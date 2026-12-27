"""Renderer Pygame bergaya Normandy 1944 Field Command: medan tempur full-bleed & konsol artileri taktil."""

from collections import OrderedDict
from dataclasses import dataclass
import math
import pygame

from numerik import KETINGGIAN_SUAR

from . import config
from .effects import EffectsSystem, kemiringan_ombak_rad, tinggi_ombak
from .entities import Kapal
from .state import (
    BIAYA_PERBAIKI_BENTENG,
    BIAYA_SAMPEL_MC_ENDLESS,
    COOLDOWN_SUAR_ENDLESS,
    FASE_GILIRAN_PEMAIN,
    FASE_KALAH,
    JUMLAH_PERBAIKI_BENTENG,
    LEVEL_MERIAM_MAKS,
    SPESIFIKASI_KAPAL,
    GameState,
)
from .settings import (
    DAFTAR_KONTROL,
    DEFAULT_BINDINGS,
    LABEL_AKSI,
    nama_tombol,
    salin_default_bindings,
)


@dataclass
class InteraktifRect:
    aksi: str
    rect: pygame.Rect
    aktif: bool = True
    tooltip: str = ""
    fokus_bisa: bool = True


class _FontCache:
    """Cache LRU sederhana untuk font.render agar teks statis tidak dirasterisasi tiap frame."""

    def __init__(self, font: pygame.font.Font, kapasitas: int = 256) -> None:
        self._font = font
        self._kapasitas = kapasitas
        self._cache: OrderedDict[tuple[str, tuple[int, ...]], pygame.Surface] = OrderedDict()

    def render(self, teks: str, antialias: bool, warna: tuple[int, ...]) -> pygame.Surface:
        kunci = (teks, warna)
        surf = self._cache.get(kunci)
        if surf is not None:
            self._cache.move_to_end(kunci)
            return surf
        surf = self._font.render(teks, antialias, warna)
        self._cache[kunci] = surf
        if len(self._cache) > self._kapasitas:
            self._cache.popitem(last=False)
        return surf

    def size(self, teks: str) -> tuple[int, int]:
        return self._font.size(teks)


class Renderer:
    """Menggambar medan tempur Normandy full-bleed, visualisasi 4 modul numerik, dan konsol artileri."""

    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        pygame.font.init()

        self.vp = config.Viewport.dari_ukuran(screen.get_width(), screen.get_height())
        self._siapkan_font()
        self._bg_cache: pygame.Surface | None = None
        self._bg_ukuran: tuple[int, int] = (0, 0)
        self._preview_kapal_cache: dict[tuple[int, int, int], pygame.Surface] = {}

        # Registrasi elemen interaktif per-frame untuk klik, hover, fokus keyboard, dan kursor
        self.tombol_rects: dict[str, pygame.Rect] = {}
        self.interaktif: list[InteraktifRect] = []
        self.slider_sudut_rect = pygame.Rect(0, 0, 1, 1)
        self.slider_v0_rect = pygame.Rect(0, 0, 1, 1)
        self.area_bidik_rect = pygame.Rect(0, 0, 1, 1)
        self.panel_angin_rect = pygame.Rect(0, 0, 1, 1)

        # Status UI lokal
        self.panel_angin_terbuka = True
        self.tampil_briefing = True
        self.tampil_inspector = False
        self.tampil_pengaturan = False
        self.tampil_riwayat = False
        self.aksi_menunggu_binding: str | None = None
        self.bindings: dict[str, int] = salin_default_bindings()
        self.pesan_pengaturan = ""
        self.indeks_fokus: int = -1
        self.tekan_aksi: str | None = None
        self.sedang_bidik_drag = False
        self.tooltip_aktif = ""

    @property
    def key_ganti_meriam(self) -> int:
        return self.bindings.get("ganti_meriam", DEFAULT_BINDINGS["ganti_meriam"])

    @key_ganti_meriam.setter
    def key_ganti_meriam(self, key: int) -> None:
        self.bindings["ganti_meriam"] = key

    @property
    def menunggu_binding(self) -> bool:
        return self.aksi_menunggu_binding is not None

    @menunggu_binding.setter
    def menunggu_binding(self, aktif: bool) -> None:
        self.aksi_menunggu_binding = "ganti_meriam" if aktif else None

    def nama_key(self, aksi: str) -> str:
        return nama_tombol(self.bindings.get(aksi, DEFAULT_BINDINGS[aksi]))

    def _siapkan_font(self) -> None:
        self.font_hero = _FontCache(pygame.font.SysFont("georgia", 46, bold=True))
        self.font_display = _FontCache(pygame.font.SysFont("georgia", 30, bold=True))
        self.font_judul = _FontCache(pygame.font.SysFont("georgia", 20, bold=True))
        self.font_ui_besar = _FontCache(pygame.font.SysFont("segoeui", 16, bold=True))
        self.font_ui = _FontCache(pygame.font.SysFont("segoeui", 13, bold=True))
        self.font_ui_reg = _FontCache(pygame.font.SysFont("segoeui", 13))
        self.font_ui_kecil = _FontCache(pygame.font.SysFont("segoeui", 12))
        # Monospace hanya pada angka telemetri agar digit tabular tetap stabil saat diseret (R-06)
        self.font_mono_besar = _FontCache(pygame.font.SysFont("consolas", 22, bold=True))
        self.font_mono = _FontCache(pygame.font.SysFont("consolas", 14, bold=True))
        self.font_mono_kecil = _FontCache(pygame.font.SysFont("consolas", 12))

    def perbarui_layar(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.vp = config.Viewport.dari_ukuran(screen.get_width(), screen.get_height())
        self._bg_cache = None

    def _pastikan_bg_cache(self) -> pygame.Surface:
        ukuran = (self.vp.lebar, self.vp.tinggi)
        if self._bg_cache is not None and self._bg_ukuran == ukuran:
            return self._bg_cache

        surf = pygame.Surface(ukuran)
        vp = self.vp
        y_air = vp.garis_air_y
        tinggi_langit = max(1, y_air)

        # Gradien langit fajar badai Normandy 1944 (full-bleed dari y=0 sampai cakrawala)
        for y in range(y_air):
            t = y / tinggi_langit
            if t < 0.52:
                u = t / 0.52
                c = self._lerp_warna(config.WARNA_LANGIT_ATAS, config.WARNA_LANGIT_TENGAH, u)
            else:
                u = (t - 0.52) / 0.48
                c = self._lerp_warna(config.WARNA_LANGIT_TENGAH, config.WARNA_LANGIT_BAWAH, u ** 1.15)
            pygame.draw.line(surf, c, (0, y), (vp.lebar, y))

        # Pita kabut fajar hangat rendah di atas cakrawala
        pita_h = max(32, int(tinggi_langit * 0.16))
        pita_fajar = pygame.Surface((vp.lebar, pita_h), pygame.SRCALPHA)
        for dy in range(pita_h):
            al = int(34 * (dy / max(1, pita_h)) ** 1.4)
            pygame.draw.line(pita_fajar, (238, 224, 194, al), (0, dy), (vp.lebar, dy))
        surf.blit(pita_fajar, (0, y_air - pita_h))

        # Lapisan tebing kapur & perbukitan Normandy jauh yang berkabut
        titik_bukit_jauh = [
            (0, y_air),
            (0, y_air - 78),
            (int(vp.lebar * 0.09), y_air - 94),
            (int(vp.lebar * 0.18), y_air - 66),
            (int(vp.lebar * 0.29), y_air - 48),
            (int(vp.lebar * 0.42), y_air - 24),
            (int(vp.lebar * 0.55), y_air - 8),
            (int(vp.lebar * 0.62), y_air),
        ]
        pygame.draw.polygon(surf, config.WARNA_BUKIT_JAUH, titik_bukit_jauh)

        titik_bukit_dekat = [
            (0, y_air),
            (0, y_air - 48),
            (int(vp.lebar * 0.08), y_air - 64),
            (int(vp.lebar * 0.17), y_air - 38),
            (int(vp.lebar * 0.27), y_air - 16),
            (int(vp.lebar * 0.35), y_air),
        ]
        pygame.draw.polygon(surf, config.WARNA_BUKIT_DEKAT, titik_bukit_dekat)

        # Siluet armada battleship jauh & balon barrage Normandy 1944 (lembut di cakrawala)
        warna_siluet = (116, 124, 125)
        warna_siluet_jauh = (132, 140, 140)
        for idx_f, (fx, skala) in enumerate(((0.46, 0.78), (0.60, 1.05), (0.74, 0.90), (0.88, 0.70))):
            sx = int(vp.lebar * fx)
            col_s = warna_siluet if idx_f in (1, 2) else warna_siluet_jauh
            hw = int(26 * skala)
            hh = int(6 * skala)
            pygame.draw.polygon(
                surf,
                col_s,
                [(sx - hw, y_air - 1), (sx + hw, y_air - 1), (sx + hw - 5, y_air - hh), (sx - hw + 4, y_air - hh)],
            )
            # Superstruktur bertingkat + tiang mast & palang radar khas battleship Normandy
            pygame.draw.rect(surf, col_s, (sx - int(9 * skala), y_air - hh - int(6 * skala), int(18 * skala), int(6 * skala)))
            pygame.draw.rect(surf, col_s, (sx - int(5 * skala), y_air - hh - int(12 * skala), int(9 * skala), int(6 * skala)))
            mast_top = y_air - hh - int(22 * skala)
            pygame.draw.line(surf, col_s, (sx - int(1 * skala), y_air - hh - int(12 * skala)), (sx - int(1 * skala), mast_top), 1)
            pygame.draw.line(surf, col_s, (sx - int(6 * skala), mast_top + int(4 * skala)), (sx + int(4 * skala), mast_top + int(4 * skala)), 1)
            pygame.draw.line(surf, col_s, (sx - int(4 * skala), mast_top + int(8 * skala)), (sx + int(2 * skala), mast_top + int(8 * skala)), 1)

        for bx_f, by_f in [(0.54, 0.40), (0.71, 0.34), (0.83, 0.44)]:
            bx = int(vp.lebar * bx_f)
            by = int(tinggi_langit * by_f)
            pygame.draw.line(surf, (124, 134, 136), (bx, by + 5), (bx - 4, y_air - 8), 1)
            pygame.draw.ellipse(surf, (108, 118, 122), (bx - 11, by - 5, 22, 10))
            pygame.draw.polygon(surf, (98, 108, 114), [(bx + 9, by), (bx + 15, by - 4), (bx + 15, by + 4)])

        # Dasar laut gelap (lapisan ombak hidup digambar dinamis di atasnya)
        pygame.draw.rect(
            surf,
            config.WARNA_LAUT_BELAKANG,
            pygame.Rect(0, y_air, vp.lebar, vp.tinggi - y_air),
        )

        self._bg_cache = surf
        self._bg_ukuran = ukuran
        return surf

    @staticmethod
    def _lerp_warna(
        c1: tuple[int, int, int],
        c2: tuple[int, int, int],
        t: float,
    ) -> tuple[int, int, int]:
        return (
            int(c1[0] + (c2[0] - c1[0]) * t),
            int(c1[1] + (c2[1] - c1[1]) * t),
            int(c1[2] + (c2[2] - c1[2]) * t),
        )

    def _daftar_interaktif(
        self,
        aksi: str,
        rect: pygame.Rect,
        aktif: bool = True,
        tooltip: str = "",
        fokus_bisa: bool = True,
    ) -> None:
        self.interaktif.append(InteraktifRect(aksi, rect, aktif, tooltip, fokus_bisa))
        self.tombol_rects[aksi] = rect

    def cek_klik_tombol(self, pos: tuple[int, int]) -> str | None:
        for item in reversed(self.interaktif):
            if item.rect.collidepoint(pos):
                return item.aksi if item.aktif else None
        return None

    def cek_item_di_posisi(self, pos: tuple[int, int]) -> InteraktifRect | None:
        for item in reversed(self.interaktif):
            if item.rect.collidepoint(pos):
                return item
        return None

    def geser_fokus(self, arah: int) -> None:
        kandidat = [i for i, it in enumerate(self.interaktif) if it.aktif and it.fokus_bisa]
        if not kandidat:
            self.indeks_fokus = -1
            return
        if self.indeks_fokus not in kandidat:
            self.indeks_fokus = kandidat[0] if arah >= 0 else kandidat[-1]
            return
        pos_k = kandidat.index(self.indeks_fokus)
        self.indeks_fokus = kandidat[(pos_k + arah) % len(kandidat)]

    def aksi_fokus_aktif(self) -> str | None:
        if 0 <= self.indeks_fokus < len(self.interaktif):
            it = self.interaktif[self.indeks_fokus]
            if it.aktif:
                return it.aksi
        return None

    def kursor_untuk_posisi(self, pos: tuple[int, int], state: GameState) -> int:
        item = self.cek_item_di_posisi(pos)
        if item is not None:
            return pygame.SYSTEM_CURSOR_HAND if item.aktif else pygame.SYSTEM_CURSOR_NO
        if self.slider_sudut_rect.collidepoint(pos) or self.slider_v0_rect.collidepoint(pos):
            return (
                pygame.SYSTEM_CURSOR_HAND
                if state.fase == FASE_GILIRAN_PEMAIN and not self.ada_modal_terbuka
                else pygame.SYSTEM_CURSOR_NO
            )
        if (
            not self.ada_modal_terbuka
            and state.fase == FASE_GILIRAN_PEMAIN
            and self.area_bidik_rect.collidepoint(pos)
            and not (self.panel_angin_terbuka and self.panel_angin_rect.collidepoint(pos))
        ):
            return pygame.SYSTEM_CURSOR_CROSSHAIR
        return pygame.SYSTEM_CURSOR_ARROW

    @property
    def ada_modal_terbuka(self) -> bool:
        return (
            self.tampil_briefing
            or self.tampil_inspector
            or self.tampil_pengaturan
            or self.tampil_riwayat
        )

    def hitung_bidik_dari_mouse(
        self,
        mouse_pos: tuple[int, int],
        state: GameState,
    ) -> tuple[float, float]:
        """Ubah posisi tarikan kursor di langit menjadi (sudut_deg, v0) yang intuitif."""
        cx, cy = self.vp.ke_layar(state.x_meriam, 4.0)
        dx = max(12.0, mouse_pos[0] - cx)
        dy = max(12.0, cy - mouse_pos[1])
        sudut_deg = math.degrees(math.atan2(dy, dx))
        sudut_deg = max(config.SUDUT_MIN_DEG, min(config.SUDUT_MAKS_DEG, sudut_deg))

        jarak_px = math.hypot(dx, dy)
        jarak_maks_px = max(240.0, min(self.vp.lebar * 0.42, 460.0))
        rasio = max(0.0, min(1.0, (jarak_px - 42.0) / (jarak_maks_px - 42.0)))
        v0 = config.V0_MIN + rasio * (config.V0_MAKS - config.V0_MIN)
        return (sudut_deg, v0)

    def _batas_kanan_langit(self) -> int:
        vp = self.vp
        if not self.panel_angin_terbuka:
            return vp.lebar - 24
        pw = 186 if vp.lebar >= 1120 else 172
        return vp.lebar - pw - 22

    def _gambar_teks_berbayang(
        self,
        font: _FontCache,
        teks: str,
        warna: tuple[int, int, int],
        pos: tuple[int, int],
    ) -> pygame.Surface:
        bayang = font.render(teks, True, (16, 20, 18))
        surf = font.render(teks, True, warna)
        self.screen.blit(bayang, (pos[0] + 1, pos[1] + 1))
        self.screen.blit(surf, pos)
        return surf

    def gambar(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
        effects: EffectsSystem,
        suara_aktif: bool = True,
    ) -> None:
        self.interaktif.clear()
        self.tombol_rects.clear()
        self.tooltip_aktif = ""

        vp = self.vp

        # Layar Judul Sinematik Normandy 1944 (pra-tempur)
        if self.tampil_briefing:
            self.area_bidik_rect = pygame.Rect(0, 0, 0, 0)
            self.slider_sudut_rect = pygame.Rect(0, 0, 0, 0)
            self.slider_v0_rect = pygame.Rect(0, 0, 0, 0)
            self._gambar_layar_panduan(state, mouse_pos, effects)
            if self.tampil_pengaturan:
                self.interaktif.clear()
                self.tombol_rects.clear()
                self._gambar_modal_pengaturan(mouse_pos)
            elif self.tampil_riwayat:
                self.interaktif.clear()
                self.tombol_rects.clear()
                self._gambar_modal_riwayat(state, mouse_pos)
            self._gambar_cincin_fokus()
            return

        self.area_bidik_rect = pygame.Rect(0, 56, vp.lebar, vp.garis_air_y - 38)
        ox, oy = effects.offset_kamera()

        # 1. Langit fajar full-bleed & siluet pantai/armada jauh
        self.screen.blit(self._pastikan_bg_cache(), (0, 0))

        # 2. Awan & pita arus angin organik (Modul 8)
        self._gambar_awan_dan_pita_angin(state, effects, ox, oy)

        # 3. Ombak belakang & tengah
        self._gambar_ombak_belakang(effects, ox, oy)

        # 4. Kapal invasi Normandy mengangguk mengikuti ombak
        self._gambar_kapal(state, mouse_pos, effects, ox, oy)

        # 5. Ombak depan memecah ke pantai + skala jarak
        self._gambar_ombak_depan_dan_skala(effects, ox, oy)

        # 6. Histogram sebaran Monte Carlo di permukaan laut (Modul 9)
        self._gambar_histogram_mc(state, ox, oy)

        # 7. Pantai Normandy, rintangan Czech Hedgehogs, bunker, & dua unit Howitzer P1/P2
        self._gambar_benteng_dan_meriam(state, mouse_pos, effects, ox, oy)

        # 8. Garis prediksi RK4 + jejak tembakan terakhir (Modul 7)
        self._gambar_jejak_dan_prediksi(state, mouse_pos, ox, oy)

        # 9. Proyektil simultan, suar angin, partikel, & callout
        self._gambar_animasi_proyektil(state, effects, ox, oy)
        effects.gambar_partikel(self.screen, vp, ox, oy)
        effects.gambar_callouts(self.screen, vp, self.font_ui, ox, oy)

        # 10. Banner transisi gelombang (non-blocking)
        if state.waktu_banner > 0.0 and state.banner_gelombang:
            self._gambar_banner_gelombang(state.banner_gelombang, state.waktu_banner)

        # 11. HUD Sudut Mengambang (kiri-atas status militer, kanan-atas tombol utilitas)
        self._gambar_hud_sudut_atas(state, mouse_pos, suara_aktif)

        # 12. Strip Aerologi Lagrange ramping di tepi kanan (Modul 8)
        self._gambar_panel_angin_lagrange(state, mouse_pos)

        # 13. Konsol Fire-Control Artileri asimetris di bawah
        self._gambar_konsol_bawah(state, mouse_pos)

        # 14. Overlay Kalah / Modal Pengaturan / Riwayat Skor / Inspektor Numerik
        if self.tampil_pengaturan:
            self.interaktif.clear()
            self.tombol_rects.clear()
            self._gambar_modal_pengaturan(mouse_pos)
        elif self.tampil_riwayat:
            self.interaktif.clear()
            self.tombol_rects.clear()
            self._gambar_modal_riwayat(state, mouse_pos)
        elif state.fase == FASE_KALAH:
            self._gambar_overlay_selesai(state, mouse_pos)
        elif self.tampil_inspector:
            self._gambar_modal_inspector(state, mouse_pos)

        # 15. Cincin fokus keyboard (R-32)
        self._gambar_cincin_fokus()

        # 16. Tooltip singkat saat hover
        item_hover = self.cek_item_di_posisi(mouse_pos)
        if item_hover is not None and item_hover.tooltip:
            self.tooltip_aktif = item_hover.tooltip

    # ------------------------------------------------------------------
    # Lapisan Langit & Pita Angin Organik (Modul 8)
    # ------------------------------------------------------------------
    def _gambar_pita_angin_lengkung(
        self,
        cx: float,
        cy: float,
        panjang: float,
        arah: int,
        intensitas: float,
        fase: float,
        warna: tuple[int, int, int],
        alpha: int,
        terpilih: bool,
        terukur: bool,
    ) -> None:
        n_seg = 16
        amp = (3.0 + intensitas * 2.6) if terukur else 2.0
        titik: list[tuple[float, float]] = []
        for i in range(n_seg + 1):
            u = i / n_seg
            px = cx + arah * (u * panjang)
            gel = math.sin(u * math.pi * 2.1 - fase) * amp * (1.0 - 0.55 * u)
            py = cy + gel
            titik.append((px, py))

        xs = [p[0] for p in titik]
        ys = [p[1] for p in titik]
        min_x = int(min(xs)) - 14
        max_x = int(max(xs)) + 14
        min_y = int(min(ys)) - 14
        max_y = int(max(ys)) + 14
        w = max(4, max_x - min_x)
        h = max(4, max_y - min_y)
        surf = pygame.Surface((w, h), pygame.SRCALPHA)

        for i in range(n_seg):
            u = i / n_seg
            if not terukur and (i % 2 == 1):
                continue
            al = int(alpha * math.sin(u * math.pi) ** 0.7)
            if al < 8:
                continue
            tebal = (3 if terpilih else 2) if 0.25 <= u <= 0.85 else 1
            p1 = (titik[i][0] - min_x, titik[i][1] - min_y)
            p2 = (titik[i + 1][0] - min_x, titik[i + 1][1] - min_y)
            pygame.draw.line(surf, (*warna, al), p1, p2, tebal)

        if terukur and intensitas >= 0.35:
            ex, ey = titik[0][0] - min_x, titik[0][1] - min_y
            r_curl = 3.4 + intensitas * 2.4
            curl_pts = []
            for k in range(10):
                ang = (k / 9.0) * math.pi * 1.45
                rad_k = r_curl * (1.0 - 0.55 * (k / 9.0))
                cx_k = ex - arah * math.sin(ang) * rad_k
                cy_k = ey - (1.0 - math.cos(ang)) * rad_k
                curl_pts.append((cx_k, cy_k))
            if len(curl_pts) >= 2:
                pygame.draw.lines(surf, (*warna, int(alpha * 0.72)), False, curl_pts, 1)

        hx, hy = titik[-1][0] - min_x, titik[-1][1] - min_y
        al_head = min(255, int(alpha * 1.05))
        wing = 5 if terpilih else 4
        pygame.draw.line(surf, (*warna, al_head), (hx, hy), (hx - arah * (wing + 2), hy - wing), 2 if terpilih else 1)
        pygame.draw.line(surf, (*warna, al_head), (hx, hy), (hx - arah * (wing + 2), hy + wing), 2 if terpilih else 1)
        self.screen.blit(surf, (min_x, min_y))

    def _gambar_awan_dan_pita_angin(
        self,
        state: GameState,
        effects: EffectsSystem,
        ox: int,
        oy: int,
        tampil_tag_angin: bool = True,
    ) -> None:
        vp = self.vp
        f_angin = state.fungsi_angin_prediksi
        w_rata = sum(f_angin(y) for y in KETINGGIAN_SUAR) / len(KETINGGIAN_SUAR)
        t_anim = effects.waktu_dunia

        # Awan berlapis volumetrik (perut gelap + tepi fajar hangat)
        awan_data = [
            (0.18, 0.22, 92, 24),
            (0.47, 0.16, 118, 28),
            (0.74, 0.27, 98, 22),
            (0.93, 0.19, 80, 20),
        ]
        tinggi_langit = vp.garis_air_y
        for fx, fy, lw, lh in awan_data:
            geser = (t_anim * (w_rata * 1.35)) % (vp.lebar + 220)
            cx = int((fx * vp.lebar + geser) % (vp.lebar + 220)) - 110 + ox
            cy = int(fy * tinggi_langit) + oy
            pygame.draw.ellipse(self.screen, config.WARNA_AWAN_BAYANG, (cx - lw // 2, cy - lh // 2 + 5, lw, lh))
            pygame.draw.ellipse(self.screen, config.WARNA_AWAN, (cx - lw // 2 + 4, cy - lh // 2, lw - 8, lh - 3))
            pygame.draw.ellipse(
                self.screen,
                config.WARNA_AWAN,
                (cx - lw // 4, cy - lh + 3, int(lw * 0.56), int(lh * 1.05)),
            )

        if not tampil_tag_angin:
            return

        batas_kanan = self._batas_kanan_langit()
        x_kiri_koridor = vp.batas_x_kiri + 10
        lebar_koridor = max(240, batas_kanan - x_kiri_koridor)

        for idx, y_m in enumerate(KETINGGIAN_SUAR):
            if y_m == 0.0:
                continue
            _, py = vp.ke_layar(0.0, y_m)
            py += oy
            if py < 68 or py > vp.garis_air_y - 20:
                continue
            terpilih = idx == state.indeks_suar
            terukur = y_m in state.data_angin_suar
            w_val = f_angin(y_m)
            intensitas = min(1.0, abs(w_val) / 14.0)

            if terpilih:
                pita_h = 20
                band = pygame.Surface((lebar_koridor, pita_h), pygame.SRCALPHA)
                band.fill((*config.WARNA_BRASS, 20))
                self.screen.blit(band, (x_kiri_koridor, py - pita_h // 2))

            # Tag ketinggian minimalis di tepi kiri
            tanda_arah = ">" if w_val > 0.5 else ("<" if w_val < -0.5 else "=")
            tag_txt = f"{y_m:.0f}m {tanda_arah}" if terukur else f"{y_m:.0f}m?"
            tag_bg = config.WARNA_BRASS if terpilih else config.WARNA_PANEL
            tag_fg = config.WARNA_TEKS_GELAP if terpilih else config.WARNA_TEKS_REDUP
            surf = self.font_mono_kecil.render(tag_txt, True, tag_fg)
            r_tag = pygame.Rect(10, py - 9, surf.get_width() + 10, 18)
            pygame.draw.rect(self.screen, tag_bg, r_tag, border_radius=2)
            if terpilih:
                pygame.draw.rect(self.screen, config.WARNA_BRASS_TERANG, r_tag, 1, border_radius=2)
            self.screen.blit(surf, (r_tag.x + 5, r_tag.y + 2))

            if abs(w_val) >= 0.35:
                arah = 1 if w_val > 0 else -1
                panjang = 46.0 + intensitas * 64.0
                jumlah_pita = 3 if lebar_koridor < 760 else 4
                warna_pita = (
                    config.WARNA_BRASS_TERANG
                    if terpilih
                    else ((232, 236, 230) if terukur else (196, 206, 208))
                )
                alpha_pita = 220 if terpilih else (155 if terukur else 95)
                laju_px = w_val * 10.5
                for k in range(jumlah_pita):
                    slot = lebar_koridor / jumlah_pita
                    offset_awal = k * slot + ((idx * 53) % int(max(30, slot)))
                    pos_rel = (offset_awal + t_anim * laju_px) % lebar_koridor
                    px_start = x_kiri_koridor + pos_rel + ox
                    if px_start > batas_kanan - 18:
                        continue
                    py_variasi = py + ((k % 2) * 2 - 1) * 5
                    self._gambar_pita_angin_lengkung(
                        cx=px_start,
                        cy=py_variasi,
                        panjang=min(
                            panjang,
                            max(24.0, batas_kanan - px_start - 10)
                            if arah > 0
                            else max(24.0, px_start - x_kiri_koridor),
                        ),
                        arah=arah,
                        intensitas=intensitas,
                        fase=t_anim * (3.2 + intensitas * 2.5) + k * 1.6 + idx,
                        warna=warna_pita,
                        alpha=alpha_pita,
                        terpilih=terpilih,
                        terukur=terukur,
                    )

        # Serpihan kabut laut halus (wind motes)
        mote_surf = pygame.Surface((vp.lebar, vp.garis_air_y), pygame.SRCALPHA)
        for m in range(20):
            y_m = 16.0 + (m * 140.0 / 20.0)
            w_m = f_angin(y_m)
            _, py_m = vp.ke_layar(0.0, y_m)
            if py_m <= 64 or py_m >= vp.garis_air_y - 12:
                continue
            x_m = ((m * 97 + t_anim * (w_m * 14.0 + (12.0 if w_m >= 0 else -12.0))) % lebar_koridor) + x_kiri_koridor
            if x_m > batas_kanan - 8:
                continue
            panjang_m = max(4, int(abs(w_m) * 1.1))
            arah_m = 1 if w_m >= 0 else -1
            pygame.draw.line(
                mote_surf,
                (234, 238, 232, 65),
                (int(x_m), py_m),
                (int(x_m + arah_m * panjang_m), py_m),
                1,
            )
        self.screen.blit(mote_surf, (0, 0))

    # ------------------------------------------------------------------
    # Ombak Berlapis Selat Inggris
    # ------------------------------------------------------------------
    def _gambar_lapisan_ombak(
        self,
        y_dasar: int,
        warna_isi: tuple[int, int, int],
        warna_puncak: tuple[int, int, int],
        lapisan: int,
        effects: EffectsSystem,
        ox: int,
        oy: int,
        tebal_buih: int = 2,
    ) -> None:
        vp = self.vp
        y_bawah = vp.tinggi + 4
        titik_atas: list[tuple[int, int]] = []
        for x in range(-16, vp.lebar + 24, 14):
            wy = tinggi_ombak(float(x), effects.waktu_dunia, lapisan=lapisan)
            titik_atas.append((x + ox, int(y_dasar + wy + oy)))
        poligon = [(vp.lebar + 24, y_bawah), (-16, y_bawah)] + titik_atas
        pygame.draw.polygon(self.screen, warna_isi, poligon)
        if len(titik_atas) >= 2:
            pygame.draw.lines(self.screen, warna_puncak, False, titik_atas, tebal_buih)

    def _gambar_ombak_belakang(self, effects: EffectsSystem, ox: int, oy: int) -> None:
        vp = self.vp
        self._gambar_lapisan_ombak(
            vp.garis_air_y - 4,
            config.WARNA_LAUT_BELAKANG,
            (92, 118, 126),
            lapisan=0,
            effects=effects,
            ox=ox,
            oy=oy,
            tebal_buih=1,
        )
        self._gambar_lapisan_ombak(
            vp.garis_air_y + 1,
            config.WARNA_LAUT_ATAS,
            (164, 184, 186),
            lapisan=1,
            effects=effects,
            ox=ox,
            oy=oy,
            tebal_buih=2,
        )

    def _gambar_ombak_depan_dan_skala(self, effects: EffectsSystem, ox: int, oy: int, tampil_skala: bool = True) -> None:
        vp = self.vp
        self._gambar_lapisan_ombak(
            vp.garis_air_y + 10,
            config.WARNA_LAUT_TENGAH,
            config.WARNA_BUIH,
            lapisan=2,
            effects=effects,
            ox=ox,
            oy=oy,
            tebal_buih=2,
        )
        y_dalam = vp.garis_air_y + 34 + oy
        if y_dalam < vp.tinggi:
            titik_dalam = []
            for x in range(-16, vp.lebar + 24, 22):
                wy = tinggi_ombak(float(x) + 45.0, effects.waktu_dunia, lapisan=0) * 0.65
                titik_dalam.append((x + ox, int(y_dalam + wy)))
            poli_dalam = [(vp.lebar + 24, vp.tinggi + 4), (-16, vp.tinggi + 4)] + titik_dalam
            pygame.draw.polygon(self.screen, config.WARNA_LAUT_BAWAH, poli_dalam)

        for baris, offset_y in enumerate((22, 46)):
            py = vp.garis_air_y + offset_y + oy
            if py >= vp.y_hud_bawah - 10:
                continue
            for i in range(8):
                geser = effects.waktu_dunia * (24.0 + baris * 10.0)
                x0 = int(((i * 190 + baris * 75 - geser) % (vp.lebar + 80)) - 40)
                pygame.draw.line(self.screen, (58, 92, 106), (x0, py), (x0 + 32, py), 1)

        if not tampil_skala:
            return

        for jarak in range(80, 281, 40):
            px, py = vp.ke_layar(float(jarak), 0.0)
            px += ox
            py += oy
            if px > vp.lebar - 22:
                continue
            pygame.draw.line(self.screen, (162, 186, 192), (px, py + 12), (px, py + 18), 1)
            lbl = self.font_mono_kecil.render(f"{jarak}m", True, (206, 218, 216))
            self.screen.blit(lbl, (px - lbl.get_width() // 2, py + 19))

    # ------------------------------------------------------------------
    # Histogram Sebaran Monte Carlo (Modul 9)
    # ------------------------------------------------------------------
    def _gambar_histogram_mc(self, state: GameState, ox: int, oy: int) -> None:
        if state.fase != FASE_GILIRAN_PEMAIN:
            return
        mc = state.ambil_monte_carlo()
        target = state.target_aktif
        if mc is None or target is None or not mc.titik_jatuh:
            return

        vp = self.vp
        y_dasar = min(vp.y_hud_bawah - 24, vp.garis_air_y + 74) + oy
        tinggi_maks = min(34, max(20, y_dasar - (vp.garis_air_y + 24)))

        radius_z = target.radius_kena
        x_kiri_z = vp.ke_layar(target.x - radius_z, 0.0)[0] + ox
        x_kanan_z = vp.ke_layar(target.x + radius_z, 0.0)[0] + ox
        lebar_z = max(6, x_kanan_z - x_kiri_z)
        zona_surf = pygame.Surface((lebar_z, tinggi_maks + 8), pygame.SRCALPHA)
        zona_surf.fill((*config.WARNA_BRASS, 34))
        self.screen.blit(zona_surf, (x_kiri_z, y_dasar - tinggi_maks - 4))
        pygame.draw.line(self.screen, config.WARNA_BRASS, (x_kiri_z, y_dasar - tinggi_maks - 4), (x_kiri_z, y_dasar + 2), 1)
        pygame.draw.line(self.screen, config.WARNA_BRASS, (x_kanan_z, y_dasar - tinggi_maks - 4), (x_kanan_z, y_dasar + 2), 1)

        lebar_bin_m = 4.0
        bins: dict[int, int] = {}
        for xj in mc.titik_jatuh:
            b = int(math.floor(xj / lebar_bin_m))
            bins[b] = bins.get(b, 0) + 1

        maks_isi = max(bins.values(), default=1)
        for b, jumlah in bins.items():
            pusat_m = (b + 0.5) * lebar_bin_m
            px1 = vp.ke_layar(b * lebar_bin_m, 0.0)[0] + ox
            px2 = vp.ke_layar((b + 1) * lebar_bin_m, 0.0)[0] + ox
            if px2 < 0 or px1 > vp.lebar:
                continue
            bw = max(3, px2 - px1 - 1)
            bh = max(3, int((jumlah / maks_isi) * tinggi_maks))
            kena = abs(pusat_m - target.x) <= radius_z
            warna = config.WARNA_BRASS if kena else (162, 192, 198)
            r_bar = pygame.Rect(px1, y_dasar - bh, bw, bh)
            pygame.draw.rect(self.screen, warna, r_bar, border_radius=1)
            if kena:
                pygame.draw.line(self.screen, config.WARNA_TEKS, (r_bar.left, r_bar.top), (r_bar.right, r_bar.top), 2)

        label_mc = self.font_mono_kecil.render(
            f"MC N={mc.n_sampel} · kena {mc.n_kena}",
            True,
            config.WARNA_TEKS_REDUP,
        )
        lx = max(vp.batas_x_kiri + 12, min(vp.lebar - label_mc.get_width() - 16, x_kiri_z - 12))
        ly = min(vp.y_hud_bawah - label_mc.get_height() - 6, y_dasar + 3)
        self.screen.blit(label_mc, (lx, ly))

    # ------------------------------------------------------------------
    # Pantai Normandy, Bunker Atlantic Wall, & Dual Howitzer P1/P2
    # ------------------------------------------------------------------
    def _gambar_benteng_dan_meriam(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
        effects: EffectsSystem,
        ox: int,
        oy: int,
        interaktif: bool = True,
    ) -> None:
        vp = self.vp
        y_air = vp.garis_air_y + oy
        x_pantai = vp.ke_layar(config.BATAS_PANTAI_KALAH_M, 0.0)[0] + ox
        y_bawah = vp.tinggi

        # Pantai Normandy: pasir basah gelap + pasir atas hangat + buih ombak pecah
        pygame.draw.polygon(
            self.screen,
            config.WARNA_PASIR_GELAP,
            [(0, y_air - 26), (x_pantai - 8, y_air - 2), (x_pantai + 28, y_bawah), (0, y_bawah)],
        )
        pygame.draw.polygon(
            self.screen,
            config.WARNA_PASIR,
            [(0, y_air - 30), (x_pantai - 16, y_air - 8), (x_pantai + 6, y_air + 16), (0, y_air + 26)],
        )
        geser_buih = math.sin(effects.waktu_dunia * 2.4) * 5.0
        pygame.draw.line(
            self.screen,
            config.WARNA_BUIH,
            (int(x_pantai - 6 + geser_buih), y_air + 2),
            (int(x_pantai + 14 + geser_buih), y_air + 32),
            3,
        )

        # Bunker Beton Atlantic Wall + rumput tebing + karung pasir
        x_p2 = vp.ke_layar(config.POSISI_MERIAM_M[1], 0.0)[0] + ox
        lebar_benteng = max(145, x_p2 + 30)
        pygame.draw.polygon(
            self.screen,
            config.WARNA_RUMPUT_TEBING,
            [(0, y_air - 34), (lebar_benteng - 28, y_air - 30), (lebar_benteng - 12, y_air - 20), (0, y_air - 20)],
        )
        poli_bunker = [
            (0, y_air - 24),
            (lebar_benteng - 6, y_air - 24),
            (lebar_benteng + 6, y_air + 4),
            (0, y_air + 4),
        ]
        pygame.draw.polygon(self.screen, config.WARNA_BENTENG, poli_bunker)
        pygame.draw.line(self.screen, config.WARNA_BENTENG_TERANG, (0, y_air - 24), (lebar_benteng - 6, y_air - 24), 2)
        pygame.draw.line(self.screen, config.WARNA_BENTENG_GELAP, (0, y_air + 4), (lebar_benteng + 6, y_air + 4), 2)
        for ex in range(26, lebar_benteng - 24, 52):
            pygame.draw.rect(self.screen, config.WARNA_BENTENG_GELAP, (ex, y_air - 14, 22, 6), border_radius=1)
        for sb in range(8, 56, 13):
            pygame.draw.ellipse(self.screen, config.WARNA_KARUNG_PASIR, (sb, y_air - 30, 14, 7))
            pygame.draw.ellipse(self.screen, config.WARNA_BENTENG_GELAP, (sb, y_air - 30, 14, 7), 1)

        # Kaos angin (windsock) fisik di atas bunker kiri
        ws_x = max(58, min(vp.batas_x_kiri - 26, 72)) + ox
        self._gambar_windsock_bunker(
            mx=ws_x,
            my_dasar=y_air - 26,
            w_permukaan=state.fungsi_angin_prediksi(0.0),
            waktu=effects.waktu_dunia,
            tinggi_tiang=24 if vp.tinggi < 680 else 32,
        )

        # Rintangan pantai Czech Hedgehogs
        for hx_m in (14.0, 34.0, 39.0):
            hx, hy = vp.ke_layar(hx_m, 0.0)
            hx += ox
            hy = y_air + (2 if hx_m > 30.0 else 6)
            pygame.draw.line(self.screen, config.WARNA_BESI_MERIAM, (hx - 7, hy + 5), (hx + 7, hy - 8), 2)
            pygame.draw.line(self.screen, config.WARNA_BESI_MERIAM, (hx + 7, hy + 5), (hx - 7, hy - 8), 2)
            pygame.draw.line(self.screen, config.WARNA_BESI_TERANG, (hx, hy + 6), (hx, hy - 9), 2)

        # Bendera batas pendaratan 40 m
        pygame.draw.line(self.screen, config.WARNA_VERMILION, (x_pantai, y_air - 26), (x_pantai, y_air + 14), 2)
        pygame.draw.polygon(
            self.screen,
            config.WARNA_VERMILION,
            [(x_pantai, y_air - 26), (x_pantai + 14, y_air - 20), (x_pantai, y_air - 14)],
        )
        if interaktif:
            self._gambar_teks_berbayang(self.font_mono_kecil, "40m", config.WARNA_BAHAYA, (x_pantai + 6, y_air + 16))

        # Dua pos meriam Normandy (P1 & P2) dengan status cooldown langsung di landasan
        bisa_pindah = interaktif and state.fase == FASE_GILIRAN_PEMAIN and not self.ada_modal_terbuka
        for idx, pos_x in enumerate(config.POSISI_MERIAM_M):
            px, py = vp.ke_layar(pos_x, 0.0)
            px += ox
            py += oy
            aktif = idx == state.indeks_pos_meriam
            pad_rect = pygame.Rect(px - 28, py - 38, 56, 54)
            hover = pad_rect.collidepoint(mouse_pos) and not aktif and bisa_pindah
            cd = state.cooldown_meriam[idx]
            siap = cd <= 0.0

            warna_rel = config.WARNA_BRASS if aktif else (config.WARNA_BRASS_TERANG if hover else (config.WARNA_AKSEN if siap else config.WARNA_BENTENG_GELAP))
            pygame.draw.rect(self.screen, config.WARNA_BENTENG_GELAP, (px - 24, py - 18, 48, 14), border_radius=2)
            pygame.draw.rect(self.screen, warna_rel, (px - 26, py - 21, 52, 5), border_radius=2)

            if interaktif:
                teks_pad = f"P{idx + 1} {cd:.1f}s" if not siap else f"P{idx + 1} SIAP"
                bg_pad = config.WARNA_BRASS if aktif else (config.WARNA_PANEL_KARTU if siap else config.WARNA_PANEL_GELAP)
                fg_pad = config.WARNA_TEKS_GELAP if aktif else (config.WARNA_AKSEN if siap else config.WARNA_BAHAYA)
                lbl_pos = self.font_mono_kecil.render(teks_pad, True, fg_pad)
                r_p = pygame.Rect(px - (lbl_pos.get_width() + 8) // 2, py + 12, lbl_pos.get_width() + 8, 17)
                pygame.draw.rect(self.screen, bg_pad, r_p, border_radius=2)
                if not siap:
                    rasio_cd = max(0.0, min(1.0, 1.0 - cd / max(0.1, state.cooldown_maks_meriam)))
                    pygame.draw.rect(self.screen, config.WARNA_BRASS, (r_p.x, r_p.bottom - 2, int(r_p.w * rasio_cd), 2))
                self.screen.blit(lbl_pos, (r_p.centerx - lbl_pos.get_width() // 2, r_p.y + 1))

                if not aktif:
                    self._daftar_interaktif(
                        f"pos_{idx}",
                        pad_rect,
                        aktif=bisa_pindah,
                        tooltip=f"Klik untuk beralih ke Meriam P{idx + 1} (instan, gratis)",
                        fokus_bisa=False,
                    )
                    if hover:
                        pygame.draw.rect(self.screen, config.WARNA_BRASS_TERANG, pad_rect, 2, border_radius=3)

            if aktif:
                self._gambar_unit_meriam(px, py - 20, state.sudut_deg, effects.recoil_meriam, effects.flash_moncong)
            else:
                self._gambar_unit_meriam(px, py - 20, 26.0, 0.0, 0.0)

    def _gambar_windsock_bunker(
        self,
        mx: int,
        my_dasar: int,
        w_permukaan: float,
        waktu: float,
        tinggi_tiang: int = 32,
    ) -> None:
        my_atas = my_dasar - tinggi_tiang
        pygame.draw.line(self.screen, config.WARNA_BESI_TERANG, (mx, my_dasar), (mx, my_atas), 2)
        pygame.draw.circle(self.screen, config.WARNA_BRASS, (mx, my_atas), 2)

        arah = 1 if w_permukaan >= 0 else -1
        kuat = min(1.0, abs(w_permukaan) / 12.0)
        panjang = 14.0 + kuat * 16.0
        turun = (1.0 - kuat) * 14.0
        kibar = math.sin(waktu * (5.5 + kuat * 6.0)) * (1.5 + kuat * 2.5)

        segmen = 3
        for s in range(segmen):
            u0 = s / segmen
            u1 = (s + 1) / segmen
            x0 = mx + arah * (u0 * panjang)
            y0 = my_atas + u0 * turun + math.sin(waktu * 7.0 - u0 * 3.0) * (u0 * 2.4)
            x1 = mx + arah * (u1 * panjang)
            y1 = my_atas + u1 * turun + kibar * u1
            r0 = 4.5 * (1.0 - 0.55 * u0)
            r1 = 4.5 * (1.0 - 0.55 * u1)
            warna = config.WARNA_VERMILION if (s % 2 == 0) else config.WARNA_TEKS
            poli = [(x0, y0 - r0), (x1, y1 - r1), (x1, y1 + r1), (x0, y0 + r0)]
            pygame.draw.polygon(self.screen, warna, poli)

    def _gambar_unit_meriam(
        self,
        cx: int,
        cy: int,
        sudut_deg: float,
        recoil: float,
        flash_moncong: float = 0.0,
    ) -> None:
        """Howitzer lapangan WWII Normandy (perisai baja miring, silinder recoil, rem moncong berlubang, ban karet)."""
        rad = math.radians(sudut_deg)
        ux = math.cos(rad)
        uy = -math.sin(rad)
        nx = -math.sin(rad)
        ny = -math.cos(rad)

        # 1. Split trail & ground spade
        trail = [
            (cx - 2, cy + 5),
            (cx - 34, cy + 12),
            (cx - 38, cy + 14),
            (cx - 32, cy + 16),
            (cx + 2, cy + 9),
        ]
        pygame.draw.polygon(self.screen, config.WARNA_HOWITZER_GELAP, trail)
        pygame.draw.line(self.screen, config.WARNA_HOWITZER_TERANG, (cx - 2, cy + 5), (cx - 34, cy + 12), 2)

        # 2. Silinder recoil bawah laras (recuperator)
        p_rec_x = cx + ux * 29.0
        p_rec_y = (cy - 3) + uy * 29.0
        rec_poli = [
            (cx + nx * 1.5, (cy - 3) + ny * 1.5),
            (p_rec_x + nx * 1.5, p_rec_y + ny * 1.5),
            (p_rec_x - nx * 5.2, p_rec_y - ny * 5.2),
            (cx - nx * 5.2, (cy - 3) - ny * 5.2),
        ]
        pygame.draw.polygon(self.screen, config.WARNA_HOWITZER_GELAP, rec_poli)
        pygame.draw.line(
            self.screen,
            config.WARNA_HOWITZER_TERANG,
            (cx - nx * 1.0, (cy - 3) - ny * 1.0),
            (p_rec_x - nx * 1.0, p_rec_y - ny * 1.0),
            1,
        )

        # 3. Laras panjang olive-drab dengan recoil mundur
        mundur = recoil * 9.0
        bx = cx - ux * mundur
        by = (cy - 5) - uy * mundur
        panjang = 44.0
        px_u = bx + ux * panjang
        py_u = by + uy * panjang
        p_laras = [
            (bx + nx * 4.4, by + ny * 4.4),
            (px_u + nx * 2.8, py_u + ny * 2.8),
            (px_u - nx * 2.8, py_u - ny * 2.8),
            (bx - nx * 4.4, by - ny * 4.4),
        ]
        pygame.draw.polygon(self.screen, config.WARNA_HOWITZER_UTAMA, p_laras)
        pygame.draw.line(
            self.screen,
            config.WARNA_HOWITZER_TERANG,
            (bx + nx * 3.0, by + ny * 3.0),
            (px_u + nx * 1.8, py_u + ny * 1.8),
            2,
        )

        # 4. Double-baffle muzzle brake
        mb_x1 = px_u - ux * 1.0
        mb_y1 = py_u - uy * 1.0
        mb_x2 = px_u + ux * 10.0
        mb_y2 = py_u + uy * 10.0
        mb_poli = [
            (mb_x1 + nx * 4.4, mb_y1 + ny * 4.4),
            (mb_x2 + nx * 4.4, mb_y2 + ny * 4.4),
            (mb_x2 - nx * 4.4, mb_y2 - ny * 4.4),
            (mb_x1 - nx * 4.4, mb_y1 - ny * 4.4),
        ]
        pygame.draw.polygon(self.screen, config.WARNA_HOWITZER_UTAMA, mb_poli)
        pygame.draw.polygon(self.screen, config.WARNA_HOWITZER_GELAP, mb_poli, 1)
        for fr in (0.35, 0.72):
            hx = int(mb_x1 + ux * (10.0 * fr))
            hy = int(mb_y1 + uy * (10.0 * fr))
            pygame.draw.circle(self.screen, (20, 24, 20), (hx, hy), 2)

        # 5. Kilatan tembakan singkat di depan muzzle brake
        if flash_moncong > 0.0:
            fx = mb_x2 + ux * 16.0
            fy = mb_y2 + uy * 16.0
            kilat = [
                (mb_x2 + nx * 6.5, mb_y2 + ny * 6.5),
                (fx, fy),
                (mb_x2 - nx * 6.5, mb_y2 - ny * 6.5),
            ]
            pygame.draw.polygon(self.screen, (252, 212, 118), kilat)
            pygame.draw.circle(self.screen, (255, 244, 206), (int(mb_x2 + ux * 4), int(mb_y2 + uy * 4)), 5)

        # 6. Perisai baja miring + pelat perunggu
        perisai = [(cx - 8, cy - 22), (cx + 6, cy - 20), (cx + 14, cy + 7), (cx + 1, cy + 9)]
        pygame.draw.polygon(self.screen, config.WARNA_HOWITZER_UTAMA, perisai)
        pygame.draw.line(self.screen, config.WARNA_HOWITZER_TERANG, (cx - 8, cy - 22), (cx + 1, cy + 9), 2)
        pygame.draw.polygon(self.screen, config.WARNA_HOWITZER_GELAP, perisai, 1)
        plakat = [(cx - 1, cy - 6), (cx + 5, cy - 5), (cx + 8, cy + 4), (cx + 2, cy + 4)]
        pygame.draw.polygon(self.screen, config.WARNA_PLAKAT_PERUNGGU, plakat)

        # 7. Roda artileri karet tebal berprofil
        wx, wy = cx - 7, cy + 5
        pygame.draw.circle(self.screen, config.WARNA_BAN_KARET, (wx, wy), 12)
        for idx_t in range(10):
            ang = idx_t * (2.0 * math.pi / 10.0)
            tx = int(wx + math.cos(ang) * 12)
            ty = int(wy + math.sin(ang) * 12)
            pygame.draw.circle(self.screen, (52, 56, 54), (tx, ty), 2)
        pygame.draw.circle(self.screen, config.WARNA_HOWITZER_UTAMA, (wx, wy), 7)
        pygame.draw.circle(self.screen, config.WARNA_HOWITZER_TERANG, (wx, wy), 7, 1)
        pygame.draw.circle(self.screen, config.WARNA_HOWITZER_GELAP, (wx, wy), 3)

    # ------------------------------------------------------------------
    # Geometri Penjangkaran Lintasan ke Ujung Laras (diuji oleh test_renderer_lintasan.py)
    # ------------------------------------------------------------------
    def _arah_awal_lintasan(
        self,
        lintasan: list[tuple[float, float]],
    ) -> tuple[float, float, float]:
        if not lintasan:
            return (0.0, 1.0, 0.0)
        x0 = lintasan[0][0]
        if len(lintasan) < 2:
            return (x0, 1.0, 0.0)
        return (x0, lintasan[1][0] - x0, lintasan[1][1] - lintasan[0][1])

    def _muzzle_layar(
        self,
        x_awal_m: float,
        arah_x: float,
        arah_y: float,
    ) -> tuple[float, float]:
        panjang = math.hypot(arah_x, arah_y) or 1.0
        ux = arah_x / panjang
        uy = -arah_y / panjang
        gx, gy = self.vp.ke_layar(x_awal_m, 0.0)
        return (gx + ux * 54.0, gy - 25.0 + uy * 54.0)

    def _offset_laras_layar(self, x0: float, arah_x: float, arah_y: float) -> tuple[float, float]:
        gx, gy = self.vp.ke_layar(x0, 0.0)
        mx, my = self._muzzle_layar(x0, arah_x, arah_y)
        return (mx - gx, my - gy)

    def _ke_layar_titik(
        self,
        x0: float,
        arah_x: float,
        arah_y: float,
        x_m: float,
        y_m: float,
        fraksi: float,
    ) -> tuple[float, float]:
        px, py = self.vp.ke_layar(x_m, y_m)
        sisa = max(0.0, min(1.0, 1.0 - fraksi))
        if sisa > 0.0:
            dx_l, dy_l = self._offset_laras_layar(x0, arah_x, arah_y)
            px += dx_l * sisa
            py += dy_l * sisa
        return (px, py)

    def _gambar_jejak_dan_prediksi(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
        ox: int,
        oy: int,
    ) -> None:
        vp = self.vp
        ke_layar = vp.ke_layar

        if len(state.jejak_terakhir) >= 2:
            jejak = state.jejak_terakhir
            x0, ax, ay = self._arah_awal_lintasan(jejak)
            dx_l, dy_l = self._offset_laras_layar(x0, ax, ay)
            n_jejak = len(jejak)
            titik_l: list[tuple[float, float]] = []
            for i in range(0, n_jejak, 3):
                px, py = ke_layar(jejak[i][0], jejak[i][1])
                sisa = 1.0 - i / (n_jejak - 1)
                titik_l.append((px + dx_l * sisa + ox, py + dy_l * sisa + oy))
            for i in range(0, len(titik_l) - 1, 2):
                p1 = titik_l[i]
                p2 = titik_l[i + 1]
                if 40 <= p1[1] <= vp.garis_air_y + 4:
                    pygame.draw.line(self.screen, (232, 232, 224), p1, p2, 1)
            if state.x_jatuh_terakhir is not None:
                px_last, py_last = ke_layar(state.x_jatuh_terakhir, 0.0)
                px_last += ox
                py_last += oy
                pygame.draw.line(self.screen, (232, 232, 224), (px_last - 4, py_last - 4), (px_last + 4, py_last + 4), 2)
                pygame.draw.line(self.screen, (232, 232, 224), (px_last - 4, py_last + 4), (px_last + 4, py_last - 4), 2)

        if state.fase != FASE_GILIRAN_PEMAIN:
            return

        lintasan, x_pred, t_pred, y_puncak = state.ambil_info_prediksi()
        x0, ax, ay = self._arah_awal_lintasan(lintasan)
        dx_l, dy_l = self._offset_laras_layar(x0, ax, ay)
        n_lintasan = len(lintasan)
        pembagi = max(1, n_lintasan - 1)
        titik_puncak: tuple[float, float, float] | None = None
        y_tertinggi = -1.0
        for i in range(0, n_lintasan - 2, 3):
            x_m, y_m = lintasan[i]
            fraksi = i / pembagi
            if y_m > y_tertinggi:
                y_tertinggi = y_m
                titik_puncak = (x_m, y_m, fraksi)
            p1x, p1y = ke_layar(x_m, y_m)
            sisa1 = 1.0 - fraksi
            p1 = (p1x + dx_l * sisa1 + ox, p1y + dy_l * sisa1 + oy)
            j = min(pembagi, i + 1)
            x2_m, y2_m = lintasan[j]
            p2x, p2y = ke_layar(x2_m, y2_m)
            sisa2 = 1.0 - j / pembagi
            p2 = (p2x + dx_l * sisa2 + ox, p2y + dy_l * sisa2 + oy)
            if 0 <= p1[0] <= vp.lebar and 24 <= p1[1] <= vp.garis_air_y:
                pygame.draw.line(self.screen, config.WARNA_PANEL, p1, p2, 4)
                pygame.draw.line(self.screen, config.WARNA_BRASS_TERANG, p1, p2, 2)

        if titik_puncak is not None and y_puncak > 12.0:
            x_pk, y_pk, frac_pk = titik_puncak
            apx, apy = ke_layar(x_pk, y_pk)
            sisa_pk = 1.0 - frac_pk
            apx += dx_l * sisa_pk + ox
            apy += dy_l * sisa_pk + oy
            if 60 < apy < vp.garis_air_y - 24 and 40 < apx < vp.lebar - 110:
                pygame.draw.circle(self.screen, config.WARNA_PANEL, (apx, apy), 4)
                pygame.draw.circle(self.screen, config.WARNA_BRASS_TERANG, (apx, apy), 2)
                self._gambar_teks_berbayang(self.font_mono_kecil, f"{y_puncak:.0f}m", config.WARNA_TEKS, (int(apx) - 14, int(apy) - 18))

        px_pr, py_pr = vp.ke_layar(x_pred, 0.0)
        px_pr += ox
        py_pr += oy
        if 0 <= px_pr <= vp.lebar:
            wajik = [(px_pr, py_pr - 8), (px_pr + 6, py_pr), (px_pr, py_pr + 8), (px_pr - 6, py_pr)]
            pygame.draw.polygon(self.screen, config.WARNA_BRASS_TERANG, wajik)
            pygame.draw.polygon(self.screen, config.WARNA_PANEL, wajik, 2)

        if self.sedang_bidik_drag:
            rad = math.radians(state.sudut_deg)
            cx, cy = self._muzzle_layar(state.x_meriam, math.cos(rad), math.sin(rad))
            cx += ox
            cy += oy
            pygame.draw.line(self.screen, config.WARNA_BRASS_TERANG, (cx, cy), mouse_pos, 2)
            pygame.draw.circle(self.screen, config.WARNA_BRASS_TERANG, mouse_pos, 7, 2)
            badge_txt = f"{state.sudut_deg:.1f} deg | {state.v0:.1f} m/s | {x_pred:.0f} m"
            surf = self.font_mono_kecil.render(badge_txt, True, config.WARNA_TEKS)
            r_b = pygame.Rect(
                min(vp.lebar - surf.get_width() - 20, mouse_pos[0] + 14),
                max(64, mouse_pos[1] - 28),
                surf.get_width() + 12,
                22,
            )
            pygame.draw.rect(self.screen, config.WARNA_PANEL, r_b, border_radius=3)
            pygame.draw.rect(self.screen, config.WARNA_BRASS, r_b, 1, border_radius=3)
            self.screen.blit(surf, (r_b.x + 6, r_b.y + 4))

    # ------------------------------------------------------------------
    # Armada Kapal Perang Normandy 1944 (4 Kelas: LCT, DD, CA, Battleship)
    # ------------------------------------------------------------------
    @staticmethod
    def _rotasi_titik(
        cx: float,
        cy: float,
        titik: list[tuple[float, float]],
        sudut_rad: float,
    ) -> list[tuple[int, int]]:
        ca = math.cos(sudut_rad)
        sa = math.sin(sudut_rad)
        return [(int(round(cx + lx * ca - ly * sa)), int(round(cy + lx * sa + ly * ca))) for lx, ly in titik]

    def _gambar_turet_kapal(
        self,
        px: float,
        py: float,
        pitch: float,
        lokal_xy: tuple[float, float],
        sudut_rad: float,
        panjang_laras: float,
        tebal_laras: int,
        warna_kubah: tuple[int, int, int],
        ganda: bool = False,
        arah_kanan: bool = False,
        lebar_kubah: float = 12.0,
        tinggi_kubah: float = 6.5,
    ) -> None:
        """Gambar rumah turet meriam laut berlapis baja dengan laras tunggal atau ganda."""
        lx, ly = lokal_xy
        hw = lebar_kubah * 0.5
        if arah_kanan:
            bentuk = [
                (lx - hw, ly),
                (lx + hw * 0.85, ly),
                (lx + hw, ly - tinggi_kubah * 0.72),
                (lx + hw * 0.45, ly - tinggi_kubah),
                (lx - hw * 0.85, ly - tinggi_kubah),
            ]
        else:
            bentuk = [
                (lx - hw * 0.85, ly),
                (lx + hw, ly),
                (lx + hw * 0.85, ly - tinggi_kubah),
                (lx - hw * 0.45, ly - tinggi_kubah),
                (lx - hw, ly - tinggi_kubah * 0.72),
            ]
        poli = self._rotasi_titik(px, py, bentuk, pitch)
        pivot = self._rotasi_titik(px, py, [(lx + (2.0 if arah_kanan else -2.0), ly - tinggi_kubah * 0.55)], pitch)[0]

        sudut_eff = (sudut_rad + pitch) if arah_kanan else (sudut_rad - pitch)
        arah_x = 1.0 if arah_kanan else -1.0
        ux = arah_x * math.cos(sudut_eff)
        uy = -math.sin(sudut_eff)
        nx = -uy
        ny = ux

        offset_list = (-1.6, 1.6) if ganda else (0.0,)
        for off in offset_list:
            sx = pivot[0] + nx * off
            sy = pivot[1] + ny * off
            ex = sx + ux * panjang_laras
            ey = sy + uy * panjang_laras
            pygame.draw.line(self.screen, config.WARNA_BESI_MERIAM, (int(sx), int(sy)), (int(ex), int(ey)), tebal_laras)
            if tebal_laras >= 3:
                pygame.draw.line(
                    self.screen,
                    config.WARNA_BESI_TERANG,
                    (int(sx + nx * 0.7), int(sy + ny * 0.7)),
                    (int(ex * 0.85 + sx * 0.15 + nx * 0.7), int(ey * 0.85 + sy * 0.15 + ny * 0.7)),
                    1,
                )

        pygame.draw.polygon(self.screen, warna_kubah, poli)
        pygame.draw.polygon(self.screen, config.WARNA_BESI_MERIAM, poli, 1)

    def _gambar_model_kapal_normandy(
        self,
        k,
        px: int,
        py: int,
        pitch: float,
        waktu: float,
    ) -> tuple[int, int]:
        """Gambar siluet & detail 4 kelas kapal perang Normandy 1944; kembalikan (setengah_lebar, tinggi_tiang)."""
        rt = lambda pts: self._rotasi_titik(px, py, pts, pitch)
        percik = math.sin(waktu * 6.0 + k.id_kapal * 1.7) * 2.0

        if k.jenis == 1:
            # --- KELAS 1: LCT Pendarat Bersenjata (ringan & lincah) ---
            pygame.draw.line(self.screen, config.WARNA_BUIH, (px + 26, py + 4), (px + 60, py + 6), 2)
            pygame.draw.polygon(
                self.screen,
                config.WARNA_BUIH,
                [(px - 34, py + 2), (px - 44, py - 4 + int(percik)), (px - 28, py + 5)],
            )
            # Lambung & garis air merah oksida
            pygame.draw.polygon(self.screen, config.WARNA_KAPAL_1, rt([(-34, -9), (31, -8), (26, 8), (-28, 8)]))
            pygame.draw.polygon(self.screen, config.WARNA_GARIS_AIR_MERAH, rt([(-30, 4), (28, 4), (26, 8), (-28, 8)]))
            pygame.draw.line(self.screen, config.WARNA_KAPAL_1_DEK, *rt([(-32, -9), (31, -8)]), 2)
            # Ramp pendaratan baja berengsel di haluan
            pygame.draw.polygon(self.screen, config.WARNA_BESI_TERANG, rt([(-36, -15), (-31, -15), (-30, 5), (-35, 5)]))
            pygame.draw.line(self.screen, config.WARNA_BESI_MERIAM, *rt([(-33, -14), (-22, -9)]), 1)
            # Anjungan buritan + jendela + cerobong berpita kuningan
            pygame.draw.polygon(self.screen, config.WARNA_KAPAL_1_DEK, rt([(6, -22), (24, -22), (26, -8), (4, -8)]))
            pygame.draw.polygon(self.screen, config.WARNA_BESI_MERIAM, rt([(8, -19), (14, -19), (14, -16), (8, -16)]))
            pygame.draw.polygon(self.screen, config.WARNA_BESI_MERIAM, rt([(13, -32), (20, -32), (19, -22), (12, -22)]))
            pygame.draw.polygon(self.screen, config.WARNA_BRASS, rt([(13, -29), (20, -29), (19.5, -26), (12.5, -26)]))
            pygame.draw.line(self.screen, config.WARNA_TEKS_REDUP, *rt([(8, -22), (8, -35)]), 1)
            # Turet meriam haluan 75mm
            self._gambar_turet_kapal(
                px, py, pitch, (-15.0, -9.0), k.sudut_rad,
                panjang_laras=20.0, tebal_laras=3, warna_kubah=config.WARNA_KAPAL_1_DEK,
                ganda=False, lebar_kubah=12.0, tinggi_kubah=6.0,
            )
            return (38, 38)

        if k.jenis == 2:
            # --- KELAS 2: Perusak / Destroyer (cepat, haluan tajam, 2 cerobong, radar mast) ---
            pygame.draw.line(self.screen, config.WARNA_BUIH, (px + 32, py + 4), (px + 78, py + 6), 2)
            pygame.draw.line(self.screen, (164, 188, 194), (px + 28, py + 7), (px + 66, py + 9), 1)
            pygame.draw.polygon(
                self.screen,
                config.WARNA_BUIH,
                [(px - 42, py + 2), (px - 54, py - 6 + int(percik)), (px - 34, py + 6)],
            )
            # Lambung panjang ramping dengan haluan clipper & pola dazzle gelap
            pygame.draw.polygon(
                self.screen,
                config.WARNA_KAPAL_2,
                rt([(-44, -12), (-20, -8), (39, -7), (33, 8), (-33, 8)]),
            )
            pygame.draw.polygon(
                self.screen,
                config.WARNA_KAPAL_2_DAZZLE,
                rt([(-22, -7), (2, -7), (-6, 5), (-26, 5)]),
            )
            pygame.draw.polygon(self.screen, config.WARNA_GARIS_AIR_MERAH, rt([(-36, 4.5), (35, 4.5), (33, 8), (-33, 8)]))
            pygame.draw.line(self.screen, config.WARNA_KAPAL_2_DEK, *rt([(-44, -12), (-20, -8)]), 2)
            pygame.draw.line(self.screen, config.WARNA_KAPAL_2_DEK, *rt([(-20, -8), (39, -7)]), 2)
            # Anjungan tempur depan + menara kontrol + tiang radar berkisi
            pygame.draw.polygon(self.screen, config.WARNA_KAPAL_2_DEK, rt([(-18, -21), (-4, -21), (-1, -8), (-20, -8)]))
            pygame.draw.polygon(self.screen, config.WARNA_BESI_MERIAM, rt([(-17, -18), (-10, -18), (-10, -15), (-17, -15)]))
            pygame.draw.polygon(self.screen, config.WARNA_KAPAL_2, rt([(-15, -26), (-7, -26), (-6, -21), (-16, -21)]))
            # Tiang radar tripod & yardarm (baja gelap agar kontras tajam di langit fajar)
            tiang_col = config.WARNA_BESI_MERIAM
            pygame.draw.line(self.screen, tiang_col, *rt([(-10, -26), (-10, -43)]), 2)
            pygame.draw.line(self.screen, (52, 62, 68), *rt([(-6, -21), (-10, -35)]), 1)
            pygame.draw.line(self.screen, tiang_col, *rt([(-17, -36), (-3, -36)]), 2)
            pygame.draw.line(self.screen, tiang_col, *rt([(-14, -40), (-6, -40)]), 1)
            # Dua cerobong miring khas perusak + rak torpedo tengah
            for fx0, fh in ((2.0, -29.0), (14.0, -26.5)):
                pygame.draw.polygon(
                    self.screen,
                    config.WARNA_KAPAL_2_DEK,
                    rt([(fx0 + 2, fh), (fx0 + 8, fh), (fx0 + 6, -8), (fx0, -8)]),
                )
                pygame.draw.polygon(
                    self.screen,
                    config.WARNA_BESI_MERIAM,
                    rt([(fx0 + 2, fh), (fx0 + 8, fh), (fx0 + 7.6, fh + 3.2), (fx0 + 1.6, fh + 3.2)]),
                )
            pygame.draw.polygon(self.screen, config.WARNA_BESI_MERIAM, rt([(9, -12), (14, -12), (14, -8), (9, -8)]))
            # Turet A depan (membidik GD) + Turet Y buritan
            self._gambar_turet_kapal(
                px, py, pitch, (-30.0, -10.5), k.sudut_rad,
                panjang_laras=23.0, tebal_laras=3, warna_kubah=config.WARNA_KAPAL_2_DEK,
                ganda=False, lebar_kubah=12.0, tinggi_kubah=6.0,
            )
            self._gambar_turet_kapal(
                px, py, pitch, (28.0, -7.5), 0.32,
                panjang_laras=15.0, tebal_laras=2, warna_kubah=config.WARNA_KAPAL_2_DEK,
                ganda=False, arah_kanan=True, lebar_kubah=10.0, tinggi_kubah=5.0,
            )
            return (46, 46)

        if k.jenis == 3:
            # --- KELAS 3: Penjelajah Berat / Heavy Cruiser (2 turet kembar super-firing + 2 tiang) ---
            pygame.draw.line(self.screen, config.WARNA_BUIH, (px + 38, py + 4), (px + 86, py + 6), 2)
            pygame.draw.line(self.screen, (168, 192, 198), (px + 34, py + 8), (px + 74, py + 10), 1)
            pygame.draw.polygon(
                self.screen,
                config.WARNA_BUIH,
                [(px - 48, py + 2), (px - 62, py - 8 + int(percik)), (px - 38, py + 6)],
            )
            # Lambung berat bertingkat + sabuk baja citadel + garis air merah
            pygame.draw.polygon(
                self.screen,
                config.WARNA_KAPAL_3,
                rt([(-51, -13), (-16, -9), (47, -8), (40, 9), (-39, 9)]),
            )
            pygame.draw.polygon(self.screen, config.WARNA_BESI_MERIAM, rt([(-26, -3), (26, -3), (24, 3), (-24, 3)]))
            pygame.draw.polygon(self.screen, config.WARNA_GARIS_AIR_MERAH, rt([(-42, 5), (42, 5), (40, 9), (-39, 9)]))
            pygame.draw.line(self.screen, config.WARNA_KAPAL_3_DEK, *rt([(-51, -13), (-16, -9)]), 2)
            pygame.draw.line(self.screen, config.WARNA_KAPAL_3_DEK, *rt([(-16, -9), (47, -8)]), 2)
            # Superstruktur menara anjungan bertingkat + 2 tiang tripod & kabel radio
            pygame.draw.polygon(self.screen, config.WARNA_KAPAL_3_DEK, rt([(-22, -20), (24, -20), (26, -8), (-24, -8)]))
            pygame.draw.polygon(self.screen, config.WARNA_KAPAL_3, rt([(-18, -30), (-3, -30), (-1, -20), (-20, -20)]))
            pygame.draw.polygon(self.screen, config.WARNA_BESI_MERIAM, rt([(-17, -26), (-9, -26), (-9, -23), (-17, -23)]))
            pygame.draw.polygon(self.screen, config.WARNA_KAPAL_3_DEK, rt([(-14, -35), (-6, -35), (-5, -30), (-15, -30)]))
            # Tiang tripod depan & belakang (siluet baja gelap tajam melawan langit fajar)
            tiang_col = config.WARNA_BESI_MERIAM
            pygame.draw.line(self.screen, tiang_col, *rt([(-10, -35), (-10, -53)]), 2)
            pygame.draw.line(self.screen, (56, 62, 66), *rt([(-5, -30), (-10, -45)]), 1)
            pygame.draw.line(self.screen, tiang_col, *rt([(-18, -45), (-2, -45)]), 2)
            pygame.draw.line(self.screen, tiang_col, *rt([(-15, -49), (-5, -49)]), 1)
            pygame.draw.line(self.screen, (54, 60, 64), *rt([(21, -20), (21, -41)]), 2)
            pygame.draw.line(self.screen, (54, 60, 64), *rt([(16, -36), (26, -36)]), 1)
            pygame.draw.line(self.screen, (76, 84, 88), *rt([(-10, -50), (21, -40)]), 1)
            # Dua cerobong berat berpita identifikasi
            for fx0, fh in ((1.0, -35.0), (11.0, -33.0)):
                pygame.draw.polygon(
                    self.screen,
                    config.WARNA_KAPAL_3_DEK,
                    rt([(fx0 + 2.5, fh), (fx0 + 9.5, fh), (fx0 + 7.5, -20), (fx0 + 0.5, -20)]),
                )
                pygame.draw.polygon(
                    self.screen,
                    config.WARNA_BESI_MERIAM,
                    rt([(fx0 + 2.5, fh), (fx0 + 9.5, fh), (fx0 + 9.0, fh + 3.5), (fx0 + 2.0, fh + 3.5)]),
                )
                pygame.draw.polygon(
                    self.screen,
                    config.WARNA_BRASS,
                    rt([(fx0 + 2.0, fh + 5.0), (fx0 + 8.8, fh + 5.0), (fx0 + 8.5, fh + 7.2), (fx0 + 1.7, fh + 7.2)]),
                )
            # Baterai AA samping mengarah ke atas
            for ax_m in (-2.0, 22.0):
                p_aa = rt([(ax_m, -20.0), (ax_m - 6.0, -28.0)])
                pygame.draw.line(self.screen, config.WARNA_BESI_MERIAM, p_aa[0], p_aa[1], 2)
            # Turet kembar super-firing A & B (depan) + turet X (buritan)
            self._gambar_turet_kapal(
                px, py, pitch, (-36.0, -11.5), k.sudut_rad,
                panjang_laras=24.0, tebal_laras=3, warna_kubah=config.WARNA_KAPAL_3_DEK,
                ganda=True, lebar_kubah=14.0, tinggi_kubah=6.5,
            )
            self._gambar_turet_kapal(
                px, py, pitch, (-24.0, -18.0), k.sudut_rad,
                panjang_laras=23.0, tebal_laras=3, warna_kubah=config.WARNA_KAPAL_3_DEK,
                ganda=True, lebar_kubah=13.5, tinggi_kubah=6.5,
            )
            self._gambar_turet_kapal(
                px, py, pitch, (34.0, -8.5), 0.35,
                panjang_laras=18.0, tebal_laras=2, warna_kubah=config.WARNA_KAPAL_3_DEK,
                ganda=True, arah_kanan=True, lebar_kubah=13.0, tinggi_kubah=6.0,
            )
            return (54, 56)

        # --- KELAS 4: BATTLESHIP NORMANDY DREADNOUGHT (HMS Warspite / USS Texas style) ---
        # Ombak haluan besar & jejak buritan lebar
        pygame.draw.line(self.screen, config.WARNA_BUIH, (px + 44, py + 4), (px + 98, py + 7), 3)
        pygame.draw.line(self.screen, (176, 198, 204), (px + 38, py + 8), (px + 86, py + 11), 2)
        pygame.draw.polygon(
            self.screen,
            config.WARNA_BUIH,
            [(px - 56, py + 3), (px - 74, py - 11 + int(percik)), (px - 60, py - 2), (px - 44, py + 7)],
        )
        pygame.draw.polygon(
            self.screen,
            (204, 218, 222),
            [(px - 50, py + 4), (px - 65, py - 6 - int(percik)), (px - 40, py + 7)],
        )

        # Lambung baja raksasa + sabuk armor citadel + garis air anti-fouling merah
        pygame.draw.polygon(
            self.screen,
            config.WARNA_KAPAL_4,
            rt([(-60, -15), (-26, -11), (55, -10), (48, 10), (-47, 10)]),
        )
        pygame.draw.polygon(self.screen, (42, 48, 52), rt([(-34, -4), (32, -4), (29, 4), (-31, 4)]))
        pygame.draw.polygon(self.screen, config.WARNA_GARIS_AIR_MERAH, rt([(-50, 5.5), (50, 5.5), (48, 10), (-47, 10)]))
        pygame.draw.line(self.screen, config.WARNA_KAPAL_4_DEK, *rt([(-60, -15), (-26, -11)]), 2)
        pygame.draw.line(self.screen, config.WARNA_KAPAL_4_DEK, *rt([(-26, -11), (55, -10)]), 2)

        # Menara superstruktur bertingkat khas Battleship Normandy (pagoda / Queen Anne's Mansions)
        # Tingkat 1: Citadel utama
        pygame.draw.polygon(self.screen, config.WARNA_KAPAL_4_MENARA, rt([(-26, -22), (30, -22), (32, -10), (-28, -10)]))
        pygame.draw.polygon(self.screen, config.WARNA_BESI_MERIAM, rt([(-26, -22), (30, -22), (30, -20), (-26, -20)]))
        # Tingkat 2: Menara anjungan berlapis baja
        pygame.draw.polygon(self.screen, config.WARNA_KAPAL_4_DEK, rt([(-20, -34), (4, -34), (7, -22), (-22, -22)]))
        pygame.draw.polygon(self.screen, config.WARNA_BESI_MERIAM, rt([(-19, -30), (-7, -30), (-7, -27), (-19, -27)]))
        # Tingkat 3: Menara komando & rangefinder director + piringan radar bulat
        pygame.draw.polygon(self.screen, config.WARNA_KAPAL_4_MENARA, rt([(-15, -44), (-1, -44), (1, -34), (-17, -34)]))
        pygame.draw.polygon(self.screen, config.WARNA_KAPAL_4_DEK, rt([(-13, -49), (-3, -49), (-2, -44), (-14, -44)]))
        rad_pos = rt([(-13, -42)])[0]
        pygame.draw.circle(self.screen, config.WARNA_BESI_MERIAM, rad_pos, 4)
        pygame.draw.circle(self.screen, config.WARNA_KAPAL_4_DEK, rad_pos, 3, 1)

        # Tiang Tripod Utama Menjulang + 3 tingkat yardarm (siluet gelap tegas seperti foto Normandy)
        tiang_bb = config.WARNA_BESI_MERIAM
        pygame.draw.line(self.screen, tiang_bb, *rt([(-8, -49), (-8, -68)]), 2)
        pygame.draw.line(self.screen, (54, 60, 64), *rt([(-14, -34), (-8, -56)]), 2)
        pygame.draw.line(self.screen, (54, 60, 64), *rt([(0, -34), (-8, -56)]), 2)
        pygame.draw.line(self.screen, tiang_bb, *rt([(-19, -53), (3, -53)]), 2)
        pygame.draw.line(self.screen, tiang_bb, *rt([(-16, -58), (0, -58)]), 2)
        pygame.draw.line(self.screen, tiang_bb, *rt([(-12, -63), (-4, -63)]), 1)

        # Cerobong baja raksasa di tengah dengan pita komando kuningan
        pygame.draw.polygon(self.screen, config.WARNA_KAPAL_4_MENARA, rt([(7, -41), (20, -41), (18, -22), (5, -22)]))
        pygame.draw.polygon(self.screen, config.WARNA_BESI_MERIAM, rt([(7, -41), (20, -41), (19.5, -36.5), (6.5, -36.5)]))
        pygame.draw.polygon(self.screen, config.WARNA_BRASS, rt([(6.5, -34.5), (19.2, -34.5), (18.8, -31.5), (6.2, -31.5)]))

        # Tiang buritan & kawat antena penghubung
        pygame.draw.line(self.screen, (52, 58, 62), *rt([(25, -22), (25, -45)]), 2)
        pygame.draw.line(self.screen, (52, 58, 62), *rt([(19, -39), (31, -39)]), 1)
        pygame.draw.line(self.screen, (72, 80, 84), *rt([(-8, -63), (25, -44)]), 1)

        # Meriam sekunder / AA mencuat di lambung kanan-kiri (seperti foto kapal perang Normandy)
        for ax_m, ay_m, dx_m, dy_m in (
            (-3.0, -22.0, -8.0, -11.0),
            (0.0, -22.0, -6.0, -12.0),
            (20.0, -22.0, 8.0, -10.0),
            (23.0, -22.0, 10.0, -9.0),
        ):
            p_aa = rt([(ax_m, ay_m), (ax_m + dx_m, ay_m + dy_m)])
            pygame.draw.line(self.screen, config.WARNA_BESI_MERIAM, p_aa[0], p_aa[1], 2)

        # Turet Utama Berat Super-Firing A & B (laras ganda 15-inch mengikuti sudut GD!)
        self._gambar_turet_kapal(
            px, py, pitch, (-44.0, -13.0), k.sudut_rad,
            panjang_laras=28.0, tebal_laras=3, warna_kubah=config.WARNA_KAPAL_4_DEK,
            ganda=True, lebar_kubah=17.0, tinggi_kubah=7.5,
        )
        self._gambar_turet_kapal(
            px, py, pitch, (-30.0, -20.5), k.sudut_rad,
            panjang_laras=27.0, tebal_laras=3, warna_kubah=config.WARNA_KAPAL_4_DEK,
            ganda=True, lebar_kubah=16.5, tinggi_kubah=7.5,
        )
        # Turet Utama Buritan X
        self._gambar_turet_kapal(
            px, py, pitch, (41.0, -10.5), 0.36,
            panjang_laras=22.0, tebal_laras=3, warna_kubah=config.WARNA_KAPAL_4_DEK,
            ganda=True, arah_kanan=True, lebar_kubah=16.0, tinggi_kubah=7.0,
        )
        return (62, 68)

    def _gambar_kapal(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
        effects: EffectsSystem,
        ox: int,
        oy: int,
    ) -> None:
        vp = self.vp
        target = state.target_aktif
        bisa_pilih = state.fase == FASE_GILIRAN_PEMAIN and not self.ada_modal_terbuka

        for k in state.kapal_hidup:
            px_base, py_base = vp.ke_layar(k.x, 0.0)
            if px_base - 68 > vp.lebar:
                continue
            ombak_y = tinggi_ombak(float(px_base), effects.waktu_dunia, lapisan=1)
            skala_pitch = 0.45 if k.jenis == 4 else (0.60 if k.jenis == 3 else 0.75)
            pitch = kemiringan_ombak_rad(float(px_base), effects.waktu_dunia) * skala_pitch
            alun_x = math.cos(effects.waktu_dunia * 2.15 + k.id_kapal) * (1.2 if k.jenis == 4 else 2.0)
            px = int(px_base + ox + alun_x)
            py = int(py_base + oy + ombak_y + 1)

            aktif = target is not None and k.id_kapal == target.id_kapal
            setengah_w, tinggi_m = self._gambar_model_kapal_normandy(k, px, py, pitch, effects.waktu_dunia)

            hit_rect = pygame.Rect(px - setengah_w, py - tinggi_m - 6, setengah_w * 2, tinggi_m + 20)
            hover = hit_rect.collidepoint(mouse_pos) and bisa_pilih

            info_salvo = f"salvo {k.jumlah_salvo}x{k.damage_langsung}" if k.jumlah_salvo > 1 else f"dmg {k.damage_langsung}"
            self._daftar_interaktif(
                f"kapal_{k.id_kapal}",
                hit_rect,
                aktif=bisa_pilih,
                tooltip=f"Kunci target: {k.nama_kelas} K{k.id_kapal} ({k.hp}/{k.hp_maks} HP, {info_salvo}, jarak pantai {max(0.0, k.x - config.BATAS_PANTAI_KALAH_M):.0f}m)",
                fokus_bisa=False,
            )

            # Siku pembidik target aktif (atau hover)
            if aktif or hover:
                warna_b = config.WARNA_BRASS_TERANG if aktif else config.WARNA_TEKS
                tebal = 2 if aktif else 1
                bx1, by1 = px - setengah_w - 2, py - tinggi_m - 2
                bx2, by2 = px + setengah_w + 2, py + 13
                s = 10 if k.jenis >= 3 else 8
                for cx, cy, dx, dy in [
                    (bx1, by1, s, s),
                    (bx2, by1, -s, s),
                    (bx1, by2, s, -s),
                    (bx2, by2, -s, -s),
                ]:
                    pygame.draw.line(self.screen, warna_b, (cx, cy), (cx + dx, cy), tebal)
                    pygame.draw.line(self.screen, warna_b, (cx, cy), (cx, cy + dy), tebal)

            # Indikator diegetik ramping di atas kapal (bar HP menyesuaikan kelas kapal)
            jarak_pantai = max(0.0, k.x - config.BATAS_PANTAI_KALAH_M)
            dekat_pantai = jarak_pantai <= 48.0
            rasio_hp = k.hp / max(1, k.hp_maks)
            bar_w = {1: 60, 2: 64, 3: 74, 4: 86}.get(k.jenis, 64)
            bar_x = max(8, min(vp.lebar - bar_w - 8, px - bar_w // 2))
            bar_y = py_base + oy - (tinggi_m + 14)

            # Tag stensil kelas kapal: BB K3 180m / CA K2 210m / DD K1 150m
            tag_salvo = " x2" if k.jumlah_salvo > 1 else ""
            tag_str = f"{k.kode_kelas} K{k.id_kapal} {jarak_pantai:.0f}m{tag_salvo}"
            tag_col = config.WARNA_BRASS_TERANG if (aktif or k.jenis == 4) else config.WARNA_TEKS
            tw = self.font_mono_kecil.size(tag_str)[0]
            self._gambar_teks_berbayang(self.font_mono_kecil, tag_str, tag_col, (bar_x + (bar_w - tw) // 2, bar_y - 16))

            # Bar HP tipis berbingkai baja (Battleship diberi bingkai kuningan tipis)
            r_hp = pygame.Rect(bar_x, bar_y, bar_w, 7 if k.jenis == 4 else 6)
            pygame.draw.rect(self.screen, config.WARNA_PANEL, r_hp.inflate(2, 2))
            if k.jenis == 4:
                pygame.draw.rect(self.screen, config.WARNA_BRASS_GELAP, r_hp.inflate(2, 2), 1)
            warna_hp = config.WARNA_AKSEN if rasio_hp > 0.5 else config.WARNA_VERMILION
            pygame.draw.rect(self.screen, warna_hp, (r_hp.x, r_hp.y, int(r_hp.w * rasio_hp), r_hp.h))

            # Garis isi ulang tembakan otomatis (2px di bawah bar HP)
            if k.interval_tembak > 0.0 and k.x <= 265.0:
                isi_cd = max(0.0, min(1.0, 1.0 - k.cooldown_tembak / k.interval_tembak))
                warna_cd = config.WARNA_VERMILION if isi_cd > 0.82 else config.WARNA_BRASS
                pygame.draw.rect(self.screen, warna_cd, (r_hp.x, r_hp.bottom + 2, int(r_hp.w * isi_cd), 2))

            # Peringatan kompak hanya saat bahaya / terkunci
            if dekat_pantai or k.terkunci_bahaya:
                teks_al = "! PANTAI" if dekat_pantai else f"! KUNCI {math.degrees(k.sudut_rad):.0f}d"
                s_al = self.font_mono_kecil.render(teks_al, True, (255, 224, 218))
                r_al = pygame.Rect(bar_x + (bar_w - s_al.get_width() - 10) // 2, bar_y - 34, s_al.get_width() + 10, 16)
                pygame.draw.rect(self.screen, (112, 32, 26), r_al, border_radius=2)
                pygame.draw.rect(self.screen, config.WARNA_BAHAYA, r_al, 1, border_radius=2)
                self.screen.blit(s_al, (r_al.x + 5, r_al.y + 1))

    # ------------------------------------------------------------------
    # Proyektil Simultan & Suar Angin
    # ------------------------------------------------------------------
    def _gambar_animasi_proyektil(
        self,
        state: GameState,
        effects: EffectsSystem,
        ox: int,
        oy: int,
    ) -> None:
        vp = self.vp

        for pel in state.peluru_aktif:
            jejak = pel.jejak_sejauh_ini()
            n_pel = len(pel.lintasan)
            pemain = pel.pemilik == "pemain" and n_pel > 1
            x0, ax, ay = self._arah_awal_lintasan(pel.lintasan)
            if len(jejak) >= 2:
                pts = []
                for indeks in range(max(0, len(jejak) - 28), len(jejak), 2):
                    x_j, y_j = jejak[indeks]
                    if pemain:
                        px, py = self._ke_layar_titik(x0, ax, ay, x_j, y_j, indeks / (n_pel - 1))
                    else:
                        px, py = vp.ke_layar(x_j, y_j)
                    pts.append((px + ox, py + oy))
                if len(pts) >= 2:
                    warna_j = config.WARNA_BRASS_TERANG if pel.pemilik == "pemain" else config.WARNA_BAHAYA
                    pygame.draw.lines(self.screen, warna_j, False, pts, 2)

            if pemain:
                indeks_now = int(pel.progres() * (n_pel - 1))
                xm, ym = pel.lintasan[indeks_now]
                px, py = self._ke_layar_titik(x0, ax, ay, xm, ym, indeks_now / (n_pel - 1))
                efek_x, efek_y = vp.ke_dunia(px, py)
                effects.tambah_jejak_peluru(efek_x, efek_y, pel.pemilik)
            else:
                xm, ym = pel.posisi_saat_ini()
                effects.tambah_jejak_peluru(xm, ym, pel.pemilik)
                px, py = vp.ke_layar(xm, ym)
            px += ox
            py += oy
            warna = config.WARNA_BRASS_TERANG if pel.pemilik == "pemain" else config.WARNA_VERMILION
            pygame.draw.circle(self.screen, config.WARNA_PANEL, (px, py), 7)
            pygame.draw.circle(self.screen, warna, (px, py), 5)

        if state.animasi_suar is not None:
            suar = state.animasi_suar
            y_skrg = suar.ketinggian_target * suar.progres_naik
            px, py = vp.ke_layar(suar.x, y_skrg)
            px += ox
            py += oy
            py_dasar = vp.garis_air_y - 16 + oy
            pygame.draw.line(self.screen, (238, 224, 178), (px, py_dasar), (px, py), 2)
            if suar.progres_naik >= 0.92:
                pygame.draw.arc(self.screen, config.WARNA_TEKS, pygame.Rect(px - 10, py - 18, 20, 14), 0.0, math.pi, 2)
                pygame.draw.line(self.screen, config.WARNA_TEKS, (px - 9, py - 11), (px, py), 1)
                pygame.draw.line(self.screen, config.WARNA_TEKS, (px + 9, py - 11), (px, py), 1)
                arah_s = 1 if suar.kecepatan_angin >= 0 else -1
                panjang_asap = min(72, max(16, int(abs(suar.kecepatan_angin) * 4.5)))
                for k in range(5):
                    frac = (k + 1) / 5.0
                    ax = px + int(arah_s * panjang_asap * frac)
                    ay = py + int(math.sin(effects.waktu_dunia * 5.0 + k) * 3.0 * frac)
                    rad_a = max(2, int(2 + frac * 4))
                    al_a = int(170 * (1.0 - frac * 0.65))
                    asap_s = pygame.Surface((rad_a * 2 + 2, rad_a * 2 + 2), pygame.SRCALPHA)
                    pygame.draw.circle(asap_s, (*config.WARNA_BRASS_TERANG, al_a), (rad_a + 1, rad_a + 1), rad_a)
                    self.screen.blit(asap_s, (ax - rad_a - 1, ay - rad_a - 1))
            pygame.draw.circle(self.screen, config.WARNA_BRASS_TERANG, (px, py), 6)
            pygame.draw.circle(self.screen, config.WARNA_TEKS, (px, py), 3)

        if state.waktu_ledak > 0.0 and state.titik_ledak is not None:
            xl, yl, tipe = state.titik_ledak
            px, py = vp.ke_layar(xl, yl)
            px += ox
            py += oy
            radius = int(10 + (1.0 - state.waktu_ledak) * 28)
            warna = config.WARNA_VERMILION if tipe == "kena" else config.WARNA_BUIH
            pygame.draw.circle(self.screen, warna, (px, py), radius, 2)

    # ------------------------------------------------------------------
    # HUD Sudut Mengambang (Tanpa Navbar Tebal)
    # ------------------------------------------------------------------
    def _gambar_hud_sudut_atas(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
        suara_aktif: bool,
    ) -> None:
        vp = self.vp

        # Sudut Kiri Atas: Pelat Status Komando Lapangan (semi-transparan baja zaitun)
        pw = 418 if vp.lebar >= 1120 else 376
        ph = 50
        pelat = pygame.Rect(12, 10, pw, ph)
        bg = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(bg, (*config.WARNA_PANEL, 224), bg.get_rect(), border_radius=4)
        self.screen.blit(bg, pelat.topleft)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GARIS, pelat, 1, border_radius=4)
        pygame.draw.line(self.screen, config.WARNA_BRASS, (pelat.x + 1, pelat.y), (pelat.right - 2, pelat.y), 2)

        # Kolom 1: Gelombang & Angin
        x = pelat.x + 12
        t_gl = self.font_ui.render(f"GELOMBANG {state.gelombang}", True, config.WARNA_BRASS)
        t_sub = self.font_mono_kecil.render(
            f"{state.faktor_laju:.1f}x · Angin {int(math.ceil(state.waktu_ganti_angin))}s",
            True,
            config.WARNA_BAHAYA if state.data_angin_lama else config.WARNA_TEKS_REDUP,
        )
        self.screen.blit(t_gl, (x, pelat.y + 7))
        self.screen.blit(t_sub, (x, pelat.y + 27))
        x += max(t_gl.get_width(), t_sub.get_width()) + 14
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (x, pelat.y + 8), (x, pelat.bottom - 8), 1)
        x += 12

        # Kolom 2: Skor / HI (berkilau kuningan saat pecah rekor!) & Dana ($)
        hi_label = f"*HI {state.rekor_tertinggi:05d}" if state.pecah_rekor_sesi else f"HI {state.rekor_tertinggi:05d}"
        hi_col = config.WARNA_BRASS_TERANG if state.pecah_rekor_sesi else config.WARNA_TEKS_REDUP
        t_hi = self.font_mono_kecil.render(hi_label, True, hi_col)
        t_sk = self.font_mono.render(f"{state.skor:05d}", True, config.WARNA_BRASS_TERANG if state.pecah_rekor_sesi else config.WARNA_TEKS)
        self.screen.blit(t_hi, (x, pelat.y + 8))
        self.screen.blit(t_sk, (x, pelat.y + 26))
        x += max(t_hi.get_width(), t_sk.get_width()) + 14

        t_dl = self.font_ui_kecil.render("DANA", True, config.WARNA_TEKS_REDUP)
        t_dv = self.font_mono.render(f"${state.uang}", True, config.WARNA_AKSEN)
        self.screen.blit(t_dl, (x, pelat.y + 7))
        self.screen.blit(t_dv, (x, pelat.y + 26))
        x += max(t_dl.get_width(), t_dv.get_width(), 42) + 12
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (x, pelat.y + 8), (x, pelat.bottom - 8), 1)
        x += 12

        # Kolom 3: Pelat Armor Benteng bersegmen (10 segmen)
        t_bl = self.font_ui_kecil.render(f"BENTENG {state.ketahanan_benteng}", True, config.WARNA_TEKS)
        self.screen.blit(t_bl, (x, pelat.y + 7))
        seg_total = 10
        seg_isi = int(math.ceil((state.ketahanan_benteng / config.KETAHANAN_BENTENG_MAKS) * seg_total))
        seg_w = max(7, (pelat.right - x - 12 - (seg_total - 1) * 2) // seg_total)
        warna_seg = config.WARNA_AKSEN if state.ketahanan_benteng > 50 else (config.WARNA_BRASS if state.ketahanan_benteng > 25 else config.WARNA_VERMILION)
        for s in range(seg_total):
            r_s = pygame.Rect(x + s * (seg_w + 2), pelat.y + 28, seg_w, 12)
            pygame.draw.rect(self.screen, warna_seg if s < seg_isi else config.WARNA_PANEL_GELAP, r_s, border_radius=1)

        # Sudut Kanan Atas: Tab utilitas kompak (44px tinggi, tanpa bilah penuh)
        k_ulang = self.nama_key("ulang")
        k_suara = self.nama_key("suara")
        k_insp = self.nama_key("inspector")
        tombol_kanan = [
            ("ulang", "Ulang", k_ulang, f"Ulang dari Gelombang 1 ({k_ulang})"),
            ("suara", "Suara" if suara_aktif else "Bisu", k_suara, f"Nyalakan atau matikan efek suara ({k_suara})"),
            ("inspector", "Numerik", k_insp, f"Buka rincian 4 modul numerik & kontrol ({k_insp})"),
            ("riwayat_skor", "Skor", "", "Lihat rekor tertinggi & riwayat skor berdasarkan tanggal/jam"),
            ("pengaturan", "Kontrol", "", "Buka pengaturan ubah semua tombol kontrol"),
        ]
        rx = vp.lebar - 12
        for aksi, label, key_lbl, tip in tombol_kanan:
            tw = self.font_ui.size(label)[0] + (self._lebar_keycap(key_lbl) if key_lbl else 0) + (24 if vp.lebar < 1120 else 28)
            rx -= tw
            r_btn = pygame.Rect(rx, 10, tw, 44)
            aktif_toggle = (
                (aksi == "inspector" and self.tampil_inspector)
                or (aksi == "riwayat_skor" and self.tampil_riwayat)
                or (aksi == "suara" and not suara_aktif)
            )
            self._gambar_tombol(
                aksi,
                r_btn,
                label,
                True,
                mouse_pos,
                tooltip=tip,
                gaya="brass_outline" if aksi in ("pengaturan", "riwayat_skor") or aktif_toggle else "sekunder",
                shortcut=key_lbl,
            )
            rx -= 6 if vp.lebar < 1120 else 8

    # ------------------------------------------------------------------
    # Strip Aerologi Lagrange Ramping di Tepi Kanan (Modul 8)
    # ------------------------------------------------------------------
    def _gambar_panel_angin_lagrange(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
    ) -> None:
        vp = self.vp
        if not self.panel_angin_terbuka:
            r_buka = pygame.Rect(vp.lebar - 128, 62, 116, 36)
            self.panel_angin_rect = r_buka
            self._gambar_tombol(
                "toggle_angin",
                r_buka,
                "Angin (+)",
                True,
                mouse_pos,
                tooltip="Buka strip profil angin Lagrange",
                gaya="sekunder",
            )
            return

        kompak = vp.tinggi < 680 or vp.lebar < 1120
        pw = 172 if kompak else 186
        baris_h = 20 if kompak else 24
        gap_baris = 2
        graf_h = 5 * baris_h + 4 * gap_baris
        extra_warn = 18 if state.data_angin_lama else 0
        ph = 32 + extra_warn + graf_h + 10
        px = vp.lebar - pw - 12
        py = 62
        panel = pygame.Rect(px, py, pw, ph)
        self.panel_angin_rect = panel

        bg = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(bg, (*config.WARNA_PANEL, 226), bg.get_rect(), border_radius=4)
        self.screen.blit(bg, (px, py))
        warna_border = config.WARNA_BAHAYA if state.data_angin_lama else config.WARNA_PANEL_GARIS_BRASS
        pygame.draw.rect(self.screen, warna_border, panel, 2 if state.data_angin_lama else 1, border_radius=4)

        judul = self.font_ui_kecil.render("ANGIN LAGRANGE", True, config.WARNA_BRASS)
        self.screen.blit(judul, (px + 10, py + 7))

        r_min = pygame.Rect(px + pw - 28, py + 4, 22, 20)
        self._gambar_tombol("toggle_angin", r_min, "-", True, mouse_pos, tooltip="Lipat strip angin", gaya="kecil")

        y_konten = py + 28
        if state.data_angin_lama:
            r_warn = pygame.Rect(px + 8, y_konten, pw - 16, 16)
            pygame.draw.rect(self.screen, (96, 30, 24), r_warn, border_radius=2)
            t_w = self.font_mono_kecil.render("! ANGIN BERUBAH", True, (255, 220, 212))
            self.screen.blit(t_w, (r_warn.centerx - t_w.get_width() // 2, r_warn.y + 1))
            y_konten += 19

        # Kurva Lagrange ramping di kiri (56px) + 5 tombol ketinggian di kanan
        graf_w = 54 if kompak else 62
        r_graf = pygame.Rect(px + 8, y_konten, graf_w, graf_h)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GELAP, r_graf, border_radius=3)
        x_nol = r_graf.centerx
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (x_nol, r_graf.top + 4), (x_nol, r_graf.bottom - 4), 1)

        f_angin = state.fungsi_angin_prediksi
        w_maks_skala = 22.0
        titik_kurva = []
        fill_surf = pygame.Surface((r_graf.w, r_graf.h), pygame.SRCALPHA)
        for langkah in range(0, 25):
            y_m = 160.0 * (langkah / 24.0)
            w_val = max(-w_maks_skala, min(w_maks_skala, f_angin(y_m)))
            gx = x_nol + int((w_val / w_maks_skala) * (graf_w * 0.44))
            gy = (r_graf.bottom - 6) - int((y_m / 160.0) * (graf_h - 12))
            titik_kurva.append((gx, gy))
            warna_isi = (134, 212, 168, 48) if w_val <= 0 else (223, 178, 86, 52)
            x_a = min(x_nol, gx) - r_graf.x
            x_b = max(x_nol, gx) - r_graf.x
            y_lok = gy - r_graf.y
            if x_b > x_a:
                pygame.draw.line(fill_surf, warna_isi, (x_a, y_lok), (x_b, y_lok), 2)
        self.screen.blit(fill_surf, (r_graf.x, r_graf.y))
        if len(titik_kurva) >= 2:
            pygame.draw.lines(self.screen, config.WARNA_AKSEN, False, titik_kurva, 2)

        for y_m, w_val in state.data_angin_suar.items():
            w_clamp = max(-w_maks_skala, min(w_maks_skala, w_val))
            gx = x_nol + int((w_clamp / w_maks_skala) * (graf_w * 0.44))
            gy = (r_graf.bottom - 6) - int((y_m / 160.0) * (graf_h - 12))
            pygame.draw.circle(self.screen, config.WARNA_BRASS_TERANG, (gx, gy), 3)

        rx = r_graf.right + 6
        rw = panel.right - rx - 8
        bisa_pilih = state.fase == FASE_GILIRAN_PEMAIN and not self.ada_modal_terbuka
        for urutan, idx in enumerate(reversed(range(len(KETINGGIAN_SUAR)))):
            y_m = KETINGGIAN_SUAR[idx]
            ry = y_konten + urutan * (baris_h + gap_baris)
            r_row = pygame.Rect(rx, ry, rw, baris_h)
            terpilih = idx == state.indeks_suar
            hover = r_row.collidepoint(mouse_pos) and bisa_pilih
            val = state.data_angin_suar.get(y_m)

            bg_row = config.WARNA_BRASS if terpilih else (config.WARNA_TOMBOL_HOVER if hover else config.WARNA_PANEL_KARTU)
            fg_row = config.WARNA_TEKS_GELAP if terpilih else config.WARNA_TEKS
            pygame.draw.rect(self.screen, bg_row, r_row, border_radius=3)

            isi = f"{val:+4.0f}" if val is not None else " --"
            txt = self.font_mono_kecil.render(f"{y_m:3.0f} {isi}", True, fg_row)
            self.screen.blit(txt, (r_row.x + 5, r_row.centery - txt.get_height() // 2))

            self._daftar_interaktif(
                f"suar_alt_{idx}",
                r_row,
                aktif=bisa_pilih,
                tooltip=f"Pilih tinggi suar {y_m:.0f} m (klik 2x atau tekan F untuk meluncurkan suar)",
                fokus_bisa=False,
            )

    def _gambar_banner_gelombang(self, teks: str, waktu_sisa: float) -> None:
        vp = self.vp
        alpha = int(235 * min(1.0, waktu_sisa * 1.4))
        font_b = self.font_ui_besar if vp.lebar < 1120 else self.font_judul
        surf_t = font_b.render(teks, True, config.WARNA_BRASS_TERANG).copy()
        bw = surf_t.get_width() + 36
        bh = surf_t.get_height() + 14
        bx = max(440, (vp.lebar - bw) // 2)
        if bx + bw > vp.lebar - 280:
            bx = max(16, (vp.lebar - bw) // 2)
        by = 68 if vp.lebar < 1200 else 14
        box = pygame.Surface((bw, bh), pygame.SRCALPHA)
        pygame.draw.rect(box, (*config.WARNA_PANEL, alpha), box.get_rect(), border_radius=3)
        pygame.draw.rect(box, (*config.WARNA_BRASS, alpha), box.get_rect(), 1, border_radius=3)
        surf_t.set_alpha(alpha)
        box.blit(surf_t, (18, 7))
        self.screen.blit(box, (bx, by))

    # ------------------------------------------------------------------
    # Konsol Artileri Asimetris Bawah (Tanpa Template 3 Kartu Sama!)
    # ------------------------------------------------------------------
    def _gambar_konsol_bawah(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
    ) -> None:
        vp = self.vp
        y0 = vp.y_hud_bawah
        h = vp.hud_bawah_h

        # Radio ticker tipis menempel di bibir atas kiri konsol (hanya bila ada tooltip atau log)
        teks_radio = self.tooltip_aktif if self.tooltip_aktif else (state.log.baris[-1] if state.log.baris else "")
        if teks_radio:
            s_rad = self.font_ui_kecil.render(teks_radio, True, config.WARNA_BRASS_TERANG if self.tooltip_aktif else config.WARNA_TEKS)
            rw = min(vp.lebar - 28, s_rad.get_width() + 20)
            r_rad = pygame.Rect(12, y0 - 22, rw, 20)
            rad_bg = pygame.Surface((rw, 20), pygame.SRCALPHA)
            pygame.draw.rect(rad_bg, (*config.WARNA_PANEL, 212), rad_bg.get_rect(), border_top_left_radius=3, border_top_right_radius=3)
            self.screen.blit(rad_bg, r_rad.topleft)
            self.screen.blit(s_rad, (r_rad.x + 10, r_rad.y + 2))

        # Badan tunggal konsol artileri baja zaitun berbingkai rel kuningan atas
        desk = pygame.Rect(0, y0, vp.lebar, h)
        pygame.draw.rect(self.screen, config.WARNA_PANEL, desk)
        pygame.draw.line(self.screen, config.WARNA_BRASS, (0, y0), (vp.lebar, y0), 2)
        pygame.draw.line(self.screen, config.WARNA_PANEL_GELAP, (0, y0 + 2), (vp.lebar, y0 + 2), 1)

        # Pembagian asimetris 3 sektor yang terhubung garis ukir vertikal (bukan 3 kartu kotak terpisah!)
        pad = 14
        w_total = vp.lebar - pad * 2
        w_bidik = int(w_total * 0.31)
        w_mc = int(w_total * 0.25)
        w_aksi = w_total - w_bidik - w_mc - 24

        x1 = pad
        x2 = x1 + w_bidik + 12
        x3 = x2 + w_mc + 12

        # Garis ukir pemisah halus antar instrumen
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (x2 - 6, y0 + 10), (x2 - 6, vp.tinggi - 10), 1)
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (x3 - 6, y0 + 10), (x3 - 6, vp.tinggi - 10), 1)

        self._gambar_sektor_bidik(state, pygame.Rect(x1, y0 + 8, w_bidik, h - 14), mouse_pos)
        self._gambar_sektor_mc(state, pygame.Rect(x2, y0 + 8, w_mc, h - 14), mouse_pos)
        self._gambar_sektor_aksi(state, pygame.Rect(x3, y0 + 8, w_aksi, h - 14), mouse_pos)

    def _gambar_sektor_bidik(
        self,
        state: GameState,
        rect: pygame.Rect,
        mouse_pos: tuple[int, int],
    ) -> None:
        _, x_pred, t_pred, _ = state.ambil_info_prediksi()
        lbl = self.font_ui_kecil.render("BIDIKAN RK4", True, config.WARNA_BRASS)
        meta = self.font_mono_kecil.render(f"x={x_pred:.0f}m · t={t_pred:.1f}s", True, config.WARNA_AKSEN)
        self.screen.blit(lbl, (rect.x, rect.y))
        self.screen.blit(meta, (rect.right - meta.get_width(), rect.y))

        aktif = state.fase == FASE_GILIRAN_PEMAIN and not self.ada_modal_terbuka
        self.slider_sudut_rect = self._gambar_baris_slider(
            rect=pygame.Rect(rect.x, rect.y + 20, rect.w, 38),
            label=f"Sudut ({self.nama_key('sudut_turun')}/{self.nama_key('sudut_naik')})",
            nilai_teks=f"{state.sudut_deg:4.1f}°",
            nilai=state.sudut_deg,
            v_min=config.SUDUT_MIN_DEG,
            v_max=config.SUDUT_MAKS_DEG,
            aksi_min="sudut_kurang",
            aksi_plus="sudut_tambah",
            aktif=aktif,
            mouse_pos=mouse_pos,
        )
        self.slider_v0_rect = self._gambar_baris_slider(
            rect=pygame.Rect(rect.x, rect.y + 62, rect.w, 38),
            label=f"v0 ({self.nama_key('v0_naik')}/{self.nama_key('v0_turun')})",
            nilai_teks=f"{state.v0:4.1f} m/s",
            nilai=state.v0,
            v_min=config.V0_MIN,
            v_max=config.V0_MAKS,
            aksi_min="v0_kurang",
            aksi_plus="v0_tambah",
            aktif=aktif,
            mouse_pos=mouse_pos,
        )

    def _gambar_baris_slider(
        self,
        rect: pygame.Rect,
        label: str,
        nilai_teks: str,
        nilai: float,
        v_min: float,
        v_max: float,
        aksi_min: str,
        aksi_plus: str,
        aktif: bool,
        mouse_pos: tuple[int, int],
    ) -> pygame.Rect:
        lbl = self.font_ui_kecil.render(label, True, config.WARNA_TEKS_REDUP)
        val = self.font_mono.render(nilai_teks, True, config.WARNA_TEKS)
        self.screen.blit(lbl, (rect.x, rect.y))
        self.screen.blit(val, (rect.right - val.get_width(), rect.y - 1))

        y_ctrl = rect.y + 15
        r_min = pygame.Rect(rect.x, y_ctrl, 28, 22)
        r_plus = pygame.Rect(rect.right - 28, y_ctrl, 28, 22)
        self._gambar_tombol(aksi_min, r_min, "-", aktif, mouse_pos, tooltip=f"Kurangi {label}", gaya="kecil")
        self._gambar_tombol(aksi_plus, r_plus, "+", aktif, mouse_pos, tooltip=f"Tambah {label}", gaya="kecil")

        track = pygame.Rect(r_min.right + 8, y_ctrl + 8, max(40, r_plus.left - r_min.right - 16), 6)
        hit_track = pygame.Rect(track.x - 4, y_ctrl - 2, track.w + 8, 26)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GELAP, track, border_radius=2)
        # Tanda skala vernier halus
        for t_i in range(1, 5):
            tx_t = track.x + int(track.w * (t_i / 5.0))
            pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (tx_t, track.y - 2), (tx_t, track.bottom + 2), 1)

        rasio = (nilai - v_min) / max(1e-6, v_max - v_min)
        isi_w = int(track.w * rasio)
        pygame.draw.rect(
            self.screen,
            config.WARNA_BRASS if aktif else config.WARNA_PANEL_GARIS,
            (track.x, track.y, isi_w, track.h),
            border_radius=2,
        )
        tx = track.x + isi_w
        ty = track.centery
        hover = hit_track.collidepoint(mouse_pos) and aktif
        # Knob kuningan persegi bevel (estetika mekanik artileri, bukan pill web)
        r_knob = pygame.Rect(tx - 5, ty - 7, 10, 14)
        pygame.draw.rect(self.screen, config.WARNA_BRASS_TERANG if hover else config.WARNA_BRASS, r_knob, border_radius=2)
        pygame.draw.rect(self.screen, config.WARNA_PANEL, r_knob, 1, border_radius=2)
        return hit_track

    def _gambar_sektor_mc(
        self,
        state: GameState,
        rect: pygame.Rect,
        mouse_pos: tuple[int, int],
    ) -> None:
        mc = state.ambil_monte_carlo()
        target = state.target_aktif

        # Busur dial optik Monte Carlo di kiri + info & 2 sakelar kompak di kanan
        dial_d = min(84, rect.h - 10)
        dial_r = pygame.Rect(rect.x + 2, rect.centery - dial_d // 2 + 4, dial_d, dial_d)
        pygame.draw.arc(self.screen, config.WARNA_PANEL_GELAP, dial_r, 0.0, math.pi, 7)

        if mc is not None and target is not None:
            pct = mc.peluang * 100.0
            se_pct = mc.se * 100.0
            warna_p = config.WARNA_AKSEN if pct >= 50.0 else (config.WARNA_BRASS_TERANG if pct >= 25.0 else config.WARNA_BAHAYA)
            if mc.peluang > 0.01:
                sudut_akhir = math.pi * (1.0 - mc.peluang)
                pygame.draw.arc(self.screen, warna_p, dial_r, sudut_akhir, math.pi, 7)
            s_pct = self.font_mono_besar.render(f"{pct:3.0f}%", True, warna_p)
            self.screen.blit(s_pct, (dial_r.centerx - s_pct.get_width() // 2, dial_r.centery - 18))
            s_se = self.font_mono_kecil.render(f"±{se_pct:.0f}%", True, config.WARNA_TEKS_REDUP)
            self.screen.blit(s_se, (dial_r.centerx - s_se.get_width() // 2, dial_r.centery + 4))
            t_info = f"{target.kode_kelas} K{target.id_kapal} · {abs(target.x - state.x_meriam):.0f}m · N={mc.n_sampel}"
        else:
            s_pct = self.font_mono.render("--%", True, config.WARNA_TEKS_REDUP)
            self.screen.blit(s_pct, (dial_r.centerx - s_pct.get_width() // 2, dial_r.centery - 12))
            t_info = "Menunggu target..."

        self.screen.blit(self.font_ui_kecil.render("MONTE CARLO", True, config.WARNA_BRASS), (rect.x, rect.y))

        rx = dial_r.right + 10
        rw = max(84, rect.right - rx)
        self.screen.blit(self.font_mono_kecil.render(t_info, True, config.WARNA_TEKS), (rx, rect.y + 1))

        # 2 tombol kompak bertumpuk rapi di sisi kanan dial
        btn_h = 36
        k_target = self.nama_key("target")
        k_sampel = self.nama_key("sampel")
        bisa_target = state.fase == FASE_GILIRAN_PEMAIN and len(state.kapal_hidup) > 1 and not self.ada_modal_terbuka
        self._gambar_tombol(
            "target",
            pygame.Rect(rx, rect.y + 22, rw, btn_h),
            "Target",
            bisa_target,
            mouse_pos,
            tooltip=f"Ganti kapal target analisis Monte Carlo ({k_target})",
            gaya="sekunder",
            shortcut=k_target,
        )

        belum_maks = state.indeks_sampel_mc < len(config.TINGKAT_SAMPEL_MC) - 1
        bisa_sampel = (
            state.fase == FASE_GILIRAN_PEMAIN
            and state.uang >= BIAYA_SAMPEL_MC_ENDLESS
            and belum_maks
            and not self.ada_modal_terbuka
        )
        if belum_maks:
            n_berikut = config.TINGKAT_SAMPEL_MC[state.indeks_sampel_mc + 1]
            lbl_s = f"N->{n_berikut} (${BIAYA_SAMPEL_MC_ENDLESS})"
        else:
            lbl_s = "N Maks"
        self._gambar_tombol(
            "sampel",
            pygame.Rect(rx, rect.y + 22 + btn_h + 6, rw, btn_h),
            lbl_s,
            bisa_sampel,
            mouse_pos,
            tooltip=f"Naikkan sampel Monte Carlo dengan dana ${BIAYA_SAMPEL_MC_ENDLESS} ({k_sampel})",
            gaya="sekunder",
            shortcut=k_sampel,
        )

    def _gambar_sektor_aksi(
        self,
        state: GameState,
        rect: pygame.Rect,
        mouse_pos: tuple[int, int],
    ) -> None:
        giliran_aktif = state.fase == FASE_GILIRAN_PEMAIN and not self.ada_modal_terbuka
        pos_skrg = state.indeks_pos_meriam + 1
        pos_lain = 2 if state.indeks_pos_meriam == 0 else 1
        cd_aktif = state.cooldown_meriam_aktif
        cd_lain = state.cooldown_meriam[1 - state.indeks_pos_meriam]
        k_tembak = self.nama_key("tembak")
        k_ganti = self.nama_key("ganti_meriam")
        k_suar = self.nama_key("suar")
        k_dana = self.nama_key("perbaiki_upgrade")

        # Hero Fire Trigger asimetris besar di sisi kiri sektor aksi (tinggi penuh!)
        w_hero = int(rect.w * 0.40)
        r_tembak = pygame.Rect(rect.x, rect.y + 2, w_hero, rect.h - 4)
        bisa_tembak = giliran_aktif and cd_aktif <= 0.0
        lbl_tembak = f"TEMBAK P{pos_skrg}" if cd_aktif <= 0.0 else f"ISI ULANG {cd_aktif:.1f}s"
        self._gambar_tombol(
            "tembak",
            r_tembak,
            lbl_tembak,
            bisa_tembak,
            mouse_pos,
            tooltip=f"Tembakkan meriam P{pos_skrg} (Dmg {state.damage_pemain_aktif}, isi ulang {state.cooldown_maks_meriam:.1f}s, {k_tembak})",
            gaya="utama",
            shortcut=k_tembak,
        )
        if cd_aktif > 0.0:
            rasio_t = max(0.0, min(1.0, 1.0 - cd_aktif / max(0.1, state.cooldown_maks_meriam)))
            pygame.draw.rect(
                self.screen,
                config.WARNA_BRASS,
                (r_tembak.x + 3, r_tembak.bottom - 7, int((r_tembak.w - 6) * rasio_t), 4),
                border_radius=2,
            )

        # 3 Sakelar taktis di kanan tombol TEMBAK
        rx = r_tembak.right + 10
        rw = rect.right - rx
        bh_atas = 44
        bh_bawah = max(44, rect.h - 4 - bh_atas - 8)
        y_bawah = rect.y + 2 + bh_atas + 8

        # Baris atas: Ganti Meriam P1 <-> P2 (penuh selebar kolom kanan)
        sarankan_ganti = (cd_aktif > 0.0 and cd_lain <= 0.0) or any(k.terkunci_bahaya for k in state.kapal_hidup)
        status_lain = "SIAP" if cd_lain <= 0.0 else f"{cd_lain:.1f}s"
        self._gambar_tombol(
            "pindah",
            pygame.Rect(rx, rect.y + 2, rw, bh_atas),
            f"Ganti ke Meriam P{pos_lain} ({status_lain})",
            giliran_aktif,
            mouse_pos,
            tooltip=f"Beralih instan ke Meriam P{pos_lain} saat isi ulang atau menghindar GD kapal ({k_ganti})",
            gaya="brass" if (sarankan_ganti and giliran_aktif) else "sekunder",
            shortcut=k_ganti,
        )

        # Baris bawah: Suar Angin + Perbaiki / Upgrade
        bw2 = (rw - 8) // 2
        bisa_suar = giliran_aktif and state.cooldown_suar <= 0.0
        lbl_suar = f"Suar {state.ketinggian_suar_terpilih:.0f}m" if state.cooldown_suar <= 0.0 else f"Suar {state.cooldown_suar:.1f}s"
        r_suar = pygame.Rect(rx, y_bawah, bw2, bh_bawah)
        self._gambar_tombol(
            "suar",
            r_suar,
            lbl_suar,
            bisa_suar,
            mouse_pos,
            tooltip=f"Luncurkan suar angin Lagrange (gratis, isi ulang 4 detik, {k_suar})",
            gaya="brass_outline" if state.data_angin_lama and bisa_suar else "sekunder",
            shortcut=k_suar,
        )
        if state.cooldown_suar > 0.0:
            rasio_s = max(0.0, min(1.0, 1.0 - state.cooldown_suar / COOLDOWN_SUAR_ENDLESS))
            pygame.draw.rect(self.screen, config.WARNA_BRASS, (r_suar.x + 2, r_suar.bottom - 5, int((r_suar.w - 4) * rasio_s), 3))

        if state.ketahanan_benteng < config.KETAHANAN_BENTENG_MAKS:
            lbl_dana = f"Perbaiki (${BIAYA_PERBAIKI_BENTENG})"
            bisa_dana = state.bisa_perbaiki and not self.ada_modal_terbuka
            tip_dana = f"Perbaiki benteng +{JUMLAH_PERBAIKI_BENTENG} HP dengan ${BIAYA_PERBAIKI_BENTENG} ({k_dana})"
            gaya_dana = "brass_outline" if bisa_dana else "sekunder"
        elif state.level_meriam < LEVEL_MERIAM_MAKS:
            biaya_u = state.biaya_upgrade_meriam
            lbl_dana = f"Lv.{state.level_meriam + 1} (${biaya_u})"
            bisa_dana = state.bisa_upgrade and not self.ada_modal_terbuka
            tip_dana = f"Upgrade meriam ke Lv.{state.level_meriam + 1}: +15 dmg & isi ulang lebih cepat (${biaya_u}, {k_dana})"
            gaya_dana = "brass_outline" if bisa_dana else "sekunder"
        else:
            lbl_dana = f"Lv.{LEVEL_MERIAM_MAKS} Maks"
            bisa_dana = False
            tip_dana = "Meriam sudah di level maksimal dan benteng utuh"
            gaya_dana = "sekunder"

        self._gambar_tombol(
            "perbaiki_upgrade",
            pygame.Rect(rx + bw2 + 8, y_bawah, rw - bw2 - 8, bh_bawah),
            lbl_dana,
            bisa_dana,
            mouse_pos,
            tooltip=tip_dana,
            gaya=gaya_dana,
            shortcut=k_dana,
        )

    def _lebar_keycap(self, shortcut: str) -> int:
        return self.font_mono_kecil.size(shortcut)[0] + 10

    def _gambar_tombol(
        self,
        aksi: str,
        rect: pygame.Rect,
        teks: str,
        aktif: bool,
        mouse_pos: tuple[int, int],
        tooltip: str = "",
        gaya: str = "sekunder",
        shortcut: str = "",
    ) -> None:
        self._daftar_interaktif(aksi, rect, aktif=aktif, tooltip=tooltip)
        hover = aktif and rect.collidepoint(mouse_pos)
        ditekan = aktif and self.tekan_aksi == aksi

        if not aktif:
            bg = config.WARNA_TOMBOL_NONAKTIF
            border = (52, 60, 52)
            fg = config.WARNA_TEKS_NONAKTIF
            top_hi = None
        elif gaya == "utama":
            bg = config.WARNA_VERMILION_TEKAN if ditekan else (config.WARNA_VERMILION_HOVER if hover else config.WARNA_VERMILION)
            border = (232, 128, 110) if hover else (120, 32, 20)
            fg = (255, 255, 255)
            top_hi = (224, 102, 82)
        elif gaya == "brass":
            bg = config.WARNA_BRASS_GELAP if ditekan else (config.WARNA_BRASS_TERANG if hover else config.WARNA_BRASS)
            border = config.WARNA_TEKS if hover else config.WARNA_BRASS_TERANG
            fg = config.WARNA_TEKS_GELAP
            top_hi = (248, 224, 158)
        elif gaya == "brass_outline":
            bg = config.WARNA_TOMBOL_TEKAN if ditekan else (config.WARNA_TOMBOL_HOVER if hover else config.WARNA_TOMBOL)
            border = config.WARNA_BRASS_TERANG if hover else config.WARNA_BRASS
            fg = config.WARNA_BRASS_TERANG
            top_hi = (120, 108, 68)
        else:
            bg = config.WARNA_TOMBOL_TEKAN if ditekan else (config.WARNA_TOMBOL_HOVER if hover else config.WARNA_TOMBOL)
            border = config.WARNA_BRASS if hover else config.WARNA_PANEL_GARIS
            fg = config.WARNA_TEKS
            top_hi = (66, 78, 66)

        pygame.draw.rect(self.screen, bg, rect, border_radius=3)
        if top_hi is not None and not ditekan:
            pygame.draw.line(self.screen, top_hi, (rect.x + 2, rect.y + 1), (rect.right - 3, rect.y + 1), 1)
        pygame.draw.rect(self.screen, border, rect, 2 if (hover or gaya in ("utama", "brass", "brass_outline")) else 1, border_radius=3)

        font = self.font_ui_kecil if gaya == "kecil" else (self.font_ui_besar if gaya == "utama" else self.font_ui)
        y_off = 1 if ditekan else 0
        key_w = self._lebar_keycap(shortcut) if shortcut else 0
        label_left = rect.x + 8
        label_area_w = max(0, rect.w - 16 - (key_w + 4 if key_w else 0))
        surf = font.render(teks, True, fg)
        if key_w and surf.get_width() > label_area_w:
            surf = self.font_ui_kecil.render(teks, True, fg)
        if surf.get_width() > label_area_w and label_area_w > 24:
            pendek = teks
            while pendek and self.font_ui_kecil.size(pendek + "...")[0] > label_area_w:
                pendek = pendek[:-1]
            surf = self.font_ui_kecil.render(pendek.rstrip() + "...", True, fg)

        if key_w:
            label_x = label_left + (label_area_w - surf.get_width()) // 2
            self.screen.blit(surf, (label_x, rect.centery - surf.get_height() // 2 + y_off))
            r_key = pygame.Rect(rect.right - key_w - 7, rect.centery - 9 + y_off, key_w, 18)
            key_bg = config.WARNA_PANEL_GELAP if aktif else config.WARNA_TOMBOL_NONAKTIF
            key_border = config.WARNA_BRASS_TERANG if aktif else (52, 60, 52)
            key_fg = config.WARNA_TEKS if aktif else config.WARNA_TEKS_NONAKTIF
            pygame.draw.rect(self.screen, key_bg, r_key, border_radius=2)
            pygame.draw.rect(self.screen, key_border, r_key, 1, border_radius=2)
            key_surf = self.font_mono_kecil.render(shortcut, True, key_fg)
            self.screen.blit(key_surf, (r_key.centerx - key_surf.get_width() // 2, r_key.centery - key_surf.get_height() // 2))
        else:
            self.screen.blit(surf, (rect.centerx - surf.get_width() // 2, rect.centery - surf.get_height() // 2 + y_off))

    # ------------------------------------------------------------------
    # Layar Judul Sinematik Normandy 1944 (Bukan Kotak Pop-Up Dokumentasi!)
    # ------------------------------------------------------------------
    def _gambar_scrim_modal(self) -> None:
        scrim = pygame.Surface((self.vp.lebar, self.vp.tinggi), pygame.SRCALPHA)
        scrim.fill((14, 18, 15, 192))
        self.screen.blit(scrim, (0, 0))

    def _ambil_preview_kapal(self, jenis: int, w: int, h: int) -> pygame.Surface:
        """Render pratinjau model kapal sungguhan di latar fajar laut untuk panduan pra-main."""
        kunci = (jenis, w, h)
        cached = self._preview_kapal_cache.get(kunci)
        if cached is not None:
            return cached

        # Pertahankan rasio aspek 1:1 agar siluet kapal tidak melebar/gepeng di kartu pratinjau
        ch = 104
        cw = max(144, int(round(ch * (w / max(1, h)))))
        kanvas = pygame.Surface((cw, ch))
        y_air = ch - 22
        for y in range(y_air):
            t = y / max(1, y_air)
            c = self._lerp_warna(config.WARNA_LANGIT_TENGAH, config.WARNA_LANGIT_BAWAH, t * 0.92)
            pygame.draw.line(kanvas, c, (0, y), (cw, y))
        pygame.draw.rect(kanvas, config.WARNA_LAUT_ATAS, (0, y_air, cw, ch - y_air))
        pygame.draw.rect(kanvas, config.WARNA_LAUT_TENGAH, (0, y_air + 9, cw, ch - y_air - 9))
        pygame.draw.line(kanvas, (172, 192, 194), (0, y_air), (cw, y_air), 1)
        pygame.draw.line(kanvas, config.WARNA_BUIH, (0, y_air + 9), (cw, y_air + 9), 1)

        spek = SPESIFIKASI_KAPAL[jenis]
        kapal_contoh = Kapal(
            id_kapal=jenis,
            jenis=jenis,
            x=180.0,
            sudut_rad=math.radians(24.0),
            alpha=spek.alpha_gd,
            hp=spek.hp_dasar,
            hp_maks=spek.hp_dasar,
            v0=spek.v0,
            kode_kelas=spek.kode,
            nama_kelas=spek.nama,
        )

        screen_asli = self.screen
        self.screen = kanvas
        try:
            self._gambar_model_kapal_normandy(kapal_contoh, cw // 2 + 4, y_air + 2, -0.02, 1.2)
        finally:
            self.screen = screen_asli

        hasil = pygame.transform.smoothscale(kanvas, (max(40, w), max(30, h)))
        self._preview_kapal_cache[kunci] = hasil
        return hasil

    def _gambar_layar_panduan(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
        effects: EffectsSystem,
    ) -> None:
        """Layar briefing pra-tempur Normandy 1944: panduan kontrol, UI, dan identifikasi 4 kelas musuh."""
        vp = self.vp
        kompak = vp.tinggi < 690 or vp.lebar < 1120

        # Latar pantai hidup (langit, awan, ombak, bunker & howitzer)
        self.screen.blit(self._pastikan_bg_cache(), (0, 0))
        self._gambar_awan_dan_pita_angin(state, effects, 0, 0, tampil_tag_angin=False)
        self._gambar_ombak_belakang(effects, 0, 0)
        self._gambar_ombak_depan_dan_skala(effects, 0, 0, tampil_skala=False)
        self._gambar_benteng_dan_meriam(state, mouse_pos, effects, 0, 0, interaktif=False)

        # Vignette gelap agar dossier panduan dan siluet musuh sangat mudah dibaca
        scrim = pygame.Surface((vp.lebar, vp.tinggi), pygame.SRCALPHA)
        scrim.fill((14, 18, 15, 186))
        self.screen.blit(scrim, (0, 0))

        cx = vp.lebar // 2
        y_top = 14 if kompak else 22

        # 1. Header Editorial Militer
        font_j = self.font_display if kompak else self.font_hero
        judul_s = font_j.render("MERIAM PANTAI", True, config.WARNA_TEKS)
        bayang_j = font_j.render("MERIAM PANTAI", True, (10, 13, 11))
        self.screen.blit(bayang_j, (cx - judul_s.get_width() // 2 + 2, y_top + 2))
        self.screen.blit(judul_s, (cx - judul_s.get_width() // 2, y_top))

        y_rule = y_top + judul_s.get_height() + (4 if kompak else 7)
        pygame.draw.line(self.screen, config.WARNA_BRASS, (cx - 210, y_rule), (cx - 12, y_rule), 2)
        pygame.draw.line(self.screen, config.WARNA_BRASS, (cx + 12, y_rule), (cx + 210, y_rule), 2)
        pygame.draw.polygon(
            self.screen,
            config.WARNA_BRASS_TERANG,
            [(cx, y_rule - 4), (cx + 5, y_rule), (cx, y_rule + 4), (cx - 5, y_rule)],
        )

        sub_txt = "NORMANDY 1944 · PANDUAN KONTROL, UI & IDENTIFIKASI ARMADA MUSUH"
        font_sub = self.font_ui if kompak else self.font_ui_besar
        sub_s = font_sub.render(sub_txt, True, config.WARNA_BRASS_TERANG)
        self._gambar_teks_berbayang(font_sub, sub_txt, config.WARNA_BRASS_TERANG, (cx - sub_s.get_width() // 2, y_rule + 6))

        # 2. Dossier Dua Kolom: Kiri (Kontrol & Panduan UI), Kanan (Identifikasi 4 Kapal Musuh)
        dossier_w = min(1220, vp.lebar - 36)
        dossier_y = y_rule + (28 if kompak else 36)
        ruang_bawah = 82 if kompak else 98
        dossier_h = max(350, vp.tinggi - dossier_y - ruang_bawah)
        r_dos = pygame.Rect(cx - dossier_w // 2, dossier_y, dossier_w, dossier_h)

        dos_bg = pygame.Surface((r_dos.w, r_dos.h), pygame.SRCALPHA)
        pygame.draw.rect(dos_bg, (*config.WARNA_PANEL, 232), dos_bg.get_rect(), border_radius=4)
        self.screen.blit(dos_bg, r_dos.topleft)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GARIS_BRASS, r_dos, 1, border_radius=4)
        pygame.draw.line(self.screen, config.WARNA_BRASS, (r_dos.x, r_dos.y), (r_dos.right - 1, r_dos.y), 2)

        pad = 14 if kompak else 18
        kol_kiri_w = int((r_dos.w - pad * 3) * 0.43)
        r_kiri = pygame.Rect(r_dos.x + pad, r_dos.y + pad, kol_kiri_w, r_dos.h - pad * 2)
        r_kanan = pygame.Rect(r_kiri.right + pad, r_dos.y + pad, r_dos.right - pad - (r_kiri.right + pad), r_dos.h - pad * 2)
        pygame.draw.line(
            self.screen,
            config.WARNA_PANEL_GARIS,
            (r_kiri.right + pad // 2, r_dos.y + 12),
            (r_kiri.right + pad // 2, r_dos.bottom - 12),
            1,
        )

        # --- KOLOM KIRI: KONTROL & PANDUAN PANEL UI ---
        hdr_k = self.font_ui_besar.render("KONTROL & CARA BACA UI", True, config.WARNA_BRASS_TERANG)
        self.screen.blit(hdr_k, (r_kiri.x, r_kiri.y))
        misi_txt = "Tahan kapal sebelum batas pantai 40 m & jaga ketahanan benteng."
        self.screen.blit(self.font_ui_kecil.render(misi_txt, True, config.WARNA_TEKS_REDUP), (r_kiri.x, r_kiri.y + 20))
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (r_kiri.x, r_kiri.y + 38), (r_kiri.right, r_kiri.y + 38), 1)

        panduan_baris = [
            (
                f"{self.nama_key('sudut_turun')}{self.nama_key('sudut_naik')}/{self.nama_key('v0_naik')}{self.nama_key('v0_turun')}",
                "Bidik Sudut & v0 (RK4)",
                "Seret langit / slider / tombol; garis emas = prediksi jatuh.",
            ),
            (
                f"{self.nama_key('tembak')} / {self.nama_key('ganti_meriam')}",
                "Tembak & Ganti P1/P2",
                "P1 & P2 isi ulang terpisah; ganti pos hindari GD.",
            ),
            (
                f"{self.nama_key('suar')} / 1-5",
                "Suar Angin Lagrange",
                "Ukur angin 0-160m di strip kanan saat angin berubah.",
            ),
            (
                f"{self.nama_key('target')} / {self.nama_key('sampel')}",
                "Target & Monte Carlo",
                "Pilih target; baca Dial % & Histogram batang laut.",
            ),
            (
                self.nama_key("perbaiki_upgrade"),
                "Dana ($) Perbaiki/Upgr.",
                "Pulihkan benteng (+25 HP, $75) atau upgrade meriam.",
            ),
            (
                f"{self.nama_key('inspector')}/{self.nama_key('suara')}/{self.nama_key('ulang')}",
                "Inspektor, Suara, Ulang",
                "Semua tombol bisa diubah lewat menu Pengaturan Kontrol.",
            ),
        ]

        y_list = r_kiri.y + 46
        footer_modul_h = 34 if kompak else 40
        tinggi_list = max(180, r_kiri.bottom - y_list - footer_modul_h - 6)
        step_y = tinggi_list // len(panduan_baris)
        lebar_key = 96 if kompak else 104

        for i, (tombol_k, judul_k, desc_k) in enumerate(panduan_baris):
            by = y_list + i * step_y
            r_kc = pygame.Rect(r_kiri.x, by + 2, lebar_key, 22)
            pygame.draw.rect(self.screen, config.WARNA_PANEL_GELAP, r_kc, border_radius=2)
            pygame.draw.rect(self.screen, config.WARNA_BRASS, r_kc, 1, border_radius=2)
            ks = self.font_mono_kecil.render(tombol_k, True, config.WARNA_BRASS_TERANG)
            self.screen.blit(ks, (r_kc.centerx - ks.get_width() // 2, r_kc.centery - ks.get_height() // 2))

            tx = r_kc.right + 10
            s_jud = self.font_ui.render(judul_k, True, config.WARNA_TEKS)
            self.screen.blit(s_jud, (tx, by))
            if step_y >= 36:
                maks_w = max(80, r_kiri.right - tx)
                d_tampil = desc_k
                while d_tampil and self.font_ui_kecil.size(d_tampil)[0] > maks_w:
                    d_tampil = d_tampil[:-1]
                if len(d_tampil) < len(desc_k):
                    d_tampil = d_tampil.rstrip() + "..."
                self.screen.blit(self.font_ui_kecil.render(d_tampil, True, config.WARNA_TEKS_REDUP), (tx, by + 17))

        # Strip 4 Modul Numerik di kaki kolom kiri
        r_mod = pygame.Rect(r_kiri.x, r_kiri.bottom - footer_modul_h, r_kiri.w, footer_modul_h)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_KARTU, r_mod, border_radius=3)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GARIS, r_mod, 1, border_radius=3)
        mod_txt = "M7 RK4 · M8 Lagrange · M9 Monte Carlo · M10 GD"
        if self.font_mono_kecil.size(mod_txt)[0] > r_mod.w - 14:
            mod_txt = "M7 RK4 · M8 Lagrange · M9 MC · M10 GD"
        ms = self.font_mono_kecil.render(mod_txt, True, config.WARNA_AKSEN)
        self.screen.blit(ms, (r_mod.centerx - ms.get_width() // 2, r_mod.centery - ms.get_height() // 2))

        # --- KOLOM KANAN: IDENTIFIKASI 4 KELAS KAPAL MUSUH (MODEL SUNGGUHAN) ---
        hdr_r = self.font_ui_besar.render("IDENTIFIKASI MUSUH (4 KELAS ARMADA NORMANDY)", True, config.WARNA_BRASS_TERANG)
        self.screen.blit(hdr_r, (r_kanan.x, r_kanan.y))
        sub_r = "Setiap kelas punya siluet, armor, kecepatan, dan daya tembak berbeda."
        self.screen.blit(self.font_ui_kecil.render(sub_r, True, config.WARNA_TEKS_REDUP), (r_kanan.x, r_kanan.y + 20))
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (r_kanan.x, r_kanan.y + 38), (r_kanan.right, r_kanan.y + 38), 1)

        y_grid = r_kanan.y + 46
        gap_g = 8 if kompak else 10
        cw = (r_kanan.w - gap_g) // 2
        ch = (r_kanan.bottom - y_grid - gap_g) // 2

        deskripsi_kelas = {
            1: "Ringan · 1 turet haluan",
            2: "Tercepat · tembak rapat",
            3: "Armor tebal · 2 turet kembar",
            4: "Boss · Salvo Ganda 2x!",
        }

        for idx_j, jenis in enumerate((1, 2, 3, 4)):
            col = idx_j % 2
            row = idx_j // 2
            rx = r_kanan.x + col * (cw + gap_g)
            ry = y_grid + row * (ch + gap_g)
            r_card = pygame.Rect(rx, ry, cw, ch)
            spek = SPESIFIKASI_KAPAL[jenis]
            is_bb = jenis == 4

            pygame.draw.rect(self.screen, config.WARNA_PANEL_KARTU, r_card, border_radius=3)
            pygame.draw.rect(
                self.screen,
                config.WARNA_BRASS if is_bb else config.WARNA_PANEL_GARIS,
                r_card,
                2 if is_bb else 1,
                border_radius=3,
            )

            # Baris judul kartu kapal
            badge_col = config.WARNA_BRASS if is_bb else config.WARNA_PANEL_GELAP
            badge_fg = config.WARNA_TEKS_GELAP if is_bb else config.WARNA_BRASS_TERANG
            r_bdg = pygame.Rect(r_card.x + 8, r_card.y + 6, 34, 18)
            pygame.draw.rect(self.screen, badge_col, r_bdg, border_radius=2)
            if not is_bb:
                pygame.draw.rect(self.screen, config.WARNA_BRASS_GELAP, r_bdg, 1, border_radius=2)
            b_s = self.font_mono_kecil.render(spek.kode, True, badge_fg)
            self.screen.blit(b_s, (r_bdg.centerx - b_s.get_width() // 2, r_bdg.centery - b_s.get_height() // 2))

            nama_s = self.font_ui.render(spek.nama, True, config.WARNA_BRASS_TERANG if is_bb else config.WARNA_TEKS)
            self.screen.blit(nama_s, (r_bdg.right + 7, r_card.y + 6))

            dana_s = self.font_mono_kecil.render(f"+${spek.hadiah_dana}", True, config.WARNA_AKSEN)
            self.screen.blit(dana_s, (r_card.right - dana_s.get_width() - 8, r_card.y + 7))

            # Pratinjau visual model kapal sungguhan di atas laut fajar
            stat_h = 34 if kompak else 38
            prev_y = r_card.y + 28
            prev_h = max(44, r_card.bottom - prev_y - stat_h - 6)
            prev_w = r_card.w - 16
            r_prev = pygame.Rect(r_card.x + 8, prev_y, prev_w, prev_h)
            prev_surf = self._ambil_preview_kapal(jenis, r_prev.w, r_prev.h)
            self.screen.blit(prev_surf, r_prev.topleft)
            pygame.draw.rect(self.screen, config.WARNA_PANEL_GELAP, r_prev, 1)

            # Statistik kekuatan kapal di bawah pratinjau
            sy1 = r_prev.bottom + 4
            dmg_str = f"{spek.jumlah_salvo}x{spek.damage_langsung}" if spek.jumlah_salvo > 1 else f"{spek.damage_langsung}"
            stat_1 = f"HP {spek.hp_dasar} · Laju {spek.faktor_kecepatan:.2f}x · Dmg {dmg_str}"
            self.screen.blit(self.font_mono_kecil.render(stat_1, True, config.WARNA_TEKS), (r_card.x + 8, sy1))
            stat_2 = f"{deskripsi_kelas[jenis]}  (GD a={spek.alpha_gd:g})"
            col_s2 = config.WARNA_BRASS_TERANG if is_bb else config.WARNA_TEKS_REDUP
            self.screen.blit(self.font_ui_kecil.render(stat_2, True, col_s2), (r_card.x + 8, sy1 + 15))

        # 3. Tombol CTA Terpusat + Riwayat Skor + Pengaturan & Rekor di bawah dossier
        btn_w = 276 if not kompak else 256
        btn_h = 46 if kompak else 50
        y_btn = r_dos.bottom + (10 if kompak else 14)
        w_pengaturan = 152 if not kompak else 138
        w_riwayat = 160 if not kompak else 144
        jarak_btn = 10
        total_w_btn = w_pengaturan + jarak_btn + btn_w + jarak_btn + w_riwayat
        x_btn = cx - total_w_btn // 2
        self._gambar_tombol(
            "pengaturan",
            pygame.Rect(x_btn, y_btn, w_pengaturan, btn_h),
            "PENGATURAN",
            True,
            mouse_pos,
            tooltip="Atur semua 13 tombol kontrol",
            gaya="brass_outline",
        )
        self._gambar_tombol(
            "mulai_endless",
            pygame.Rect(x_btn + w_pengaturan + jarak_btn, y_btn, btn_w, btn_h),
            "MULAI BERTEMPUR",
            True,
            mouse_pos,
            tooltip="Masuk ke medan tempur Normandy (Enter atau Space)",
            gaya="utama",
            shortcut="Enter",
        )
        self._gambar_tombol(
            "riwayat_skor",
            pygame.Rect(x_btn + w_pengaturan + jarak_btn + btn_w + jarak_btn, y_btn, w_riwayat, btn_h),
            "RIWAYAT SKOR",
            True,
            mouse_pos,
            tooltip="Lihat rekor tertinggi & riwayat skor berdasarkan tanggal/jam",
            gaya="brass_outline",
        )

        terbaru = state.data_skor.terbaru(1)
        info_terbaru = (
            f"Terakhir: {terbaru[0].skor:05d} ({terbaru[0].waktu_ringkas})"
            if terbaru
            else "Tekan [Enter] atau [Space] untuk langsung mulai"
        )
        cap_rekor = f" ({state.rekor_waktu})" if state.rekor_waktu else ""
        rek_txt = f"REKOR TERTINGGI: {state.rekor_tertinggi:05d}{cap_rekor}  ·  {info_terbaru}"
        t_rek = self.font_mono_kecil.render(rek_txt, True, config.WARNA_TEKS)
        self._gambar_teks_berbayang(
            self.font_mono_kecil,
            rek_txt,
            config.WARNA_TEKS,
            (cx - t_rek.get_width() // 2, y_btn + btn_h + 6),
        )

    # ------------------------------------------------------------------
    # Modal Inspektor Komputasi Numerik & Overlay Selesai
    # ------------------------------------------------------------------
    def _gambar_modal_pengaturan(self, mouse_pos: tuple[int, int]) -> None:
        """Modal Pengaturan Kontrol penuh: ubah semua 13 keybind (2 kolom), tukar otomatis jika bentrok, & reset semua."""
        self._gambar_scrim_modal()
        vp = self.vp
        kompak = vp.tinggi < 680 or vp.lebar < 1080
        mw = min(880, vp.lebar - 36)
        mh = min(554 if not kompak else 544, vp.tinggi - 32)
        card = pygame.Rect((vp.lebar - mw) // 2, (vp.tinggi - mh) // 2, mw, mh)

        pygame.draw.rect(self.screen, config.WARNA_PANEL, card, border_radius=4)
        pygame.draw.rect(self.screen, config.WARNA_BRASS, card, 2, border_radius=4)

        # Header modal
        judul = self.font_judul.render("Pengaturan Kontrol Lengkap", True, config.WARNA_BRASS)
        self.screen.blit(judul, (card.x + 22, card.y + 14))
        sub = self.font_ui_kecil.render(
            "Klik tombol di kanan aksi mana saja untuk mengganti keybind (otomatis tukar bila bentrok).",
            True,
            config.WARNA_TEKS_REDUP,
        )
        self.screen.blit(sub, (card.x + 22, card.y + 39))

        r_tutup = pygame.Rect(card.right - 122, card.y + 12, 100, 42)
        self._gambar_tombol(
            "tutup_pengaturan",
            r_tutup,
            "Tutup",
            True,
            mouse_pos,
            tooltip="Tutup pengaturan kontrol (Esc)",
            gaya="sekunder",
            shortcut="Esc",
        )
        y_garis_atas = card.y + 62
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (card.x + 22, y_garis_atas), (card.right - 22, y_garis_atas), 1)

        # Area dua kolom: Kiri (Kontrol Tempur - 7 baris), Kanan (Bidikan & Panel - 6 baris + info sistem)
        footer_h = 66
        y_body = y_garis_atas + 10
        body_h = card.bottom - footer_h - y_body - 8
        kol_gap = 24
        kol_w = (card.w - 44 - kol_gap) // 2
        x_kiri = card.x + 22
        x_kanan = x_kiri + kol_w + kol_gap
        pygame.draw.line(
            self.screen,
            config.WARNA_PANEL_GARIS,
            (x_kiri + kol_w + kol_gap // 2, y_body + 2),
            (x_kiri + kol_w + kol_gap // 2, y_body + body_h - 2),
            1,
        )

        self.screen.blit(self.font_ui.render("KONTROL TEMPUR", True, config.WARNA_BRASS_TERANG), (x_kiri, y_body))
        self.screen.blit(self.font_ui.render("BIDIKAN & PANEL", True, config.WARNA_BRASS_TERANG), (x_kanan, y_body))

        kontrol_kiri = [d for d in DAFTAR_KONTROL if d.kategori == "tempur"]
        kontrol_kanan = [d for d in DAFTAR_KONTROL if d.kategori == "bidik"]

        y_list = y_body + 24
        row_h = min(50, max(42, (body_h - 26) // max(len(kontrol_kiri), len(kontrol_kanan) + 1)))
        btn_bind_w = 136 if not kompak else 124
        btn_bind_h = min(40, row_h - 6)

        def gambar_daftar(daftar, x_kol: int) -> None:
            for idx, d in enumerate(daftar):
                ry = y_list + idx * row_h
                sedang_tunggu = self.aksi_menunggu_binding == d.aksi
                r_row = pygame.Rect(x_kol, ry, kol_w, row_h - 4)
                if sedang_tunggu:
                    pygame.draw.rect(self.screen, (54, 52, 34), r_row, border_radius=3)
                    pygame.draw.rect(self.screen, config.WARNA_BRASS_TERANG, r_row, 1, border_radius=3)
                elif idx % 2 == 0:
                    pygame.draw.rect(self.screen, (31, 37, 32), r_row, border_radius=3)

                lbl_s = self.font_ui.render(d.label, True, config.WARNA_BRASS_TERANG if sedang_tunggu else config.WARNA_TEKS)
                self.screen.blit(lbl_s, (r_row.x + 8, r_row.centery - lbl_s.get_height() // 2))

                key_teks = self.nama_key(d.aksi)
                r_btn = pygame.Rect(r_row.right - btn_bind_w - 4, r_row.centery - btn_bind_h // 2, btn_bind_w, btn_bind_h)
                self._gambar_tombol(
                    f"ubah_bind_{d.aksi}",
                    r_btn,
                    "Tekan tombol..." if sedang_tunggu else f"[{key_teks}]",
                    True,
                    mouse_pos,
                    tooltip=f"Klik lalu tekan tombol baru untuk {d.label} (saat ini: {key_teks})",
                    gaya="brass" if sedang_tunggu else "brass_outline",
                )

        gambar_daftar(kontrol_kiri, x_kiri)
        gambar_daftar(kontrol_kanan, x_kanan)

        # Catatan tombol sistem tetap di slot ke-7 kolom kanan
        y_sys = y_list + len(kontrol_kanan) * row_h + 2
        r_sys = pygame.Rect(x_kanan, y_sys, kol_w, max(38, row_h - 4))
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GELAP, r_sys, border_radius=3)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GARIS, r_sys, 1, border_radius=3)
        t_sys1 = self.font_ui_kecil.render("Tombol Sistem Tetap:", True, config.WARNA_BRASS)
        t_sys2 = self.font_mono_kecil.render("Esc: Tutup · 1-5: Suar · F6: Fokus · Enter: OK", True, config.WARNA_TEKS_REDUP)
        self.screen.blit(t_sys1, (r_sys.x + 8, r_sys.y + 4))
        self.screen.blit(t_sys2, (r_sys.x + 8, r_sys.y + 20))

        # Footer: pesan status di kiri + tombol Reset Semua Default di kanan
        y_foot = card.bottom - footer_h
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (card.x + 22, y_foot), (card.right - 22, y_foot), 1)

        r_reset = pygame.Rect(card.right - 210, y_foot + 11, 188, 44)
        self._gambar_tombol(
            "reset_semua_binding",
            r_reset,
            "Reset Semua Default",
            True,
            mouse_pos,
            tooltip="Kembalikan seluruh 13 tombol kontrol ke pengaturan awal",
            gaya="sekunder",
        )

        status = self.pesan_pengaturan
        if self.aksi_menunggu_binding is not None:
            if not status:
                status = f"Tekan tombol baru untuk '{LABEL_AKSI[self.aksi_menunggu_binding]}' (Esc untuk batal)."
            warna_status = config.WARNA_BAHAYA if "tidak dapat" in status.lower() else config.WARNA_BRASS_TERANG
        elif status:
            warna_status = (
                config.WARNA_BAHAYA
                if status.startswith(("Gagal", "File", "Format", "Sebagian"))
                else config.WARNA_AKSEN
            )
        else:
            status = "Semua perubahan keybind langsung berlaku & disimpan otomatis untuk sesi berikutnya."
            warna_status = config.WARNA_TEKS_REDUP

        maks_status_w = max(140, r_reset.left - (card.x + 22) - 14)
        status_tampil = status
        while status_tampil and self.font_ui_kecil.size(status_tampil)[0] > maks_status_w:
            status_tampil = status_tampil[:-1]
        if len(status_tampil) < len(status):
            status_tampil = status_tampil.rstrip() + "..."
        status_s = self.font_ui_kecil.render(status_tampil, True, warna_status)
        self.screen.blit(status_s, (card.x + 22, y_foot + (footer_h - status_s.get_height()) // 2))

    def _gambar_modal_riwayat(self, state: GameState, mouse_pos: tuple[int, int]) -> None:
        """Modal Buku Catatan Skor: Rekor Tertinggi, Top 5 Peringkat, & Riwayat Terbaru berdasarkan tanggal/jam."""
        self._gambar_scrim_modal()
        vp = self.vp
        kompak = vp.tinggi < 680 or vp.lebar < 1080
        mw = min(880, vp.lebar - 36)
        mh = min(544 if not kompak else 536, vp.tinggi - 32)
        card = pygame.Rect((vp.lebar - mw) // 2, (vp.tinggi - mh) // 2, mw, mh)

        pygame.draw.rect(self.screen, config.WARNA_PANEL, card, border_radius=4)
        pygame.draw.rect(self.screen, config.WARNA_BRASS, card, 2, border_radius=4)

        # Header
        judul = self.font_judul.render("Riwayat Skor & Rekor Tertinggi", True, config.WARNA_BRASS)
        self.screen.blit(judul, (card.x + 22, card.y + 14))
        sub = self.font_ui_kecil.render(
            "Rekor tertinggi sepanjang waktu & catatan pertempuran terakhir berdasarkan tanggal dan jam.",
            True,
            config.WARNA_TEKS_REDUP,
        )
        self.screen.blit(sub, (card.x + 22, card.y + 39))

        r_tutup = pygame.Rect(card.right - 122, card.y + 12, 100, 42)
        self._gambar_tombol(
            "tutup_riwayat",
            r_tutup,
            "Tutup",
            True,
            mouse_pos,
            tooltip="Tutup riwayat skor (Esc)",
            gaya="sekunder",
            shortcut="Esc",
        )
        y_line = card.y + 62
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (card.x + 22, y_line), (card.right - 22, y_line), 1)

        data = state.data_skor
        top5 = data.top_tertinggi(5)
        terbaru7 = data.terbaru(7)
        sesi_terakhir = terbaru7[0] if terbaru7 else None
        gelombang_maks = max((e.gelombang for e in data.riwayat), default=state.gelombang if state.skor > 0 else 0)

        # Strip Ringkasan Rekor Tertinggi (Hero Banner)
        r_hero = pygame.Rect(card.x + 22, y_line + 10, card.w - 44, 72)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_KARTU, r_hero, border_radius=3)
        pygame.draw.rect(self.screen, config.WARNA_BRASS, r_hero, 1, border_radius=3)

        # Kiri strip: Rekor Tertinggi
        self.screen.blit(self.font_ui_kecil.render("REKOR TERTINGGI", True, config.WARNA_BRASS), (r_hero.x + 16, r_hero.y + 9))
        s_rek = self.font_display.render(f"{data.rekor:05d}", True, config.WARNA_BRASS_TERANG)
        self.screen.blit(s_rek, (r_hero.x + 16, r_hero.y + 25))
        cap_w = data.rekor_waktu if data.rekor_waktu else "Belum tercatat waktu"
        self.screen.blit(
            self.font_mono_kecil.render(f"Dicapai: {cap_w}", True, config.WARNA_TEKS_REDUP),
            (r_hero.x + 16 + s_rek.get_width() + 14, r_hero.y + 42),
        )

        # Pemisah tengah strip
        mid_h = r_hero.x + int(r_hero.w * 0.54)
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (mid_h, r_hero.y + 10), (mid_h, r_hero.bottom - 10), 1)

        # Kanan strip: Skor Terbaru & Statistik
        self.screen.blit(self.font_ui_kecil.render("SKOR TERBARU", True, config.WARNA_AKSEN), (mid_h + 16, r_hero.y + 9))
        if sesi_terakhir is not None:
            s_last = self.font_mono_besar.render(f"{sesi_terakhir.skor:05d}", True, config.WARNA_TEKS)
            self.screen.blit(s_last, (mid_h + 16, r_hero.y + 29))
            self.screen.blit(
                self.font_mono_kecil.render(
                    f"{sesi_terakhir.waktu_ringkas} · G{sesi_terakhir.gelombang} · {len(data.riwayat)} sesi",
                    True,
                    config.WARNA_TEKS_REDUP,
                ),
                (mid_h + 16 + s_last.get_width() + 12, r_hero.y + 39),
            )
        else:
            self.screen.blit(
                self.font_ui_reg.render("Belum ada sesi selesai tercatat.", True, config.WARNA_TEKS_REDUP),
                (mid_h + 16, r_hero.y + 34),
            )
        if gelombang_maks > 0:
            s_gm = self.font_mono_kecil.render(f"Gel. Maks: G{gelombang_maks}", True, config.WARNA_BRASS)
            self.screen.blit(s_gm, (r_hero.right - s_gm.get_width() - 14, r_hero.y + 10))

        # Dua Kolom Tabel: Kiri (Top 5 Tertinggi), Kanan (Riwayat Terbaru berdasarkan Waktu)
        footer_h = 62
        y_kol = r_hero.bottom + 14
        kol_h = card.bottom - footer_h - y_kol - 8
        kol_gap = 22
        kol_w = (card.w - 44 - kol_gap) // 2
        x_kiri = card.x + 22
        x_kanan = x_kiri + kol_w + kol_gap
        pygame.draw.line(
            self.screen,
            config.WARNA_PANEL_GARIS,
            (x_kiri + kol_w + kol_gap // 2, y_kol),
            (x_kiri + kol_w + kol_gap // 2, y_kol + kol_h),
            1,
        )

        # Header Kolom Kiri (Top 5)
        self.screen.blit(self.font_ui.render("TOP 5 SKOR TERTINGGI", True, config.WARNA_BRASS_TERANG), (x_kiri, y_kol))
        y_hdr = y_kol + 22
        self.screen.blit(self.font_mono_kecil.render("#   SKOR    GEL  KPL   TANGGAL & JAM", True, config.WARNA_TEKS_REDUP), (x_kiri + 6, y_hdr))
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (x_kiri, y_hdr + 17), (x_kiri + kol_w, y_hdr + 17), 1)

        y_r = y_hdr + 22
        if not top5:
            self.screen.blit(
                self.font_ui_kecil.render("Mainkan 1 sesi untuk mencatat peringkat tertinggi.", True, config.WARNA_TEKS_REDUP),
                (x_kiri + 6, y_r + 12),
            )
        else:
            row_h_top = min(46, max(36, (kol_h - 46) // 5))
            for idx, entri in enumerate(top5):
                rr = pygame.Rect(x_kiri, y_r + idx * row_h_top, kol_w, row_h_top - 4)
                is_first = idx == 0
                bg_c = (52, 48, 32) if is_first else ((31, 37, 32) if idx % 2 == 0 else config.WARNA_PANEL)
                pygame.draw.rect(self.screen, bg_c, rr, border_radius=3)
                if is_first:
                    pygame.draw.rect(self.screen, config.WARNA_BRASS, rr, 1, border_radius=3)
                col_t = config.WARNA_BRASS_TERANG if is_first else config.WARNA_TEKS
                baris = f"#{idx + 1:<2} {entri.skor:05d}   G{entri.gelombang:<2}  {entri.kapal_tenggelam:<3}   {entri.waktu_ringkas}"
                s_b = self.font_mono_kecil.render(baris, True, col_t)
                self.screen.blit(s_b, (rr.x + 8, rr.centery - s_b.get_height() // 2))

        # Header Kolom Kanan (Riwayat Terbaru berdasarkan Waktu)
        self.screen.blit(self.font_ui.render("RIWAYAT TERBARU (BERDASARKAN WAKTU)", True, config.WARNA_AKSEN), (x_kanan, y_kol))
        self.screen.blit(self.font_mono_kecil.render("TANGGAL/JAM   SKOR    GEL  AKR", True, config.WARNA_TEKS_REDUP), (x_kanan + 6, y_hdr))
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (x_kanan, y_hdr + 17), (x_kanan + kol_w, y_hdr + 17), 1)

        if not terbaru7:
            self.screen.blit(
                self.font_ui_kecil.render("Riwayat skor akan tercatat otomatis saat sesi selesai.", True, config.WARNA_TEKS_REDUP),
                (x_kanan + 6, y_r + 12),
            )
        else:
            row_h_rec = min(38, max(30, (kol_h - 46) // 7))
            for idx, entri in enumerate(terbaru7):
                rr = pygame.Rect(x_kanan, y_r + idx * row_h_rec, kol_w, row_h_rec - 3)
                if idx % 2 == 0:
                    pygame.draw.rect(self.screen, (31, 37, 32), rr, border_radius=2)
                baris = f"{entri.waktu_ringkas:<11}   {entri.skor:05d}   G{entri.gelombang:<2}  {entri.akurasi_pct:3d}%"
                s_b = self.font_mono_kecil.render(baris, True, config.WARNA_TEKS)
                self.screen.blit(s_b, (rr.x + 8, rr.centery - s_b.get_height() // 2))
                if entri.rekor_baru:
                    r_tag = pygame.Rect(rr.right - 46, rr.centery - 9, 40, 18)
                    pygame.draw.rect(self.screen, config.WARNA_BRASS, r_tag, border_radius=2)
                    s_n = self.font_mono_kecil.render("NEW", True, config.WARNA_TEKS_GELAP)
                    self.screen.blit(s_n, (r_tag.centerx - s_n.get_width() // 2, r_tag.centery - s_n.get_height() // 2))

        # Footer: Hapus Riwayat + Catatan
        y_foot = card.bottom - footer_h
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (card.x + 22, y_foot), (card.right - 22, y_foot), 1)
        bisa_hapus = data.rekor > 0 or len(data.riwayat) > 0
        r_hapus = pygame.Rect(card.right - 178, y_foot + 10, 156, 42)
        self._gambar_tombol(
            "hapus_riwayat",
            r_hapus,
            "Hapus Riwayat",
            bisa_hapus,
            mouse_pos,
            tooltip="Hapus semua catatan riwayat skor & reset rekor tertinggi",
            gaya="sekunder",
        )
        cat = self.font_ui_kecil.render(
            "Riwayat tersimpan otomatis saat sesi selesai atau diulang (maks. 30 sesi terbaru).",
            True,
            config.WARNA_TEKS_REDUP,
        )
        self.screen.blit(cat, (card.x + 22, y_foot + (footer_h - cat.get_height()) // 2))

    def _gambar_modal_inspector(self, state: GameState, mouse_pos: tuple[int, int]) -> None:
        self._gambar_scrim_modal()
        vp = self.vp
        mw = min(880, vp.lebar - 40)
        mh = min(530, vp.tinggi - 48)
        card = pygame.Rect((vp.lebar - mw) // 2, (vp.tinggi - mh) // 2, mw, mh)

        pygame.draw.rect(self.screen, config.WARNA_PANEL, card, border_radius=4)
        pygame.draw.rect(self.screen, config.WARNA_BRASS, card, 2, border_radius=4)

        judul = self.font_judul.render("Inspektor Komputasi Numerik & Kontrol", True, config.WARNA_BRASS)
        self.screen.blit(judul, (card.x + 24, card.y + 18))

        r_tutup = pygame.Rect(card.right - 120, card.y + 12, 100, 40)
        self._gambar_tombol("tutup_modal", r_tutup, "Tutup", True, mouse_pos, gaya="sekunder", shortcut="Esc")
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (card.x + 24, card.y + 60), (card.right - 24, card.y + 60), 1)

        kol_kiri_w = int((mw - 76) * 0.52)
        kiri_x = card.x + 24
        kanan_x = kiri_x + kol_kiri_w + 28
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (kanan_x - 14, card.y + 70), (kanan_x - 14, card.bottom - 20), 1)
        y0 = card.y + 72

        _, x_pred, t_pred, y_puncak = state.ambil_info_prediksi()
        mc = state.ambil_monte_carlo()

        blok_kiri = [
            ("Modul 7: Lintasan RK4 (h = 0.02 s)", [
                f"v0={state.v0:.1f} m/s | sudut={state.sudut_deg:.1f} deg | x0={state.x_meriam:.0f} m",
                f"Prediksi: x={x_pred:.1f} m | t={t_pred:.2f} s | y_maks={y_puncak:.1f} m",
            ]),
            ("Modul 8: Interpolasi Lagrange", [
                f"Node ({len(state.data_angin_suar)}/5): "
                + ", ".join(f"{int(k)}m:{v:+.1f}" for k, v in sorted(state.data_angin_suar.items())),
                f"Status data: {'LAMA (perlu suar baru)' if state.data_angin_lama else 'Terkini'}",
            ]),
            ("Modul 9: Simulasi Monte Carlo (h = 0.1 s)", [
                f"N={mc.n_sampel} | Kena={mc.n_kena} | p={mc.peluang * 100:.1f}% +/- {mc.se * 100:.1f}%"
                if mc is not None
                else "Belum ada kapal target aktif.",
                f"Simpangan: sigma_w={config.SIGMA_ANGIN:.1f} m/s, sigma_v={config.SIGMA_V0:.1f} m/s",
            ]),
        ]

        y = y0
        for kepala, baris_list in blok_kiri:
            self.screen.blit(self.font_ui.render(kepala, True, config.WARNA_AKSEN), (kiri_x, y))
            y += 22
            for b in baris_list:
                self.screen.blit(self.font_mono_kecil.render(b, True, config.WARNA_TEKS), (kiri_x, y))
                y += 18
            y += 12

        self.screen.blit(self.font_ui.render("Modul 10: Gradient Descent Kapal", True, config.WARNA_AKSEN), (kiri_x, y))
        y += 22
        for k in state.kapal_list[-5:]:
            status = "Tenggelam" if not k.hidup else f"x={k.x:.0f}m"
            meleset = f"{k.meleset_terakhir:+.1f}m" if k.meleset_terakhir is not None else "belum"
            teks_k = f"{k.kode_kelas} K{k.id_kapal} (a={k.alpha}) {status} | th={math.degrees(k.sudut_rad):.1f}d | err={meleset}"
            self.screen.blit(self.font_mono_kecil.render(teks_k, True, config.WARNA_TEKS if k.hidup else config.WARNA_TEKS_REDUP), (kiri_x, y))
            y += 18

        yk = y0
        self.screen.blit(self.font_ui.render("Kontrol Tetikus & Papan Ketik", True, config.WARNA_BRASS), (kanan_x, yk))
        yk += 24
        kontrol = [
            "Seret di langit      : Bidik sudut & kecepatan",
            "Roda gulir           : Ubah v0 (+Shift: sudut)",
            "Klik kapal / Pos 1-2 : Pilih target / ganti meriam",
            "Klik baris angin     : Pilih tinggi suar (2x: luncur)",
            f"Sudut ({self.nama_key('sudut_turun')}/{self.nama_key('sudut_naik')})          : Ubah sudut meriam",
            f"v0 ({self.nama_key('v0_naik')}/{self.nama_key('v0_turun')})             : Ubah kecepatan awal v0",
            f"{self.nama_key('tembak')}/{self.nama_key('suar')}/{self.nama_key('sampel')}/{self.nama_key('ganti_meriam')}        : Tembak / Suar / +MC / Ganti P1-P2",
            f"{self.nama_key('perbaiki_upgrade')}/{self.nama_key('target')}/1-5          : Perbaiki / Target / Tinggi suar",
            f"F6 / Esc / {self.nama_key('inspector')} / {self.nama_key('suara')} / {self.nama_key('ulang')} : Fokus / Tutup / Info / Suara / Ulang",
        ]
        for baris in kontrol:
            self.screen.blit(self.font_mono_kecil.render(baris, True, config.WARNA_TEKS), (kanan_x, yk))
            yk += 19

        yk += 12
        self.screen.blit(self.font_ui.render("Catatan Pertempuran Terakhir", True, config.WARNA_BRASS), (kanan_x, yk))
        yk += 22
        for log_baris in state.log.baris[-6:]:
            self.screen.blit(self.font_ui_kecil.render(log_baris[:54], True, config.WARNA_TEKS_REDUP), (kanan_x, yk))
            yk += 18

    def _gambar_overlay_selesai(self, state: GameState, mouse_pos: tuple[int, int]) -> None:
        self._gambar_scrim_modal()
        vp = self.vp
        terbaru3 = state.data_skor.terbaru(3)
        mw = min(560, vp.lebar - 40)
        mh = 428 if terbaru3 else 348
        card = pygame.Rect((vp.lebar - mw) // 2, (vp.tinggi - mh) // 2, mw, mh)

        pygame.draw.rect(self.screen, config.WARNA_PANEL, card, border_radius=4)
        pygame.draw.rect(self.screen, config.WARNA_BRASS if state.pecah_rekor_sesi else config.WARNA_BAHAYA, card, 2, border_radius=4)

        judul = "Pantai Ditembus"
        sub = state.alasan_kalah or "Pertahanan pesisir gagal menahan armada."

        t_j = self.font_display.render(judul, True, config.WARNA_BAHAYA)
        t_s = self.font_ui_reg.render(sub, True, config.WARNA_TEKS)
        self.screen.blit(t_j, (card.centerx - t_j.get_width() // 2, card.y + 18))
        if state.pecah_rekor_sesi:
            r_bdg = pygame.Rect(card.right - 122, card.y + 20, 102, 24)
            pygame.draw.rect(self.screen, config.WARNA_BRASS, r_bdg, border_radius=3)
            s_rb = self.font_mono_kecil.render("REKOR BARU!", True, config.WARNA_TEKS_GELAP)
            self.screen.blit(s_rb, (r_bdg.centerx - s_rb.get_width() // 2, r_bdg.centery - s_rb.get_height() // 2))
        self.screen.blit(t_s, (card.centerx - t_s.get_width() // 2, card.y + 56))
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (card.x + 28, card.y + 84), (card.right - 28, card.y + 84), 1)

        akurasi = (state.kena_pemain / state.tembakan_pemain * 100.0) if state.tembakan_pemain > 0 else 0.0
        ringkas = [
            f"Gelombang dicapai: {state.gelombang} (laju {state.faktor_laju:.1f}x)",
            f"Skor akhir       : {state.skor:05d}  |  Rekor: {state.rekor_tertinggi:05d}",
            f"Kapal tenggelam  : {state.kapal_tenggelam_total}",
            f"Tembakan kena    : {state.kena_pemain} / {state.tembakan_pemain} ({akurasi:.0f}%)",
            f"Suar diluncurkan : {state.suar_diluncurkan}",
        ]
        y = card.y + 96
        for b in ringkas:
            self.screen.blit(self.font_mono.render(b, True, config.WARNA_TEKS), (card.x + 32, y))
            y += 23

        if terbaru3:
            y += 6
            pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (card.x + 28, y), (card.right - 28, y), 1)
            y += 8
            self.screen.blit(self.font_ui_kecil.render("RIWAYAT SKOR TERBARU", True, config.WARNA_BRASS), (card.x + 32, y))
            y += 18
            for entri in terbaru3:
                tag = " [REKOR]" if entri.rekor_baru else ""
                txt_e = f"{entri.waktu_ringkas}  ·  {entri.skor:05d}  (G{entri.gelombang}, {entri.kapal_tenggelam} kpl){tag}"
                col_e = config.WARNA_BRASS_TERANG if entri.rekor_baru else config.WARNA_TEKS_REDUP
                self.screen.blit(self.font_mono_kecil.render(txt_e, True, col_e), (card.x + 32, y))
                y += 19

        btn_w1 = 224
        btn_w2 = 166
        gap = 12
        bx = card.centerx - (btn_w1 + gap + btn_w2) // 2
        self._gambar_tombol(
            "ulang",
            pygame.Rect(bx, card.bottom - 60, btn_w1, 46),
            "Coba Lagi",
            True,
            mouse_pos,
            tooltip="Mulai ulang gelombang bertahan tanpa batas (Enter atau R)",
            gaya="utama",
            shortcut="Enter",
        )
        self._gambar_tombol(
            "riwayat_skor",
            pygame.Rect(bx + btn_w1 + gap, card.bottom - 60, btn_w2, 46),
            "Riwayat Skor",
            True,
            mouse_pos,
            tooltip="Lihat papan peringkat tertinggi & riwayat berdasarkan tanggal/jam",
            gaya="brass_outline",
        )

    def _gambar_cincin_fokus(self) -> None:
        if 0 <= self.indeks_fokus < len(self.interaktif):
            it = self.interaktif[self.indeks_fokus]
            if it.aktif:
                r = it.rect.inflate(4, 4)
                pygame.draw.rect(self.screen, config.WARNA_FOKUS, r, 2, border_radius=4)
