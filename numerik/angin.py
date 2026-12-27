"""Modul 8: Interpolasi polinom Lagrange untuk profil angin per ketinggian."""

import math
from typing import Callable, Mapping

KETINGGIAN_SUAR = (0.0, 40.0, 80.0, 120.0, 160.0)
KETINGGIAN_AWAL = (0.0, 80.0, 160.0)


def interpolasi_lagrange(
    y: float,
    data_angin: Mapping[float, float],
    batas_bawah: float | None = 0.0,
    batas_atas: float | None = 160.0,
) -> float:
    if not data_angin:
        raise ValueError("Data angin tidak boleh kosong.")

    y_eval = y
    if batas_bawah is not None and y_eval < batas_bawah:
        y_eval = batas_bawah
    if batas_atas is not None and y_eval > batas_atas:
        y_eval = batas_atas

    titik = [(float(k), float(v)) for k, v in data_angin.items()]
    hasil = 0.0

    for i, (y_i, w_i) in enumerate(titik):
        bobot = 1.0
        for j, (y_j, _) in enumerate(titik):
            if i == j:
                continue
            penyebut = y_i - y_j
            if penyebut == 0.0:
                raise ValueError(f"Ketinggian titik ukur duplikat: {y_i}.")
            bobot *= (y_eval - y_j) / penyebut
        hasil += w_i * bobot

    return hasil


def _koefisien_lagrange(titik: list[tuple[float, float]], skala: float) -> list[float]:
    """Koefisien polinom Lagrange (pangkat naik) dalam variabel t = y / skala."""
    n = len(titik)
    koef = [0.0] * n
    for i, (y_i, w_i) in enumerate(titik):
        ti = y_i / skala
        basis = [1.0]
        penyebut = 1.0
        for j, (y_j, _) in enumerate(titik):
            if i == j:
                continue
            if y_i - y_j == 0.0:
                raise ValueError(f"Ketinggian titik ukur duplikat: {y_i}.")
            tj = y_j / skala
            penyebut *= ti - tj
            baru = [0.0] * (len(basis) + 1)
            for derajat, c in enumerate(basis):
                baru[derajat] -= c * tj
                baru[derajat + 1] += c
            basis = baru
        faktor = w_i / penyebut
        for derajat, c in enumerate(basis):
            koef[derajat] += c * faktor
    return koef


def buat_fungsi_angin_lagrange(
    data_angin: Mapping[float, float],
    batas_bawah: float | None = 0.0,
    batas_atas: float | None = 160.0,
) -> Callable[[float], float]:
    # Salin ke dict float supaya pembaruan data suar di luar tidak diam-diam mengubah snapshot ini.
    salinan = {float(k): float(v) for k, v in data_angin.items()}
    if not salinan:
        return lambda y: interpolasi_lagrange(
            y,
            salinan,
            batas_bawah=batas_bawah,
            batas_atas=batas_atas,
        )

    skala = 160.0
    koef = tuple(_koefisien_lagrange(sorted(salinan.items()), skala))

    def angin(y: float) -> float:
        y_eval = y
        if batas_bawah is not None and y_eval < batas_bawah:
            y_eval = batas_bawah
        if batas_atas is not None and y_eval > batas_atas:
            y_eval = batas_atas
        t = y_eval / skala
        hasil = 0.0
        for c in reversed(koef):
            hasil = hasil * t + c
        return hasil

    return angin


def profil_angin_uji(y: float) -> float:
    y_eval = max(0.0, min(160.0, y))
    return -4.0 - 0.03 * y_eval - 8.0 * math.sin(math.pi * y_eval / 120.0)


def buat_profil_angin_game(indeks_fase: int, level: int = 1) -> Callable[[float], float]:
    pola = [
        # (w0, kemiringan, amplitudo, panjang_gelombang, pergeseran)
        (-4.0, -0.025, -7.5, 120.0, 0.0),
        (5.0, -0.06, -9.0, 140.0, 0.4),
        (-9.0, 0.05, 8.0, 110.0, 0.9),
        (2.0, -0.08, 10.0, 130.0, 1.3),
        (-6.0, 0.02, -10.5, 100.0, 1.9),
    ]
    w0, kemiringan, amp, periode, geser = pola[(indeks_fase + level - 1) % len(pola)]
    skala_level = 1.0 + 0.12 * (level - 1)

    def angin_asli(y: float) -> float:
        y_eval = max(0.0, min(160.0, y))
        return (
            w0 * skala_level
            + kemiringan * y_eval
            + amp * math.sin(math.pi * y_eval / periode + geser)
        )

    return angin_asli
