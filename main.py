"""Titik masuk game Meriam Pantai (Pygame 2.6.1 / pygame-ce)."""

import sys
import pygame

from game import config
from game.audio import AudioManager
from game.effects import EffectsSystem
from game.renderer import Renderer
from game.settings import (
    DEFAULT_BINDINGS,
    LABEL_AKSI,
    muat_bindings,
    nama_tombol,
    salin_default_bindings,
    simpan_bindings,
    terapkan_binding,
)
from game.state import (
    FASE_GILIRAN_PEMAIN,
    FASE_KALAH,
    GameState,
)


def _simpan_pengaturan_kontrol(renderer: Renderer, pesan_sukses: str = "") -> None:
    try:
        simpan_bindings(renderer.bindings)
    except OSError as exc:
        print(f"Gagal menyimpan pengaturan kontrol: {exc}", file=sys.stderr)
        renderer.pesan_pengaturan = (
            "Gagal menyimpan ke disk. Perubahan hanya berlaku untuk sesi ini."
        )
    else:
        renderer.pesan_pengaturan = (
            f"{pesan_sukses} Disimpan." if pesan_sukses else "Pengaturan kontrol disimpan."
        )


def _tangani_key_pengaturan(key: int, renderer: Renderer) -> bool:
    aksi = getattr(renderer, "aksi_menunggu_binding", None)
    if aksi is None:
        return False
    if key == pygame.K_ESCAPE:
        renderer.aksi_menunggu_binding = None
        renderer.pesan_pengaturan = "Perubahan tombol dibatalkan."
        return True
    ok, _, pesan = terapkan_binding(renderer.bindings, aksi, key)
    if not ok:
        renderer.pesan_pengaturan = pesan
    else:
        renderer.aksi_menunggu_binding = None
        _simpan_pengaturan_kontrol(renderer, pesan)
    return True


def tangani_aksi_tombol(
    state: GameState,
    nama: str,
    renderer: Renderer | None = None,
    effects: EffectsSystem | None = None,
    audio: AudioManager | None = None,
) -> None:
    if nama == "pengaturan" and renderer is not None:
        renderer.tampil_pengaturan = True
        renderer.tampil_riwayat = False
        renderer.tampil_inspector = False
        renderer.aksi_menunggu_binding = None
        renderer.indeks_fokus = -1
        if audio:
            audio.mainkan("klik")
        return
    if nama == "riwayat_skor" and renderer is not None:
        renderer.tampil_riwayat = True
        renderer.tampil_pengaturan = False
        renderer.tampil_inspector = False
        renderer.aksi_menunggu_binding = None
        renderer.indeks_fokus = -1
        if audio:
            audio.mainkan("klik")
        return
    if nama == "tutup_riwayat" and renderer is not None:
        renderer.tampil_riwayat = False
        renderer.indeks_fokus = -1
        if audio:
            audio.mainkan("klik")
        return
    if nama == "hapus_riwayat" and renderer is not None:
        if state is not None:
            state.reset_riwayat_skor()
        if audio:
            audio.mainkan("klik")
        return
    if nama.startswith("ubah_bind_") and renderer is not None:
        aksi_target = nama[len("ubah_bind_") :]
        if aksi_target in DEFAULT_BINDINGS:
            renderer.aksi_menunggu_binding = aksi_target
            renderer.pesan_pengaturan = (
                f"Tekan tombol baru untuk '{LABEL_AKSI[aksi_target]}' (Esc untuk batal)."
            )
            if audio:
                audio.mainkan("klik")
        return
    if nama == "ubah_binding" and renderer is not None:
        renderer.aksi_menunggu_binding = "ganti_meriam"
        renderer.pesan_pengaturan = (
            f"Tekan tombol baru untuk '{LABEL_AKSI['ganti_meriam']}' (Esc untuk batal)."
        )
        return
    if nama in ("reset_semua_binding", "default_binding") and renderer is not None:
        renderer.bindings = salin_default_bindings()
        renderer.aksi_menunggu_binding = None
        _simpan_pengaturan_kontrol(renderer, "Semua kontrol dikembalikan ke bawaan.")
        if audio:
            audio.mainkan("klik")
        return
    if nama == "tutup_pengaturan" and renderer is not None:
        renderer.tampil_pengaturan = False
        renderer.aksi_menunggu_binding = None
        renderer.indeks_fokus = -1
        if audio:
            audio.mainkan("klik")
        return
    if nama == "mulai_endless" and renderer is not None:
        state.ulang_game()
        renderer.tampil_briefing = False
        renderer.indeks_fokus = -1
        if effects:
            effects.reset()
        if audio:
            audio.mainkan("klik")
        return
    if nama == "tutup_modal" and renderer is not None:
        renderer.tampil_inspector = False
        renderer.tampil_briefing = False
        renderer.indeks_fokus = -1
        if audio:
            audio.mainkan("klik")
        return
    if nama == "inspector" and renderer is not None:
        renderer.tampil_briefing = False
        renderer.tampil_inspector = not renderer.tampil_inspector
        renderer.indeks_fokus = -1
        if audio:
            audio.mainkan("klik")
        return
    if nama == "toggle_angin" and renderer is not None:
        renderer.panel_angin_terbuka = not renderer.panel_angin_terbuka
        if audio:
            audio.mainkan("klik")
        return
    if nama == "suara" and audio is not None:
        audio.toggle()
        if audio.aktif:
            audio.mainkan("klik")
        return

    if nama == "tembak":
        state.tembak_pemain()
    elif nama == "suar":
        state.luncurkan_suar()
    elif nama == "sampel":
        if state.tambah_sampel_mc() and audio:
            audio.mainkan("klik")
    elif nama == "pindah":
        state.pindah_meriam()
    elif nama == "perbaiki_upgrade":
        if state.aksi_perbaiki_atau_upgrade() and audio:
            audio.mainkan("klik")
    elif nama == "target":
        state.ganti_target()
        if audio:
            audio.mainkan("klik")
    elif nama == "ulang":
        state.ulang_game()
        if effects:
            effects.reset()
        if audio:
            audio.mainkan("klik")
    elif nama == "sudut_kurang":
        state.ubah_sudut(-1.0)
    elif nama == "sudut_tambah":
        state.ubah_sudut(1.0)
    elif nama == "v0_kurang":
        state.ubah_kecepatan(-1.0)
    elif nama == "v0_tambah":
        state.ubah_kecepatan(1.0)
    elif nama.startswith("kapal_"):
        id_kapal = int(nama.split("_")[1])
        if state.pilih_target_id(id_kapal) and audio:
            audio.mainkan("klik")
    elif nama.startswith("pos_"):
        idx_pos = int(nama.split("_")[1])
        state.pindah_ke_pos(idx_pos)
    elif nama.startswith("suar_alt_"):
        idx_alt = int(nama.split("_")[2])
        state.pilih_ketinggian_suar(idx_alt)
        if audio:
            audio.mainkan("klik")


