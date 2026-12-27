"""Sistem efek visual Normandy 1944 (ombak, asap mesin/kerusakan, geyser air, trauma shake)."""

from dataclasses import dataclass
import math
import random
import pygame

from . import config
from .entities import EfekEvent, Kapal


@dataclass
class Partikel:
    x_m: float
    y_m: float
    vx_m: float
    vy_m: float
    radius: float
    warna: tuple[int, int, int]
    umur: float
    durasi: float
    gravitasi: float = 18.0
    tumbuh: float = 0.0


@dataclass
class Callout:
    x_m: float
    y_m: float
    teks: str
    warna: tuple[int, int, int]
    umur: float = 0.0
    durasi: float = 1.65


@dataclass
class CincinLedak:
    x_m: float
    y_m: float
    radius_maks_m: float = 18.0
    umur: float = 0.0
    durasi: float = 0.5


def tinggi_ombak(x_px: float, waktu: float, lapisan: int = 1) -> float:
    """Menghitung simpangan vertikal ombak berlapis yang bergulung ke arah pantai (kiri)."""
    t = waktu
    if lapisan == 0:
        # Lapisan belakang: alun besar lambat
        return math.sin(x_px * 0.015 + t * 1.55) * 4.5 + math.cos(x_px * 0.029 + t * 2.1) * 2.0
    if lapisan == 1:
        # Lapisan utama tempat kapal mengapung & mengangguk
        return math.sin(x_px * 0.019 + t * 2.15 + 0.8) * 5.6 + math.sin(x_px * 0.041 + t * 3.1) * 2.4
    # Lapisan depan: ombak besar bergulung memecah ke pantai
    return math.sin(x_px * 0.023 + t * 2.75 + 2.1) * 6.4 + math.cos(x_px * 0.052 + t * 3.6) * 2.6


def kemiringan_ombak_rad(x_px: float, waktu: float) -> float:
    """Turunan lokal ombak lapisan utama untuk sudut anggukan (pitch) kapal."""
    dx = 12.0
    y1 = tinggi_ombak(x_px - dx, waktu, lapisan=1)
    y2 = tinggi_ombak(x_px + dx, waktu, lapisan=1)
    return math.atan2(y2 - y1, 2.0 * dx)


