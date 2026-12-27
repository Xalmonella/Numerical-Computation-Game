"""Manajemen keybind penuh & penyimpanan preferensi kontrol Meriam Pantai."""

from dataclasses import dataclass
import json
import os
from pathlib import Path

import pygame


@dataclass(frozen=True)
class DefinisiKontrol:
    aksi: str
    label: str
    kategori: str  # "tempur" atau "bidik"
    default_key: int


DAFTAR_KONTROL: tuple[DefinisiKontrol, ...] = (
    # Kolom Kiri: Aksi Tempur
    DefinisiKontrol("tembak", "Tembak Meriam", "tempur", pygame.K_SPACE),
    DefinisiKontrol("ganti_meriam", "Ganti Meriam P1 / P2", "tempur", pygame.K_q),
    DefinisiKontrol("suar", "Luncurkan Suar Angin", "tempur", pygame.K_f),
    DefinisiKontrol("target", "Ganti Target Kapal", "tempur", pygame.K_TAB),
    DefinisiKontrol("sampel", "Naikkan Sampel MC", "tempur", pygame.K_m),
    DefinisiKontrol("perbaiki_upgrade", "Perbaiki / Upgrade ($)", "tempur", pygame.K_e),
    DefinisiKontrol("ulang", "Ulang Gelombang", "tempur", pygame.K_r),
    # Kolom Kanan: Bidikan & Panel
    DefinisiKontrol("sudut_turun", "Sudut Meriam (-)", "bidik", pygame.K_LEFT),
    DefinisiKontrol("sudut_naik", "Sudut Meriam (+)", "bidik", pygame.K_RIGHT),
    DefinisiKontrol("v0_naik", "Kecepatan v0 (+)", "bidik", pygame.K_UP),
    DefinisiKontrol("v0_turun", "Kecepatan v0 (-)", "bidik", pygame.K_DOWN),
    DefinisiKontrol("inspector", "Inspektor Numerik", "bidik", pygame.K_i),
    DefinisiKontrol("suara", "Suara On / Off", "bidik", pygame.K_s),
)

DEFAULT_BINDINGS: dict[str, int] = {d.aksi: d.default_key for d in DAFTAR_KONTROL}
LABEL_AKSI: dict[str, str] = {d.aksi: d.label for d in DAFTAR_KONTROL}
DEFAULT_KEY_GANTI_MERIAM = DEFAULT_BINDINGS["ganti_meriam"]

# Tombol sistem yang tidak boleh ditimpa agar menu, navigasi fokus, & tinggi suar 1-5 selalu bisa dipakai
_TOMBOL_SISTEM_TETAP = frozenset(
    {
        pygame.K_ESCAPE,
        pygame.K_RETURN,
        pygame.K_KP_ENTER,
        pygame.K_F6,
        pygame.K_1,
        pygame.K_2,
        pygame.K_3,
        pygame.K_4,
        pygame.K_5,
        pygame.K_LSHIFT,
        pygame.K_RSHIFT,
        pygame.K_LCTRL,
        pygame.K_RCTRL,
        pygame.K_LALT,
        pygame.K_RALT,
        pygame.K_LMETA,
        pygame.K_RMETA,
        pygame.K_CAPSLOCK,
        pygame.K_NUMLOCK,
        pygame.K_SCROLLLOCK,
    }
)

_TOMBOL_TAMBAHAN_IZIN = frozenset(
    {
        pygame.K_SPACE,
        pygame.K_TAB,
        pygame.K_LEFT,
        pygame.K_RIGHT,
        pygame.K_UP,
        pygame.K_DOWN,
        pygame.K_BACKSPACE,
        pygame.K_MINUS,
        pygame.K_EQUALS,
        pygame.K_LEFTBRACKET,
        pygame.K_RIGHTBRACKET,
        pygame.K_SEMICOLON,
        pygame.K_QUOTE,
        pygame.K_COMMA,
        pygame.K_PERIOD,
        pygame.K_SLASH,
        pygame.K_BACKQUOTE,
    }
)

_NAMA_SINGKAT: dict[int, str] = {
    pygame.K_SPACE: "Space",
    pygame.K_TAB: "Tab",
    pygame.K_LEFT: "←",
    pygame.K_RIGHT: "→",
    pygame.K_UP: "↑",
    pygame.K_DOWN: "↓",
    pygame.K_BACKSPACE: "Bksp",
    pygame.K_MINUS: "-",
    pygame.K_EQUALS: "=",
    pygame.K_LEFTBRACKET: "[",
    pygame.K_RIGHTBRACKET: "]",
    pygame.K_SEMICOLON: ";",
    pygame.K_QUOTE: "'",
    pygame.K_COMMA: ",",
    pygame.K_PERIOD: ".",
    pygame.K_SLASH: "/",
    pygame.K_BACKQUOTE: "`",
}


def salin_default_bindings() -> dict[str, int]:
    return dict(DEFAULT_BINDINGS)


def nama_tombol(key: int) -> str:
    if key in _NAMA_SINGKAT:
        return _NAMA_SINGKAT[key]
    nama = pygame.key.name(key).strip()
    if not nama:
        return "?"
    return nama.upper() if len(nama) <= 3 else nama.title()


