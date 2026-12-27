"""Renderer Pygame bergaya Sunlit Coastal Artillery & Brass Fire-Control Desk."""

from dataclasses import dataclass
import math
import pygame

from numerik import KETINGGIAN_SUAR

from . import config
from .effects import EffectsSystem, kemiringan_ombak_rad, tinggi_ombak
from .state import (
    FASE_ANIMASI_KAPAL,
    FASE_ANIMASI_PEMAIN,
    FASE_GILIRAN_PEMAIN,
    FASE_KALAH,
    FASE_MENANG_GAME,
    FASE_MENANG_LEVEL,
    GameState,
)


@dataclass
class InteraktifRect:
    aksi: str
    rect: pygame.Rect
    aktif: bool = True
    tooltip: str = ""
    fokus_bisa: bool = True


class _FontCache:
    """Cache surface teks per (font, teks, warna) agar pygame tidak render glyph tiap frame."""

    def __init__(self, font: pygame.font.Font) -> None:
        self._font = font
        self._cache: dict[tuple, pygame.Surface] = {}

    def render(self, teks: str, antialias: bool, warna: tuple[int, int, int], latar=None) -> pygame.Surface:
        kunci = (teks, antialias, warna, latar)
        surf = self._cache.get(kunci)
        if surf is None:
            if len(self._cache) >= 512:
                self._cache.clear()
            if latar is None:
                surf = self._font.render(teks, antialias, warna)
            else:
                surf = self._font.render(teks, antialias, warna, latar)
            self._cache[kunci] = surf
        return surf

    def __getattr__(self, nama: str):
        return getattr(self._font, nama)


