"""Uji unit Modul 9: Estimasi peluang kena dengan Monte Carlo."""

import math

from numerik.monte_carlo import evaluasi_sampel_monte_carlo, simulasi_monte_carlo


def test_manual_sepuluh_sampel() -> None:
    simpangan = [-6, -4, -2, -1, 0, 1, 2, 3, 5, 6]
    sampel = [(60.0, float(d)) for d in simpangan]
    hasil = evaluasi_sampel_monte_carlo(
        v0=60.0,
        theta_rad=math.radians(45.0),
        pusat_kapal=165.0,
        fungsi_angin=lambda y: -10.0,
        daftar_sampel=sampel,
        h=0.1,
        radius_kena=10.0,
    )
    assert hasil.n_kena == 6
    assert abs(hasil.peluang - 0.6) <= 1e-9
    assert abs(hasil.se - 0.155) <= 0.001


def test_acuan_dua_ribu_sampel() -> None:
    hasil = simulasi_monte_carlo(
        v0=60.0,
        theta_rad=math.radians(45.0),
        pusat_kapal=165.0,
        fungsi_angin=lambda y: -10.0,
        n_sampel=2000,
        seed=42,
        sigma_w=4.0,
        sigma_v=0.0,
        h=0.1,
        radius_kena=10.0,
    )
    assert abs(hasil.peluang - 0.568) <= 0.033


def test_reproducibility_seed() -> None:
    a = simulasi_monte_carlo(60.0, math.radians(45.0), 165.0, lambda y: -10.0, n_sampel=100, seed=7)
    b = simulasi_monte_carlo(60.0, math.radians(45.0), 165.0, lambda y: -10.0, n_sampel=100, seed=7)
    assert a.n_kena == b.n_kena
    assert a.titik_jatuh == b.titik_jatuh
