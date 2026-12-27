# Meriam Pantai

Tugas besar praktikum Komputasi Numerik (25TI3101), kelas 3B-D4 Teknik Informatika.

Anggota:
- Raden Muhammad Farhan Fauzan / 241524059 (Modul 7 dan Modul 8)
- Salman Alfarisi / 241524060 (Modul 9 dan Modul 10)

## Susunan folder

- `numerik/` : perhitungan murni Python tanpa SciPy atau NumPy (`lintasan.py`, `angin.py`, `monte_carlo.py`, `gradient_descent.py`).
- `game/` : aturan mode bertahan tanpa batas, entitas, konfigurasi, efek visual, sintesis suara prosedural, dan renderer Pygame.
- `tests/` : uji unit pytest untuk Modul 7 sampai 10 serta alur state game.
- `experiments/` : skrip `run_percobaan.py` untuk mengambil data tabel percobaan dan menyimpannya ke `experiments/hasil/`.
- `main.py` : titik masuk game.

## Menjalankan proyek

Pasang dependensi (disarankan Python 3.13):

```bash
pip install -r requirements.txt
```

Jalankan uji unit:

```bash
pytest -v
```

Jalankan benchmark percobaan proposal (tidak membutuhkan Pygame):

```bash
python experiments/run_percobaan.py
```

Jalankan game:

```bash
python main.py
```

## Kontrol tetikus dan papan ketik

- Seret di langit medan tempur: atur sudut dan kecepatan awal secara langsung
- Slider & tombol `-` / `+` di konsol bawah: atur sudut dan kecepatan awal secara presisi
- Roda gulir tetikus: ubah kecepatan awal (`Shift` + gulir untuk ubah sudut)
- Klik langsung pada kapal musuh: pilih target analisis Monte Carlo
- Klik langsung pada Pos P1 / P2 di benteng: ganti meriam aktif (instan, gratis)
- Klik baris ketinggian pada Grafik Angin Lagrange: pilih ketinggian suar (klik dua kali untuk langsung meluncurkan suar)
- Panah kiri/kanan: ubah sudut meriam; Panah atas/bawah: ubah kecepatan awal
- Tombol `1` sampai `5`: pilih ketinggian suar (0, 40, 80, 120, 160 m)
- `Space`: tembak meriam aktif (ada cooldown per pos)
- `F`: luncurkan suar pengukur angin Lagrange (gratis)
- `M`: naikkan jumlah sampel Monte Carlo dari 100 ke 500 lalu 2.000 (butuh dana)
- `Q`: ganti meriam aktif P1 <-> P2 (default; dapat diubah lewat Pengaturan)
- `E`: perbaiki benteng (+25 HP, $75) atau upgrade meriam (+15 damage, isi ulang lebih cepat) dengan dana
- `Tab`: ganti kapal target untuk estimasi Monte Carlo
- `Enter`: jalankan tombol yang sedang difokus, atau mulai ulang saat kalah
- `I` / `H`: buka atau tutup Inspektor Komputasi Numerik & Kontrol
- `F6` / `Shift+F6`: geser fokus tombol dengan papan ketik
- `S`: matikan/hidupkan suara
- `R`: ulang permainan dari Gelombang 1
- `Esc`: tutup jendela modal, atau keluar dari game