def _terapkan_slider(
    slider_aktif: str,
    mouse_x: int,
    renderer: Renderer,
    state: GameState,
) -> None:
    if slider_aktif == "sudut":
        r = renderer.slider_sudut_rect
        rasio = max(0.0, min(1.0, (mouse_x - r.x) / max(1, r.w)))
        state.set_sudut(config.SUDUT_MIN_DEG + rasio * (config.SUDUT_MAKS_DEG - config.SUDUT_MIN_DEG))
    elif slider_aktif == "v0":
        r = renderer.slider_v0_rect
        rasio = max(0.0, min(1.0, (mouse_x - r.x) / max(1, r.w)))
        state.set_kecepatan(config.V0_MIN + rasio * (config.V0_MAKS - config.V0_MIN))


def _sinkronkan_efek(state: GameState, effects: EffectsSystem, audio: AudioManager) -> None:
    peta_suara = {
        "tembak_pemain": "tembak",
        "tembak_kapal": "tembak_kapal",
        "kena_kapal": "kena",
        "tenggelam": "kena",
        "kena_benteng": "kena",
        "laut": "laut",
        "suar": "suar",
        "pindah": "pindah",
        "menang": "menang",
        "kalah": "kalah",
        "kapal_muncul": "tembak_kapal",
    }
    boom_dimainkan = False
    for ev in state.ambil_efek_baru():
        effects.proses_event(ev)
        nama_suara = peta_suara.get(ev.tipe)
        if nama_suara and not (ev.tipe == "kapal_muncul" and boom_dimainkan):
            audio.mainkan(nama_suara)
            if ev.tipe == "kapal_muncul":
                boom_dimainkan = True


