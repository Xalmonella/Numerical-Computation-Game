"""Uji unit Modul 8: Interpolasi polinom Lagrange."""

from numerik.angin import buat_fungsi_angin_lagrange, interpolasi_lagrange


def test_manual_lagrange_y25() -> None:
    data = {0.0: -4.0, 50.0: -10.0, 100.0: -8.0}
    hasil = interpolasi_lagrange(25.0, data)
    assert abs(hasil - (-8.0)) <= 1e-9


def test_nilai_tepat_di_titik_ukur() -> None:
    data = {0.0: -4.0, 40.0: -12.0, 80.0: -13.0, 120.0: -8.0, 160.0: -15.0}
    for y_i, w_i in data.items():
        hasil = interpolasi_lagrange(y_i, data)
        assert abs(hasil - w_i) <= 1e-9


def test_clamp_dan_pembaruan_titik() -> None:
    data = {0.0: -4.0, 80.0: -10.0, 160.0: -8.0}
    assert abs(interpolasi_lagrange(220.0, data) - interpolasi_lagrange(160.0, data)) <= 1e-12
    assert abs(interpolasi_lagrange(-10.0, data) - interpolasi_lagrange(0.0, data)) <= 1e-12

    data[80.0] = -14.0
    assert abs(interpolasi_lagrange(80.0, data) - (-14.0)) <= 1e-9


def test_fungsi_angin_polinom_setara_dan_snapshot() -> None:
    data = {0.0: -4.0, 40.0: -12.0, 80.0: -13.0, 120.0: -8.0, 160.0: -15.0}
    angin = buat_fungsi_angin_lagrange(data)
    for y in (-20.0, 0.0, 25.0, 77.0, 120.0, 160.0, 210.0):
        assert abs(angin(y) - interpolasi_lagrange(y, data)) <= 1e-9

    data[40.0] = 99.0
    assert abs(angin(40.0) - (-12.0)) <= 1e-9
