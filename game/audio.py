"""Sintesis efek suara prosedural murni Python untuk umpan balik taktil Meriam Pantai."""

import array
import math
import random
import pygame


class AudioManager:
    """Menghasilkan efek suara artileri singkat tanpa berkas audio eksternal."""

    def __init__(self) -> None:
        self.aktif = True
        self.tersedia = False
        self._suara: dict[str, pygame.mixer.Sound] = {}
        self._inisialisasi()

    def _inisialisasi(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.tersedia = True
            self._buat_semua_suara()
        except pygame.error:
            self.tersedia = False

    def toggle(self) -> bool:
        self.aktif = not self.aktif
        return self.aktif

    def mainkan(self, nama: str) -> None:
        if not self.tersedia or not self.aktif:
            return
        snd = self._suara.get(nama)
        if snd is not None:
            snd.play()

    def _buat_sound_dari_sampel(self, sampel: list[float], volume: float = 0.45) -> pygame.mixer.Sound:
        buf = array.array("h")
        for s in sampel:
            v = max(-1.0, min(1.0, s * volume))
            buf.append(int(v * 32767))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _buat_semua_suara(self) -> None:
        sr = 22050
        rng = random.Random(42)

        # 1. Tembakan meriam pemain: dentuman rendah + ledakan bubuk mesiu
        n = int(sr * 0.42)
        meriam = []
        for i in range(n):
            t = i / sr
            freq = 125.0 * math.exp(-t * 9.5) + 34.0
            boom = math.sin(2.0 * math.pi * freq * t) * math.exp(-t * 6.5)
            noise = (rng.random() * 2.0 - 1.0) * math.exp(-t * 14.0) * 0.65
            meriam.append(boom * 0.85 + noise)
        self._suara["tembak"] = self._buat_sound_dari_sampel(meriam, 0.50)

        # 2. Tembakan kapal musuh (lebih jauh/terpendam)
        n = int(sr * 0.30)
        kapal = []
        for i in range(n):
            t = i / sr
            freq = 95.0 * math.exp(-t * 7.5) + 32.0
            s = math.sin(2.0 * math.pi * freq * t) * math.exp(-t * 8.0)
            noise = (rng.random() * 2.0 - 1.0) * math.exp(-t * 18.0) * 0.35
            kapal.append(s * 0.7 + noise)
        self._suara["tembak_kapal"] = self._buat_sound_dari_sampel(kapal, 0.35)

        # 3. Kena lambung baja / benteng
        n = int(sr * 0.36)
        kena = []
        for i in range(n):
            t = i / sr
            clang = (
                math.sin(2.0 * math.pi * 240.0 * t) * 0.5
                + math.sin(2.0 * math.pi * 385.0 * t) * 0.35
                + math.sin(2.0 * math.pi * 610.0 * t) * 0.2
            ) * math.exp(-t * 10.0)
            crunch = (rng.random() * 2.0 - 1.0) * math.exp(-t * 11.0) * 0.6
            kena.append(clang + crunch)
        self._suara["kena"] = self._buat_sound_dari_sampel(kena, 0.50)

        # 4. Cipratan air laut
        n = int(sr * 0.34)
        air = []
        prev = 0.0
        for i in range(n):
            t = i / sr
            raw = rng.random() * 2.0 - 1.0
            prev = prev * 0.62 + raw * 0.38
            env = math.sin(min(1.0, t / 0.03) * math.pi * 0.5) * math.exp(-t * 8.5)
            air.append(prev * env)
        self._suara["laut"] = self._buat_sound_dari_sampel(air, 0.38)

        # 5. Luncuran suar angin (siulan naik singkat)
        n = int(sr * 0.32)
        suar = []
        fase = 0.0
        for i in range(n):
            t = i / sr
            f = 420.0 + 780.0 * (t / 0.32)
            fase += 2.0 * math.pi * f / sr
            env = math.sin(min(1.0, t / 0.04) * math.pi * 0.5) * math.exp(-t * 5.2)
            suar.append((math.sin(fase) * 0.7 + (rng.random() * 2.0 - 1.0) * 0.15) * env)
        self._suara["suar"] = self._buat_sound_dari_sampel(suar, 0.32)

        # 6. Klik mekanik kuningan UI
        n = int(sr * 0.045)
        klik = []
        for i in range(n):
            t = i / sr
            s = math.sin(2.0 * math.pi * 920.0 * t) * math.exp(-t * 75.0)
            klik.append(s)
        self._suara["klik"] = self._buat_sound_dari_sampel(klik, 0.24)

        # 7. Pindah pos meriam (roda kayu/baja)
        n = int(sr * 0.22)
        pindah = []
        for i in range(n):
            t = i / sr
            s = math.sin(2.0 * math.pi * (140.0 - 40.0 * t) * t) * math.exp(-t * 10.0)
            pindah.append(s)
        self._suara["pindah"] = self._buat_sound_dari_sampel(pindah, 0.36)

        # 8. Menang level (tiga nada naik hangat)
        n = int(sr * 0.55)
        menang = []
        nada = [(0.0, 440.0), (0.14, 554.37), (0.28, 659.25)]
        for i in range(n):
            t = i / sr
            val = 0.0
            for t0, freq in nada:
                if t >= t0:
                    dt = t - t0
                    val += math.sin(2.0 * math.pi * freq * dt) * math.exp(-dt * 5.5) * 0.45
            menang.append(val)
        self._suara["menang"] = self._buat_sound_dari_sampel(menang, 0.38)

        # 9. Kalah (terompet rendah turun)
        n = int(sr * 0.50)
        kalah = []
        for i in range(n):
            t = i / sr
            freq = 220.0 if t < 0.22 else 174.61
            dt = t if t < 0.22 else (t - 0.22)
            val = (math.sin(2.0 * math.pi * freq * dt) * 0.7 + math.sin(4.0 * math.pi * freq * dt) * 0.25) * math.exp(-dt * 4.5)
            kalah.append(val)
        self._suara["kalah"] = self._buat_sound_dari_sampel(kalah, 0.36)
