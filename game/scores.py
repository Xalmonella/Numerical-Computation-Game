"""Penyimpanan rekor tertinggi & riwayat skor berbasis tanggal/waktu untuk Meriam Pantai."""

from dataclasses import asdict, dataclass
from datetime import datetime
import json
from pathlib import Path


MAKS_RIWAYAT_SKOR = 30
_FILE_REKOR_DEFAULT = Path(__file__).resolve().parent / ".highscore.json"


@dataclass(frozen=True)
class EntriSkor:
    skor: int
    gelombang: int
    kapal_tenggelam: int
    akurasi_pct: int
    waktu: str  # format "YYYY-MM-DD HH:MM"
    rekor_baru: bool = False

    @property
    def waktu_ringkas(self) -> str:
        """Format ringkas DD/MM HH:MM agar rapi di tabel HUD."""
        try:
            dt = datetime.strptime(self.waktu, "%Y-%m-%d %H:%M")
            return dt.strftime("%d/%m %H:%M")
        except ValueError:
            return self.waktu[:16]

    @property
    def waktu_lengkap(self) -> str:
        """Format lengkap DD/MM/YYYY · HH:MM."""
        try:
            dt = datetime.strptime(self.waktu, "%Y-%m-%d %H:%M")
            return dt.strftime("%d/%m/%Y · %H:%M")
        except ValueError:
            return self.waktu


@dataclass
class DataSkor:
    rekor: int
    rekor_waktu: str
    riwayat: list[EntriSkor]

    def top_tertinggi(self, batas: int = 5) -> list[EntriSkor]:
        """Urutkan skor tertinggi dulu; seri dipecahkan oleh waktu terbaru."""
        return sorted(
            self.riwayat,
            key=lambda e: (e.skor, e.gelombang, e.waktu),
            reverse=True,
        )[:batas]

    def terbaru(self, batas: int = 8) -> list[EntriSkor]:
        """Urutkan riwayat berdasarkan tanggal & waktu paling baru di atas."""
        return sorted(
            self.riwayat,
            key=lambda e: e.waktu,
            reverse=True,
        )[:batas]


def _jalur_rekor() -> Path:
    return _FILE_REKOR_DEFAULT


def waktu_sekarang_str(sekarang: datetime | None = None) -> str:
    dt = sekarang or datetime.now()
    return dt.strftime("%Y-%m-%d %H:%M")


def muat_data_skor() -> DataSkor:
    jalur = _jalur_rekor()
    try:
        if not jalur.exists():
            return DataSkor(rekor=0, rekor_waktu="", riwayat=[])
        raw = json.loads(jalur.read_text(encoding="utf-8"))
    except Exception:
        return DataSkor(rekor=0, rekor_waktu="", riwayat=[])

    if not isinstance(raw, dict):
        return DataSkor(rekor=0, rekor_waktu="", riwayat=[])

    rekor = max(0, int(raw.get("rekor", 0) or 0))
    rekor_waktu = str(raw.get("rekor_waktu", "") or "")
    riwayat: list[EntriSkor] = []
    raw_list = raw.get("riwayat", [])
    if isinstance(raw_list, list):
        for item in raw_list:
            if not isinstance(item, dict):
                continue
            try:
                entri = EntriSkor(
                    skor=max(0, int(item.get("skor", 0))),
                    gelombang=max(1, int(item.get("gelombang", 1))),
                    kapal_tenggelam=max(0, int(item.get("kapal_tenggelam", 0))),
                    akurasi_pct=max(0, min(100, int(item.get("akurasi_pct", 0)))),
                    waktu=str(item.get("waktu", "")),
                    rekor_baru=bool(item.get("rekor_baru", False)),
                )
                riwayat.append(entri)
                if entri.skor > rekor:
                    rekor = entri.skor
                    rekor_waktu = entri.waktu
            except (TypeError, ValueError):
                continue

    riwayat = riwayat[:MAKS_RIWAYAT_SKOR]
    return DataSkor(rekor=rekor, rekor_waktu=rekor_waktu, riwayat=riwayat)


def simpan_data_skor(data: DataSkor) -> None:
    jalur = _jalur_rekor()
    try:
        jalur.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "rekor": int(data.rekor),
            "rekor_waktu": data.rekor_waktu,
            "riwayat": [asdict(e) for e in data.riwayat[:MAKS_RIWAYAT_SKOR]],
        }
        tmp = jalur.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(jalur)
    except OSError:
        pass


def catat_sesi_skor(
    skor: int,
    gelombang: int,
    kapal_tenggelam: int,
    akurasi_pct: int,
    sekarang: datetime | None = None,
) -> tuple[DataSkor, EntriSkor]:
    """Tambahkan 1 hasil permainan ke riwayat berbasis waktu & perbarui rekor tertinggi."""
    data = muat_data_skor()
    cap_waktu = waktu_sekarang_str(sekarang)
    skor_bersih = max(0, int(skor))
    rekor_baru = skor_bersih > data.rekor and skor_bersih > 0

    entri = EntriSkor(
        skor=skor_bersih,
        gelombang=max(1, int(gelombang)),
        kapal_tenggelam=max(0, int(kapal_tenggelam)),
        akurasi_pct=max(0, min(100, int(akurasi_pct))),
        waktu=cap_waktu,
        rekor_baru=rekor_baru,
    )
    if rekor_baru:
        data.rekor = skor_bersih
        data.rekor_waktu = cap_waktu
    data.riwayat.insert(0, entri)
    data.riwayat = data.riwayat[:MAKS_RIWAYAT_SKOR]
    simpan_data_skor(data)
    return data, entri


def perbarui_rekor_langsung(skor: int, sekarang: datetime | None = None) -> DataSkor:
    """Perbarui rekor tertinggi secara langsung saat pemain memecahkan rekor di tengah sesi."""
    data = muat_data_skor()
    skor_bersih = max(0, int(skor))
    if skor_bersih > data.rekor:
        data.rekor = skor_bersih
        data.rekor_waktu = waktu_sekarang_str(sekarang)
        simpan_data_skor(data)
    return data


def hapus_riwayat_skor() -> DataSkor:
    """Bersihkan seluruh riwayat skor & reset rekor tertinggi ke 0."""
    kosong = DataSkor(rekor=0, rekor_waktu="", riwayat=[])
    simpan_data_skor(kosong)
    return kosong
