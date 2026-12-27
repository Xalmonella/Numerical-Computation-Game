"""Uji penjangkaran garis lintasan visual ke ujung laras meriam."""

import math

import pytest

from game import config
from game.renderer import Renderer


def _renderer_tanpa_layar(lebar: int = 1360, tinggi: int = 768) -> Renderer:
    renderer = object.__new__(Renderer)
    renderer.vp = config.Viewport.dari_ukuran(lebar, tinggi)
    return renderer


def test_titik_awal_lintasan_menempel_di_ujung_laras_dan_akhir_tetap() -> None:
    renderer = _renderer_tanpa_layar()
    vp = renderer.vp
    lintasan = [(0.0, 0.0), (0.8754, 0.8735), (120.0, 30.0), (165.0338, 0.0)]
    x0, ax, ay = renderer._arah_awal_lintasan(lintasan)

    muzzle = renderer._muzzle_layar(x0, ax, ay)
    awal = renderer._ke_layar_titik(x0, ax, ay, *lintasan[0], 0.0)
    assert awal == pytest.approx(muzzle)
    gx, gy = vp.ke_layar(x0, 0.0)
    assert muzzle[0] > gx
    assert muzzle[1] < gy

    akhir = renderer._ke_layar_titik(x0, ax, ay, *lintasan[-1], 1.0)
    assert akhir == pytest.approx(vp.ke_layar(*lintasan[-1]))


@pytest.mark.parametrize("indeks_pos", [0, 1])
@pytest.mark.parametrize("sudut_deg", [10.0, 45.0, 80.0])
def test_ujung_laras_berada_di_atas_landasan_semua_pos_dan_sudut(
    indeks_pos: int,
    sudut_deg: float,
) -> None:
    renderer = _renderer_tanpa_layar(1920, 1080)
    vp = renderer.vp
    x0 = config.POSISI_MERIAM_M[indeks_pos]
    rad = math.radians(sudut_deg)
    ax, ay = math.cos(rad), math.sin(rad)

    muzzle = renderer._muzzle_layar(x0, ax, ay)
    gx, gy = vp.ke_layar(x0, 0.0)
    assert muzzle[0] > gx
    assert muzzle[1] < gy

    # Titik antara tetap bergeser dari kurva dunia, tetapi konvergen ke x jatuh asli.
    titik_tengah = renderer._ke_layar_titik(x0, ax, ay, 80.0, 35.0, 0.5)
    dunia_tengah = vp.ke_layar(80.0, 35.0)
    assert titik_tengah[0] > dunia_tengah[0]
    assert titik_tengah[1] < dunia_tengah[1]
    assert renderer._ke_layar_titik(x0, ax, ay, 80.0, 35.0, 1.0) == pytest.approx(dunia_tengah)
