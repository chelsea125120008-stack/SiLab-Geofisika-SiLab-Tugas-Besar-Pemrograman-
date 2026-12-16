# SiLab Geofisika

Aplikasi sistem informasi peminjaman laboratorium dan peralatan geofisika berbasis Python, Streamlit, dan SQLite.

## Fitur pada versi pengembangan ini
- Login dengan empat peran: mahasiswa, dosen, laboran, dan admin.
- Jadwal laboratorium dan riwayat peminjaman.
- Pengajuan peminjaman dengan pemeriksaan bentrok dan ketersediaan alat.
- Pengajuan penelitian melalui persetujuan dosen pembimbing sebelum laboran.
- Form pengajuan survei lapangan (lokasi, anggota tim, dan keterangan surat tugas).
- Katalog alat dengan kode unit, spesifikasi, jumlah, status, dan panduan.
- Persetujuan atau penolakan dengan catatan.
- Pencatatan serah terima dan kondisi awal alat.
- Pengembalian dengan checklist dan status selesai/bermasalah.
- Jadwal perawatan dan kalibrasi.
- Analisis penggunaan memakai NumPy, SciPy, pandas, dan Matplotlib.
- SQLite dengan migrasi kolom bertahap agar data peminjaman versi sebelumnya tetap dipertahankan.

## Menjalankan di Windows / VS Code
1. Ekstrak ZIP, lalu buka folder `SiLab_Geofisika` di VS Code.
2. Buka Terminal > New Terminal.
3. Buat dan aktifkan virtual environment:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
```

Jika PowerShell menolak aktivasi:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

4. Instal pustaka:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

5. Jalankan aplikasi:

```powershell
streamlit run app.py
```

## Akun demo
| Peran | Username | Kata sandi |
|---|---|---|
| Admin | `admin` | `admin123` |
| Laboran | `laboran` | `lab12345` |
| Dosen | `dosen` | `dosen123` |
| Mahasiswa | `mahasiswa` | `mhs12345` |

Akun demo untuk pengujian tugas. Buat akun baru melalui menu Manajemen Pengguna (admin) untuk penggunaan lebih lanjut. Kata sandi disimpan dalam bentuk hash PBKDF2, bukan teks biasa.

## Menjaga data peminjaman lama
- Jangan hapus `data/silab.db` dari folder proyek lama.
- Sebelum migrasi skema, aplikasi otomatis membuat file cadangan bernama `silab_backup_TANGGAL_JAM.db` di folder `data`.
- Jalankan versi baru dari folder proyek yang sama dengan database lama, atau salin `data/silab.db` lama ke folder `data` pada proyek baru sebelum menjalankan aplikasi.
- Migrasi hanya menambahkan tabel/kolom yang belum ada; tabel dan baris peminjaman lama tidak dihapus.
- ZIP distribusi tidak menyertakan database pengguna, sehingga file `silab.db` lokal perlu disalin sendiri.

## Struktur folder
```text
SiLab_Geofisika/
├── app.py
├── modules/
│   ├── database.py
│   ├── models.py
│   └── analytics.py
├── data/                 # database lokal dibuat otomatis
├── requirements.txt
└── README.md
```

## Catatan
Aplikasi ini merupakan prototipe akademik. QR code, unggah surat dalam bentuk file, notifikasi otomatis, dan integrasi paket survei yang lebih lengkap masih dapat dikembangkan pada tahap berikutnya. Aturan peminjaman minimal dua hari mengikuti rancangan pada lembar spesifikasi.
