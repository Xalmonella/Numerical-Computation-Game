"""Modul 7: Simulasi lintasan peluru dengan metode Euler dan RK4."""

from dataclasses import dataclass
import math
from typing import Callable

G = 9.81
K_DEFAULT = 0.15

State = tuple[float, float, float, float]
FungsiAngin = Callable[[float], float]


@dataclass(frozen=True)
class HasilLintasan:
    x_jatuh: float
    t_jatuh: float
    jumlah_langkah: int
    lintasan: list[tuple[float, float]]


def turunan(
    state: State,
    fungsi_angin: FungsiAngin,
    g: float = G,
    k: float = K_DEFAULT,
) -> State:
    x, y, vx, vy = state
    w_y = fungsi_angin(y)
    dx_dt = vx
    dy_dt = vy
    dvx_dt = -k * (vx - w_y)
    dvy_dt = -g - k * vy
    return (dx_dt, dy_dt, dvx_dt, dvy_dt)


def langkah_euler(
    state: State,
    h: float,
    fungsi_angin: FungsiAngin,
    g: float = G,
    k: float = K_DEFAULT,
) -> State:
    f = turunan(state, fungsi_angin, g=g, k=k)
    return (
        state[0] + h * f[0],
        state[1] + h * f[1],
        state[2] + h * f[2],
        state[3] + h * f[3],
    )


def langkah_rk4(
    state: State,
    h: float,
    fungsi_angin: FungsiAngin,
    g: float = G,
    k: float = K_DEFAULT,
) -> State:
    setengah_h = 0.5 * h
    k1 = turunan(state, fungsi_angin, g=g, k=k)
    s2 = (
        state[0] + setengah_h * k1[0],
        state[1] + setengah_h * k1[1],
        state[2] + setengah_h * k1[2],
        state[3] + setengah_h * k1[3],
    )
    k2 = turunan(s2, fungsi_angin, g=g, k=k)
    s3 = (
        state[0] + setengah_h * k2[0],
        state[1] + setengah_h * k2[1],
        state[2] + setengah_h * k2[2],
        state[3] + setengah_h * k2[3],
    )
    k3 = turunan(s3, fungsi_angin, g=g, k=k)
    s4 = (
        state[0] + h * k3[0],
        state[1] + h * k3[1],
        state[2] + h * k3[2],
        state[3] + h * k3[3],
    )
    k4 = turunan(s4, fungsi_angin, g=g, k=k)
    faktor = h / 6.0
    return (
        state[0] + faktor * (k1[0] + 2.0 * k2[0] + 2.0 * k3[0] + k4[0]),
        state[1] + faktor * (k1[1] + 2.0 * k2[1] + 2.0 * k3[1] + k4[1]),
        state[2] + faktor * (k1[2] + 2.0 * k2[2] + 2.0 * k3[2] + k4[2]),
        state[3] + faktor * (k1[3] + 2.0 * k2[3] + 2.0 * k3[3] + k4[3]),
    )


def simulasi_lintasan(
    v0: float,
    theta_rad: float,
    fungsi_angin: FungsiAngin,
    h: float = 0.02,
    metode: str = "rk4",
    g: float = G,
    k: float = K_DEFAULT,
    x_awal: float = 0.0,
    simpan_lintasan: bool = True,
    maks_langkah: int = 100_000,
) -> HasilLintasan:
    if h <= 0.0:
        raise ValueError("Langkah waktu h harus lebih besar dari 0.")

    metode_kecil = metode.lower()
    if metode_kecil == "rk4":
        step_fn = langkah_rk4
    elif metode_kecil == "euler":
        step_fn = langkah_euler
    else:
        raise ValueError(f"Metode tidak dikenal: {metode!r}. Pilih 'euler' atau 'rk4'.")

    state: State = (
        x_awal,
        0.0,
        v0 * math.cos(theta_rad),
        v0 * math.sin(theta_rad),
    )
    t = 0.0
    jumlah_langkah = 0
    lintasan: list[tuple[float, float]] = [(x_awal, 0.0)] if simpan_lintasan else []

    # Minimal satu langkah dijalankan dulu supaya y=0 pada t=0 tidak langsung menghentikan loop.
    while jumlah_langkah < maks_langkah:
        state_baru = step_fn(state, h, fungsi_angin, g=g, k=k)
        t_baru = t + h
        jumlah_langkah += 1

        if state_baru[1] <= 0.0:
            dy = state[1] - state_baru[1]
            rasio = 0.0 if dy == 0.0 else state[1] / dy
            x_jatuh = state[0] + rasio * (state_baru[0] - state[0])
            t_jatuh = t + rasio * h
            if simpan_lintasan:
                lintasan.append((x_jatuh, 0.0))
            return HasilLintasan(
                x_jatuh=x_jatuh,
                t_jatuh=t_jatuh,
                jumlah_langkah=jumlah_langkah,
                lintasan=lintasan,
            )

        state = state_baru
        t = t_baru
        if simpan_lintasan:
            lintasan.append((state[0], state[1]))

    raise RuntimeError(
        f"Simulasi melewati batas {maks_langkah} langkah tanpa menyentuh y <= 0."
    )


def solusi_analitik_angin_tetap(
    v0: float,
    theta_rad: float,
    w_konstan: float,
    g: float = G,
    k: float = K_DEFAULT,
    tol: float = 1e-12,
) -> tuple[float, float]:
    vx0 = v0 * math.cos(theta_rad)
    vy0 = v0 * math.sin(theta_rad)

    if k == 0.0:
        t_jatuh = (2.0 * vy0) / g
        x_jatuh = vx0 * t_jatuh
        return (x_jatuh, t_jatuh)

    def y_pada(t: float) -> float:
        return (vy0 + g / k) * (1.0 - math.exp(-k * t)) / k - (g / k) * t

    bawah = 1e-9
    atas = max(1.0, (2.0 * vy0) / g)
    while y_pada(atas) > 0.0:
        atas *= 2.0

    for _ in range(200):
        tengah = 0.5 * (bawah + atas)
        if y_pada(tengah) > 0.0:
            bawah = tengah
        else:
            atas = tengah
        if atas - bawah <= tol:
            break

    t_jatuh = 0.5 * (bawah + atas)
    x_jatuh = w_konstan * t_jatuh + (vx0 - w_konstan) * (1.0 - math.exp(-k * t_jatuh)) / k
    return (x_jatuh, t_jatuh)
