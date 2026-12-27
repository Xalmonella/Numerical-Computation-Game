"""Modul 9: Estimasi peluang kena dengan simulasi Monte Carlo."""

from dataclasses import dataclass
import math
import random
from typing import Iterable

from .lintasan import G, K_DEFAULT, FungsiAngin, simulasi_lintasan


@dataclass(frozen=True)
class HasilMonteCarlo:
    peluang: float
    se: float
    n_kena: int
    n_sampel: int
    titik_jatuh: list[float]
    seed: int | None


def evaluasi_sampel_monte_carlo(
    v0: float,
    theta_rad: float,
    pusat_kapal: float,
    fungsi_angin: FungsiAngin,
    daftar_sampel: Iterable[tuple[float, float]],
    h: float = 0.1,
    radius_kena: float = 10.0,
    g: float = G,
    k: float = K_DEFAULT,
    x_awal: float = 0.0,
    seed: int | None = None,
) -> HasilMonteCarlo:
    n_kena = 0
    n_sampel = 0
    titik_jatuh: list[float] = []

    for v0_i, delta_i in daftar_sampel:
        n_sampel += 1

        def angin_sampel(y: float, d: float = delta_i) -> float:
            return fungsi_angin(y) + d

        hasil = simulasi_lintasan(
            v0=v0_i,
            theta_rad=theta_rad,
            fungsi_angin=angin_sampel,
            h=h,
            metode="rk4",
            g=g,
            k=k,
            x_awal=x_awal,
            simpan_lintasan=False,
        )
        titik_jatuh.append(hasil.x_jatuh)
        if abs(hasil.x_jatuh - pusat_kapal) <= radius_kena:
            n_kena += 1

    if n_sampel == 0:
        raise ValueError("Daftar sampel Monte Carlo tidak boleh kosong.")

    p_hat = n_kena / n_sampel
    se = math.sqrt(p_hat * (1.0 - p_hat) / n_sampel)
    return HasilMonteCarlo(
        peluang=p_hat,
        se=se,
        n_kena=n_kena,
        n_sampel=n_sampel,
        titik_jatuh=titik_jatuh,
        seed=seed,
    )


def simulasi_monte_carlo(
    v0: float,
    theta_rad: float,
    pusat_kapal: float,
    fungsi_angin: FungsiAngin,
    n_sampel: int = 100,
    seed: int = 42,
    sigma_w: float = 4.0,
    sigma_v: float = 1.0,
    h: float = 0.1,
    radius_kena: float = 10.0,
    g: float = G,
    k: float = K_DEFAULT,
    x_awal: float = 0.0,
) -> HasilMonteCarlo:
    if n_sampel <= 0:
        raise ValueError("Jumlah sampel harus lebih besar dari 0.")

    rng = random.Random(seed)
    daftar_sampel = [
        (
            v0 if sigma_v == 0.0 else rng.gauss(v0, sigma_v),
            0.0 if sigma_w == 0.0 else rng.gauss(0.0, sigma_w),
        )
        for _ in range(n_sampel)
    ]
    return evaluasi_sampel_monte_carlo(
        v0=v0,
        theta_rad=theta_rad,
        pusat_kapal=pusat_kapal,
        fungsi_angin=fungsi_angin,
        daftar_sampel=daftar_sampel,
        h=h,
        radius_kena=radius_kena,
        g=g,
        k=k,
        x_awal=x_awal,
        seed=seed,
    )