class Renderer:
    """Menggambar medan tempur pantai, visualisasi 4 modul numerik, dan konsol taktis interaktif."""

    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        pygame.font.init()

        self.vp = config.Viewport.dari_ukuran(screen.get_width(), screen.get_height())
        self._siapkan_font()
        self._bg_cache: pygame.Surface | None = None
        self._bg_ukuran: tuple[int, int] = (0, 0)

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
        self.indeks_fokus: int = -1
        self.tekan_aksi: str | None = None
        self.sedang_bidik_drag = False
        self.tooltip_aktif = ""

    def _siapkan_font(self) -> None:
        self.font_display = _FontCache(pygame.font.SysFont("georgia", 32, bold=True))
        self.font_judul = _FontCache(pygame.font.SysFont("georgia", 21, bold=True))
        self.font_ui_besar = _FontCache(pygame.font.SysFont("segoeui", 16, bold=True))
        self.font_ui = _FontCache(pygame.font.SysFont("segoeui", 14, bold=True))
        self.font_ui_reg = _FontCache(pygame.font.SysFont("segoeui", 13))
        self.font_ui_kecil = _FontCache(pygame.font.SysFont("segoeui", 12))
        # Monospace hanya dipakai pada angka telemetri agar digit tabular tidak bergeser saat diseret (R-06)
        self.font_mono_besar = _FontCache(pygame.font.SysFont("consolas", 24, bold=True))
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

        # Gradien langit fajar mendung Normandy 1944 (Selat Inggris)
        y_mulai = vp.top_bar_h
        y_air = vp.garis_air_y
        tinggi_langit = max(1, y_air - y_mulai)
        for y in range(y_mulai, y_air):
            t = (y - y_mulai) / tinggi_langit
            if t < 0.58:
                u = t / 0.58
                c = self._lerp_warna(config.WARNA_LANGIT_ATAS, config.WARNA_LANGIT_TENGAH, u)
            else:
                u = (t - 0.58) / 0.42
                c = self._lerp_warna(config.WARNA_LANGIT_TENGAH, config.WARNA_LANGIT_BAWAH, u)
            pygame.draw.line(surf, c, (0, y), (vp.lebar, y))

        # Pita tipis cahaya fajar horizontal di cakrawala mendung (tanpa orb melingkar)
        pita_h = max(24, int(tinggi_langit * 0.14))
        pita_fajar = pygame.Surface((vp.lebar, pita_h), pygame.SRCALPHA)
        for dy in range(pita_h):
            al = int(22 * (dy / max(1, pita_h)))
            pygame.draw.line(pita_fajar, (232, 224, 204, al), (0, dy), (vp.lebar, dy))
        surf.blit(pita_fajar, (0, y_air - pita_h))

        # Siluet tebing Normandy berkabut di sisi kiri-tengah
        titik_bukit_jauh = [
            (0, y_air),
            (0, y_air - 58),
            (int(vp.lebar * 0.12), y_air - 76),
            (int(vp.lebar * 0.24), y_air - 48),
            (int(vp.lebar * 0.36), y_air - 30),
            (int(vp.lebar * 0.48), y_air - 14),
            (int(vp.lebar * 0.56), y_air),
        ]
        pygame.draw.polygon(surf, config.WARNA_BUKIT_JAUH, titik_bukit_jauh)

        titik_bukit_dekat = [
            (0, y_air),
            (0, y_air - 40),
            (int(vp.lebar * 0.09), y_air - 54),
            (int(vp.lebar * 0.18), y_air - 34),
            (int(vp.lebar * 0.28), y_air - 12),
            (int(vp.lebar * 0.34), y_air),
        ]
        pygame.draw.polygon(surf, config.WARNA_BUKIT_DEKAT, titik_bukit_dekat)

        # Siluet armada jauh & balon penghalang (barrage balloons) Normandy 1944 yang samar di cakrawala
        warna_siluet = (128, 138, 142)
        for fx in (0.46, 0.58, 0.72, 0.86):
            sx = int(vp.lebar * fx)
            pygame.draw.polygon(
                surf,
                warna_siluet,
                [(sx - 20, y_air - 2), (sx + 20, y_air - 2), (sx + 16, y_air - 7), (sx - 14, y_air - 7)],
            )
            pygame.draw.rect(surf, warna_siluet, (sx - 5, y_air - 13, 9, 6))
            pygame.draw.line(surf, warna_siluet, (sx + 1, y_air - 13), (sx + 1, y_air - 18), 1)

        # Balon barrage samar di langit jauh (ikon khas D-Day 1944, sangat lembut agar tidak mengganggu bidikan)
        for bx_f, by_f in [(0.52, 0.36), (0.68, 0.30), (0.81, 0.40)]:
            bx = int(vp.lebar * bx_f)
            by = y_mulai + int(tinggi_langit * by_f)
            pygame.draw.line(surf, (132, 144, 150), (bx, by + 5), (bx - 4, y_air - 8), 1)
            pygame.draw.ellipse(surf, (118, 130, 138), (bx - 11, by - 5, 22, 10))
            pygame.draw.polygon(surf, (110, 122, 130), [(bx + 9, by), (bx + 15, by - 4), (bx + 15, by + 4)])

        # Dasar laut gelap (lapisan ombak hidup digambar dinamis setiap frame di atasnya)
        pygame.draw.rect(
            surf,
            config.WARNA_LAUT_BELAKANG,
            pygame.Rect(0, y_air, vp.lebar, vp.y_hud_bawah - y_air),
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
        # Periksa dari belakang agar elemen teratas (modal/overlay) didahulukan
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
        return self.tampil_briefing or self.tampil_inspector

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
        self.area_bidik_rect = pygame.Rect(
            0, vp.top_bar_h, vp.lebar, vp.garis_air_y - vp.top_bar_h + 18
        )
        ox, oy = effects.offset_kamera()

        # 1. Latar langit fajar Normandy & siluet armada jauh ter-cache
        self.screen.blit(self._pastikan_bg_cache(), (0, 0))

        # 2. Awan mendung & pita arus angin di langit (visualisasi langsung profil angin)
        self._gambar_awan_dan_pita_angin(state, effects, ox, oy)

        # 3. Ombak lapisan belakang & tengah (berada di belakang kapal agar kapal tenggelam alami di palung ombak)
        self._gambar_ombak_belakang(effects, ox, oy)

        # 4. Kapal pendarat & pengawal Normandy yang mengangguk mengikuti kemiringan ombak
        self._gambar_kapal(state, mouse_pos, effects, ox, oy)

        # 5. Ombak lapisan depan yang bergulung & memecah ke pantai + skala jarak
        self._gambar_ombak_depan_dan_skala(effects, ox, oy)

        # 6. Histogram sebaran Monte Carlo di pita laut bawah (Modul 9)
        self._gambar_histogram_mc(state, ox, oy)

        # 7. Pantai Normandy, rintangan Czech Hedgehogs, bunker Atlantic Wall, dan meriam
        self._gambar_benteng_dan_meriam(state, mouse_pos, effects, ox, oy)

        # 8. Garis prediksi RK4 + jejak tembakan sebelumnya (Modul 7)
        self._gambar_jejak_dan_prediksi(state, mouse_pos, ox, oy)

        # 9. Animasi peluru, suar angin, partikel (geyser air, asap kapal), dan callout
        self._gambar_animasi_proyektil(state, effects, ox, oy)
        effects.gambar_partikel(self.screen, vp, ox, oy)
        effects.gambar_callouts(self.screen, vp, self.font_ui, ox, oy)

        # 9b. Banner transisi gelombang (non-blocking, mode Tanpa Batas)
        if state.waktu_banner > 0.0 and state.banner_gelombang:
            self._gambar_banner_gelombang(state.banner_gelombang, state.waktu_banner)

        # 10. Plotter profil angin Lagrange (Modul 8) di kanan atas medan tempur
        self._gambar_panel_angin_lagrange(state, mouse_pos)

        # 11. Bilah taktis atas & Konsol Fire-Control bawah
        self._gambar_top_bar(state, mouse_pos, effects.gerak_tenang, suara_aktif)
        self._gambar_konsol_bawah(state, mouse_pos)

        # 12. Overlay selesai level/game, atau modal Inspector / Briefing
        if state.fase in (FASE_MENANG_LEVEL, FASE_MENANG_GAME, FASE_KALAH):
            self._gambar_overlay_selesai(state, mouse_pos)
        elif self.tampil_inspector:
            self._gambar_modal_inspector(state, mouse_pos)
        elif self.tampil_briefing:
            self._gambar_modal_briefing(state, mouse_pos)

        # 12. Cincin fokus keyboard (R-32)
        self._gambar_cincin_fokus()

        # 13. Tooltip singkat saat hover (di baris status bawah agar tidak menutupi aksi)
        item_hover = self.cek_item_di_posisi(mouse_pos)
        if item_hover is not None and item_hover.tooltip:
            self.tooltip_aktif = item_hover.tooltip

    # ------------------------------------------------------------------
    # Lapisan Medan Tempur
    # ------------------------------------------------------------------
    def _gambar_awan_dan_pita_angin(
        self,
        state: GameState,
        effects: EffectsSystem,
        ox: int,
        oy: int,
    ) -> None:
        vp = self.vp
        f_angin = state.fungsi_angin_prediksi
        w_rata = sum(f_angin(y) for y in KETINGGIAN_SUAR) / len(KETINGGIAN_SUAR)

        # Awan ringan bergerak searah angin rata-rata
        awan_data = [
            (0.16, 0.22, 68, 22),
            (0.45, 0.16, 86, 26),
            (0.72, 0.28, 72, 20),
            (0.92, 0.19, 60, 18),
        ]
        tinggi_langit = vp.garis_air_y - vp.top_bar_h
        for fx, fy, lw, lh in awan_data:
            geser = (effects.waktu_dunia * (w_rata * 1.4)) % (vp.lebar + 180)
            cx = int((fx * vp.lebar + geser) % (vp.lebar + 180)) - 90 + ox
            cy = vp.top_bar_h + int(fy * tinggi_langit) + oy
            pygame.draw.ellipse(self.screen, config.WARNA_AWAN_BAYANG, (cx - lw // 2, cy - lh // 2 + 4, lw, lh))
            pygame.draw.ellipse(self.screen, config.WARNA_AWAN, (cx - lw // 2, cy - lh // 2, lw, lh))
            pygame.draw.ellipse(
                self.screen,
                config.WARNA_AWAN,
                (cx - lw // 4, cy - lh, int(lw * 0.56), int(lh * 1.15)),
            )

        # Garis tipis pita ketinggian suar + panah angin halus (memberi konteks fisik Modul 8)
        batas_kanan = (self.panel_angin_rect.left - 18) if self.panel_angin_terbuka else (vp.lebar - 28)
        for idx, y_m in enumerate(KETINGGIAN_SUAR):
            if y_m == 0.0:
                continue
            _, py = vp.ke_layar(0.0, y_m)
            py += oy
            if py < vp.top_bar_h + 14 or py > vp.garis_air_y - 18:
                continue
            terpilih = idx == state.indeks_suar
            terukur = y_m in state.data_angin_suar
            w_val = f_angin(y_m)

            # Garis ketinggian sangat halus pada kiri medan tempur
            warna_garis = (212, 168, 87) if terpilih else (206, 224, 236)
            for sx in range(vp.batas_x_kiri + 10, max(vp.batas_x_kiri + 12, batas_kanan), 26):
                pygame.draw.line(self.screen, warna_garis, (sx, py), (sx + 7, py), 1)

            # Label ketinggian kecil di tepi kiri langit (kontras di atas pill gelap tipis)
            tag_bg = config.WARNA_BRASS if terpilih else config.WARNA_PANEL
            tag_fg = config.WARNA_TEKS_GELAP if terpilih else config.WARNA_TEKS
            tag_txt = f"{y_m:.0f}m" + ("" if terukur else "?")
            surf = self.font_mono_kecil.render(tag_txt, True, tag_fg)
            r_tag = pygame.Rect(10, py - 9, surf.get_width() + 10, 18)
            pygame.draw.rect(self.screen, tag_bg, r_tag, border_radius=3)
            self.screen.blit(surf, (r_tag.x + 5, r_tag.y + 2))

            # Pita arus angin (bergerak pelan sesuai arah & besar w(y))
            if abs(w_val) >= 0.4:
                panjang = int(min(54, max(16, abs(w_val) * 3.0)))
                arah = 1 if w_val > 0 else -1
                rentang = max(240, batas_kanan - vp.batas_x_kiri - 80)
                for k in range(3):
                    fase = (k * (rentang / 3.0) + effects.waktu_dunia * w_val * 6.5) % rentang
                    sx = int(vp.batas_x_kiri + 40 + fase) + ox
                    ex = sx + arah * panjang
                    warna_pita = (232, 206, 134) if terpilih else (235, 244, 248)
                    pygame.draw.line(self.screen, warna_pita, (sx, py), (ex, py), 2 if terpilih else 1)
                    pygame.draw.line(self.screen, warna_pita, (ex, py), (ex - arah * 5, py - 3), 1)
                    pygame.draw.line(self.screen, warna_pita, (ex, py), (ex - arah * 5, py + 3), 1)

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
        y_bawah = vp.y_hud_bawah + 4
        titik_atas: list[tuple[int, int]] = []
        for x in range(-16, vp.lebar + 24, 14):
            wy = tinggi_ombak(float(x), effects.waktu_dunia, lapisan=lapisan, gerak_tenang=effects.gerak_tenang)
            titik_atas.append((x + ox, int(y_dasar + wy + oy)))
        poligon = [(vp.lebar + 24, y_bawah), (-16, y_bawah)] + titik_atas
        pygame.draw.polygon(self.screen, warna_isi, poligon)
        if len(titik_atas) >= 2:
            pygame.draw.lines(self.screen, warna_puncak, False, titik_atas, tebal_buih)

    def _gambar_ombak_belakang(self, effects: EffectsSystem, ox: int, oy: int) -> None:
        vp = self.vp
        # Lapisan 0: alun Selat Inggris di belakang kapal
        self._gambar_lapisan_ombak(
            vp.garis_air_y - 4,
            config.WARNA_LAUT_BELAKANG,
            (92, 134, 156),
            lapisan=0,
            effects=effects,
            ox=ox,
            oy=oy,
            tebal_buih=1,
        )
        # Lapisan 1: ombak utama tempat kapal berlayar & mengangguk
        self._gambar_lapisan_ombak(
            vp.garis_air_y + 1,
            config.WARNA_LAUT_ATAS,
            (166, 200, 216),
            lapisan=1,
            effects=effects,
            ox=ox,
            oy=oy,
            tebal_buih=2,
        )

    def _gambar_ombak_depan_dan_skala(self, effects: EffectsSystem, ox: int, oy: int) -> None:
        vp = self.vp
        # Lapisan 2: gelombang depan berbusa yang menutupi sebagian lunas kapal & memecah ke pantai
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
        # Lapisan dasar laut gelap di bawah gelombang depan
        y_dalam = vp.garis_air_y + 34 + oy
        if y_dalam < vp.y_hud_bawah:
            titik_dalam = []
            for x in range(-16, vp.lebar + 24, 22):
                wy = tinggi_ombak(float(x) + 45.0, effects.waktu_dunia, lapisan=0, gerak_tenang=effects.gerak_tenang) * 0.65
                titik_dalam.append((x + ox, int(y_dalam + wy)))
            poli_dalam = [(vp.lebar + 24, vp.y_hud_bawah + 4), (-16, vp.y_hud_bawah + 4)] + titik_dalam
            pygame.draw.polygon(self.screen, config.WARNA_LAUT_BAWAH, poli_dalam)

        # Garis riak buih mengalir ke arah pantai (kiri)
        for baris, offset_y in enumerate((22, 46)):
            py = vp.garis_air_y + offset_y + oy
            if py >= vp.y_hud_bawah - 10:
                continue
            for i in range(8):
                geser = 0.0 if effects.gerak_tenang else effects.waktu_dunia * (24.0 + baris * 10.0)
                x0 = int(((i * 190 + baris * 75 - geser) % (vp.lebar + 80)) - 40)
                pygame.draw.line(self.screen, (74, 118, 142), (x0, py), (x0 + 32, py), 1)

        # Penggaris jarak laut setiap 40 meter (lewati 0m dan 40m karena sudah ditandai P1 & Garis Pantai 40m)
        for jarak in range(80, 281, 40):
            px, py = vp.ke_layar(float(jarak), 0.0)
            px += ox
            py += oy
            if px > vp.lebar - 22:
                continue
            pygame.draw.line(self.screen, (176, 208, 224), (px, py + 12), (px, py + 19), 1)
            lbl = self.font_mono_kecil.render(f"{jarak}m", True, (218, 234, 244))
            self.screen.blit(lbl, (px - lbl.get_width() // 2, py + 20))

    def _gambar_histogram_mc(self, state: GameState, ox: int, oy: int) -> None:
        """Visualisasi sebaran titik jatuh Monte Carlo langsung di pita air (Modul 9)."""
        if state.fase != FASE_GILIRAN_PEMAIN:
            return
        mc = state.ambil_monte_carlo()
        target = state.target_aktif
        if mc is None or target is None or not mc.titik_jatuh:
            return

        vp = self.vp
        y_dasar = min(vp.y_hud_bawah - 22, vp.garis_air_y + 68) + oy
        tinggi_maks = min(34, max(20, y_dasar - (vp.garis_air_y + 24)))

        # Zona kena target [target.x - 10m, target.x + 10m]
        x_kiri_z = vp.ke_layar(target.x - config.RADIUS_KENA_KAPAL, 0.0)[0] + ox
        x_kanan_z = vp.ke_layar(target.x + config.RADIUS_KENA_KAPAL, 0.0)[0] + ox
        lebar_z = max(6, x_kanan_z - x_kiri_z)
        zona_surf = pygame.Surface((lebar_z, tinggi_maks + 10), pygame.SRCALPHA)
        zona_surf.fill((*config.WARNA_BRASS, 38))
        self.screen.blit(zona_surf, (x_kiri_z, y_dasar - tinggi_maks - 4))
        pygame.draw.line(self.screen, config.WARNA_BRASS, (x_kiri_z, y_dasar - tinggi_maks - 4), (x_kiri_z, y_dasar + 4), 1)
        pygame.draw.line(self.screen, config.WARNA_BRASS, (x_kanan_z, y_dasar - tinggi_maks - 4), (x_kanan_z, y_dasar + 4), 1)

        # Bin histogram 4 meter per batang agar akurat & rapi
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
            kena = abs(pusat_m - target.x) <= config.RADIUS_KENA_KAPAL
            warna = config.WARNA_BRASS if kena else (164, 206, 224)
            r_bar = pygame.Rect(px1, y_dasar - bh, bw, bh)
            pygame.draw.rect(self.screen, warna, r_bar, border_radius=1)
            if kena:
                # Penanda puncak khusus non-warna untuk bin kena (C-4)
                pygame.draw.line(self.screen, config.WARNA_TEKS, (r_bar.left, r_bar.top), (r_bar.right, r_bar.top), 2)

        # Label ringkas sebaran di kiri pita histogram (dijaga agar tidak menabrak garis konsol)
        label_mc = self.font_mono_kecil.render(
            f"Sebaran MC (N={mc.n_sampel}, kena={mc.n_kena})",
            True,
            config.WARNA_TEKS_REDUP,
        )
        lx = max(vp.batas_x_kiri + 12, min(vp.lebar - label_mc.get_width() - 16, x_kiri_z - 12))
        ly = min(vp.y_hud_bawah - label_mc.get_height() - 4, y_dasar + 3)
        self.screen.blit(label_mc, (lx, ly))

    def _gambar_benteng_dan_meriam(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
        effects: EffectsSystem,
        ox: int,
        oy: int,
    ) -> None:
        vp = self.vp
        y_air = vp.garis_air_y + oy
        x_pantai = vp.ke_layar(config.BATAS_PANTAI_KALAH_M, 0.0)[0] + ox
        y_bawah = vp.y_hud_bawah

        # Daratan pantai Normandy: tebing berumput -> pasir kering -> pasir basah pasang surut
        pygame.draw.polygon(
            self.screen,
            config.WARNA_PASIR_GELAP,
            [
                (0, y_air - 26),
                (x_pantai - 8, y_air - 2),
                (x_pantai + 26, y_bawah),
                (0, y_bawah),
            ],
        )
        pygame.draw.polygon(
            self.screen,
            config.WARNA_PASIR,
            [
                (0, y_air - 30),
                (x_pantai - 16, y_air - 8),
                (x_pantai + 6, y_air + 16),
                (0, y_air + 26),
            ],
        )
        # Buih ombak memecah naik-turun di garis pasir pantai Normandy
        geser_buih = 0.0 if effects.gerak_tenang else math.sin(effects.waktu_dunia * 2.4) * 5.0
        pygame.draw.line(
            self.screen,
            config.WARNA_BUIH,
            (int(x_pantai - 6 + geser_buih), y_air + 2),
            (int(x_pantai + 14 + geser_buih), y_air + 32),
            3,
        )

        # Bunker Beton Atlantic Wall + karung pasir di atas tebing
        x_p2 = vp.ke_layar(config.POSISI_MERIAM_M[1], 0.0)[0] + ox
        lebar_benteng = max(145, x_p2 + 30)
        # Rumput tebing atas di belakang bunker
        pygame.draw.polygon(
            self.screen,
            config.WARNA_RUMPUT_TEBING,
            [(0, y_air - 34), (lebar_benteng - 28, y_air - 30), (lebar_benteng - 12, y_air - 20), (0, y_air - 20)],
        )
        # Tembok beton miring khas bunker Normandy 1944
        poli_bunker = [
            (0, y_air - 24),
            (lebar_benteng - 6, y_air - 24),
            (lebar_benteng + 6, y_air + 4),
            (0, y_air + 4),
        ]
        pygame.draw.polygon(self.screen, config.WARNA_BENTENG, poli_bunker)
        pygame.draw.line(self.screen, config.WARNA_BENTENG_TERANG, (0, y_air - 24), (lebar_benteng - 6, y_air - 24), 2)
        pygame.draw.line(self.screen, config.WARNA_BENTENG_GELAP, (0, y_air + 4), (lebar_benteng + 6, y_air + 4), 2)
        # Celah pengintai (embrasure) bunker beton
        for ex in range(26, lebar_benteng - 24, 52):
            pygame.draw.rect(self.screen, config.WARNA_BENTENG_GELAP, (ex, y_air - 14, 22, 6), border_radius=1)
        # Karung pasir pelindung di bibir bunker kiri
        for sb in range(8, 56, 13):
            pygame.draw.ellipse(self.screen, config.WARNA_KARUNG_PASIR, (sb, y_air - 30, 14, 7))
            pygame.draw.ellipse(self.screen, config.WARNA_BENTENG_GELAP, (sb, y_air - 30, 14, 7), 1)

        # Rintangan pantai khas D-Day 1944: Czech Hedgehogs (besi silang anti-pendaratan) di pasir
        for hx_m in (14.0, 34.0, 39.0):
            hx, hy = vp.ke_layar(hx_m, 0.0)
            hx += ox
            hy = y_air + (2 if hx_m > 30.0 else 6)
            pygame.draw.line(self.screen, config.WARNA_BESI_MERIAM, (hx - 7, hy + 5), (hx + 7, hy - 8), 2)
            pygame.draw.line(self.screen, config.WARNA_BESI_MERIAM, (hx + 7, hy + 5), (hx - 7, hy - 8), 2)
            pygame.draw.line(self.screen, config.WARNA_BESI_TERANG, (hx, hy + 6), (hx, hy - 9), 2)

        # Tanda batas pendaratan 40 m (garis kalah jika kapal menyentuh rintangan pantai)
        pygame.draw.line(self.screen, config.WARNA_VERMILION, (x_pantai, y_air - 26), (x_pantai, y_air + 14), 2)
        pygame.draw.polygon(
            self.screen,
            config.WARNA_VERMILION,
            [(x_pantai, y_air - 26), (x_pantai + 14, y_air - 20), (x_pantai, y_air - 14)],
        )
        lbl_batas = self.font_ui_kecil.render("Pantai 40m", True, config.WARNA_TEKS)
        r_batas = pygame.Rect(x_pantai + 4, y_air + 18, lbl_batas.get_width() + 8, 17)
        pygame.draw.rect(self.screen, config.WARNA_PANEL, r_batas, border_radius=3)
        pygame.draw.rect(self.screen, config.WARNA_VERMILION, r_batas, 1, border_radius=3)
        self.screen.blit(lbl_batas, (r_batas.x + 4, r_batas.y + 1))

        # Dua pos meriam interaktif (klik langsung untuk pindah pos!)
        bisa_pindah = (
            state.fase == FASE_GILIRAN_PEMAIN
            and state.poin_aksi >= config.BIAYA_PINDAH_MERIAM
            and not self.ada_modal_terbuka
        )
        for idx, pos_x in enumerate(config.POSISI_MERIAM_M):
            px, py = vp.ke_layar(pos_x, 0.0)
            px += ox
            py += oy
            aktif = idx == state.indeks_pos_meriam
            pad_rect = pygame.Rect(px - 28, py - 34, 56, 48)
            hover = pad_rect.collidepoint(mouse_pos) and not aktif and bisa_pindah

            # Landasan beton & rel kuningan
            warna_rel = config.WARNA_BRASS if aktif else (config.WARNA_BRASS_TERANG if hover else config.WARNA_BENTENG_GELAP)
            pygame.draw.rect(self.screen, config.WARNA_BENTENG_GELAP, (px - 24, py - 18, 48, 14), border_radius=2)
            pygame.draw.rect(self.screen, warna_rel, (px - 26, py - 21, 52, 5), border_radius=2)

            lbl_pos = self.font_mono_kecil.render(f"P{idx + 1}", True, config.WARNA_TEKS_GELAP if aktif else config.WARNA_TEKS)
            r_p = pygame.Rect(px - 14, py + 12, 28, 17)
            pygame.draw.rect(self.screen, config.WARNA_BRASS if aktif else config.WARNA_PANEL, r_p, border_radius=3)
            self.screen.blit(lbl_pos, (r_p.centerx - lbl_pos.get_width() // 2, r_p.y + 2))

            if not aktif:
                self._daftar_interaktif(
                    f"pos_{idx}",
                    pad_rect,
                    aktif=bisa_pindah,
                    tooltip=f"Klik untuk memindahkan meriam ke Pos {idx + 1} (biaya 2 AP)",
                    fokus_bisa=False,
                )
                if hover:
                    pygame.draw.rect(self.screen, config.WARNA_BRASS_TERANG, pad_rect, 2, border_radius=4)

            if aktif:
                self._gambar_unit_meriam(px, py - 20, state.sudut_deg, effects.recoil_meriam, effects.flash_moncong)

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

        # 1. Kaki penahan belakang (split trail + spade) menancap di lantai bunker kiri
        trail = [
            (cx - 2, cy + 5),
            (cx - 34, cy + 12),
            (cx - 38, cy + 14),
            (cx - 32, cy + 16),
            (cx + 2, cy + 9),
        ]
        pygame.draw.polygon(self.screen, config.WARNA_HOWITZER_GELAP, trail)
        pygame.draw.line(self.screen, config.WARNA_HOWITZER_TERANG, (cx - 2, cy + 5), (cx - 34, cy + 12), 2)

        # 2. Silinder recoil bawah laras (recuperator) yang tetap kokoh saat laras mundur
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

        # 3. Laras panjang olive-drab yang meluncur mundur saat recoil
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

        # 4. Rem moncong berlubang ganda (double-baffle muzzle brake khas artileri Normandy)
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
        # Dua lubang baffle gelap pada rem moncong
        for fr in (0.35, 0.72):
            hx = int(mb_x1 + ux * (10.0 * fr))
            hy = int(mb_y1 + uy * (10.0 * fr))
            pygame.draw.circle(self.screen, (20, 26, 22), (hx, hy), 2)

        # 5. Kilatan tembakan singkat di depan muzzle brake (aman WCAG 2.3.1)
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

        # 6. Perisai baja miring (sloped armored gun shield) khas field gun Normandy
        perisai = [
            (cx - 8, cy - 22),
            (cx + 6, cy - 20),
            (cx + 14, cy + 7),
            (cx + 1, cy + 9),
        ]
        pygame.draw.polygon(self.screen, config.WARNA_HOWITZER_UTAMA, perisai)
        pygame.draw.line(self.screen, config.WARNA_HOWITZER_TERANG, (cx - 8, cy - 22), (cx + 1, cy + 9), 2)
        pygame.draw.polygon(self.screen, config.WARNA_HOWITZER_GELAP, perisai, 1)
        # Pelat aksen perunggu pada bagian depan perisai
        plakat = [(cx - 1, cy - 6), (cx + 5, cy - 5), (cx + 8, cy + 4), (cx + 2, cy + 4)]
        pygame.draw.polygon(self.screen, config.WARNA_PLAKAT_PERUNGGU, plakat)

        # 7. Roda artileri besar berban karet tebal dengan velg hijau zaitun
        wx, wy = cx - 7, cy + 5
        pygame.draw.circle(self.screen, config.WARNA_BAN_KARET, (wx, wy), 12)
        # Gerigi tapak ban di sekeliling roda
        for idx_t in range(10):
            ang = idx_t * (2.0 * math.pi / 10.0)
            tx = int(wx + math.cos(ang) * 12)
            ty = int(wy + math.sin(ang) * 12)
            pygame.draw.circle(self.screen, (52, 58, 60), (tx, ty), 2)
        pygame.draw.circle(self.screen, config.WARNA_HOWITZER_UTAMA, (wx, wy), 7)
        pygame.draw.circle(self.screen, config.WARNA_HOWITZER_TERANG, (wx, wy), 7, 1)
        pygame.draw.circle(self.screen, config.WARNA_HOWITZER_GELAP, (wx, wy), 3)

    def _arah_awal_lintasan(
        self,
        lintasan: list[tuple[float, float]],
    ) -> tuple[float, float, float]:
        """Titik awal (x0) dan vektor arah awal lintasan dunia."""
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
        """Posisi ujung laras di layar, mengikuti geometri _gambar_unit_meriam."""
        panjang = math.hypot(arah_x, arah_y) or 1.0
        ux = arah_x / panjang
        uy = -arah_y / panjang  # sumbu y layar ke bawah
        gx, gy = self.vp.ke_layar(x_awal_m, 0.0)
        # Pivot 20 px di atas landasan, pangkal laras 5 px di atas pivot, 44 px + rem moncong 10 px.
        return (gx + ux * 54.0, gy - 25.0 + uy * 54.0)

    def _offset_laras_layar(self, x0: float, arah_x: float, arah_y: float) -> tuple[float, float]:
        """Vektor geser layar dari titik awal dunia ke ujung laras (dihitung sekali per lintasan)."""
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
        """Titik lintasan ke layar: awal dijangkarkan ke ujung laras, akhir tetap di x jatuh simulasi."""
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

        # Jejak tembakan terakhir (putus-putus putih halus agar bisa dibandingkan dengan prediksi)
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
                if vp.top_bar_h <= p1[1] <= vp.garis_air_y + 4:
                    pygame.draw.line(self.screen, (238, 242, 244), p1, p2, 1)
            if state.x_jatuh_terakhir is not None:
                px_last, py_last = ke_layar(state.x_jatuh_terakhir, 0.0)
                px_last += ox
                py_last += oy
                pygame.draw.line(self.screen, (238, 242, 244), (px_last - 4, py_last - 4), (px_last + 4, py_last + 4), 2)
                pygame.draw.line(self.screen, (238, 242, 244), (px_last - 4, py_last + 4), (px_last + 4, py_last - 4), 2)

        if state.fase != FASE_GILIRAN_PEMAIN:
            return

        lintasan, x_pred, t_pred, y_puncak = state.ambil_info_prediksi()
        x0, ax, ay = self._arah_awal_lintasan(lintasan)
        dx_l, dy_l = self._offset_laras_layar(x0, ax, ay)
        n_lintasan = len(lintasan)
        pembagi = n_lintasan - 1
        # Kurva prediksi RK4 + Lagrange (garis putus-putus kuningan kontras dgn outline gelap)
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
            if 0 <= p1[0] <= vp.lebar and vp.top_bar_h <= p1[1] <= vp.garis_air_y:
                pygame.draw.line(self.screen, config.WARNA_PANEL, p1, p2, 4)
                pygame.draw.line(self.screen, config.WARNA_BRASS_TERANG, p1, p2, 2)

        # Penanda titik puncak lintasan (apex)
        if titik_puncak is not None and y_puncak > 12.0:
            x_pk, y_pk, frac_pk = titik_puncak
            apx, apy = ke_layar(x_pk, y_pk)
            sisa_pk = 1.0 - frac_pk
            apx += dx_l * sisa_pk + ox
            apy += dy_l * sisa_pk + oy
            if vp.top_bar_h + 18 < apy < vp.garis_air_y - 24 and 40 < apx < vp.lebar - 110:
                pygame.draw.circle(self.screen, config.WARNA_PANEL, (apx, apy), 5)
                pygame.draw.circle(self.screen, config.WARNA_BRASS_TERANG, (apx, apy), 3)
                lbl_ap = self.font_mono_kecil.render(f"y={y_puncak:.0f}m", True, config.WARNA_TEKS)
                r_ap = pygame.Rect(apx - lbl_ap.get_width() // 2 - 4, apy - 22, lbl_ap.get_width() + 8, 17)
                pygame.draw.rect(self.screen, config.WARNA_PANEL, r_ap, border_radius=3)
                self.screen.blit(lbl_ap, (r_ap.x + 4, r_ap.y + 2))

        # Penanda wajik titik jatuh prediksi di garis air
        px_pr, py_pr = vp.ke_layar(x_pred, 0.0)
        px_pr += ox
        py_pr += oy
        if 0 <= px_pr <= vp.lebar:
            wajik = [(px_pr, py_pr - 9), (px_pr + 7, py_pr), (px_pr, py_pr + 9), (px_pr - 7, py_pr)]
            pygame.draw.polygon(self.screen, config.WARNA_BRASS_TERANG, wajik)
            pygame.draw.polygon(self.screen, config.WARNA_PANEL, wajik, 2)

        # Vektor bidik langsung saat pengguna menyeret kursor di langit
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
                max(vp.top_bar_h + 8, mouse_pos[1] - 28),
                surf.get_width() + 12,
                22,
            )
            pygame.draw.rect(self.screen, config.WARNA_PANEL, r_b, border_radius=4)
            pygame.draw.rect(self.screen, config.WARNA_BRASS, r_b, 1, border_radius=4)
            self.screen.blit(surf, (r_b.x + 6, r_b.y + 4))

    @staticmethod
    def _rotasi_titik(
        cx: float,
        cy: float,
        titik: list[tuple[float, float]],
        sudut_rad: float,
    ) -> list[tuple[int, int]]:
        ca = math.cos(sudut_rad)
        sa = math.sin(sudut_rad)
        hasil: list[tuple[int, int]] = []
        for lx, ly in titik:
            rx = cx + lx * ca - ly * sa
            ry = cy + lx * sa + ly * ca
            hasil.append((int(round(rx)), int(round(ry))))
        return hasil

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
            px_base, py_base = vp.ke_layar(k.x_tampil, 0.0)
            # Posisi vertikal & sudut anggukan mengikuti profil ombak lapisan 1 secara real-time
            ombak_y = tinggi_ombak(float(px_base), effects.waktu_dunia, lapisan=1, gerak_tenang=effects.gerak_tenang)
            pitch = kemiringan_ombak_rad(float(px_base), effects.waktu_dunia, gerak_tenang=effects.gerak_tenang) * 0.75
            # Dorongan halus maju-mundur bersama alun gelombang yang menuju pantai
            alun_x = 0.0 if effects.gerak_tenang else math.cos(effects.waktu_dunia * 2.15 + k.id_kapal) * 2.0
            px = int(px_base + ox + alun_x)
            py = int(py_base + oy + ombak_y + 1)

            aktif = target is not None and k.id_kapal == target.id_kapal
            hit_rect = pygame.Rect(px - 42, py - 52, 84, 68)
            hover = hit_rect.collidepoint(mouse_pos) and bisa_pilih

            self._daftar_interaktif(
                f"kapal_{k.id_kapal}",
                hit_rect,
                aktif=bisa_pilih,
                tooltip=f"Klik untuk kunci target Monte Carlo pada Kapal K{k.id_kapal} (J{k.jenis}, jarak ke pantai {max(0.0, k.x - config.BATAS_PANTAI_KALAH_M):.0f}m)",
                fokus_bisa=False,
            )

            # Jejak buih buritan (kanan) & semburan haluan (kiri) menandakan kapal bergerak maju ke pantai
            panjang_wake = 54 if k.sedang_maju else 34
            pygame.draw.line(self.screen, config.WARNA_BUIH, (px + 28, py + 4), (px + 28 + panjang_wake, py + 6), 2)
            pygame.draw.line(self.screen, (176, 208, 222), (px + 24, py + 7), (px + 24 + int(panjang_wake * 0.8), py + 9), 1)
            # Buih pemecah gelombang di haluan kiri
            pygame.draw.polygon(
                self.screen,
                config.WARNA_BUIH,
                [(px - 36, py + 2), (px - 44, py - 4), (px - 30, py + 5)],
            )

            if k.jenis == 1:
                # Jenis 1: Kapal Pendarat Bersenjata / LST Normandy (alpha=0.005, lambat & berat)
                lambung = self._rotasi_titik(px, py, [(-35, -9), (32, -8), (26, 8), (-28, 8)], pitch)
                pygame.draw.polygon(self.screen, config.WARNA_KAPAL_1, lambung)
                # Ramp pendaratan baja di haluan kiri khas kapal pendarat D-Day
                ramp = self._rotasi_titik(px, py, [(-35, -14), (-31, -14), (-30, 5), (-35, 5)], pitch)
                pygame.draw.polygon(self.screen, config.WARNA_BESI_TERANG, ramp)
                dek = self._rotasi_titik(px, py, [(-32, -9), (32, -8)], pitch)
                pygame.draw.line(self.screen, config.WARNA_KAPAL_1_DEK, dek[0], dek[1], 2)
                # Anjungan belakang & cerobong asap
                anjungan = self._rotasi_titik(px, py, [(4, -22), (24, -22), (26, -8), (2, -8)], pitch)
                pygame.draw.polygon(self.screen, config.WARNA_KAPAL_1_DEK, anjungan)
                cerobong = self._rotasi_titik(px, py, [(10, -32), (17, -32), (17, -22), (10, -22)], pitch)
                pygame.draw.polygon(self.screen, config.WARNA_BESI_MERIAM, cerobong)
                pita_c = self._rotasi_titik(px, py, [(10, -29), (17, -29), (17, -26), (10, -26)], pitch)
                pygame.draw.polygon(self.screen, config.WARNA_BRASS, pita_c)
            else:
                # Jenis 2: Destroyer / Korvet Pengawal Agresif (alpha=0.03, cepat menyesuaikan sudut)
                lambung = self._rotasi_titik(px, py, [(-40, -8), (35, -7), (27, 7), (-28, 7)], pitch)
                pygame.draw.polygon(self.screen, config.WARNA_KAPAL_2, lambung)
                dek = self._rotasi_titik(px, py, [(-40, -8), (35, -7)], pitch)
                pygame.draw.line(self.screen, config.WARNA_KAPAL_2_DEK, dek[0], dek[1], 2)
                anjungan = self._rotasi_titik(px, py, [(-12, -8), (20, -8), (14, -22), (-6, -22)], pitch)
                pygame.draw.polygon(self.screen, config.WARNA_KAPAL_2_DEK, anjungan)
                tiang = self._rotasi_titik(px, py, [(4, -22), (4, -36)], pitch)
                pygame.draw.line(self.screen, config.WARNA_TEKS, tiang[0], tiang[1], 2)
                palang = self._rotasi_titik(px, py, [(-2, -30), (10, -30)], pitch)
                pygame.draw.line(self.screen, config.WARNA_TEKS, palang[0], palang[1], 1)

            # Turet meriam kapal menghadap bunker pantai (kiri)
            t_pos = self._rotasi_titik(px, py, [(-16, -13)], pitch)[0]
            pygame.draw.circle(self.screen, config.WARNA_BESI_MERIAM, t_pos, 5)
            sudut_laras = k.sudut_rad - pitch
            ux = t_pos[0] - int(math.cos(sudut_laras) * 22)
            uy = t_pos[1] - int(math.sin(sudut_laras) * 22)
            pygame.draw.line(self.screen, config.WARNA_BESI_MERIAM, t_pos, (ux, uy), 4)

            # Siku pembidik kuningan pada target aktif (atau highlight hover)
            if aktif or hover:
                warna_b = config.WARNA_BRASS_TERANG if aktif else config.WARNA_TEKS
                tebal = 2 if aktif else 1
                bx1, by1, bx2, by2 = px - 42, py - 44, px + 42, py + 12
                s = 9
                for cx, cy, dx, dy in [
                    (bx1, by1, s, s),
                    (bx2, by1, -s, s),
                    (bx1, by2, s, -s),
                    (bx2, by2, -s, -s),
                ]:
                    pygame.draw.line(self.screen, warna_b, (cx, cy), (cx + dx, cy), tebal)
                    pygame.draw.line(self.screen, warna_b, (cx, cy), (cx, cy + dy), tebal)

            # Pelat status ringkas di atas kapal (HP + jarak ke pantai + peringatan terkunci/dekat pantai)
            jarak_pantai = max(0.0, k.x - config.BATAS_PANTAI_KALAH_M)
            dekat_pantai = jarak_pantai <= 48.0
            rasio_hp = k.hp / k.hp_maks
            pelat_w = 104
            ada_alert = k.terkunci_bahaya or dekat_pantai
            pelat_h = 48 if ada_alert else 34
            pelat_x = max(8, min(vp.lebar - pelat_w - 8, px - pelat_w // 2))
            pelat_y = py_base + oy - (44 if vp.tinggi < 680 else 56) - pelat_h
            r_pelat = pygame.Rect(pelat_x, pelat_y, pelat_w, pelat_h)
            pygame.draw.rect(self.screen, config.WARNA_PANEL, r_pelat, border_radius=4)
            pygame.draw.rect(
                self.screen,
                config.WARNA_BAHAYA if dekat_pantai else (config.WARNA_BRASS if aktif else config.WARNA_PANEL_GARIS),
                r_pelat,
                2 if (aktif or dekat_pantai) else 1,
                border_radius=4,
            )

            judul_k = self.font_mono_kecil.render(
                f"K{k.id_kapal} J{k.jenis} {jarak_pantai:.0f}m",
                True,
                config.WARNA_TEKS,
            )
            self.screen.blit(judul_k, (r_pelat.x + 6, r_pelat.y + 4))

            # Bar HP
            r_hp_bg = pygame.Rect(r_pelat.x + 6, r_pelat.y + 20, pelat_w - 12, 8)
            pygame.draw.rect(self.screen, config.WARNA_PANEL_GELAP, r_hp_bg, border_radius=2)
            warna_hp = config.WARNA_AKSEN if rasio_hp > 0.5 else config.WARNA_VERMILION
            pygame.draw.rect(self.screen, warna_hp, (r_hp_bg.x, r_hp_bg.y, int(r_hp_bg.w * rasio_hp), r_hp_bg.h), border_radius=2)

            if ada_alert:
                tri = [(r_pelat.x + 11, r_pelat.y + 33), (r_pelat.x + 6, r_pelat.y + 42), (r_pelat.x + 16, r_pelat.y + 42)]
                pygame.draw.polygon(self.screen, config.WARNA_BAHAYA, tri)
                teks_alert = "DEKAT PANTAI" if dekat_pantai else f"TERKUNCI {math.degrees(k.sudut_rad):.0f}d"
                lbl_w = self.font_ui_kecil.render(teks_alert, True, config.WARNA_BAHAYA)
                self.screen.blit(lbl_w, (r_pelat.x + 20, r_pelat.y + 31))

    def _gambar_animasi_proyektil(
        self,
        state: GameState,
        effects: EffectsSystem,
        ox: int,
        oy: int,
    ) -> None:
        vp = self.vp

        if state.animasi_peluru is not None:
            pel = state.animasi_peluru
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
                frac_now = indeks_now / (n_pel - 1)
                px, py = self._ke_layar_titik(x0, ax, ay, xm, ym, frac_now)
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
            # Parasut kecil & bola suar kuningan
            if suar.progres_naik >= 0.95:
                pygame.draw.arc(self.screen, config.WARNA_TEKS, pygame.Rect(px - 10, py - 18, 20, 14), 0.0, math.pi, 2)
                pygame.draw.line(self.screen, config.WARNA_TEKS, (px - 9, py - 11), (px, py), 1)
                pygame.draw.line(self.screen, config.WARNA_TEKS, (px + 9, py - 11), (px, py), 1)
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
    # Panel Plotter Angin Lagrange (Modul 8)
    # ------------------------------------------------------------------
    def _gambar_panel_angin_lagrange(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
    ) -> None:
        vp = self.vp
        if not self.panel_angin_terbuka:
            r_buka = pygame.Rect(vp.lebar - 164, vp.top_bar_h + 12, 150, 36)
            self.panel_angin_rect = r_buka
            self._gambar_tombol(
                "toggle_angin",
                r_buka,
                "Grafik Angin (+)",
                True,
                mouse_pos,
                tooltip="Buka grafik profil angin Lagrange dan pemilih ketinggian suar",
                gaya="sekunder",
            )
            return

        kompak = vp.tinggi < 680 or vp.lebar < 1120
        pw = 248 if kompak else 286
        baris_h = 20 if kompak else 28
        gap_baris = 2 if kompak else 3
        graf_h = 5 * baris_h + 4 * gap_baris
        extra_warn = (20 if kompak else 24) if state.data_angin_lama else 0
        ph = (34 if kompak else 38) + extra_warn + graf_h + (22 if kompak else 26)
        px = vp.lebar - pw - 14
        py = vp.top_bar_h + (6 if kompak else 10)
        panel = pygame.Rect(px, py, pw, ph)
        self.panel_angin_rect = panel

        # Permukaan semi-solid berbingkai kuningan agar tetap terbaca 100% di atas langit
        bg = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(bg, (*config.WARNA_PANEL, 238), bg.get_rect(), border_radius=6)
        self.screen.blit(bg, (px, py))
        warna_border = config.WARNA_BAHAYA if state.data_angin_lama else config.WARNA_PANEL_GARIS_BRASS
        pygame.draw.rect(self.screen, warna_border, panel, 2 if state.data_angin_lama else 1, border_radius=6)

        # Header panel
        judul = self.font_ui.render("Profil Angin Lagrange", True, config.WARNA_BRASS)
        self.screen.blit(judul, (px + 12, py + 8))

        r_min = pygame.Rect(px + pw - 34, py + 6, 26, 24)
        self._gambar_tombol(
            "toggle_angin",
            r_min,
            "-",
            True,
            mouse_pos,
            tooltip="Sembunyikan sementara panel profil angin",
            gaya="kecil",
        )

        # Peringatan angin berubah (kontras terverifikasi 10.47:1, ikon + teks)
        y_konten = py + 32
        if state.data_angin_lama:
            r_warn = pygame.Rect(px + 10, y_konten, pw - 20, 21)
            pygame.draw.rect(self.screen, (77, 30, 27), r_warn, border_radius=3)
            pygame.draw.rect(self.screen, config.WARNA_BAHAYA, r_warn, 1, border_radius=3)
            t_w = self.font_ui_kecil.render("! Angin berubah. Ukur ulang dgn Suar.", True, (255, 215, 208))
            self.screen.blit(t_w, (r_warn.x + 8, r_warn.y + 2))
            y_konten += 24

        # Kiri: grafik kurva polinom Lagrange w(y) untuk y in [0..160]
        graf_w = 82 if kompak else 104
        r_graf = pygame.Rect(px + 12, y_konten + 4, graf_w, graf_h)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GELAP, r_graf, border_radius=4)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GARIS, r_graf, 1, border_radius=4)

        # Sumbu nol vertikal
        x_nol = r_graf.centerx
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (x_nol, r_graf.top + 6), (x_nol, r_graf.bottom - 18), 1)
        lbl_arah = self.font_mono_kecil.render("<P 0 L>", True, config.WARNA_TEKS_REDUP)
        self.screen.blit(lbl_arah, (r_graf.centerx - lbl_arah.get_width() // 2, r_graf.bottom - 16))

        f_angin = state.fungsi_angin_prediksi
        w_maks_skala = 22.0
        titik_kurva = []
        for langkah in range(0, 33):
            y_m = 160.0 * (langkah / 32.0)
            w_val = max(-w_maks_skala, min(w_maks_skala, f_angin(y_m)))
            gx = x_nol + int((w_val / w_maks_skala) * (graf_w * 0.42))
            gy = (r_graf.bottom - 20) - int((y_m / 160.0) * (graf_h - 28))
            titik_kurva.append((gx, gy))
        if len(titik_kurva) >= 2:
            pygame.draw.lines(self.screen, config.WARNA_AKSEN, False, titik_kurva, 2)

        # Titik ukur aktual pada kurva
        for y_m, w_val in state.data_angin_suar.items():
            w_clamp = max(-w_maks_skala, min(w_maks_skala, w_val))
            gx = x_nol + int((w_clamp / w_maks_skala) * (graf_w * 0.42))
            gy = (r_graf.bottom - 20) - int((y_m / 160.0) * (graf_h - 28))
            pygame.draw.circle(self.screen, config.WARNA_BRASS_TERANG, (gx, gy), 4)

        # Kanan: 5 baris ketinggian klikable (urut 160m ke 0m sesuai ketinggian grafik)
        rx = r_graf.right + 8
        rw = panel.right - rx - 10
        bisa_pilih = state.fase == FASE_GILIRAN_PEMAIN and not self.ada_modal_terbuka
        for urutan, idx in enumerate(reversed(range(len(KETINGGIAN_SUAR)))):
            y_m = KETINGGIAN_SUAR[idx]
            ry = y_konten + 4 + urutan * (baris_h + gap_baris)
            r_row = pygame.Rect(rx, ry, rw, baris_h)
            terpilih = idx == state.indeks_suar
            hover = r_row.collidepoint(mouse_pos) and bisa_pilih
            val = state.data_angin_suar.get(y_m)

            bg_row = (
                config.WARNA_BRASS
                if terpilih
                else (config.WARNA_TOMBOL_HOVER if hover else config.WARNA_PANEL_KARTU)
            )
            fg_row = config.WARNA_TEKS_GELAP if terpilih else config.WARNA_TEKS
            pygame.draw.rect(self.screen, bg_row, r_row, border_radius=4)
            if terpilih:
                pygame.draw.rect(self.screen, config.WARNA_BRASS_TERANG, r_row, 1, border_radius=4)

            # Indikator titik ukur (solid jika terukur, cincin kosong jika belum)
            cx_dot = r_row.x + 11
            cy_dot = r_row.centery
            if val is not None:
                pygame.draw.circle(self.screen, fg_row if terpilih else config.WARNA_BRASS, (cx_dot, cy_dot), 4)
            else:
                pygame.draw.circle(self.screen, fg_row if terpilih else config.WARNA_TEKS_REDUP, (cx_dot, cy_dot), 4, 1)

            isi = f"{val:+5.1f}" if val is not None else "  ---"
            txt = self.font_mono_kecil.render(f"{y_m:3.0f}m {isi}", True, fg_row)
            self.screen.blit(txt, (r_row.x + 21, r_row.centery - txt.get_height() // 2))

            self._daftar_interaktif(
                f"suar_alt_{idx}",
                r_row,
                aktif=bisa_pilih,
                tooltip=f"Klik untuk pilih tinggi suar {y_m:.0f} m (klik dua kali untuk langsung meluncurkan suar)",
                fokus_bisa=False,
            )

        # Catatan kecil di dasar panel
        n_ukur = len(state.data_angin_suar)
        ket = self.font_ui_kecil.render(f"{n_ukur}/5 titik terukur · klik tinggi suar", True, config.WARNA_TEKS_REDUP)
        self.screen.blit(ket, (px + 12, panel.bottom - 22))

    def _gambar_banner_gelombang(self, teks: str, waktu_sisa: float) -> None:
        vp = self.vp
        alpha = int(235 * min(1.0, waktu_sisa * 1.4))
        # Salin karena set_alpha di bawah mengubah surface; surface font di-cache dan dipakai ulang.
        surf_t = self.font_judul.render(teks, True, config.WARNA_BRASS_TERANG).copy()
        bw = surf_t.get_width() + 40
        bh = surf_t.get_height() + 18
        bx = (vp.lebar - bw) // 2
        by = vp.top_bar_h + 18
        box = pygame.Surface((bw, bh), pygame.SRCALPHA)
        pygame.draw.rect(box, (*config.WARNA_PANEL, alpha), box.get_rect(), border_radius=6)
        pygame.draw.rect(box, (*config.WARNA_BRASS, alpha), box.get_rect(), 2, border_radius=6)
        surf_t.set_alpha(alpha)
        box.blit(surf_t, (20, 9))
        self.screen.blit(box, (bx, by))

    # ------------------------------------------------------------------
    # Bilah Taktis Atas
    # ------------------------------------------------------------------
    def _gambar_top_bar(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
        gerak_tenang: bool,
        suara_aktif: bool,
    ) -> None:
        vp = self.vp
        bar = pygame.Rect(0, 0, vp.lebar, vp.top_bar_h)
        pygame.draw.rect(self.screen, config.WARNA_PANEL, bar)
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS_BRASS, (0, vp.top_bar_h - 1), (vp.lebar, vp.top_bar_h - 1), 2)

        x = 14
        # Identitas Gelombang (Tanpa Batas) atau Level (Kampanye 3 Level)
        if state.mode_endless:
            judul_lvl = f"GELOMBANG {state.gelombang}"
            sub_lvl = f"Laju {state.faktor_laju:.1f}x · Angin: {state.sisa_giliran_angin} glr"
        else:
            judul_lvl = f"{state.nama_level.upper()} / {state.total_level}"
            sub_lvl = f"Giliran {state.giliran} · Angin: {state.sisa_giliran_angin} glr"
        lvl_txt = self.font_ui_besar.render(judul_lvl, True, config.WARNA_BRASS)
        self.screen.blit(lvl_txt, (x, 10))
        sub_txt = self.font_mono_kecil.render(
            sub_lvl,
            True,
            config.WARNA_BAHAYA if state.data_angin_lama else config.WARNA_TEKS_REDUP,
        )
        self.screen.blit(sub_txt, (x, 32))
        x += max(lvl_txt.get_width(), sub_txt.get_width()) + 18

        # Pemisah vertikal
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (x, 10), (x, vp.top_bar_h - 10), 1)
        x += 14

        # Skor & Rekor gaya Chrome Dino pada mode Tanpa Batas
        if state.mode_endless:
            lbl_s = self.font_mono_kecil.render(f"HI {state.rekor_tertinggi:05d}", True, config.WARNA_TEKS_REDUP)
            val_s = self.font_mono.render(f"{state.skor:05d}", True, config.WARNA_BRASS_TERANG)
            self.screen.blit(lbl_s, (x, 9))
            self.screen.blit(val_s, (x, 28))
            x += max(lbl_s.get_width(), val_s.get_width()) + 16
            pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (x, 10), (x, vp.top_bar_h - 10), 1)
            x += 14

        # Ketahanan Benteng (bar + angka nyata)
        lbl_b = self.font_ui_kecil.render("BENTENG", True, config.WARNA_TEKS_REDUP)
        val_b = self.font_mono.render(f"{state.ketahanan_benteng}/{config.KETAHANAN_BENTENG_MAKS}", True, config.WARNA_TEKS)
        self.screen.blit(lbl_b, (x, 8))
        self.screen.blit(val_b, (x + 60, 6))
        bw = 122 if vp.lebar >= 1180 else 96
        r_bbg = pygame.Rect(x, 30, bw, 12)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GELAP, r_bbg, border_radius=3)
        rasio_b = state.ketahanan_benteng / config.KETAHANAN_BENTENG_MAKS
        warna_b = config.WARNA_AKSEN if rasio_b > 0.5 else (config.WARNA_BRASS if rasio_b > 0.25 else config.WARNA_VERMILION)
        pygame.draw.rect(self.screen, warna_b, (r_bbg.x, r_bbg.y, int(r_bbg.w * rasio_b), r_bbg.h), border_radius=3)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GARIS, r_bbg, 1, border_radius=3)
        x += bw + 16

        # Pemisah
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (x, 10), (x, vp.top_bar_h - 10), 1)
        x += 14

        # Token Poin Aksi (4 selongsong kuningan taktil)
        lbl_ap = self.font_ui_kecil.render(f"POIN AKSI ({state.poin_aksi}/{config.POIN_AKSI_MAKS})", True, config.WARNA_TEKS_REDUP)
        self.screen.blit(lbl_ap, (x, 8))
        for i in range(config.POIN_AKSI_MAKS):
            sx = x + i * 24
            sy = 27
            terisi = i < state.poin_aksi
            r_shell = pygame.Rect(sx, sy, 18, 17)
            pygame.draw.rect(
                self.screen,
                config.WARNA_BRASS if terisi else config.WARNA_PANEL_GELAP,
                r_shell,
                border_radius=3,
            )
            pygame.draw.rect(
                self.screen,
                config.WARNA_BRASS_TERANG if terisi else config.WARNA_PANEL_GARIS,
                r_shell,
                1,
                border_radius=3,
            )
        x += 108

        # Status fase aktif (hanya ditampilkan jika ruang cukup)
        if state.fase == FASE_GILIRAN_PEMAIN:
            fase_txt = "GILIRAN PEMAIN" if state.poin_aksi > 0 else "AP HABIS · AKHIRI GILIRAN"
            fase_col = config.WARNA_AKSEN if state.poin_aksi > 0 else config.WARNA_BRASS_TERANG
        elif state.fase == FASE_ANIMASI_PEMAIN:
            fase_txt = "PELURU MELUNCUR"
            fase_col = config.WARNA_BRASS_TERANG
        elif state.fase == FASE_ANIMASI_KAPAL:
            id_k = state.animasi_peluru.id_kapal if state.animasi_peluru else ""
            fase_txt = f"KAPAL K{id_k} MENEMBAK"
            fase_col = config.WARNA_BAHAYA
        else:
            fase_txt = state.fase.replace("_", " ")
            fase_col = config.WARNA_BRASS

        # Tombol utilitas kanan (Info Numerik, Mode Gerak, Suara, Ulang)
        kompak_bar = vp.lebar < 1100
        tombol_kanan = [
            ("ulang", "Ulang [R]", "Ulang permainan dari Level 1"),
            ("suara", "Suara: On" if suara_aktif else "Suara: Off", "Nyalakan atau matikan efek suara artileri"),
            ("gerak", "Tenang" if (kompak_bar and gerak_tenang) else ("Gerak: Tenang" if gerak_tenang else ("Gerak" if kompak_bar else "Gerak: Penuh")), "Aktifkan mode gerak tenang tanpa guncangan dan partikel"),
            ("inspector", "Numerik [I]" if kompak_bar else "Info Numerik [I]", "Buka rincian rumus 4 modul numerik dan panduan kontrol"),
        ]
        rx = vp.lebar - 12
        for aksi, label, tip in tombol_kanan:
            surf = self.font_ui.render(label, True, config.WARNA_TEKS)
            tw = max(76, surf.get_width() + 24)
            rx -= tw
            r_btn = pygame.Rect(rx, 6, tw, 44)
            aktif_toggle = (aksi == "inspector" and self.tampil_inspector) or (aksi == "gerak" and gerak_tenang)
            self._gambar_tombol(
                aksi,
                r_btn,
                label,
                True,
                mouse_pos,
                tooltip=tip,
                gaya="brass_outline" if aktif_toggle else "sekunder",
            )
            rx -= 8

        # Gambar pill status fase jika tidak menabrak tombol utilitas kanan
        surf_f = self.font_ui_kecil.render(fase_txt, True, fase_col)
        fw = surf_f.get_width() + 18
        if x + fw + 12 < rx:
            r_f = pygame.Rect(x, 14, fw, 28)
            pygame.draw.rect(self.screen, config.WARNA_PANEL_KARTU, r_f, border_radius=4)
            pygame.draw.rect(self.screen, fase_col, r_f, 1, border_radius=4)
            self.screen.blit(surf_f, (r_f.x + 9, r_f.centery - surf_f.get_height() // 2))

    # ------------------------------------------------------------------
    # Konsol Fire-Control Bawah
    # ------------------------------------------------------------------
    def _gambar_konsol_bawah(
        self,
        state: GameState,
        mouse_pos: tuple[int, int],
    ) -> None:
        vp = self.vp
        y0 = vp.y_hud_bawah
        desk = pygame.Rect(0, y0, vp.lebar, vp.hud_bawah_h)
        pygame.draw.rect(self.screen, config.WARNA_PANEL, desk)
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS_BRASS, (0, y0), (vp.lebar, y0), 2)

        pad = 14
        gap = 12
        tinggi_zona = vp.hud_bawah_h - 42  # Sisakan 28px untuk bilah log bawah
        lebar_isi = vp.lebar - pad * 2 - gap * 2

        w_bidik = int(lebar_isi * 0.36)
        w_mc = int(lebar_isi * 0.28)
        w_aksi = lebar_isi - w_bidik - w_mc

        r_bidik = pygame.Rect(pad, y0 + 10, w_bidik, tinggi_zona)
        r_mc = pygame.Rect(r_bidik.right + gap, y0 + 10, w_mc, tinggi_zona)
        r_aksi = pygame.Rect(r_mc.right + gap, y0 + 10, w_aksi, tinggi_zona)

        self._gambar_zona_bidik(state, r_bidik, mouse_pos)
        self._gambar_zona_mc(state, r_mc, mouse_pos)
        self._gambar_zona_aksi(state, r_aksi, mouse_pos)

        # Bilah log singkat + tooltip di dasar konsol
        r_log = pygame.Rect(0, vp.tinggi - 26, vp.lebar, 26)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GELAP, r_log)
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (0, r_log.top), (vp.lebar, r_log.top), 1)
        teks_bawah = self.tooltip_aktif if self.tooltip_aktif else (
            " | ".join(state.log.baris[-2:]) if state.log.baris else "Seret di langit untuk membidik langsung."
        )
        warna_bawah = config.WARNA_BRASS_TERANG if self.tooltip_aktif else config.WARNA_TEKS_REDUP
        surf_log = self.font_ui_kecil.render(teks_bawah, True, warna_bawah)
        self.screen.blit(surf_log, (pad, r_log.centery - surf_log.get_height() // 2))

        petunjuk_kanan = self.font_ui_kecil.render("Seret langit: Bidik · Klik kapal: Target · I: Info Numerik", True, config.WARNA_TEKS_REDUP)
        if pad + surf_log.get_width() + 24 < vp.lebar - petunjuk_kanan.get_width() - pad:
            self.screen.blit(petunjuk_kanan, (vp.lebar - petunjuk_kanan.get_width() - pad, r_log.centery - petunjuk_kanan.get_height() // 2))

    def _gambar_zona_bidik(
        self,
        state: GameState,
        rect: pygame.Rect,
        mouse_pos: tuple[int, int],
    ) -> None:
        pygame.draw.rect(self.screen, config.WARNA_PANEL_KARTU, rect, border_radius=6)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GARIS, rect, 1, border_radius=6)

        judul = self.font_ui.render("Bidikan Balistik (RK4)", True, config.WARNA_BRASS)
        self.screen.blit(judul, (rect.x + 12, rect.y + 8))

        _, x_pred, t_pred, _ = state.ambil_info_prediksi()
        meta = self.font_mono_kecil.render(f"x={x_pred:.1f}m · t={t_pred:.2f}s", True, config.WARNA_AKSEN)
        self.screen.blit(meta, (rect.right - meta.get_width() - 12, rect.y + 10))

        aktif = state.fase == FASE_GILIRAN_PEMAIN and not self.ada_modal_terbuka

        # Baris 1: Sudut elevasi
        self.slider_sudut_rect = self._gambar_baris_slider(
            rect=pygame.Rect(rect.x + 12, rect.y + 34, rect.w - 24, 42),
            label="Sudut",
            nilai_teks=f"{state.sudut_deg:4.1f} deg",
            nilai=state.sudut_deg,
            v_min=config.SUDUT_MIN_DEG,
            v_max=config.SUDUT_MAKS_DEG,
            aksi_min="sudut_kurang",
            aksi_plus="sudut_tambah",
            aktif=aktif,
            mouse_pos=mouse_pos,
        )

        # Baris 2: Kecepatan awal v0
        self.slider_v0_rect = self._gambar_baris_slider(
            rect=pygame.Rect(rect.x + 12, rect.y + 84, rect.w - 24, 42),
            label="Kecepatan",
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

        y_ctrl = rect.y + 16
        r_min = pygame.Rect(rect.x, y_ctrl, 34, 28)
        r_plus = pygame.Rect(rect.right - 34, y_ctrl, 34, 28)
        self._gambar_tombol(aksi_min, r_min, "-", aktif, mouse_pos, tooltip=f"Kurangi {label.lower()}", gaya="kecil")
        self._gambar_tombol(aksi_plus, r_plus, "+", aktif, mouse_pos, tooltip=f"Tambah {label.lower()}", gaya="kecil")

        track = pygame.Rect(r_min.right + 10, y_ctrl + 10, max(40, r_plus.left - r_min.right - 20), 8)
        hit_track = pygame.Rect(track.x - 4, y_ctrl - 2, track.w + 8, 32)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GELAP, track, border_radius=4)
        rasio = (nilai - v_min) / max(1e-6, v_max - v_min)
        isi_w = int(track.w * rasio)
        pygame.draw.rect(
            self.screen,
            config.WARNA_BRASS if aktif else config.WARNA_PANEL_GARIS,
            (track.x, track.y, isi_w, track.h),
            border_radius=4,
        )
        tx = track.x + isi_w
        ty = track.centery
        hover = hit_track.collidepoint(mouse_pos) and aktif
        pygame.draw.circle(self.screen, config.WARNA_PANEL, (tx, ty), 9)
        pygame.draw.circle(
            self.screen,
            config.WARNA_BRASS_TERANG if hover else config.WARNA_BRASS,
            (tx, ty),
            7,
        )
        return hit_track

    def _gambar_zona_mc(
        self,
        state: GameState,
        rect: pygame.Rect,
        mouse_pos: tuple[int, int],
    ) -> None:
        pygame.draw.rect(self.screen, config.WARNA_PANEL_KARTU, rect, border_radius=6)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GARIS, rect, 1, border_radius=6)

        judul = self.font_ui.render("Peluang Kena (Monte Carlo)", True, config.WARNA_BRASS)
        self.screen.blit(judul, (rect.x + 12, rect.y + 8))

        mc = state.ambil_monte_carlo()
        target = state.target_aktif
        if mc is not None and target is not None:
            pct = mc.peluang * 100.0
            se_pct = mc.se * 100.0
            warna_p = config.WARNA_AKSEN if pct >= 50.0 else (config.WARNA_BRASS_TERANG if pct >= 25.0 else config.WARNA_BAHAYA)
            s_pct = self.font_mono_besar.render(f"{pct:5.1f}%", True, warna_p)
            self.screen.blit(s_pct, (rect.x + 12, rect.y + 32))

            s_se = self.font_mono_kecil.render(f"+/- {se_pct:.1f}%  (N={mc.n_sampel})", True, config.WARNA_TEKS_REDUP)
            self.screen.blit(s_se, (rect.x + 16 + s_pct.get_width(), rect.y + 39))

            s_tgt = self.font_ui_kecil.render(
                f"Target: Kapal K{target.id_kapal} (J{target.jenis}) · jarak {abs(target.x - state.x_meriam):.0f} m",
                True,
                config.WARNA_TEKS,
            )
            self.screen.blit(s_tgt, (rect.x + 12, rect.y + 62))
        else:
            kosong = self.font_ui_reg.render("Tidak ada kapal target aktif.", True, config.WARNA_TEKS_REDUP)
            self.screen.blit(kosong, (rect.x + 12, rect.y + 42))

        # Dua tombol di dasar zona Monte Carlo
        y_btn = rect.bottom - 50
        bw = (rect.w - 30) // 2
        bisa_target = state.fase == FASE_GILIRAN_PEMAIN and len(state.kapal_hidup) > 1 and not self.ada_modal_terbuka
        self._gambar_tombol(
            "target",
            pygame.Rect(rect.x + 12, y_btn, bw, 44),
            "Ganti Target",
            bisa_target,
            mouse_pos,
            tooltip="Pindahkan kunci target Monte Carlo ke kapal berikutnya (Tab)",
            gaya="sekunder",
        )

        belum_maks = state.indeks_sampel_mc < len(config.TINGKAT_SAMPEL_MC) - 1
        bisa_sampel = (
            state.fase == FASE_GILIRAN_PEMAIN
            and state.poin_aksi >= config.BIAYA_TAMBAH_SAMPEL
            and belum_maks
            and not self.ada_modal_terbuka
        )
        if belum_maks:
            n_berikut = config.TINGKAT_SAMPEL_MC[state.indeks_sampel_mc + 1]
            lbl_s = f"N->{n_berikut} (1 AP)"
        else:
            lbl_s = "Sampel Maks"
        self._gambar_tombol(
            "sampel",
            pygame.Rect(rect.x + 18 + bw, y_btn, bw, 44),
            lbl_s,
            bisa_sampel,
            mouse_pos,
            tooltip="Naikkan jumlah sampel Monte Carlo untuk memperkecil galat baku SE (1 AP, tombol M)",
            gaya="sekunder",
        )

    def _gambar_zona_aksi(
        self,
        state: GameState,
        rect: pygame.Rect,
        mouse_pos: tuple[int, int],
    ) -> None:
        pygame.draw.rect(self.screen, config.WARNA_PANEL_KARTU, rect, border_radius=6)
        pygame.draw.rect(self.screen, config.WARNA_PANEL_GARIS, rect, 1, border_radius=6)

        judul = self.font_ui.render("Perintah Meriam", True, config.WARNA_BRASS)
        self.screen.blit(judul, (rect.x + 12, rect.y + 8))

        pos_txt = self.font_mono_kecil.render(f"Pos P{state.indeks_pos_meriam + 1} ({state.x_meriam:.0f}m)", True, config.WARNA_TEKS_REDUP)
        self.screen.blit(pos_txt, (rect.right - pos_txt.get_width() - 12, rect.y + 10))

        giliran_aktif = state.fase == FASE_GILIRAN_PEMAIN and not self.ada_modal_terbuka
        gap = 8
        bw = (rect.w - 24 - gap) // 2
        bh = 44
        y1 = rect.y + 32
        y2 = y1 + bh + 8

        # 1. Tombol Utama Signal Vermilion: TEMBAK MERIAM
        bisa_tembak = giliran_aktif and state.poin_aksi >= config.BIAYA_TEMBAK
        self._gambar_tombol(
            "tembak",
            pygame.Rect(rect.x + 12, y1, bw, bh),
            "TEMBAK (1 AP)",
            bisa_tembak,
            mouse_pos,
            tooltip="Tembakkan meriam memakai sudut & kecepatan saat ini (Spasi)",
            gaya="utama",
        )

        # 2. Luncurkan Suar Angin
        bisa_suar = giliran_aktif and state.poin_aksi >= config.BIAYA_SUAR
        self._gambar_tombol(
            "suar",
            pygame.Rect(rect.x + 12 + bw + gap, y1, bw, bh),
            f"Suar {state.ketinggian_suar_terpilih:.0f}m (1 AP)",
            bisa_suar,
            mouse_pos,
            tooltip="Luncurkan suar pengukur angin di ketinggian terpilih untuk memperbarui Lagrange (F)",
            gaya="brass_outline" if state.data_angin_lama and bisa_suar else "sekunder",
        )

        # 3. Pindah Pos Meriam
        bisa_pindah = giliran_aktif and state.poin_aksi >= config.BIAYA_PINDAH_MERIAM
        pos_tujuan = 2 if state.indeks_pos_meriam == 0 else 1
        ada_terkunci = any(k.terkunci_bahaya for k in state.kapal_hidup)
        self._gambar_tombol(
            "pindah",
            pygame.Rect(rect.x + 12, y2, bw, bh),
            f"Pindah ke P{pos_tujuan} (2 AP)",
            bisa_pindah,
            mouse_pos,
            tooltip="Pindahkan meriam agar pencarian sudut Gradient Descent kapal meleset lagi (P)",
            gaya="brass_outline" if ada_terkunci and bisa_pindah else "sekunder",
        )

        # 4. Akhiri Giliran (disorot kuningan saat AP habis)
        self._gambar_tombol(
            "akhiri",
            pygame.Rect(rect.x + 12 + bw + gap, y2, bw, bh),
            "Akhiri Giliran",
            giliran_aktif,
            mouse_pos,
            tooltip="Selesaikan giliran pemain; kapal musuh akan memperbarui sudut GD, menembak, lalu maju (Enter)",
            gaya="brass" if giliran_aktif and state.poin_aksi == 0 else "sekunder",
        )

    def _gambar_tombol(
        self,
        aksi: str,
        rect: pygame.Rect,
        teks: str,
        aktif: bool,
        mouse_pos: tuple[int, int],
        tooltip: str = "",
        gaya: str = "sekunder",
    ) -> None:
        self._daftar_interaktif(aksi, rect, aktif=aktif, tooltip=tooltip)
        hover = aktif and rect.collidepoint(mouse_pos)
        ditekan = aktif and self.tekan_aksi == aksi

        if not aktif:
            bg = config.WARNA_TOMBOL_NONAKTIF
            border = (46, 62, 76)
            fg = config.WARNA_TEKS_NONAKTIF
        elif gaya == "utama":
            bg = config.WARNA_VERMILION_TEKAN if ditekan else (config.WARNA_VERMILION_HOVER if hover else config.WARNA_VERMILION)
            border = (232, 118, 102) if hover else (152, 42, 28)
            fg = (255, 255, 255)
        elif gaya == "brass":
            bg = config.WARNA_BRASS_GELAP if ditekan else (config.WARNA_BRASS_TERANG if hover else config.WARNA_BRASS)
            border = config.WARNA_TEKS if hover else config.WARNA_BRASS_TERANG
            fg = config.WARNA_TEKS_GELAP
        elif gaya == "brass_outline":
            bg = config.WARNA_TOMBOL_TEKAN if ditekan else (config.WARNA_TOMBOL_HOVER if hover else config.WARNA_TOMBOL)
            border = config.WARNA_BRASS_TERANG if hover else config.WARNA_BRASS
            fg = config.WARNA_BRASS_TERANG
        else:
            bg = config.WARNA_TOMBOL_TEKAN if ditekan else (config.WARNA_TOMBOL_HOVER if hover else config.WARNA_TOMBOL)
            border = config.WARNA_BRASS if hover else config.WARNA_PANEL_GARIS
            fg = config.WARNA_TEKS

        pygame.draw.rect(self.screen, bg, rect, border_radius=5)
        pygame.draw.rect(self.screen, border, rect, 2 if (hover or gaya in ("utama", "brass", "brass_outline")) else 1, border_radius=5)

        font = self.font_ui_kecil if gaya == "kecil" else (self.font_ui_besar if gaya == "utama" else self.font_ui)
        surf = font.render(teks, True, fg)
        y_off = 1 if ditekan else 0
        self.screen.blit(surf, (rect.centerx - surf.get_width() // 2, rect.centery - surf.get_height() // 2 + y_off))

    # ------------------------------------------------------------------
    # Modal Briefing, Inspector Numerik, dan Overlay Selesai
    # ------------------------------------------------------------------
    def _gambar_scrim_modal(self) -> None:
        scrim = pygame.Surface((self.vp.lebar, self.vp.tinggi), pygame.SRCALPHA)
        scrim.fill((12, 20, 28, 185))
        self.screen.blit(scrim, (0, 0))

    def _gambar_modal_briefing(self, state: GameState, mouse_pos: tuple[int, int]) -> None:
        self._gambar_scrim_modal()
        vp = self.vp
        mw = min(660, vp.lebar - 48)
        mh = 436
        card = pygame.Rect((vp.lebar - mw) // 2, (vp.tinggi - mh) // 2, mw, mh)

        pygame.draw.rect(self.screen, config.WARNA_PANEL, card, border_radius=8)
        pygame.draw.rect(self.screen, config.WARNA_BRASS, card, 2, border_radius=8)

        # Header perintah pesisir
        judul = self.font_display.render("Meriam Pantai: Normandy", True, config.WARNA_BRASS)
        self.screen.blit(judul, (card.x + 28, card.y + 22))
        sub = self.font_ui_reg.render("Pertahankan pantai dari armada pendaratan dengan 4 metode komputasi numerik", True, config.WARNA_TEKS_REDUP)
        self.screen.blit(sub, (card.x + 28, card.y + 62))
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (card.x + 28, card.y + 88), (card.right - 28, card.y + 88), 1)

        poin = [
            ("Lintasan RK4 (Modul 7)", "Seret di langit atau geser slider untuk membidik kapal yang terus mendekat."),
            ("Profil Angin Lagrange (Modul 8)", "Angin berganti tiap 3 giliran dan tiap gelombang baru. Luncurkan suar (1 AP)."),
            ("Peluang Monte Carlo (Modul 9)", "Klik kapal untuk mengunci target. Naikkan sampel N (1 AP) untuk menekan galat."),
            ("Kapal Gradient Descent (Modul 10)", "Kapal memperbaiki sudut tiap serangan balik. Pindah pos meriam (2 AP) saat terkunci."),
        ]
        y = card.y + 104
        for kepala, isi in poin:
            t_k = self.font_ui.render(kepala, True, config.WARNA_AKSEN)
            t_i = self.font_ui_reg.render(isi, True, config.WARNA_TEKS)
            self.screen.blit(t_k, (card.x + 28, y))
            self.screen.blit(t_i, (card.x + 28, y + 20))
            y += 50

        catatan = self.font_ui_kecil.render(
            f"Mode Tanpa Batas: armada terus maju real-time dan makin cepat tiap gelombang (Rekor: {state.rekor_tertinggi:05d}).",
            True,
            config.WARNA_BRASS_TERANG,
        )
        self.screen.blit(catatan, (card.x + 28, card.bottom - 94))

        r_endless = pygame.Rect(card.x + 28, card.bottom - 64, 260, 44)
        self._gambar_tombol(
            "mulai_endless",
            r_endless,
            "Bertahan Tanpa Batas",
            True,
            mouse_pos,
            tooltip="Mulai mode bertahan tanpa batas: armada maju real-time, gelombang makin cepat (Enter)",
            gaya="utama",
        )
        r_kampanye = pygame.Rect(r_endless.right + 14, card.bottom - 64, 224, 44)
        self._gambar_tombol(
            "mulai_kampanye",
            r_kampanye,
            "Mode 3 Level (Proposal)",
            True,
            mouse_pos,
            tooltip="Mulai mode giliran murni 3 level sesuai skenario dasar proposal",
            gaya="sekunder",
        )

    def _gambar_modal_inspector(self, state: GameState, mouse_pos: tuple[int, int]) -> None:
        self._gambar_scrim_modal()
        vp = self.vp
        mw = min(880, vp.lebar - 40)
        mh = min(540, vp.tinggi - 48)
        card = pygame.Rect((vp.lebar - mw) // 2, (vp.tinggi - mh) // 2, mw, mh)

        pygame.draw.rect(self.screen, config.WARNA_PANEL, card, border_radius=8)
        pygame.draw.rect(self.screen, config.WARNA_BRASS, card, 2, border_radius=8)

        judul = self.font_judul.render("Inspektor Komputasi Numerik & Kontrol", True, config.WARNA_BRASS)
        self.screen.blit(judul, (card.x + 24, card.y + 18))

        r_tutup = pygame.Rect(card.right - 120, card.y + 12, 100, 40)
        self._gambar_tombol("tutup_modal", r_tutup, "Tutup [Esc]", True, mouse_pos, gaya="sekunder")
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (card.x + 24, card.y + 60), (card.right - 24, card.y + 60), 1)

        kol_kiri_w = int((mw - 76) * 0.52)
        kiri_x = card.x + 24
        kanan_x = kiri_x + kol_kiri_w + 28
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (kanan_x - 14, card.y + 70), (kanan_x - 14, card.bottom - 20), 1)
        y0 = card.y + 72

        # Kolom Kiri: Data nyata 4 modul numerik saat ini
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

        # Modul 10: Status Gradient Descent tiap kapal
        self.screen.blit(self.font_ui.render("Modul 10: Gradient Descent Kapal", True, config.WARNA_AKSEN), (kiri_x, y))
        y += 22
        for k in state.kapal_list:
            status = "Tenggelam" if not k.hidup else f"x={k.x:.0f}m"
            meleset = f"{k.meleset_terakhir:+.1f}m" if k.meleset_terakhir is not None else "belum"
            teks_k = f"K{k.id_kapal} (J{k.jenis} a={k.alpha}) {status} | th={math.degrees(k.sudut_rad):.1f}d | meleset={meleset}"
            self.screen.blit(self.font_mono_kecil.render(teks_k, True, config.WARNA_TEKS if k.hidup else config.WARNA_TEKS_REDUP), (kiri_x, y))
            y += 18

        # Kolom Kanan: Panduan kontrol & Riwayat log nyata
        yk = y0
        self.screen.blit(self.font_ui.render("Kontrol Tetikus & Papan Ketik", True, config.WARNA_BRASS), (kanan_x, yk))
        yk += 24
        kontrol = [
            "Seret di langit      : Bidik sudut & kecepatan",
            "Roda gulir           : Ubah v0 (+Shift: sudut)",
            "Klik kapal / Pos 1-2 : Pilih target / pindah pos",
            "Klik baris angin     : Pilih tinggi suar (2x: luncur)",
            "Panah Kiri/Kanan     : Ubah sudut meriam",
            "Panah Atas/Bawah     : Ubah kecepatan awal v0",
            "Spasi / F / M / P    : Tembak / Suar / +MC / Pindah",
            "1-5 / Tab / Enter    : Tinggi suar / Target / Akhiri",
            "F6 / Esc / I         : Fokus tombol / Tutup / Info",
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
        mw = min(540, vp.lebar - 48)
        mh = 330 if state.mode_endless else 300
        card = pygame.Rect((vp.lebar - mw) // 2, (vp.tinggi - mh) // 2, mw, mh)

        menang = state.fase in (FASE_MENANG_LEVEL, FASE_MENANG_GAME)
        warna_garis = config.WARNA_AKSEN if menang else config.WARNA_BAHAYA
        pygame.draw.rect(self.screen, config.WARNA_PANEL, card, border_radius=8)
        pygame.draw.rect(self.screen, warna_garis, card, 2, border_radius=8)

        if state.fase == FASE_MENANG_LEVEL:
            judul = f"{state.nama_level} Selesai"
            sub = "Semua kapal musuh pada sektor ini tenggelam."
        elif state.fase == FASE_MENANG_GAME:
            judul = "Kemenangan Total"
            sub = "Benteng bertahan dan seluruh armada di 3 level berhasil ditenggelamkan."
        else:
            judul = "Pantai Ditembus" if state.mode_endless else "Benteng Jatuh"
            sub = state.alasan_kalah or "Pertahanan pesisir gagal menahan armada."

        self.screen.blit(self.font_display.render(judul, True, warna_garis), (card.x + 28, card.y + 24))
        self.screen.blit(self.font_ui_reg.render(sub, True, config.WARNA_TEKS), (card.x + 28, card.y + 68))
        pygame.draw.line(self.screen, config.WARNA_PANEL_GARIS, (card.x + 28, card.y + 98), (card.right - 28, card.y + 98), 1)

        # Ringkasan data nyata sesi (tanpa angka fiktif)
        akurasi = (state.kena_pemain / state.tembakan_pemain * 100.0) if state.tembakan_pemain > 0 else 0.0
        if state.mode_endless:
            ringkas = [
                f"Gelombang dicapai: {state.gelombang} (laju {state.faktor_laju:.1f}x)",
                f"Skor akhir       : {state.skor:05d}  |  Rekor: {state.rekor_tertinggi:05d}",
                f"Kapal tenggelam  : {state.kapal_tenggelam_total}",
                f"Tembakan kena    : {state.kena_pemain} / {state.tembakan_pemain} ({akurasi:.0f}%)",
                f"Suar diluncurkan : {state.suar_diluncurkan}",
            ]
        else:
            ringkas = [
                f"Giliran selesai : {state.giliran}",
                f"Tembakan kena   : {state.kena_pemain} / {state.tembakan_pemain} ({akurasi:.0f}%)",
                f"Suar diluncurkan: {state.suar_diluncurkan}",
                f"Sisa benteng    : {state.ketahanan_benteng} / {config.KETAHANAN_BENTENG_MAKS}",
            ]
        y = card.y + 112
        for b in ringkas:
            self.screen.blit(self.font_mono.render(b, True, config.WARNA_TEKS), (card.x + 28, y))
            y += 24

        # Tombol aksi nyata di overlay
        y_btn = card.bottom - 62
        if state.fase == FASE_MENANG_LEVEL:
            self._gambar_tombol(
                "lanjut_level",
                pygame.Rect(card.x + 28, y_btn, 220, 44),
                f"Lanjut ke Level {state.level_indeks + 2}",
                True,
                mouse_pos,
                tooltip="Masuk ke level berikutnya (Enter)",
                gaya="utama",
            )
            self._gambar_tombol(
                "ulang_level",
                pygame.Rect(card.x + 260, y_btn, 140, 44),
                "Ulang Level",
                True,
                mouse_pos,
                gaya="sekunder",
            )
        elif state.mode_endless:
            self._gambar_tombol(
                "ulang",
                pygame.Rect(card.x + 28, y_btn, 210, 44),
                "Coba Lagi [Enter]",
                True,
                mouse_pos,
                tooltip="Mulai ulang gelombang bertahan tanpa batas (Enter atau R)",
                gaya="utama",
            )
            self._gambar_tombol(
                "mulai_kampanye",
                pygame.Rect(card.x + 250, y_btn, 210, 44),
                "Mode 3 Level (Proposal)",
                True,
                mouse_pos,
                tooltip="Beralih ke mode kampanye 3 level sesuai proposal",
                gaya="sekunder",
            )
        else:
            self._gambar_tombol(
                "ulang",
                pygame.Rect(card.x + 28, y_btn, 200, 44),
                "Main dari Level 1",
                True,
                mouse_pos,
                tooltip="Mulai ulang permainan dari Level 1 (Enter atau R)",
                gaya="utama",
            )
            if state.fase == FASE_KALAH:
                self._gambar_tombol(
                    "ulang_level",
                    pygame.Rect(card.x + 240, y_btn, 160, 44),
                    f"Ulang {state.nama_level}",
                    True,
                    mouse_pos,
                    gaya="sekunder",
                )

    def _gambar_cincin_fokus(self) -> None:
        if 0 <= self.indeks_fokus < len(self.interaktif):
            it = self.interaktif[self.indeks_fokus]
            if it.aktif:
                r = it.rect.inflate(4, 4)
                pygame.draw.rect(self.screen, config.WARNA_FOKUS, r, 2, border_radius=6)
