"""Uji unit Modul 10: Pembaruan sudut tembak kapal dengan Gradient Descent."""

import math

from numerik.gradient_descent import (
    BATAS_MAX_RAD,
    BATAS_MIN_RAD,
    langkah_gd_analitik_tanpa_hambatan,
    perbarui_sudut_kapal,
)
from numerik.lintasan import G


def test_manual_satu_iterasi_analitik() -> None:
    hasil = langkah_gd_analitik_tanpa_hambatan(
        theta_rad=math.radians(20.0),
        jarak_target=200.0,
        v0=50.0,
        alpha=0.01,
    )
    assert abs(math.degrees(hasil.theta_baru) - 21.62) <= 0.01


def test_acuan_tiga_puluh_iterasi() -> None:
    theta_acuan = 0.5 * math.asin((G * 200.0) / (50.0**2))
    assert abs(math.degrees(theta_acuan) - 25.85) <= 0.01

    theta = math.radians(20.0)
    for _ in range(30):
        hasil = perbarui_sudut_kapal(
            theta_rad=theta,
            jarak_target=200.0,
            v0=50.0,
            fungsi_angin=lambda y: 0.0,
            alpha=0.01,
            k=0.0,
            balik_angin=False,
        )
        theta = hasil.theta_baru

    assert abs(math.degrees(theta) - math.degrees(theta_acuan)) <= 0.1


def test_batas_sudut_dan_pembalikan_angin() -> None:
    hasil_bawah = perbarui_sudut_kapal(
        theta_rad=math.radians(5.0),
        jarak_target=10.0,
        v0=90.0,
        fungsi_angin=lambda y: 0.0,
        alpha=1.0,
        balik_angin=True,
    )
    assert hasil_bawah.theta_baru >= BATAS_MIN_RAD
    assert hasil_bawah.theta_baru <= BATAS_MAX_RAD

    # Angin global +10 m/s (ke laut) berarti melawan tembakan kapal (ke pantai).
    hasil_lawan = perbarui_sudut_kapal(
        theta_rad=math.radians(20.0),
        jarak_target=150.0,
        v0=60.0,
        fungsi_angin=lambda y: 10.0,
        alpha=0.0,
        balik_angin=True,
    )
    hasil_searah = perbarui_sudut_kapal(
        theta_rad=math.radians(20.0),
        jarak_target=150.0,
        v0=60.0,
        fungsi_angin=lambda y: -10.0,
        alpha=0.0,
        balik_angin=True,
    )
    assert hasil_searah.x_jatuh > hasil_lawan.x_jatuh
