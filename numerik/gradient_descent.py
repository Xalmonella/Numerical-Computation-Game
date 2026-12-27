"""Modul 10: Pembaruan sudut tembak kapal dengan Gradient Descent."""

from dataclasses import dataclass
import math

from .lintasan import G, K_DEFAULT, FungsiAngin, simulasi_lintasan

S_SKALA = 100.0
DELTA_RAD = math.radians(0.5)
BATAS_MIN_RAD = math.radians(5.0)
BATAS_MAX_RAD = math.radians(40.0)
ALPHA_KAPAL_1 = 0.005
ALPHA_KAPAL_2 = 0.03


@dataclass(frozen=True)
class HasilLangkahGD:
    theta_baru: float
    x_jatuh: float
    jarak_meleset: float
    biaya: float
    gradien: float


def fungsi_biaya(
    x_jatuh: float,
    jarak_target: float,
    s_skala: float = S_SKALA,
) -> float:
    return ((x_jatuh - jarak_target) / s_skala) ** 2


def perbarui_sudut_kapal(
    theta_rad: float,
    jarak_target: float,
    v0: float,
    fungsi_angin: FungsiAngin,
    alpha: float,
    delta_rad: float = DELTA_RAD,
    s_skala: float = S_SKALA,
    h: float = 0.02,
    g: float = G,
    k: float = K_DEFAULT,
    balik_angin: bool = True,
) -> HasilLangkahGD:
    if balik_angin:
        angin_efektif: FungsiAngin = lambda y: -fungsi_angin(y)
    else:
        angin_efektif = fungsi_angin

    hasil_plus = simulasi_lintasan(
        v0=v0,
        theta_rad=theta_rad + delta_rad,
        fungsi_angin=angin_efektif,
        h=h,
        metode="rk4",
        g=g,
        k=k,
        simpan_lintasan=False,
    )
    hasil_minus = simulasi_lintasan(
        v0=v0,
        theta_rad=theta_rad - delta_rad,
        fungsi_angin=angin_efektif,
        h=h,
        metode="rk4",
        g=g,
        k=k,
        simpan_lintasan=False,
    )

    j_plus = fungsi_biaya(hasil_plus.x_jatuh, jarak_target, s_skala=s_skala)
    j_minus = fungsi_biaya(hasil_minus.x_jatuh, jarak_target, s_skala=s_skala)
    gradien = (j_plus - j_minus) / (2.0 * delta_rad)

    theta_baru = theta_rad - alpha * gradien
    theta_baru = max(BATAS_MIN_RAD, min(BATAS_MAX_RAD, theta_baru))

    hasil_baru = simulasi_lintasan(
        v0=v0,
        theta_rad=theta_baru,
        fungsi_angin=angin_efektif,
        h=h,
        metode="rk4",
        g=g,
        k=k,
        simpan_lintasan=False,
    )
    biaya_baru = fungsi_biaya(hasil_baru.x_jatuh, jarak_target, s_skala=s_skala)

    return HasilLangkahGD(
        theta_baru=theta_baru,
        x_jatuh=hasil_baru.x_jatuh,
        jarak_meleset=hasil_baru.x_jatuh - jarak_target,
        biaya=biaya_baru,
        gradien=gradien,
    )


def langkah_gd_analitik_tanpa_hambatan(
    theta_rad: float,
    jarak_target: float,
    v0: float,
    alpha: float,
    s_skala: float = S_SKALA,
    g: float = G,
) -> HasilLangkahGD:
    x_awal = (v0**2 * math.sin(2.0 * theta_rad)) / g
    dx_dtheta = (2.0 * v0**2 * math.cos(2.0 * theta_rad)) / g
    gradien = 2.0 * ((x_awal - jarak_target) / s_skala) * (dx_dtheta / s_skala)

    theta_baru = max(BATAS_MIN_RAD, min(BATAS_MAX_RAD, theta_rad - alpha * gradien))
    x_baru = (v0**2 * math.sin(2.0 * theta_baru)) / g
    biaya_baru = fungsi_biaya(x_baru, jarak_target, s_skala=s_skala)

    return HasilLangkahGD(
        theta_baru=theta_baru,
        x_jatuh=x_baru,
        jarak_meleset=x_baru - jarak_target,
        biaya=biaya_baru,
        gradien=gradien,
    )