def main() -> None:
    # Giliran GIL 1 ms supaya thread Monte Carlo latar cepat menyerahkan CPU ke loop render.
    sys.setswitchinterval(0.001)
    pygame.init()
    screen = pygame.display.set_mode(
        (config.LEBAR_LAYAR, config.TINGGI_LAYAR),
        pygame.RESIZABLE,
    )
    pygame.display.set_caption("Meriam Pantai - Pertahanan Artileri Numerik")
    clock = pygame.time.Clock()

    state = GameState()
    renderer = Renderer(screen)
    renderer.bindings, pesan_pengaturan = muat_bindings()
    if pesan_pengaturan:
        print(pesan_pengaturan, file=sys.stderr)
        renderer.pesan_pengaturan = pesan_pengaturan
    effects = EffectsSystem()
    audio = AudioManager()

    slider_drag: str | None = None
    kursor_terakhir: int = pygame.SYSTEM_CURSOR_ARROW
    waktu_klik_angin = 0
    alt_klik_terakhir = -1

    berjalan = True
    while berjalan:
        dt = min(0.05, clock.tick(config.FPS) / 1000.0)
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                berjalan = False

            elif event.type == pygame.VIDEORESIZE:
                w = max(config.LEBAR_MIN, event.w)
                h = max(config.TINGGI_MIN, event.h)
                screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
                renderer.perbarui_layar(screen)

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                nama_tombol = renderer.cek_klik_tombol(event.pos)
                if nama_tombol is not None:
                    renderer.tekan_aksi = nama_tombol
                    # Deteksi klik dua kali pada baris ketinggian suar untuk langsung meluncurkan suar
                    if nama_tombol.startswith("suar_alt_"):
                        idx_alt = int(nama_tombol.split("_")[2])
                        sekarang = pygame.time.get_ticks()
                        tangani_aksi_tombol(state, nama_tombol, renderer, effects, audio)
                        if idx_alt == alt_klik_terakhir and (sekarang - waktu_klik_angin) <= 380:
                            state.luncurkan_suar()
                            alt_klik_terakhir = -1
                        else:
                            alt_klik_terakhir = idx_alt
                            waktu_klik_angin = sekarang
                    else:
                        tangani_aksi_tombol(state, nama_tombol, renderer, effects, audio)
                elif not renderer.ada_modal_terbuka and state.fase == FASE_GILIRAN_PEMAIN:
                    if renderer.slider_sudut_rect.collidepoint(event.pos):
                        slider_drag = "sudut"
                        _terapkan_slider(slider_drag, event.pos[0], renderer, state)
                    elif renderer.slider_v0_rect.collidepoint(event.pos):
                        slider_drag = "v0"
                        _terapkan_slider(slider_drag, event.pos[0], renderer, state)
                    elif renderer.area_bidik_rect.collidepoint(event.pos) and not (
                        renderer.panel_angin_terbuka and renderer.panel_angin_rect.collidepoint(event.pos)
                    ):
                        renderer.sedang_bidik_drag = True
                        sudut, v0 = renderer.hitung_bidik_dari_mouse(event.pos, state)
                        state.set_sudut(sudut)
                        state.set_kecepatan(v0)

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                renderer.tekan_aksi = None
                slider_drag = None
                renderer.sedang_bidik_drag = False

            elif event.type == pygame.MOUSEMOTION:
                if slider_drag is not None and state.fase == FASE_GILIRAN_PEMAIN:
                    _terapkan_slider(slider_drag, event.pos[0], renderer, state)
                elif renderer.sedang_bidik_drag and state.fase == FASE_GILIRAN_PEMAIN:
                    sudut, v0 = renderer.hitung_bidik_dari_mouse(event.pos, state)
                    state.set_sudut(sudut)
                    state.set_kecepatan(v0)

            elif event.type == pygame.MOUSEWHEEL:
                if not renderer.ada_modal_terbuka and state.fase == FASE_GILIRAN_PEMAIN:
                    mods = pygame.key.get_mods()
                    if mods & pygame.KMOD_SHIFT:
                        state.ubah_sudut(event.y * 1.5)
                    else:
                        state.ubah_kecepatan(event.y * 1.5)

            elif event.type == pygame.KEYDOWN:
                b = renderer.bindings
                if renderer.tampil_pengaturan:
                    if renderer.aksi_menunggu_binding is not None:
                        _tangani_key_pengaturan(event.key, renderer)
                    elif event.key == pygame.K_ESCAPE:
                        tangani_aksi_tombol(state, "tutup_pengaturan", renderer, effects, audio)
                    elif event.key == pygame.K_F6:
                        arah = -1 if (pygame.key.get_mods() & pygame.KMOD_SHIFT) else 1
                        renderer.geser_fokus(arah)
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        aksi_f = renderer.aksi_fokus_aktif()
                        if aksi_f:
                            tangani_aksi_tombol(state, aksi_f, renderer, effects, audio)
                elif renderer.tampil_riwayat:
                    if event.key == pygame.K_ESCAPE:
                        tangani_aksi_tombol(state, "tutup_riwayat", renderer, effects, audio)
                    elif event.key == pygame.K_F6:
                        arah = -1 if (pygame.key.get_mods() & pygame.KMOD_SHIFT) else 1
                        renderer.geser_fokus(arah)
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        aksi_f = renderer.aksi_fokus_aktif()
                        if aksi_f:
                            tangani_aksi_tombol(state, aksi_f, renderer, effects, audio)
                elif event.key == pygame.K_ESCAPE:
                    if renderer.tampil_briefing:
                        pass  # panduan pra-tempur hanya bisa ditutup dengan memulai pertempuran
                    elif renderer.ada_modal_terbuka:
                        renderer.tampil_inspector = False
                        renderer.indeks_fokus = -1
                    else:
                        berjalan = False
                elif event.key == pygame.K_F6:
                    arah = -1 if (pygame.key.get_mods() & pygame.KMOD_SHIFT) else 1
                    renderer.geser_fokus(arah)
                elif renderer.tampil_briefing:
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        tangani_aksi_tombol(state, "mulai_endless", renderer, effects, audio)
                elif renderer.tampil_inspector:
                    if event.key == b["inspector"] or (event.key == pygame.K_h and pygame.K_h not in b.values()):
                        tangani_aksi_tombol(state, "tutup_modal", renderer, effects, audio)
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        aksi_f = renderer.aksi_fokus_aktif()
                        if aksi_f:
                            tangani_aksi_tombol(state, aksi_f, renderer, effects, audio)
                elif event.key == b["inspector"] or (event.key == pygame.K_h and pygame.K_h not in b.values()):
                    tangani_aksi_tombol(state, "inspector", renderer, effects, audio)
                elif event.key == b["ulang"]:
                    tangani_aksi_tombol(state, "ulang", renderer, effects, audio)
                elif event.key == b["suara"]:
                    tangani_aksi_tombol(state, "suara", renderer, effects, audio)
                elif state.fase == FASE_KALAH and event.key == pygame.K_RETURN:
                    tangani_aksi_tombol(state, "ulang", renderer, effects, audio)
                elif state.fase == FASE_GILIRAN_PEMAIN:
                    aksi_f = renderer.aksi_fokus_aktif()
                    if aksi_f and event.key == pygame.K_RETURN:
                        tangani_aksi_tombol(state, aksi_f, renderer, effects, audio)
                    elif event.key == b["tembak"]:
                        state.tembak_pemain()
                    elif event.key == b["suar"]:
                        state.luncurkan_suar()
                    elif event.key == b["sampel"]:
                        tangani_aksi_tombol(state, "sampel", renderer, effects, audio)
                    elif event.key == b["ganti_meriam"]:
                        state.pindah_meriam()
                    elif event.key == b["perbaiki_upgrade"]:
                        tangani_aksi_tombol(state, "perbaiki_upgrade", renderer, effects, audio)
                    elif event.key == b["target"]:
                        tangani_aksi_tombol(state, "target", renderer, effects, audio)
                    elif pygame.K_1 <= event.key <= pygame.K_5:
                        state.pilih_ketinggian_suar(event.key - pygame.K_1)
                        audio.mainkan("klik")

        if state.fase == FASE_GILIRAN_PEMAIN and not renderer.ada_modal_terbuka:
            b = renderer.bindings
            keys = pygame.key.get_pressed()
            if keys[b["sudut_turun"]]:
                state.ubah_sudut(-28.0 * dt)
            if keys[b["sudut_naik"]]:
                state.ubah_sudut(28.0 * dt)
            if keys[b["v0_naik"]]:
                state.ubah_kecepatan(24.0 * dt)
            if keys[b["v0_turun"]]:
                state.ubah_kecepatan(-24.0 * dt)

        if not renderer.tampil_briefing:
            state.update(dt, jeda_realtime=renderer.ada_modal_terbuka)
            _sinkronkan_efek(state, effects, audio)
            if not renderer.ada_modal_terbuka:
                effects.update_ambient_kapal(state.kapal_hidup, state.angin_asli(0.0), dt)
        effects.update(dt)
        renderer.gambar(state, mouse_pos, effects, suara_aktif=audio.aktif)

        # Kursor sistem interaktif (R-39)
        kursor_baru = renderer.kursor_untuk_posisi(mouse_pos, state)
        if kursor_baru != kursor_terakhir:
            try:
                pygame.mouse.set_cursor(kursor_baru)
            except pygame.error:
                pass
            kursor_terakhir = kursor_baru

        pygame.display.flip()

    if state._mc_eksekutor is not None:
        state._mc_eksekutor.shutdown(wait=False)
    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