class EffectsSystem:
    """Mengelola trauma shake halus, hit-stop singkat, geyser air, asap kapal, dan callout."""

    def __init__(self) -> None:
        self.partikel: list[Partikel] = []
        self.callouts: list[Callout] = []
        self.ledakan: list[CincinLedak] = []
        self.recoil_meriam = 0.0
        self.flash_moncong = 0.0
        self.trauma = 0.0
        self.hit_stop = 0.0
        self._t_shake = 0.0
        self.waktu_dunia = 0.0
        self._akum_asap = 0.0
        self._rng = random.Random(1944)

    def reset(self) -> None:
        self.partikel.clear()
        self.callouts.clear()
        self.ledakan.clear()
        self.recoil_meriam = 0.0
        self.flash_moncong = 0.0
        self.trauma = 0.0
        self.hit_stop = 0.0

    def _tambah_trauma(self, jumlah: float) -> None:
        self.trauma = min(1.0, self.trauma + max(0.0, jumlah))

    def proses_event(self, ev: EfekEvent) -> None:
        if ev.tipe == "tembak_pemain":
            self.recoil_meriam = 1.0
            self.flash_moncong = 0.09
            self._tambah_trauma(0.38)
            self._spawn_asap_meriam(ev.x, ev.y, ev.sudut_deg, intensitas=1.0)
        elif ev.tipe == "tembak_kapal":
            salvo = ev.label == "salvo"
            self._tambah_trauma(0.32 if salvo else 0.18)
            self._spawn_asap_meriam(ev.x, ev.y, ev.sudut_deg, intensitas=1.15 if salvo else 0.75)
        elif ev.tipe == "kena_kapal":
            self._tambah_trauma(0.58)
            self.hit_stop = max(self.hit_stop, 0.05)
            self._spawn_ledakan_baja(ev.x, ev.y, besar=False)
            if ev.label:
                self.callouts.append(Callout(ev.x, ev.y + 12.0, ev.label, config.WARNA_BRASS_TERANG))
        elif ev.tipe == "tenggelam":
            self._tambah_trauma(0.88)
            self.hit_stop = max(self.hit_stop, 0.09)
            self._spawn_ledakan_baja(ev.x, ev.y, besar=True)
            self._spawn_geyser_air(ev.x, besar=True)
            if ev.label:
                self.callouts.append(Callout(ev.x, ev.y + 16.0, ev.label, config.WARNA_AKSEN))
        elif ev.tipe == "kena_benteng":
            self._tambah_trauma(0.72)
            self.hit_stop = max(self.hit_stop, 0.06)
            self._spawn_ledakan_baja(ev.x, ev.y, besar=False)
            if ev.label:
                self.callouts.append(Callout(ev.x, ev.y + 13.0, ev.label, config.WARNA_BAHAYA))
        elif ev.tipe == "laut":
            self._tambah_trauma(0.14)
            self._spawn_geyser_air(ev.x, besar=False)
            if ev.label:
                self.callouts.append(Callout(ev.x, 10.0, ev.label, config.WARNA_TEKS))
        elif ev.tipe == "suar":
            if ev.label:
                self.callouts.append(Callout(ev.x + 8.0, ev.y + 6.0, ev.label, config.WARNA_BRASS_TERANG, durasi=2.0))
        elif ev.tipe == "pindah":
            if ev.label:
                self.callouts.append(Callout(ev.x, 12.0, ev.label, config.WARNA_AKSEN, durasi=1.3))
        elif ev.tipe == "kapal_maju":
            self._spawn_cipratan_haluan(ev.x, jumlah=10)
            if ev.label:
                self.callouts.append(Callout(ev.x, 18.0, ev.label, config.WARNA_BAHAYA, durasi=1.5))
        elif ev.tipe == "kapal_muncul":
            self._tambah_trauma(0.22)
            self.ledakan.append(CincinLedak(ev.x, ev.y))
            self._spawn_boom_kapal(ev.x, ev.y)

    def tambah_jejak_peluru(self, x_m: float, y_m: float, pemilik: str) -> None:
        if len(self.partikel) > 260:
            return
        warna = (224, 222, 212) if pemilik == "pemain" else (210, 168, 158)
        self.partikel.append(
            Partikel(
                x_m=x_m + self._rng.uniform(-0.5, 0.5),
                y_m=y_m + self._rng.uniform(-0.5, 0.5),
                vx_m=self._rng.uniform(-1.5, 1.5),
                vy_m=self._rng.uniform(0.5, 2.2),
                radius=2.5,
                warna=warna,
                umur=0.0,
                durasi=0.45,
                gravitasi=-2.2,
                tumbuh=3.0,
            )
        )

    def update_ambient_kapal(self, kapal_list: list[Kapal], angin_permukaan: float, dt: float) -> None:
        """Asap cerobong kapal, asap kerusakan, dan cipratan haluan saat kapal menerjang ombak."""
        self._akum_asap += dt
        if self._akum_asap < 0.14 or len(self.partikel) > 240:
            return
        self._akum_asap = 0.0

        drift_x = max(-14.0, min(14.0, angin_permukaan * 0.9))
        for k in kapal_list:
            if not k.hidup:
                continue
            xk = k.x
            # Posisi cerobong & intensitas asap menyesuaikan kelas kapal perang Normandy
            if k.jenis == 4:
                cerobong_list = [(xk + 3.4, 11.5)]
                skala_asap = 1.15
                haluan_off = 14.5
                cipratan_n = 3
            elif k.jenis == 3:
                cerobong_list = [(xk + 1.4, 10.0), (xk + 4.2, 9.5)]
                skala_asap = 0.95
                haluan_off = 12.0
                cipratan_n = 2
            elif k.jenis == 2:
                cerobong_list = [(xk + 1.2, 8.5), (xk + 4.2, 8.0)]
                skala_asap = 0.80
                haluan_off = 10.5
                cipratan_n = 2
            else:
                cerobong_list = [(xk + 4.0, 8.5)]
                skala_asap = 0.78
                haluan_off = 8.5
                cipratan_n = 2

            for cx_m, cy_m in cerobong_list:
                self.partikel.append(
                    Partikel(
                        x_m=cx_m,
                        y_m=cy_m,
                        vx_m=drift_x + self._rng.uniform(-1.5, 1.5),
                        vy_m=self._rng.uniform(4.5, 7.5),
                        radius=self._rng.uniform(2.2, 3.6) * skala_asap,
                        warna=(74, 80, 86) if k.jenis >= 3 else (88, 94, 98),
                        umur=0.0,
                        durasi=self._rng.uniform(0.95, 1.55),
                        gravitasi=-1.8,
                        tumbuh=4.8 * skala_asap,
                    )
                )
            # Asap hitam + percikan bara bila kapal sudah terkena tembakan (HP < maks)
            if k.hp < k.hp_maks:
                api = self._rng.random() < 0.35
                self.partikel.append(
                    Partikel(
                        x_m=xk + self._rng.uniform(-5.0, 4.0),
                        y_m=6.5,
                        vx_m=drift_x * 0.8 + self._rng.uniform(-2.0, 2.0),
                        vy_m=self._rng.uniform(7.0, 12.5),
                        radius=self._rng.uniform(2.4, 4.2) if not api else 2.4,
                        warna=(228, 122, 54) if api else (44, 46, 48),
                        umur=0.0,
                        durasi=0.45 if api else 1.2,
                        gravitasi=-2.5,
                        tumbuh=5.2 if not api else -1.5,
                    )
                )
            # Cipratan buih haluan saat kapal bergerak maju menuju pantai
            if self._rng.random() < 0.65:
                self._spawn_cipratan_haluan(xk - haluan_off, jumlah=cipratan_n)

    def _spawn_cipratan_haluan(self, x: float, jumlah: int) -> None:
        for _ in range(jumlah):
            self.partikel.append(
                Partikel(
                    x_m=x + self._rng.uniform(-2.0, 2.0),
                    y_m=0.8,
                    vx_m=self._rng.uniform(-9.0, 5.0),
                    vy_m=self._rng.uniform(5.0, 14.0),
                    radius=self._rng.uniform(1.8, 3.2),
                    warna=config.WARNA_BUIH,
                    umur=0.0,
                    durasi=self._rng.uniform(0.28, 0.55),
                    gravitasi=34.0,
                    tumbuh=1.2,
                )
            )

    def _spawn_asap_meriam(self, x: float, y: float, sudut_deg: float, intensitas: float) -> None:
        rad = math.radians(sudut_deg)
        mx = x + math.cos(rad) * 8.5
        my = y + math.sin(rad) * 8.5
        jumlah = int(16 * intensitas)
        for _ in range(jumlah):
            sebar = self._rng.uniform(-0.48, 0.48)
            kecepatan = self._rng.uniform(10.0, 30.0) * intensitas
            vx = math.cos(rad + sebar) * kecepatan
            vy = math.sin(rad + sebar) * kecepatan
            api = self._rng.random() < 0.42
            warna = (242, 162, 66) if api else (210, 208, 198)
            self.partikel.append(
                Partikel(
                    x_m=mx,
                    y_m=my,
                    vx_m=vx,
                    vy_m=vy,
                    radius=self._rng.uniform(3.0, 5.5) if not api else self._rng.uniform(2.5, 4.0),
                    warna=warna,
                    umur=0.0,
                    durasi=self._rng.uniform(0.32, 0.72) if not api else self._rng.uniform(0.12, 0.24),
                    gravitasi=3.0 if api else -3.5,
                    tumbuh=8.5 if not api else -4.0,
                )
            )

    def _spawn_ledakan_baja(self, x: float, y: float, besar: bool) -> None:
        jumlah = 32 if besar else 20
        for _ in range(jumlah):
            sudut = self._rng.uniform(0.15, math.pi - 0.15)
            cepat = self._rng.uniform(12.0, 44.0 if besar else 30.0)
            pilihan = self._rng.random()
            if pilihan < 0.36:
                warna = (232, 92, 54)
            elif pilihan < 0.68:
                warna = (242, 194, 88)
            else:
                warna = (66, 70, 74)
            self.partikel.append(
                Partikel(
                    x_m=x + self._rng.uniform(-2.0, 2.0),
                    y_m=max(0.5, y),
                    vx_m=math.cos(sudut) * cepat,
                    vy_m=math.sin(sudut) * cepat,
                    radius=self._rng.uniform(3.2, 6.8 if besar else 4.8),
                    warna=warna,
                    umur=0.0,
                    durasi=self._rng.uniform(0.4, 0.95),
                    gravitasi=36.0,
                    tumbuh=5.0,
                )
            )

    def _spawn_boom_kapal(self, x: float, y: float) -> None:
        """Ledakan kemunculan kapal: bola api, asap membumbung, dan cipratan air di titik spawn."""
        for _ in range(14):
            sudut = self._rng.uniform(0.0, math.tau)
            cepat = self._rng.uniform(5.0, 22.0)
            api = self._rng.random() < 0.55
            self.partikel.append(
                Partikel(
                    x_m=x + self._rng.uniform(-10.0, 10.0),
                    y_m=max(0.8, y + self._rng.uniform(-3.0, 4.0)),
                    vx_m=math.cos(sudut) * cepat,
                    vy_m=abs(math.sin(sudut)) * cepat * 0.8 + 4.0,
                    radius=self._rng.uniform(4.0, 8.5),
                    warna=(255, 186, 76) if api else (232, 88, 48),
                    umur=0.0,
                    durasi=self._rng.uniform(0.28, 0.55),
                    gravitasi=-4.0,
                    tumbuh=-3.5,
                )
            )
        for _ in range(12):
            self.partikel.append(
                Partikel(
                    x_m=x + self._rng.uniform(-12.0, 12.0),
                    y_m=max(1.0, y + self._rng.uniform(-1.0, 5.0)),
                    vx_m=self._rng.uniform(-9.0, 9.0),
                    vy_m=self._rng.uniform(5.0, 14.0),
                    radius=self._rng.uniform(5.0, 9.0),
                    warna=(48, 50, 52) if self._rng.random() < 0.6 else (92, 96, 98),
                    umur=0.0,
                    durasi=self._rng.uniform(0.7, 1.25),
                    gravitasi=-3.0,
                    tumbuh=8.0,
                )
            )
        for _ in range(14):
            sudut = self._rng.uniform(0.15, math.pi - 0.15)
            cepat = self._rng.uniform(10.0, 28.0)
            self.partikel.append(
                Partikel(
                    x_m=x + self._rng.uniform(-8.0, 8.0),
                    y_m=1.0,
                    vx_m=math.cos(sudut) * cepat * 0.7,
                    vy_m=math.sin(sudut) * cepat,
                    radius=self._rng.uniform(2.0, 4.0),
                    warna=config.WARNA_BUIH if self._rng.random() < 0.65 else (152, 192, 210),
                    umur=0.0,
                    durasi=self._rng.uniform(0.35, 0.65),
                    gravitasi=40.0,
                    tumbuh=1.6,
                )
            )

    def _spawn_geyser_air(self, x: float, besar: bool) -> None:
        """Kolom air laut vertikal khas artileri pantai saat peluru jatuh ke laut."""
        jumlah = 30 if besar else 22
        for i in range(jumlah):
            tiang = i < (jumlah // 2)
            sudut = self._rng.uniform(math.pi * 0.43, math.pi * 0.57) if tiang else self._rng.uniform(math.pi * 0.25, math.pi * 0.75)
            cepat = self._rng.uniform(26.0, 48.0 if besar else 38.0) if tiang else self._rng.uniform(12.0, 26.0)
            warna = config.WARNA_BUIH if self._rng.random() < 0.7 else (152, 192, 210)
            self.partikel.append(
                Partikel(
                    x_m=x + self._rng.uniform(-1.5, 1.5),
                    y_m=0.5,
                    vx_m=math.cos(sudut) * cepat * (0.35 if tiang else 0.72),
                    vy_m=math.sin(sudut) * cepat,
                    radius=self._rng.uniform(2.6, 5.2) if tiang else self._rng.uniform(1.8, 3.2),
                    warna=warna,
                    umur=0.0,
                    durasi=self._rng.uniform(0.45, 0.88),
                    gravitasi=56.0,
                    tumbuh=2.2,
                )
            )

    def update(self, dt: float) -> None:
        # Trauma & hit-stop selalu meluruh dalam waktu nyata agar tidak membeku (game-feel)
        self.trauma = max(0.0, self.trauma - dt * 1.65)
        self.hit_stop = max(0.0, self.hit_stop - dt)
        self.flash_moncong = max(0.0, self.flash_moncong - dt)
        self.recoil_meriam = max(0.0, self.recoil_meriam - dt * 3.8)
        self._t_shake += dt * 34.0
        self.waktu_dunia += dt

        dt_sim = dt * 0.12 if self.hit_stop > 0.0 else dt

        aktif_p: list[Partikel] = []
        for p in self.partikel:
            p.umur += dt_sim
            if p.umur >= p.durasi:
                continue
            p.vy_m -= p.gravitasi * dt_sim
            p.x_m += p.vx_m * dt_sim
            p.y_m += p.vy_m * dt_sim
            p.radius = max(1.0, p.radius + p.tumbuh * dt_sim)
            aktif_p.append(p)
        self.partikel = aktif_p

        aktif_l: list[CincinLedak] = []
        for l in self.ledakan:
            l.umur += dt
            if l.umur < l.durasi:
                aktif_l.append(l)
        self.ledakan = aktif_l

        aktif_c: list[Callout] = []
        for c in self.callouts:
            c.umur += dt
            if c.umur >= c.durasi:
                continue
            c.y_m += 7.5 * dt
            aktif_c.append(c)
        self.callouts = aktif_c

    def offset_kamera(self) -> tuple[int, int]:
        """Trauma-squared summed-sine shake (halus tanpa static buzz, game-feel)."""
        if self.trauma <= 0.01:
            return (0, 0)
        skala = self.trauma * self.trauma * 9.0
        ox = int(round(math.sin(self._t_shake * 1.7) * skala))
        oy = int(round(math.sin(self._t_shake * 2.3) * skala * 0.72))
        return (ox, oy)

    def gambar_partikel(
        self,
        screen: pygame.Surface,
        vp: config.Viewport,
        ox: int,
        oy: int,
    ) -> None:
        for l in self.ledakan:
            frac = min(1.0, l.umur / max(0.01, l.durasi))
            px, py = vp.ke_layar(l.x_m, l.y_m)
            px += ox
            py += oy
            radius_px = max(4, int(l.radius_maks_m * vp.skala_x * (0.25 + 0.75 * frac)))
            alpha = int(235 * (1.0 - frac))
            diameter = radius_px * 2 + 8
            ring = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
            pusat = (radius_px + 4, radius_px + 4)
            pygame.draw.circle(
                ring,
                (*config.WARNA_BRASS_TERANG, alpha),
                pusat,
                radius_px,
                max(2, int(5 * (1.0 - frac)) + 1),
            )
            if frac < 0.4:
                r_inti = max(2, int(radius_px * 0.45 * (1.0 - frac / 0.4)))
                pygame.draw.circle(ring, (255, 236, 176, alpha), pusat, r_inti)
            screen.blit(ring, (px - pusat[0], py - pusat[1]))

        for p in self.partikel:
            sisa = max(0.0, 1.0 - p.umur / p.durasi)
            px, py = vp.ke_layar(p.x_m, p.y_m)
            px += ox
            py += oy
            r = max(1, int(p.radius))
            if px + r < 0 or px - r > vp.lebar or py + r < vp.top_bar_h or py - r > vp.y_hud_bawah:
                continue
            alpha = int(215 * sisa)
            surf = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*p.warna, alpha), (r + 1, r + 1), r)
            screen.blit(surf, (px - r - 1, py - r - 1))

    def gambar_callouts(
        self,
        screen: pygame.Surface,
        vp: config.Viewport,
        font: pygame.font.Font,
        ox: int,
        oy: int,
    ) -> None:
        terpakai: list[pygame.Rect] = []
        for c in self.callouts:
            sisa = max(0.0, 1.0 - c.umur / c.durasi)
            px, py = vp.ke_layar(c.x_m, c.y_m)
            px += ox
            py += oy
            teks_surf = font.render(c.teks, True, c.warna)
            pad_x, pad_y = 8, 4
            bw = teks_surf.get_width() + pad_x * 2
            bh = teks_surf.get_height() + pad_y * 2
            bx = max(12, min(vp.lebar - bw - 12, px - bw // 2))
            by = max(vp.top_bar_h + 8, min(vp.y_hud_bawah - bh - 8, py - bh // 2))
            kandidat = pygame.Rect(bx, by, bw, bh)
            while any(kandidat.colliderect(r) for r in terpakai) and kandidat.top > vp.top_bar_h + 12:
                kandidat.y -= bh + 6
            terpakai.append(kandidat)
            pill = pygame.Surface((bw, bh), pygame.SRCALPHA)
            alpha_bg = int(224 * min(1.0, sisa * 1.4))
            pygame.draw.rect(pill, (*config.WARNA_PANEL, alpha_bg), pill.get_rect(), border_radius=4)
            pygame.draw.rect(pill, (*c.warna, alpha_bg), pill.get_rect(), 1, border_radius=4)
            teks_surf.set_alpha(int(255 * min(1.0, sisa * 1.6)))
            pill.blit(teks_surf, (pad_x, pad_y))
            screen.blit(pill, (kandidat.x, kandidat.y))
