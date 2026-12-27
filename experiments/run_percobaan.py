"""Skrip benchmark untuk menjalankan keempat percobaan pada proposal tugas besar."""

import csv
import math
from pathlib import Path
import statistics
import sys
import time

AKAR_PROYEK = Path(__file__).resolve().parent.parent
if str(AKAR_PROYEK) not in sys.path:
    sys.path.insert(0, str(AKAR_PROYEK))

from numerik.angin import interpolasi_lagrange, profil_angin_uji
from numerik.gradient_descent import ALPHA_KAPAL_1, ALPHA_KAPAL_2, perbarui_sudut_kapal
from numerik.lintasan import simulasi_lintasan, solusi_analitik_angin_tetap
from numerik.monte_carlo import simulasi_monte_carlo

FOLDER_HASIL = Path(__file__).resolve().parent / "hasil"


def simpan_csv(nama_file: str, header: list[str], baris: list[list[object]]) -> Path:
    FOLDER_HASIL.mkdir(parents=True, exist_ok=True)
    jalur = FOLDER_HASIL / nama_file
    with jalur.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(baris)
    return jalur


def percobaan_modul7() -> str:
    v0 = 60.0
    theta = math.radians(45.0)
    w_tetap = -10.0
    pusat_kapal = 170.5
    radius = 10.0

    x_ref, t_ref = solusi_analitik_angin_tetap(v0, theta, w_tetap)
    baris = []
    ringkas = [
        "=== Percobaan Modul 7: Langkah waktu h pada Euler ===",
        f"Tetap: Euler, v0=60 m/s, theta=45 deg, w=-10 m/s, k=0.15 1/s, kapal={pusat_kapal} m",
        f"Acuan analitik: x={x_ref:.3f} m, t={t_ref:.3f} s",
    ]
    for h in (0.1, 0.02):
        hasil = simulasi_lintasan(v0, theta, lambda y: w_tetap, h=h, metode="euler")
        galat = abs(hasil.x_jatuh - x_ref)
        kena = abs(hasil.x_jatuh - pusat_kapal) <= radius
        baris.append([h, f"{hasil.x_jatuh:.3f}", f"{galat:.3f}", hasil.jumlah_langkah, kena])
        ringkas.append(
            f"  h={h:<4} -> x={hasil.x_jatuh:.3f} m | galat={galat:.3f} m | "
            f"langkah={hasil.jumlah_langkah} | kena={kena}"
        )

    simpan_csv(
        "percobaan_modul7.csv",
        ["h_s", "x_jatuh_m", "galat_m", "jumlah_langkah", "kena_kapal_170_5m"],
        baris,
    )
    return "\n".join(ringkas)


def percobaan_modul8() -> str:
    v0 = 80.0
    theta = math.radians(60.0)
    x_asli = simulasi_lintasan(v0, theta, profil_angin_uji, h=0.02, metode="rk4").x_jatuh
    konfig = [
        ("n=3", (0.0, 80.0, 160.0)),
        ("n=5", (0.0, 40.0, 80.0, 120.0, 160.0)),
    ]

    baris = []
    ringkas = [
        "=== Percobaan Modul 8: Jumlah titik ukur n pada Lagrange ===",
        f"Tetap: profil w_uji(y) [0..160 m], v0=80 m/s, theta=60 deg | x_asli={x_asli:.3f} m",
    ]
    for label, ys in konfig:
        data = {y: profil_angin_uji(y) for y in ys}
        galat_list = [abs(interpolasi_lagrange(float(y), data) - profil_angin_uji(float(y))) for y in range(161)]
        galat_rata = sum(galat_list) / len(galat_list)
        galat_maks = max(galat_list)
        x_pred = simulasi_lintasan(
            v0,
            theta,
            lambda y, d=data: interpolasi_lagrange(y, d),
            h=0.02,
            metode="rk4",
        ).x_jatuh
        selisih_x = abs(x_pred - x_asli)
        baris.append([label, len(ys), f"{galat_rata:.3f}", f"{galat_maks:.3f}", f"{x_pred:.3f}", f"{selisih_x:.3f}"])
        ringkas.append(
            f"  {label} ({', '.join(str(int(y)) for y in ys)} m) -> "
            f"galat_rata={galat_rata:.3f} m/s | galat_maks={galat_maks:.3f} m/s | "
            f"x_pred={x_pred:.3f} m | selisih_x={selisih_x:.3f} m"
        )

    simpan_csv(
        "percobaan_modul8.csv",
        ["konfigurasi", "jumlah_titik", "galat_rata_ms", "galat_maks_ms", "x_pred_m", "selisih_x_m"],
        baris,
    )
    return "\n".join(ringkas)