def tombol_bisa_dipakai(key: int) -> bool:
    if not isinstance(key, int) or isinstance(key, bool):
        return False
    if key in _TOMBOL_SISTEM_TETAP:
        return False
    if pygame.K_a <= key <= pygame.K_z:
        return True
    if pygame.K_0 <= key <= pygame.K_9:
        return True
    if pygame.K_F1 <= key <= pygame.K_F12:
        return True
    return key in _TOMBOL_TAMBAHAN_IZIN


def terapkan_binding(
    bindings: dict[str, int],
    aksi: str,
    key_baru: int,
) -> tuple[bool, str | None, str]:
    """Ubah keybind untuk `aksi`. Jika tombol sudah dipakai aksi lain, tukar otomatis (swap)."""
    if aksi not in DEFAULT_BINDINGS:
        return False, None, f"Aksi '{aksi}' tidak dikenal."
    if not tombol_bisa_dipakai(key_baru):
        return False, None, "Tombol sistem (Esc/Enter/F6/1-5/Shift/Ctrl) tidak dapat digunakan."

    key_lama = bindings.get(aksi, DEFAULT_BINDINGS[aksi])
    if key_baru == key_lama:
        return True, None, f"{LABEL_AKSI[aksi]} tetap memakai tombol {nama_tombol(key_baru)}."

    aksi_bentrok: str | None = None
    for lain, k_lain in bindings.items():
        if lain != aksi and k_lain == key_baru:
            aksi_bentrok = lain
            break

    bindings[aksi] = key_baru
    if aksi_bentrok is not None:
        bindings[aksi_bentrok] = key_lama
        pesan = (
            f"{LABEL_AKSI[aksi]} -> {nama_tombol(key_baru)} "
            f"(ditukar dengan {LABEL_AKSI[aksi_bentrok]} -> {nama_tombol(key_lama)})."
        )
        return True, aksi_bentrok, pesan

    return True, None, f"{LABEL_AKSI[aksi]} diubah ke tombol {nama_tombol(key_baru)}."


def _jalur_pengaturan() -> Path:
    if os.name == "nt":
        folder = Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
    else:
        folder = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    return folder / "MeriamPantai" / "settings.json"


def muat_bindings() -> tuple[dict[str, int], str | None]:
    bindings = salin_default_bindings()
    jalur = _jalur_pengaturan()
    try:
        isi = jalur.read_text(encoding="utf-8")
    except FileNotFoundError:
        return bindings, None
    except OSError as exc:
        return bindings, f"Gagal membaca pengaturan tersimpan: {exc}"

    try:
        data = json.loads(isi)
    except json.JSONDecodeError as exc:
        return bindings, f"File pengaturan rusak; kontrol bawaan digunakan ({exc})."

    if not isinstance(data, dict):
        return bindings, "Format pengaturan tidak valid; kontrol bawaan digunakan."

    # Dukung format baru {"bindings": {...}} maupun format lama {"ganti_meriam": int}
    raw_map = data.get("bindings") if isinstance(data.get("bindings"), dict) else data
    tidak_valid = False
    dipakai: set[int] = set()
    dimuat: dict[str, int] = {}

    for d in DAFTAR_KONTROL:
        val = raw_map.get(d.aksi)
        if val is None:
            continue
        if isinstance(val, int) and not isinstance(val, bool) and tombol_bisa_dipakai(val) and val not in dipakai:
            dimuat[d.aksi] = val
            dipakai.add(val)
        else:
            tidak_valid = True

    # Terapkan yang valid, lalu pastikan aksi sisanya tidak bentrok dengan yang dimuat
    for aksi, key_val in dimuat.items():
        terapkan_binding(bindings, aksi, key_val)

    if tidak_valid:
        return bindings, "Sebagian keybind tersimpan tidak valid; sisanya dikembalikan ke bawaan."
    return bindings, None


def simpan_bindings(bindings: dict[str, int]) -> None:
    bersih: dict[str, int] = {}
    dipakai: set[int] = set()
    for d in DAFTAR_KONTROL:
        val = bindings.get(d.aksi, d.default_key)
        if not tombol_bisa_dipakai(val):
            raise ValueError(f"Tombol tidak valid untuk '{d.aksi}'.")
        if val in dipakai:
            raise ValueError(f"Tombol duplikat untuk '{d.aksi}'.")
        bersih[d.aksi] = val
        dipakai.add(val)

    jalur = _jalur_pengaturan()
    jalur.parent.mkdir(parents=True, exist_ok=True)
    sementara = jalur.with_suffix(".tmp")
    payload = {
        "bindings": bersih,
        "ganti_meriam": bersih["ganti_meriam"],
    }
    sementara.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    sementara.replace(jalur)


def muat_key_ganti_meriam() -> tuple[int, str | None]:
    """Kompatibilitas helper tunggal: muat keybind ganti_meriam."""
    bindings, pesan = muat_bindings()
    return bindings["ganti_meriam"], pesan


def simpan_key_ganti_meriam(key: int) -> None:
    """Kompatibilitas helper tunggal: simpan keybind ganti_meriam."""
    if not tombol_bisa_dipakai(key):
        raise ValueError("Tombol untuk ganti meriam tidak valid.")
    bindings, _ = muat_bindings()
    terapkan_binding(bindings, "ganti_meriam", key)
    simpan_bindings(bindings)
