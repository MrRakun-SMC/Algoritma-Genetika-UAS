# Tutorial Menjalankan Program Penjadwalan Kuliah

Proyek ini memakai algoritma genetika untuk membuat jadwal kuliah. Jika baru
pertama kali mencoba, mulai dengan **aplikasi Streamlit**. Program yang sama
juga menyediakan GUI desktop dan perintah terminal untuk eksperimen.

## Isi file program

| File | Kegunaan |
| --- | --- |
| `UAS_CLI.py` | Program inti algoritma genetika. Bisa dijalankan sebagai GUI Tkinter atau CLI untuk optimasi, eksperimen, tuning, dan perbandingan metode. |
| `streamlit_GA_UAS.py` | Antarmuka web. Memiliki tombol optimasi, eksperimen, tuning, perbandingan, pilihan data, serta unduhan jadwal. |
| `UTS_GA.py` | Modul pendukung yang menyediakan fungsi pemuatan dataset UTS. Tidak perlu dijalankan langsung. |
| `UTS_CLI.py` | Dataset UTS dan CLI untuk menjalankan/verifikasi beberapa run AG versi UTS. Juga menyediakan fungsi dataset yang dipakai `UAS_CLI.py`. |
| `requirements.txt` | Daftar pustaka Python yang diperlukan. |

Folder `hasil_uas` dan `hasil_uts_verifikasi` berisi keluaran proses sebelumnya.
Folder tersebut bukan file program dan tidak perlu dijalankan.

## 1. Persiapan (Windows)

Buka PowerShell atau terminal VS Code, lalu pindah ke folder proyek:

```powershell
cd "C:\Users\putra\Documents\KULIAH\SEMESTER_5\Algoritma Genetik\UAS_Final\Code"
```

Buat dan aktifkan virtual environment (disarankan), kemudian pasang dependensi:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Jika PowerShell menolak aktivasi, jalankan perintah berikut di terminal yang
sama, lalu aktifkan ulang:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 2. Cara termudah: aplikasi web

Jalankan:

```powershell
python -m streamlit run streamlit_GA_UAS.py
```

Streamlit akan membuka alamat lokal di browser (biasanya
`http://localhost:8501`). Di sidebar, pilih data awal atau dataset UTS, atur
parameter jika diperlukan, lalu klik salah satu tombol:

- **Mulai Optimasi**: membuat satu jadwal dari data yang sedang dipilih.
- **AG Versi UTS**: menjalankan algoritma versi UTS dengan dataset UTS.
- **Eksperimen**: menjalankan beberapa run; jumlah minimal 30.
- **Tuning**: mencari konfigurasi parameter, lalu menguji konfigurasi terbaik.
- **Bandingkan**: membandingkan metode dengan dataset UTS; jumlah run minimal 30.

Jadwal juga dapat diunduh dari aplikasi sebagai CSV atau Excel. Hasil proses
disimpan di folder `hasil_uas`.

Untuk memakai data sendiri, unggah tiga CSV melalui sidebar: mata kuliah,
dosen, dan ruangan. Kolom wajib:

- Mata kuliah: `id`, `mata_kuliah`, `kode`, `semester`, `sks`, `prodi`,
  `dosen`, `jumlah_mahasiswa`.
- Dosen: `id_dosen`, `nama_dosen`.
- Ruangan: `ruang`, `kapasitas`.

Nama dosen pada CSV mata kuliah harus cocok dengan data dosen, dan kapasitas
ruangan/jumlah mahasiswa harus berupa angka positif.

## 3. Alternatif: GUI desktop Tkinter

Jalankan:

```powershell
python UAS_CLI.py
```

Jendela desktop akan terbuka. Pilih data dan parameter, lalu gunakan tombol
optimasi, eksperimen, tuning, atau perbandingan. GUI desktop tidak berjalan
di lingkungan yang tidak menyediakan Tkinter; gunakan Streamlit atau CLI
jika aplikasi desktop tidak dapat dibuka.

## 4. Alternatif: CLI program utama

Semua perintah CLI dijalankan dari folder proyek. Contoh:

```powershell
# Satu kali optimasi dengan data awal
python UAS_CLI.py optimasi --seed 1 --pop 100 --gen 200

# 30 run eksperimen
python UAS_CLI.py eksperimen --runs 30

# Tuning, lalu menguji konfigurasi terbaik pada 30 run
python UAS_CLI.py tuning --runs 30 --tuning-run 5

# Satu run menggunakan dataset UTS
python UAS_CLI.py uts --seed 1

# Perbandingan metode pada dataset UTS (30 run per metode)
python UAS_CLI.py bandingkan --runs 30
```

Keluaran default berada di `hasil_uas`. Ganti lokasi keluaran dengan
`--keluaran`, misalnya:

```powershell
python UAS_CLI.py optimasi --keluaran hasil_uas\percobaan_1
```

Lihat seluruh argumen yang tersedia:

```powershell
python UAS_CLI.py --help
```

Untuk memakai CSV sendiri pada CLI, berikan ketiga file data:

```powershell
python UAS_CLI.py optimasi --mk data_mk.csv --dosen data_dosen.csv --ruang data_ruang.csv
```

Nama kolom wajibnya sama seperti pada bagian aplikasi web.

## 5. CLI khusus verifikasi AG UTS

`UTS_CLI.py` menjalankan beberapa run AG UTS dan menyimpan rekap fitness
serta jadwal run terbaik. Default-nya 30 run dengan seed 1 sampai 30:

```powershell
python UTS_CLI.py
```

Untuk percobaan singkat, misalnya satu run dengan parameter lebih kecil:

```powershell
python UTS_CLI.py --runs 1 --seed 1 --pop 50 --gen 50
```

Hasil default disimpan di `hasil_uts_verifikasi`, meliputi `hasil_per_run.csv`,
`ringkasan.json`, `ringkasan.txt`, dan folder `jadwal_run_terbaik`. Opsi lain:

```powershell
python UTS_CLI.py --help
```

## Memilih program yang tepat

- Ingin melihat dan mengunduh jadwal melalui browser: jalankan
  `streamlit_GA_UAS.py`.
- Ingin aplikasi desktop: jalankan `UAS_CLI.py` tanpa argumen.
- Ingin menjalankan eksperimen dari terminal: gunakan perintah CLI
  `UAS_CLI.py`.
- Ingin memeriksa konsistensi fitness AG versi UTS lintas beberapa run:
  jalankan `UTS_CLI.py`.
- Jangan menjalankan `UTS_GA.py` langsung; file itu modul pendukung untuk
  aplikasi web dan `UAS_CLI.py`.