def percobaan_modul9() -> str:
    v0 = 60.0
    theta = math.radians(45.0)
    pusat_kapal = 165.0
    p_acuan = 0.568
    daftar_seed = list(range(1, 31))

    baris = []
    ringkas = [
        "=== Percobaan Modul 9: Jumlah sampel N pada Monte Carlo ===",
        f"Tetap: v0=60 m/s, theta=45 deg, w=-10 m/s, sigma_w=4, sigma_v=0, kapal=165 m, 30 seed",
    ]
    for n_sampel in (100, 2000):
        estimasi = []
        galat_mutlak = []
        waktu_ms_list = []
        for seed in daftar_seed:
            mulai = time.perf_counter()
            hasil = simulasi_monte_carlo(
                v0=v0,
                theta_rad=theta,
                pusat_kapal=pusat_kapal,
                fungsi_angin=lambda y: -10.0,
                n_sampel=n_sampel,
                seed=seed,
                sigma_w=4.0,
                sigma_v=0.0,
                h=0.1,
                radius_kena=10.0,
            )
            durasi_ms = (time.perf_counter() - mulai) * 1000.0
            estimasi.append(hasil.peluang)
            galat_mutlak.append(abs(hasil.peluang - p_acuan))
            waktu_ms_list.append(durasi_ms)

        rata_galat = statistics.mean(galat_mutlak)
        simp_baku = statistics.stdev(estimasi)
        rata_waktu = statistics.mean(waktu_ms_list)
        min_persen = min(estimasi) * 100.0
        maks_persen = max(estimasi) * 100.0
        baris.append([
            n_sampel,
            f"{rata_galat:.4f}",
            f"{simp_baku:.4f}",
            f"{rata_waktu:.2f}",
            f"{min_persen:.1f}",
            f"{maks_persen:.1f}",
        ])
        ringkas.append(
            f"  N={n_sampel:<4} -> galat_rata={rata_galat:.4f} | stdev={simp_baku:.4f} | "
            f"waktu_rata={rata_waktu:.2f} ms | rentang_tampil={min_persen:.1f}%..{maks_persen:.1f}%"
        )

    simpan_csv(
        "percobaan_modul9.csv",
        ["N", "galat_rata", "stdev_estimasi", "waktu_rata_ms", "persen_min", "persen_maks"],
        baris,
    )
    return "\n".join(ringkas)


def percobaan_modul10() -> str:
    v0 = 70.0
    jarak_d = 180.0
    theta_awal = math.radians(12.0)

    baris = []
    ringkas = [
        "=== Percobaan Modul 10: Laju belajar alpha pada Gradient Descent ===",
        "Tetap: v0=70 m/s, angin searah 10 m/s, d=180 m, theta0=12 deg, 10 iterasi",
    ]
    for label, alpha in (("Kapal 1", ALPHA_KAPAL_1), ("Kapal 2", ALPHA_KAPAL_2)):
        theta = theta_awal
        iter_dekat_5m = None
        meleset_list = []
        for it in range(1, 11):
            hasil = perbarui_sudut_kapal(
                theta_rad=theta,
                jarak_target=jarak_d,
                v0=v0,
                fungsi_angin=lambda y: 10.0,
                alpha=alpha,
                balik_angin=False,
            )
            theta = hasil.theta_baru
            meleset_list.append(hasil.jarak_meleset)
            if iter_dekat_5m is None and abs(hasil.jarak_meleset) <= 5.0:
                iter_dekat_5m = it
            baris.append([
                label,
                alpha,
                it,
                f"{math.degrees(theta):.2f}",
                f"{hasil.x_jatuh:.2f}",
                f"{hasil.jarak_meleset:+.2f}",
            ])

        ringkas.append(
            f"  {label} (alpha={alpha}) -> iter pertama |meleset|<=5 m: {iter_dekat_5m}"
        )
        ringkas.append(
            "    meleset (m): " + ", ".join(f"{m:+.2f}" for m in meleset_list)
        )

    simpan_csv(
        "percobaan_modul10.csv",
        ["jenis_kapal", "alpha", "iterasi", "sudut_deg", "x_jatuh_m", "jarak_meleset_m"],
        baris,
    )
    return "\n".join(ringkas)


def main() -> None:
    bagian = [
        percobaan_modul7(),
        percobaan_modul8(),
        percobaan_modul9(),
        percobaan_modul10(),
    ]
    teks = "\n\n".join(bagian) + "\n"
    FOLDER_HASIL.mkdir(parents=True, exist_ok=True)
    (FOLDER_HASIL / "ringkasan_benchmark.txt").write_text(teks, encoding="utf-8")
    print(teks)
    print(f"CSV dan ringkasan disimpan ke: {FOLDER_HASIL}")


if __name__ == "__main__":
    main()
