"""Uji unit Modul 7: Euler dan RK4."""

import math

from numerik.lintasan import (
    langkah_euler,
    simulasi_lintasan,
    solusi_analitik_angin_tetap,
)


def test_manual_satu_langkah_euler() -> None:
    v0 = 60.0
    theta = math.radians(45.0)
    state_awal = (0.0, 0.0, v0 * math.cos(theta), v0 * math.sin(theta))
    hasil = langkah_euler(state_awal, h=0.1, fungsi_angin=lambda y: -10.0)

    assert abs(hasil[0] - 4.243) <= 0.001
    assert abs(hasil[1] - 4.243) <= 0.001
    assert abs(hasil[2] - 41.640) <= 0.001
    assert abs(hasil[3] - 40.809) <= 0.001


def test_rk4_terhadap_solusi_analitik() -> None:
    v0 = 60.0
    theta = math.radians(45.0)
    x_ref, t_ref = solusi_analitik_angin_tetap(v0, theta, w_konstan=-10.0)
    assert abs(x_ref - 159.825) <= 0.001
    assert abs(t_ref - 7.332) <= 0.001

    hasil = simulasi_lintasan(
        v0=v0,
        theta_rad=theta,
        fungsi_angin=lambda y: -10.0,
        h=0.02,
        metode="rk4",
    )
    assert abs(hasil.x_jatuh - x_ref) <= 0.01
    assert abs(hasil.t_jatuh - t_ref) <= 0.01
