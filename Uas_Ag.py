# -*- coding: utf-8 -*-
"""
OPTIMASI PENJADWALAN KULIAH - UAS
Algoritma Genetika (dikembangkan dari versi UTS) dengan:
  - kendala lunak berbobot (weighted soft constraints)
  - dua perbaikan operator: (1) repair operator, (2) mutasi adaptif
    (+ opsional random immigrants)
  - durasi riil: 1 SKS = 50 menit (kelas 3 SKS mengisi 3 slot berurutan)
  - penyetelan parameter, eksperimen 30 run, dan pembanding
    (AG versi UTS, Hill Climbing, Simulated Annealing)
  - aplikasi GUI (Tkinter) + mode CLI untuk eksperimen yang dapat direproduksi

Dependensi:
    pip install pandas matplotlib openpyxl scipy      (scipy opsional: uji statistik)

Jalankan:
    python Uas_Ag.py                 # GUI
    python Uas_Ag.py optimasi        # 1 run, hasil ke folder hasil_uas
    python Uas_Ag.py eksperimen      # 30 run
    python Uas_Ag.py tuning          # penyetelan parameter + 30 run konfigurasi terbaik
    python Uas_Ag.py uts             # AG versi UTS saja, memakai dataset UTS
    python Uas_Ag.py bandingkan      # semua metode memakai dataset UTS yang sama
"""

import argparse
import io
import itertools
import math
import os
import random
import re
import statistics
import sys
import threading
import time

import pandas as pd
from matplotlib.figure import Figure
from versi_uts_cli import muat_data_uts

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
except ImportError:          # server tanpa Tkinter: mode CLI tetap berjalan
    tk = ttk = filedialog = messagebox = None


# ================================================================
# 1. KONSTANTA DAN DATA AWAL
# ================================================================

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat"]
JAM = ["07:00-07:50", "07:50-08:40", "08:40-09:30", "09:30-10:20", "10:20-11:10", "11:10-12:00",
       "12:00-12:50", "12:50-13:40", "13:40-14:30", "14:30-15:20", "15:20-16:10", "16:10-17:00"]
N_HARI = len(HARI)
N_JAM = len(JAM)
N_SLOT = N_HARI * N_JAM          # 60 slot per minggu
MENIT_SLOT = 50                  # panjang satu slot (1 SKS)
MENIT_PER_SKS = 50               # 1 SKS = 50 menit
MAKS_SESI_DOSEN = 4              # dosen boleh mengajar sampai 4 kelas per hari
S1_MULAI = 11 * 60
S1_SELESAI = 13 * 60

DOSEN_CSV = """id_dosen,nama_dosen
D01,"Felicia Sylviana, S.T., M.M."
D02,"Enny Dwi Oktaviani, S.Kom., M.Kom."
D03,"Widiatry, S.T., M.T."
D04,"Efrans Christian, S.T., M.T."
D05,"Drs. Jadiaman Parhusip, M.Kom."
D06,"Rony Teguh, S.Kom., M.T., Ph.D."
D07,"Abertun Sagit Sahay, S.T., M.Eng."
D08,"Nahumi Nugrahaningsih, S.T., M.T., Ph.D."
D09,"Septian Geges, S.Kom., M.Kom."
D10,"Devi Karolita, S.Kom., M.Kom., Ph.D."
D11,"Licantik, S.Kom., M.Kom."
D12,"Agus Sehatman Saragih, S.T., M.Eng."
D13,"Ariesta Lestari, S.Kom., M.Cs., Ph.D."
D14,"Ressa Priskila, S.T., M.T."
D15,"Deddy Ronaldo, S.T., M.T."
D16,"Novera Kristianti, S.T., M.T."
D17,"Purmasari, S.T., M.T."
D18,"Liyando Hasibuan, S.T."
D19,"Viktor Handrianus Pranatawijaya, S.T., M.T."
D20,"Ade Chandra Saputra, S.KOM., M.CS."
D21,"Ir. DODY ARIYANTHO KUSMA WIJAYA, S.HUT., M.SI."
D22,"Dr. Syamhudian Noor, S.H.I., M.Ag."
D23,"Dr. Yosep, S.Hut., M.Si."
D24,"Ester Sonya Ulfarita Lapalu, M.Si."
D25,"Dr. Dhanu Pitoyo, M.Si."
D26,"Dr. Misnawati, S.Pd., M.Pd"
D27,"Muhammad Rezeki, S.Pd.I., M.Pd"
"""

MATAKULIAH_CSV = r'''id,mata_kuliah,kode,semester,sks,prodi,dosen,jumlah_mahasiswa
MK001,Kalkulus I (A),1DCP051020,1,3,S-1 TI,"Drs. Jadiaman Parhusip, M.Kom.",45
MK002,Kalkulus I (B),1DCP051020,1,3,S-1 TI,"Widiatry, S.T., M.T.",45
MK003,Pengantar Teknik Informatika (A),1DCP531030,1,3,S-1 TI,"Felicia Sylviana, S.T., M.M.",50
MK004,Pengantar Teknik Informatika (B),1DCP531030,1,3,S-1 TI,"Liyando Hasibuan, S.T.",45
MK005,Logika Diskrit (A),1DCP541030,1,3,S-1 TI,"Enny Dwi Oktaviani, S.Kom., M.Kom.",45
MK006,Logika Diskrit (B),1DCP541030,1,3,S-1 TI,"Ariesta Lestari, S.Kom., M.Cs., Ph.D.",45
MK007,Algoritma dan Pemrograman I (A),1DCP081032,1,3,S-1 TI,"Viktor Handrianus Pranatawijaya, S.T., M.T.",45
MK008,Algoritma dan Pemrograman I (B),1DCP081032,1,3,S-1 TI,"Ade Chandra Saputra, S.KOM., M.CS.",40
MK009,Aljabar Vektor dan Matriks (A),1DCP171030,1,3,S-1 TI,"Widiatry, S.T., M.T.",45
MK010,Aljabar Vektor dan Matriks (B),1DCP171030,1,3,S-1 TI,"Drs. Jadiaman Parhusip, M.Kom.",40
MK011,Arsitektur dan Organisasi Komputer (A),1DCP561030,1,3,S-1 TI,"Abertun Sagit Sahay, S.T., M.Eng.",45
MK012,Arsitektur dan Organisasi Komputer (B),1DCP561030,1,3,S-1 TI,"Deddy Ronaldo, S.T., M.T.",40
MK013,Sistem Digital (A),1DCP111032,1,3,S-1 TI,"Deddy Ronaldo, S.T., M.T.",45
MK014,Sistem Digital (B),1DCP111032,1,3,S-1 TI,"Abertun Sagit Sahay, S.T., M.Eng.",40
MK015,Agama Islam,1DCU033020,3,2,S-1 TI,"Dr. Syamhudian Noor, S.H.I., M.Ag.",50
MK016,Agama Kristen Protestan,1DCU043020,3,2,S-1 TI,"Ester Sonya Ulfarita Lapalu, M.Si.",45
MK017,Agama Katholik,1DCU053020,3,2,S-1 TI,"Dr. Yosep, S.Hut., M.Si.",40
MK018,Agama Hindu/Kaharingan,1DCU063020,3,2,S-1 TI,"Dr. Dhanu Pitoyo, M.Si.",40
MK019,Bahasa Inggris,1DCP523020,3,2,S-1 TI,"Muhammad Rezeki, S.Pd.I., M.Pd",50
MK020,Basis Data I (A),1DCP573032,3,3,S-1 TI,"Licantik, S.Kom., M.Kom.",45
MK021,Basis Data I (B),1DCP573032,3,3,S-1 TI,"Rony Teguh, S.Kom., M.T., Ph.D.",40
MK022,Pemrograman Berorientasi Objek (A),1DCP213032,3,3,S-1 TI,"Ade Chandra Saputra, S.KOM., M.CS.",45
MK023,Pemrograman Berorientasi Objek (B),1DCP213032,3,3,S-1 TI,"Viktor Handrianus Pranatawijaya, S.T., M.T.",40
MK024,Jaringan Komputer (A),1DCP313032,3,3,S-1 TI,"Septian Geges, S.Kom., M.Kom.",45
MK025,Jaringan Komputer (B),1DCP313032,3,3,S-1 TI,"Efrans Christian, S.T., M.T.",40
MK026,Kecerdasan Buatan (A),1DCP623030,3,3,S-1 TI,"Nahumi Nugrahaningsih, S.T., M.T., Ph.D.",45
MK027,Kecerdasan Buatan (B),1DCP623030,3,3,S-1 TI,"Devi Karolita, S.Kom., M.Kom., Ph.D.",40
MK028,Kompleksitas Algoritma (A),1DCP913030,3,3,S-1 TI,"Ariesta Lestari, S.Kom., M.Cs., Ph.D.",40
MK029,Kompleksitas Algoritma (B),1DCP913030,3,3,S-1 TI,"Enny Dwi Oktaviani, S.Kom., M.Kom.",45
MK030,Interaksi Manusia dan Komputer (A),1DCP223030,3,3,S-1 TI,"Ressa Priskila, S.T., M.T.",40
MK031,Interaksi Manusia dan Komputer (B),1DCP223030,3,3,S-1 TI,"Purmasari, S.T., M.T.",45
MK032,Pancasila,1DCU105020,5,2,S-1 TI,"Ir. DODY ARIYANTHO KUSMA WIJAYA, S.HUT., M.SI.",50
MK033,Metodologi Penelitian (A),1DCP206020,5,3,S-1 TI,"Rony Teguh, S.Kom., M.T., Ph.D.",45
MK034,Metodologi Penelitian (B),1DCP206020,5,3,S-1 TI,"Nahumi Nugrahaningsih, S.T., M.T., Ph.D.",40
MK035,Technopreneurship,1DCP665030,5,3,S-1 TI,"Felicia Sylviana, S.T., M.M.",50
MK036,Keamanan Data dan Informasi (A),1DCP905030,5,3,S-1 TI,"Efrans Christian, S.T., M.T.",45
MK037,Keamanan Data dan Informasi (B),1DCP905030,5,3,S-1 TI,"Septian Geges, S.Kom., M.Kom.",45
MK038,Jaringan Syaraf Tiruan (A),1DCP855030,5,3,S-1 TI,"Devi Karolita, S.Kom., M.Kom., Ph.D.",45
MK039,Jaringan Syaraf Tiruan (B),1DCP855030,5,3,S-1 TI,"Agus Sehatman Saragih, S.T., M.Eng.",40
MK040,Pengolahan Citra Digital (A),1DCP925032,5,3,S-1 TI,"Agus Sehatman Saragih, S.T., M.Eng.",45
MK041,Pengolahan Citra Digital (B),1DCP925032,5,3,S-1 TI,"Novera Kristianti, S.T., M.T.",45
MK042,Data Mining (A),1DCP685032,5,3,S-1 TI,"Novera Kristianti, S.T., M.T.",45
MK043,Data Mining (B),1DCP685032,5,3,S-1 TI,"Licantik, S.Kom., M.Kom.",40
MK044,Analisis dan Desain Perangkat Lunak (A),1DCP946030,3,3,S-1 TI,"Purmasari, S.T., M.T.",45
MK045,Analisis dan Desain Perangkat Lunak (B),1DCP946030,3,3,S-1 TI,"Ressa Priskila, S.T., M.T.",40
MK046,Kewarganegaraan,1DCU024020,4,2,S-1 TI,"Ir. DODY ARIYANTHO KUSMA WIJAYA, S.HUT., M.SI.",50
MK047,Penjaminan Mutu Perangkat Lunak,1DCP717030,5,3,S-1 TI,"Purmasari, S.T., M.T.",40
MK048,Requirement Engineering,1DCP727030,5,3,S-1 TI,"Liyando Hasibuan, S.T.",40
MK049,Administrasi Basis Data,1DCP737030,5,3,S-1 TI,"Licantik, S.Kom., M.Kom.",40
MK050,Perancangan User Experience,1DCP746030,5,3,S-1 TI,"Ressa Priskila, S.T., M.T.",45
MK051,Cloud Computing,1DCP966030,5,3,S-1 TI,"Septian Geges, S.Kom., M.Kom.",45
MK052,Secure Software Engineering,1DCP976030,5,3,S-1 TI,"Efrans Christian, S.T., M.T.",40
MK053,Deep Learning,1DCP707030,5,3,S-1 TI,"Nahumi Nugrahaningsih, S.T., M.T., Ph.D.",45
MK054,Visualisasi Data,1DCP987030,5,3,S-1 TI,"Novera Kristianti, S.T., M.T.",45
MK055,Algoritma Genetik,1DCP787030,5,3,S-1 TI,"Devi Karolita, S.Kom., M.Kom., Ph.D.",40
MK056,Pemrosesan Bahasa Alami,1DCP996030,5,3,S-1 TI,"Rony Teguh, S.Kom., M.T., Ph.D.",40
MK057,Computer Vision,1DCP766030,5,3,S-1 TI,"Agus Sehatman Saragih, S.T., M.Eng.",45
MK058,Penalaran Komputer,1DCP756030,5,3,S-1 TI,"Ariesta Lestari, S.Kom., M.Cs., Ph.D.",40
MK059,Bahasa Indonesia,1DCU116020,5,2,S-1 TI,"Dr. Misnawati, S.Pd., M.Pd",50
MK060,Etika Profesi,1DCP404020,5,2,S-1 TI,"Liyando Hasibuan, S.T.",45
'''

RUANG_CSV = """ruang,kapasitas
FT1,50
FT2,45
FT3,40
FT4,40
FT5,45
FT6,45
FT7,40
FT8,40
FT9,45
AUDIT,120
"""


def dataframe_dari_teks(teks):
    return pd.read_csv(io.StringIO(teks))


def muat_data_awal():
    return (dataframe_dari_teks(MATAKULIAH_CSV),
            dataframe_dari_teks(DOSEN_CSV),
            dataframe_dari_teks(RUANG_CSV))


def normalisasi_nama_dosen(nama):
    """Samakan nama dosen yang memakai/meninggalkan label '(Tetap)'."""
    nama = str(nama).strip()
    return re.sub(r"\s*\(tetap\)\s*$", "", nama, flags=re.IGNORECASE).strip()


# ================================================================
# 2. VALIDASI DATA
# ================================================================

KOLOM_MK = ["id", "mata_kuliah", "kode", "semester", "sks",
            "prodi", "dosen", "jumlah_mahasiswa"]     # kolom 'kelas' opsional


def validasi_data(df_mk, df_dosen, df_ruang):
    if not set(KOLOM_MK).issubset(df_mk.columns):
        raise ValueError("CSV mata kuliah harus memiliki kolom: " + ", ".join(KOLOM_MK))
    if not {"id_dosen", "nama_dosen"}.issubset(df_dosen.columns):
        raise ValueError("CSV dosen harus memiliki kolom id_dosen,nama_dosen.")
    if not {"ruang", "kapasitas"}.issubset(df_ruang.columns):
        raise ValueError("CSV ruangan harus memiliki kolom ruang,kapasitas.")
    if df_mk.empty or df_dosen.empty or df_ruang.empty:
        raise ValueError("Data mata kuliah, dosen, dan ruangan tidak boleh kosong.")

    for col in ["semester", "sks", "jumlah_mahasiswa"]:
        df_mk[col] = pd.to_numeric(df_mk[col], errors="raise").astype(int)
    df_ruang["kapasitas"] = pd.to_numeric(df_ruang["kapasitas"], errors="raise").astype(int)

    nama_mk = {normalisasi_nama_dosen(nama) for nama in df_mk["dosen"].astype(str)}
    nama_dosen = {normalisasi_nama_dosen(nama) for nama in df_dosen["nama_dosen"].astype(str)}
    tidak_ada = nama_mk - nama_dosen
    if tidak_ada:
        raise ValueError("Dosen berikut belum ada pada data dosen: " + ", ".join(sorted(tidak_ada)))
    if (df_mk["jumlah_mahasiswa"] <= 0).any():
        raise ValueError("Jumlah mahasiswa harus lebih dari 0.")
    if (df_mk["sks"] <= 0).any():
        raise ValueError("SKS harus lebih dari 0.")
    if (df_ruang["kapasitas"] <= 0).any():
        raise ValueError("Kapasitas ruangan harus lebih dari 0.")
    if df_mk["id"].duplicated().any():
        raise ValueError("ID mata kuliah tidak boleh duplikat.")
    if df_ruang["ruang"].duplicated().any():
        raise ValueError("Nama ruang tidak boleh duplikat.")


def kelas_dari_nama(nama):
    """'Logika Diskrit (A)' -> 'A'; tanpa sufiks kelas -> ''."""
    m = re.search(r"\(([A-Za-z])\)\s*$", str(nama).strip())
    return m.group(1).upper() if m and m.group(1).upper() in ("A", "B") else ""


def semester_romawi(semester):
    romawi = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V",
              6: "VI", 7: "VII", 8: "VIII"}
    nilai = int(semester)
    return romawi.get(nilai, str(nilai))


# ================================================================
# 3. MODEL PENJADWALAN + ALGORITMA GENETIKA
# ================================================================
#
# Kromosom : list bilangan bulat, satu gen per mata kuliah.
#            gen g (0 .. N_SLOT*jumlah_ruang-1):
#               slot  = g // jumlah_ruang        (hari = slot // N_JAM, jam = slot % N_JAM)
#               ruang = g %  jumlah_ruang
# Durasi   : satu slot = 50 menit; SKS menentukan jumlah slot berurutan
#            pada hari dan ruang yang sama.
# Kelas    : kelas A dan B pada prodi+semester yang sama adalah kelompok mahasiswa
#            berbeda; mata kuliah tanpa sufiks kelas diikuti kelas A dan B.
#
# Kendala keras : H1 dosen, H2 ruang, H3 kelompok mahasiswa, H4 kapasitas,
#                 H5 durasi (blok tidak boleh melewati akhir hari).
# Kendala lunak : S1 Jumat 11-13 (kecuali agama non-Islam),
#                 S2 dosen > MAKS_SESI_DOSEN kelas/hari,
#                 S3 jeda kosong antar kelas mahasiswa.
# Objektif = bobot_hard * (total pelanggaran keras) + sum(bobot_S * pelanggaran lunak)
# Fitness  = 1 / (1 + objektif)

class PenjadwalanGA:
    def __init__(self, df_mk, df_dosen, df_ruang, bobot=None, bobot_hard=1000.0,
                 menit_per_sks=MENIT_PER_SKS, maks_sesi_dosen=MAKS_SESI_DOSEN):
        self.mk = df_mk.reset_index(drop=True).copy()
        self.dosen = df_dosen.copy()
        self.ruang = df_ruang.reset_index(drop=True).copy()
        validasi_data(self.mk, self.dosen, self.ruang)
        self.mk["dosen"] = self.mk["dosen"].map(normalisasi_nama_dosen)
        self.dosen["nama_dosen"] = self.dosen["nama_dosen"].map(normalisasi_nama_dosen)

        self.n = len(self.mk)
        self.nama_ruang = self.ruang["ruang"].astype(str).tolist()
        self.kapasitas = self.ruang["kapasitas"].astype(int).tolist()
        self.nr = len(self.nama_ruang)
        self.nilai_gen = N_SLOT * self.nr
        self.bobot = bobot or {"S1": 2.0, "S2": 3.0, "S3": 1.0}
        self.bobot_hard = float(bobot_hard)
        self.maks_sesi_dosen = int(maks_sesi_dosen)
        self.menit_per_sks = int(menit_per_sks)
        self.slot_s1 = [self._slot_overlap(t, S1_MULAI, S1_SELESAI)
                        for t in range(N_JAM)]

        self.sem = self.mk["semester"].astype(int).tolist()
        self.prodi = self.mk["prodi"].astype(str).tolist()
        self.dsn = self.mk["dosen"].astype(str).tolist()
        self.mhs = self.mk["jumlah_mahasiswa"].astype(int).tolist()
        self.nama_mk = self.mk["mata_kuliah"].astype(str).tolist()
        self.bebas_s1_jumat = [
            nama.strip().casefold().startswith("agama ")
            and not nama.strip().casefold().startswith("agama islam")
            for nama in self.nama_mk
        ]
        self.sks = self.mk["sks"].astype(int).tolist()
        self.durasi = [s * self.menit_per_sks for s in self.sks]
        self.blok = [max(1, math.ceil(d / MENIT_SLOT)) for d in self.durasi]
        if any(b > N_JAM for b in self.blok):
            raise ValueError("Ada mata kuliah yang durasinya melebihi satu hari perkuliahan.")

        if "kelas" in self.mk.columns:
            self.kelas = self.mk["kelas"].fillna("").astype(str).str.strip().str.upper().tolist()
        else:
            self.kelas = [kelas_dari_nama(x) for x in self.nama_mk]

        # indeks dosen dan kelompok mahasiswa (untuk tabel konflik)
        idx_dosen = {}
        self.d_idx = [idx_dosen.setdefault(d, len(idx_dosen)) for d in self.dsn]
        idx_grup = {}
        self.grup = []
        for i in range(self.n):
            kunci_kelas = [self.kelas[i]] if self.kelas[i] else ["A", "B"]
            self.grup.append([idx_grup.setdefault((self.prodi[i], self.sem[i], k), len(idx_grup))
                              for k in kunci_kelas])

        # gen yang sah (kapasitas cukup dan blok muat dalam satu hari)
        self.kandidat = []
        for i in range(self.n):
            kand = [g for g in range(self.nilai_gen) if self.gen_sah(i, g)]
            if not kand:
                raise ValueError(f"Tidak ada ruang yang cukup untuk '{self.nama_mk[i]}' "
                                 f"({self.mhs[i]} mahasiswa).")
            self.kandidat.append(kand)

        # biaya kendala lunak yang hanya bergantung pada posisi (S1);
        # dipakai untuk mengarahkan inisialisasi, mutasi, dan repair.
        self.biaya_statis = []
        for i in range(self.n):
            arr = [0.0] * self.nilai_gen
            for g in self.kandidat[i]:
                hari, jam, _ = self.posisi(g)
                for t in range(jam, jam + self.blok[i]):
                    if hari == 4 and not self.bebas_s1_jumat[i] and self.slot_s1[t]:
                        arr[g] += self.bobot["S1"]
            self.biaya_statis.append(arr)

    def pilih_gen(self, i, rng, k=3):
        """Pilih gen sah secara acak, berpihak pada biaya lunak statis rendah
        (terbaik dari k kandidat acak)."""
        kand, biaya = self.kandidat[i], self.biaya_statis[i]
        return min((rng.choice(kand) for _ in range(k)), key=biaya.__getitem__)

    # ---------------- dekode ----------------
    def decode(self, gen):
        return gen // self.nr, gen % self.nr

    def posisi(self, gen):
        slot, ruang = self.decode(gen)
        return slot // N_JAM, slot % N_JAM, ruang

    @staticmethod
    def _slot_overlap(indeks, mulai, selesai):
        mulai_slot = PenjadwalanGA._mnt(JAM[indeks].split("-")[0])
        selesai_slot = PenjadwalanGA._mnt(JAM[indeks].split("-")[1])
        return mulai_slot < selesai and selesai_slot > mulai

    def gen_sah(self, i, gen):
        hari, jam, r = self.posisi(gen)
        return self.mhs[i] <= self.kapasitas[r] and jam + self.blok[i] <= N_JAM

    def individu_acak(self, rng, acak_penuh=False):
        if acak_penuh:            # versi UTS: sembarang gen
            return [rng.randrange(self.nilai_gen) for _ in range(self.n)]
        return [self.pilih_gen(i, rng) for i in range(self.n)]

    # ---------------- evaluasi ----------------
    def evaluasi(self, kr):
        ds, rs, ks = {}, {}, {}
        dosen_hari = {}
        kelompok_hari = {}
        h4 = h5 = s1 = 0

        for i, gen in enumerate(kr):
            hari, jam, r = self.posisi(gen)
            b = self.blok[i]
            if self.mhs[i] > self.kapasitas[r]:
                h4 += 1
            if jam + b > N_JAM:
                h5 += 1
            di = self.d_idx[i]
            kh = dosen_hari.get((di, hari), 0)
            dosen_hari[(di, hari)] = kh + 1
            for t in range(jam, min(jam + b, N_JAM)):
                slot = hari * N_JAM + t
                k1 = di * N_SLOT + slot
                k2 = r * N_SLOT + slot
                ds[k1] = ds.get(k1, 0) + 1
                rs[k2] = rs.get(k2, 0) + 1
                for gk in self.grup[i]:
                    k3 = gk * N_SLOT + slot
                    ks[k3] = ks.get(k3, 0) + 1
                    kelompok_hari.setdefault((gk, hari), set()).add(t)
                if hari == 4 and not self.bebas_s1_jumat[i] and self.slot_s1[t]:
                    s1 += 1

        h1 = sum(v - 1 for v in ds.values() if v > 1)
        h2 = sum(v - 1 for v in rs.values() if v > 1)
        h3 = sum(v - 1 for v in ks.values() if v > 1)
        s2 = sum(v - self.maks_sesi_dosen for v in dosen_hari.values()
                 if v > self.maks_sesi_dosen)
        s3 = 0
        for jams in kelompok_hari.values():
            jams = sorted(jams)
            for a, b2 in zip(jams, jams[1:]):
                if b2 - a > 1:
                    s3 += b2 - a - 1

        hard = {"H1_Dosen": h1, "H2_Ruang": h2, "H3_Kelompok": h3,
                "H4_Kapasitas": h4, "H5_Durasi": h5}
        soft = {"S1_Jumat": s1, "S2_Beban_Dosen": s2,
                "S3_Jeda_Kelas": s3}
        total_hard = h1 + h2 + h3 + h4 + h5
        total_soft = sum(self.bobot[k[:2]] * v for k, v in soft.items())
        objektif = self.bobot_hard * total_hard + total_soft
        return {"hard": hard, "soft": soft, "total_hard": total_hard,
                "total_soft_berbobot": total_soft, "objektif": objektif,
                "fitness": 1.0 / (1.0 + objektif)}

    @staticmethod
    def fitness_dari(ev, mode):
        if mode == "uts":                      # AG versi UTS: hanya kendala keras
            return 1.0 / (1.0 + ev["total_hard"])
        return ev["fitness"]

    # ---------------- repair operator ----------------
    def _kunci(self, i, gen):
        hari, jam, r = self.posisi(gen)
        di = self.d_idx[i]
        out = []
        for t in range(jam, min(jam + self.blok[i], N_JAM)):
            slot = hari * N_JAM + t
            out.append((di * N_SLOT + slot, r * N_SLOT + slot,
                        [gk * N_SLOT + slot for gk in self.grup[i]]))
        return out

    def _ubah(self, i, gen, delta, D, R, K):
        for dk, rk, kks in self._kunci(i, gen):
            D[dk] = D.get(dk, 0) + delta
            R[rk] = R.get(rk, 0) + delta
            for kk in kks:
                K[kk] = K.get(kk, 0) + delta

    def _bentrok(self, i, gen, D, R, K, batas):
        for dk, rk, kks in self._kunci(i, gen):
            if D.get(dk, 0) > batas or R.get(rk, 0) > batas:
                return True
            for kk in kks:
                if K.get(kk, 0) > batas:
                    return True
        return False

    def repair(self, kr, rng):
        """Repair operator: gen yang bentrok / tidak sah dipindah ke sel
        (slot, ruang) yang bebas bentrok dosen, ruang, dan kelompok."""
        kr = kr[:]
        D, R, K = {}, {}, {}
        for i, g in enumerate(kr):
            self._ubah(i, g, 1, D, R, K)
        urutan = list(range(self.n))
        rng.shuffle(urutan)
        for i in urutan:
            g = kr[i]
            if self.gen_sah(i, g) and not self._bentrok(i, g, D, R, K, 1):
                continue
            self._ubah(i, g, -1, D, R, K)
            kand = self.kandidat[i][:]
            rng.shuffle(kand)
            bebas = []
            for c in kand:
                if not self._bentrok(i, c, D, R, K, 0):
                    bebas.append(c)
                    if len(bebas) >= 8:
                        break
            if bebas:       # pilih yang kendala lunak statisnya paling kecil
                pilih = min(bebas, key=self.biaya_statis[i].__getitem__)
            else:
                pilih = g if self.gen_sah(i, g) else kand[0]
            kr[i] = pilih
            self._ubah(i, pilih, 1, D, R, K)
        return kr

    # ---------------- operator genetika ----------------
    @staticmethod
    def seleksi_roulette(pop, fit, rng, k=3):
        return rng.choices(pop, weights=fit, k=1)[0][:]

    @staticmethod
    def seleksi_turnamen(pop, fit, rng, k=3):
        idx = rng.sample(range(len(pop)), min(k, len(pop)))
        return pop[max(idx, key=lambda i: fit[i])][:]

    def crossover_satu_titik(self, a, b, rng):
        if self.n < 2:
            return a[:], b[:]
        t = rng.randint(1, self.n - 1)
        return a[:t] + b[t:], b[:t] + a[t:]

    def crossover_uniform(self, a, b, rng):
        c1, c2 = a[:], b[:]
        for i in range(self.n):
            if rng.random() < 0.5:
                c1[i], c2[i] = b[i], a[i]
        return c1, c2

    def mutasi(self, kr, pm, rng, acak_penuh=False):
        hasil = kr[:]
        for i in range(self.n):
            if rng.random() < pm:
                hasil[i] = (rng.randrange(self.nilai_gen) if acak_penuh
                            else self.pilih_gen(i, rng))
        return hasil

    # ---------------- loop evolusi ----------------
    def jalankan(self, seed=1, pop_size=100, max_gen=200, pc=0.8, pm=0.05,
                 elit=2, seleksi="turnamen", crossover="uniform",
                 gunakan_repair=True, adaptif=True, imigran=0.0,
                 patience=60, mode="uas", k_turnamen=3, progres=None):
        """mode='uas'  : fitness berbobot (hard+soft), repair, mutasi adaptif.
           mode='uts'  : AG versi UTS (fitness hanya kendala keras, berhenti saat valid)."""
        uts = (mode == "uts")
        if uts:
            gunakan_repair, adaptif, imigran, patience = False, False, 0.0, 0
        rng = random.Random(seed)
        sel = self.seleksi_roulette if seleksi == "roulette" else self.seleksi_turnamen
        cx = self.crossover_satu_titik if crossover == "satu_titik" else self.crossover_uniform

        populasi = [self.individu_acak(rng, acak_penuh=uts) for _ in range(pop_size)]
        if gunakan_repair:
            populasi = [self.repair(x, rng) for x in populasi]

        riw_fit, riw_avg, riw_obj = [], [], []
        gen_valid = None
        terbaik, ev_terbaik, fit_terbaik = None, None, -1.0
        stagnasi = 0
        n_imigran = int(round(imigran * pop_size))
        mulai = time.perf_counter()
        gen_jalan = 0

        for gen in range(1, max_gen + 1):
            gen_jalan = gen
            evs = [self.evaluasi(x) for x in populasi]
            fit = [self.fitness_dari(e, mode) for e in evs]
            ib = max(range(pop_size), key=lambda i: fit[i])
            if fit[ib] > fit_terbaik:
                fit_terbaik, terbaik, ev_terbaik = fit[ib], populasi[ib][:], evs[ib]
                stagnasi = 0
            else:
                stagnasi += 1
            riw_fit.append(fit[ib])
            riw_avg.append(sum(fit) / pop_size)
            riw_obj.append(ev_terbaik["objektif"])
            if progres and (gen % max(1, max_gen // 100) == 0 or gen == max_gen):
                progres(gen, max_gen)

            if gen_valid is None and ev_terbaik["total_hard"] == 0:
                gen_valid = gen
            if uts and ev_terbaik["total_hard"] == 0:
                break
            if not uts and patience and stagnasi >= patience:
                break
            if ev_terbaik["objektif"] == 0:
                break
            if gen == max_gen:
                break

            pm_eff = pm
            if adaptif:                       # mutasi adaptif: naik saat stagnan
                pm_eff = min(pm * (1.0 + stagnasi / 10.0), pm * 3.0, 0.3)

            urut = sorted(range(pop_size), key=lambda i: fit[i], reverse=True)
            baru = [populasi[i][:] for i in urut[:elit]]
            target = max(len(baru), pop_size - n_imigran)
            while len(baru) < target:
                a = sel(populasi, fit, rng, k=k_turnamen)
                b = sel(populasi, fit, rng, k=k_turnamen)
                if rng.random() < pc:
                    c1, c2 = cx(a, b, rng)
                else:
                    c1, c2 = a[:], b[:]
                c1 = self.mutasi(c1, pm_eff, rng, acak_penuh=uts)
                c2 = self.mutasi(c2, pm_eff, rng, acak_penuh=uts)
                if gunakan_repair:
                    c1, c2 = self.repair(c1, rng), self.repair(c2, rng)
                baru.append(c1)
                if len(baru) < target:
                    baru.append(c2)
            while len(baru) < pop_size:       # random immigrants
                x = self.individu_acak(rng)
                baru.append(self.repair(x, rng) if gunakan_repair else x)
            populasi = baru

        return {"metode": "AG UTS" if uts else "AG UAS", "seed": seed,
                "kromosom": terbaik, "evaluasi": ev_terbaik,
                "fitness_terbaik": fit_terbaik,
                "fitness_rata_akhir": riw_avg[-1],
                "gen_valid_pertama": gen_valid, "generasi_jalan": gen_jalan,
                "riwayat_terbaik": riw_fit, "riwayat_rata": riw_avg,
                "riwayat_objektif": riw_obj,
                "waktu_detik": time.perf_counter() - mulai}

    # ---------------- metode pembanding ----------------
    def _tetangga(self, kr, rng):
        baru = kr[:]
        i = rng.randrange(self.n)
        baru[i] = rng.choice(self.kandidat[i])
        return baru

    def hill_climbing(self, seed=1, evaluasi_maks=20000):
        rng = random.Random(seed)
        mulai = time.perf_counter()
        kr = self.repair(self.individu_acak(rng), rng)
        ev = self.evaluasi(kr)
        riw = [ev["objektif"]]
        for it in range(1, evaluasi_maks):
            cand = self._tetangga(kr, rng)
            e = self.evaluasi(cand)
            if e["objektif"] <= ev["objektif"]:
                kr, ev = cand, e
            if it % 100 == 0:
                riw.append(ev["objektif"])
        return {"metode": "Hill Climbing", "seed": seed, "kromosom": kr,
                "evaluasi": ev, "riwayat_objektif": riw,
                "waktu_detik": time.perf_counter() - mulai}

    def simulated_annealing(self, seed=1, evaluasi_maks=20000, t_awal=30.0, t_akhir=0.05):
        rng = random.Random(seed)
        mulai = time.perf_counter()
        kr = self.repair(self.individu_acak(rng), rng)
        ev = self.evaluasi(kr)
        terbaik, ev_terbaik = kr, ev
        alpha = (t_akhir / t_awal) ** (1.0 / max(1, evaluasi_maks - 1))
        suhu = t_awal
        riw = [ev["objektif"]]
        for it in range(1, evaluasi_maks):
            cand = self._tetangga(kr, rng)
            e = self.evaluasi(cand)
            delta = e["objektif"] - ev["objektif"]
            if delta <= 0 or rng.random() < math.exp(-delta / suhu):
                kr, ev = cand, e
                if ev["objektif"] < ev_terbaik["objektif"]:
                    terbaik, ev_terbaik = kr, ev
            suhu *= alpha
            if it % 100 == 0:
                riw.append(ev_terbaik["objektif"])
        return {"metode": "Simulated Annealing", "seed": seed, "kromosom": terbaik,
                "evaluasi": ev_terbaik, "riwayat_objektif": riw,
                "waktu_detik": time.perf_counter() - mulai}

    # ---------------- format keluaran ----------------
    @staticmethod
    def _mnt(jam_str):
        h, m = jam_str.split("-")[0].split(":")
        return int(h) * 60 + int(m)

    @staticmethod
    def _hhmm(menit):
        return f"{menit // 60:02d}:{menit % 60:02d}"

    def _kendala_per_kuliah(self, kr):
        kendala = [set() for _ in range(self.n)]
        dosen_slot, ruang_slot, kelompok_slot = {}, {}, {}
        dosen_hari, kelompok_hari = {}, {}

        for i, gen in enumerate(kr):
            hari, jam, ruang = self.posisi(gen)
            dosen = self.d_idx[i]
            dosen_hari.setdefault((dosen, hari), []).append(i)

            if self.mhs[i] > self.kapasitas[ruang]:
                kendala[i].add("H4 Kapasitas")
            if jam + self.blok[i] > N_JAM:
                kendala[i].add("H5 Durasi")

            for t in range(jam, min(jam + self.blok[i], N_JAM)):
                slot = hari * N_JAM + t
                dosen_slot.setdefault((dosen, slot), []).append(i)
                ruang_slot.setdefault((ruang, slot), []).append(i)
                for grup in self.grup[i]:
                    kelompok_slot.setdefault((grup, slot), []).append(i)
                    kelompok_hari.setdefault((grup, hari), {}).setdefault(
                        t, set()).add(i)
                if hari == 4 and not self.bebas_s1_jumat[i] and self.slot_s1[t]:
                    kendala[i].add("S1 Jumat")

        for slot_map, label in (
                (dosen_slot, "H1 Dosen"),
                (ruang_slot, "H2 Ruang"),
                (kelompok_slot, "H3 Kelompok")):
            for kuliah in slot_map.values():
                if len(kuliah) > 1:
                    for i in kuliah:
                        kendala[i].add(label)

        for jumlah_kuliah in dosen_hari.values():
            if len(jumlah_kuliah) > self.maks_sesi_dosen:
                for i in jumlah_kuliah:
                    kendala[i].add("S2 Beban Dosen")

        for slot_grup in kelompok_hari.values():
            slot_terisi = sorted(slot_grup)
            for sebelum, sesudah in zip(slot_terisi, slot_terisi[1:]):
                if sesudah - sebelum > 1:
                    for i in slot_grup[sebelum] | slot_grup[sesudah]:
                        kendala[i].add("S3 Jeda Kelas")

        return kendala

    def dataframe_jadwal(self, kr):
        baris = []
        kendala = self._kendala_per_kuliah(kr)
        for i, gen in enumerate(kr):
            hari, jam, r = self.posisi(gen)
            for t in range(jam, min(jam + self.blok[i], N_JAM)):
                baris.append({
                    "Hari": HARI[hari].upper(),
                    "Waktu": JAM[t].replace(":", ".").replace("-", " - "),
                    "Prodi": self.prodi[i], "Mata Kuliah": self.nama_mk[i],
                    "Kode": self.mk.loc[i, "kode"],
                    "Semester": semester_romawi(self.sem[i]), "SKS": self.sks[i],
                    "Dosen": self.dsn[i], "Ruang": self.nama_ruang[r],
                    "Kendala": ", ".join(sorted(kendala[i])) or "-",
                    "_hari": hari, "_slot": t, "_ruang": r})
        df = pd.DataFrame(baris)
        return df.sort_values(["_hari", "_slot", "_ruang", "Mata Kuliah"]).drop(
            columns=["_hari", "_slot", "_ruang"]).reset_index(drop=True)

    def dataframe_grid(self, kr):
        grid = [["" for _ in HARI] for _ in JAM]
        kendala = self._kendala_per_kuliah(kr)
        for i, gen in enumerate(kr):
            hari, jam, r = self.posisi(gen)
            for t in range(jam, min(jam + self.blok[i], N_JAM)):
                item = f"{self.nama_mk[i]} | {self.nama_ruang[r]}"
                if kendala[i]:
                    item += f" [KENDALA: {', '.join(sorted(kendala[i]))}]"
                if t > jam:
                    item += " (lanjutan)"
                grid[t][hari] = (grid[t][hari] + "\n" + item).strip()
        return pd.DataFrame(grid, index=JAM, columns=HARI)

    def simpan_hasil(self, hasil, folder):
        os.makedirs(folder, exist_ok=True)
        df = self.dataframe_jadwal(hasil["kromosom"])
        grid = self.dataframe_grid(hasil["kromosom"])
        df.to_csv(os.path.join(folder, "jadwal_detail.csv"), index=False, encoding="utf-8-sig")
        grid.to_csv(os.path.join(folder, "jadwal_mingguan.csv"), encoding="utf-8-sig")
        try:
            with pd.ExcelWriter(os.path.join(folder, "hasil_penjadwalan.xlsx")) as w:
                df.to_excel(w, sheet_name="Daftar Jadwal", index=False)
                grid.to_excel(w, sheet_name="Jadwal Mingguan")
                pd.DataFrame([hasil["evaluasi"]["hard"]]).to_excel(
                    w, sheet_name="Kendala Keras", index=False)
                pd.DataFrame([hasil["evaluasi"]["soft"]]).to_excel(
                    w, sheet_name="Kendala Lunak", index=False)
        except ImportError:
            print("openpyxl belum terpasang: ekspor Excel dilewati (CSV tetap dibuat).")
        if "riwayat_terbaik" in hasil:
            simpan_grafik(hasil, os.path.join(folder, "grafik_konvergensi.png"))


def gambar_konvergensi(fig, hasil):
    """Menggambar grafik konvergensi pada objek Figure (aman dipakai dari thread)."""
    fig.clear()
    ax1 = fig.add_subplot(121)
    ax1.plot(range(1, len(hasil["riwayat_terbaik"]) + 1), hasil["riwayat_terbaik"],
             label="Fitness terbaik")
    ax1.plot(range(1, len(hasil["riwayat_rata"]) + 1), hasil["riwayat_rata"],
             label="Fitness rata-rata")
    ax1.set_xlabel("Generasi")
    ax1.set_ylabel("Fitness")
    ax1.set_title("Konvergensi fitness")
    ax1.grid(alpha=0.3)
    ax1.legend()
    ax2 = fig.add_subplot(122)
    ax2.plot(range(1, len(hasil["riwayat_objektif"]) + 1), hasil["riwayat_objektif"],
             color="tab:red")
    ax2.set_xlabel("Generasi")
    ax2.set_ylabel("Objektif terbaik (hard x bobot + soft)")
    ax2.set_title("Penalti terbaik")
    ax2.set_yscale("symlog")
    ax2.grid(alpha=0.3)
    fig.tight_layout()


def simpan_grafik(hasil, path):
    fig = Figure(figsize=(10, 4.2), dpi=100)
    gambar_konvergensi(fig, hasil)
    fig.savefig(path, dpi=150)


# ================================================================
# 4. EKSPERIMEN, TUNING, PERBANDINGAN, UJI STATISTIK
# ================================================================

PARAM_AG_DASAR = {"pop_size": 100, "max_gen": 200, "pc": 0.8, "pm": 0.05,
                  "elit": 2, "seleksi": "turnamen", "crossover": "uniform",
                  "gunakan_repair": True, "adaptif": True, "imigran": 0.0,
                  "patience": 60}

GRID_TUNING = {"pop_size": [50, 100, 200], "pc": [0.6, 0.8, 0.9],
               "pm": [0.01, 0.05, 0.1], "seleksi": ["turnamen", "roulette"]}


def _sd(x):
    return statistics.stdev(x) if len(x) > 1 else 0.0


def ringkas_run(hasil_list):
    obj = [h["evaluasi"]["objektif"] for h in hasil_list]
    soft = [h["evaluasi"]["total_soft_berbobot"] for h in hasil_list]
    hard = [h["evaluasi"]["total_hard"] for h in hasil_list]
    rt = [h["waktu_detik"] for h in hasil_list]
    gv = [h["gen_valid_pertama"] for h in hasil_list
          if h.get("gen_valid_pertama") is not None]
    return {"jumlah_run": len(hasil_list),
            "objektif_mean": statistics.mean(obj), "objektif_std": _sd(obj),
            "soft_mean": statistics.mean(soft), "soft_std": _sd(soft),
            "hard_mean": statistics.mean(hard),
            "run_valid": sum(1 for x in hard if x == 0),
            "runtime_mean": statistics.mean(rt), "runtime_std": _sd(rt),
            "generasi_valid_mean": statistics.mean(gv) if gv else None}


def jalankan_eksperimen(model, param, n_run=30, seed_awal=1, progres=None,
                        progress=None):
    hasil = []
    for k in range(n_run):
        hasil.append(model.jalankan(seed=seed_awal + k, **param))
        if progress:
            progress(k + 1, n_run)
        if progres:
            progres(f"Eksperimen: run {k + 1}/{n_run}")
    return hasil, ringkas_run(hasil)


def tabel_run(hasil_list):
    return pd.DataFrame([{
        "seed": h["seed"], "fitness_terbaik": h["fitness_terbaik"],
        "objektif": h["evaluasi"]["objektif"],
        "hard_violation": h["evaluasi"]["total_hard"],
        "soft_penalty": h["evaluasi"]["total_soft_berbobot"],
        "gen_valid_pertama": h["gen_valid_pertama"],
        "generasi_jalan": h["generasi_jalan"],
        "runtime_detik": h["waktu_detik"]} for h in hasil_list])


def daftar_konfigurasi(dasar, penuh=False):
    if penuh:
        kunci = list(GRID_TUNING)
        return [dict(zip(kunci, v)) for v in itertools.product(*GRID_TUNING.values())]
    awal = {k: dasar[k] for k in GRID_TUNING}
    hasil = [awal]
    for k, daftar in GRID_TUNING.items():
        for v in daftar:
            if v != awal[k]:
                c = dict(awal)
                c[k] = v
                hasil.append(c)
    return hasil


def tuning_parameter(model, dasar, n_run=5, penuh=False, seed_awal=1001,
                     progres=None, progress=None):
    """Eksperimen terkontrol parameter. Default: satu faktor diubah per konfigurasi
    (cepat). penuh=True: seluruh kombinasi 3x3x3x2 = 54 konfigurasi."""
    konfigurasi = daftar_konfigurasi(dasar, penuh)
    total_kerja = sum(
        kf.get("pop_size", dasar["pop_size"]) * dasar["max_gen"] * n_run
        for kf in konfigurasi)
    kerja_selesai = 0
    baris = []
    for n, kf in enumerate(konfigurasi, 1):
        p = dict(dasar)
        p.update(kf)
        hs = []
        for k in range(n_run):
            hs.append(model.jalankan(seed=seed_awal + k, **p))
            kerja_selesai += p["pop_size"] * p["max_gen"]
            if progress:
                progress(kerja_selesai, total_kerja)
        r = ringkas_run(hs)
        baris.append({**kf, "objektif_mean": r["objektif_mean"],
                      "objektif_std": r["objektif_std"], "soft_mean": r["soft_mean"],
                      "run_valid": r["run_valid"], "runtime_mean": r["runtime_mean"]})
        if progres:
            progres(f"Tuning: konfigurasi {n}/{len(konfigurasi)}")
    df = pd.DataFrame(baris).sort_values(
        ["objektif_mean", "runtime_mean"]).reset_index(drop=True)
    b = df.iloc[0]
    terbaik = {"pop_size": int(b["pop_size"]), "pc": float(b["pc"]),
               "pm": float(b["pm"]), "seleksi": str(b["seleksi"])}
    return df, terbaik


def uji_statistik(a, b):
    """Wilcoxon signed-rank (berpasangan per seed) dan uji-t berpasangan."""
    if len(a) > 0 and len(a) == len(b) and all(x == y for x, y in zip(a, b)):
        return {"wilcoxon_p": 1.0, "ttest_p": 1.0}
    try:
        from scipy import stats
    except ImportError:
        return {"wilcoxon_p": None, "ttest_p": None}
    try:
        w = stats.wilcoxon(a, b).pvalue
    except ValueError:             # selisih semuanya nol
        w = 1.0
    t = stats.ttest_rel(a, b).pvalue
    return {"wilcoxon_p": float(w), "ttest_p": float(t)}


def bandingkan_metode(model, param, n_run=30, seed_awal=1, progres=None,
                      progress=None):
    """AG UAS vs AG UTS vs Hill Climbing vs Simulated Annealing (anggaran evaluasi sama)."""
    anggaran = param["pop_size"] * param["max_gen"]
    p_uas = dict(param)
    p_uts = {k: param[k] for k in ("pop_size", "max_gen", "pc", "pm", "elit",
                                   "seleksi", "crossover")}
    semua = {"AG UAS": [], "AG UTS": [], "Hill Climbing": [], "Simulated Annealing": []}
    total_metode = n_run * len(semua)
    metode_selesai = 0
    for k in range(n_run):
        s = seed_awal + k
        semua["AG UAS"].append(model.jalankan(seed=s, **p_uas))
        metode_selesai += 1
        if progress:
            progress(metode_selesai, total_metode)
        semua["AG UTS"].append(model.jalankan(seed=s, mode="uts", **p_uts))
        metode_selesai += 1
        if progress:
            progress(metode_selesai, total_metode)
        semua["Hill Climbing"].append(model.hill_climbing(seed=s, evaluasi_maks=anggaran))
        metode_selesai += 1
        if progress:
            progress(metode_selesai, total_metode)
        semua["Simulated Annealing"].append(
            model.simulated_annealing(seed=s, evaluasi_maks=anggaran))
        metode_selesai += 1
        if progress:
            progress(metode_selesai, total_metode)
        if progres:
            progres(f"Perbandingan: run {k + 1}/{n_run}")
    baris = []
    ref = [h["evaluasi"]["objektif"] for h in semua["AG UAS"]]
    for nama, hs in semua.items():
        r = ringkas_run(hs)
        obj = [h["evaluasi"]["objektif"] for h in hs]
        p = uji_statistik(ref, obj) if nama != "AG UAS" else {"wilcoxon_p": None, "ttest_p": None}
        baris.append({"Metode": nama, "Objektif mean": r["objektif_mean"],
                      "Objektif std": r["objektif_std"], "Soft mean": r["soft_mean"],
                      "Run valid": f"{r['run_valid']}/{n_run}",
                      "Runtime mean (s)": r["runtime_mean"],
                      "Runtime std (s)": r["runtime_std"],
                      "p Wilcoxon vs AG UAS": p["wilcoxon_p"],
                      "p uji-t vs AG UAS": p["ttest_p"]})
    detail = pd.DataFrame({"seed": [seed_awal + k for k in range(n_run)],
                           **{f"{m}_objektif": [h["evaluasi"]["objektif"] for h in hs]
                              for m, hs in semua.items()},
                           **{f"{m}_runtime": [h["waktu_detik"] for h in hs]
                              for m, hs in semua.items()}})
    return pd.DataFrame(baris), detail, semua


# ================================================================
# 5. GUI
# ================================================================

class Aplikasi:
    def __init__(self, root):
        self.root = root
        self.root.title("UAS - Optimasi Penjadwalan Kuliah dengan Algoritma Genetika")
        self.root.geometry("1400x860")
        self.root.minsize(1100, 700)

        self.df_mk, self.df_dosen, self.df_ruang = muat_data_awal()
        self.hasil_aktif = None
        self.folder_output = os.path.abspath("hasil_uas")
        os.makedirs(self.folder_output, exist_ok=True)
        self.status = tk.StringVar(value="Data awal berhasil dimuat. Siap melakukan optimasi.")
        self.progress = tk.StringVar(value="Belum ada proses.")
        self._progress_token = 0
        self._progress_started_at = None
        self._progress_fraction = None
        self._progress_label = ""
        self._progress_bar_mode = "determinate"
        self.vars = {}
        self._buat_menu()
        self._buat_tampilan()
        self.model = None
        self._bangun_model()

    # ---------- menu & tampilan ----------
    def _buat_menu(self):
        menu = tk.Menu(self.root)
        fm = tk.Menu(menu, tearoff=0)
        fm.add_command(label="Upload CSV Mata Kuliah", command=lambda: self._upload("mk"))
        fm.add_command(label="Upload CSV Dosen", command=lambda: self._upload("dosen"))
        fm.add_command(label="Upload CSV Ruangan", command=lambda: self._upload("ruang"))
        fm.add_separator()
        fm.add_command(label="Unduh/Ekspor Jadwal", command=self.ekspor)
        fm.add_command(label="Pilih Folder Output", command=self.pilih_folder)
        fm.add_separator()
        fm.add_command(label="Keluar", command=self.root.destroy)
        menu.add_cascade(label="File", menu=fm)
        pm = tk.Menu(menu, tearoff=0)
        pm.add_command(label="Mulai Optimasi", command=self.mulai_training)
        pm.add_command(label="Jalankan AG versi UTS", command=self.jalankan_uts)
        pm.add_command(label="Eksperimen 30 Run", command=self.eksperimen)
        pm.add_command(label="Tuning Parameter", command=self.tuning)
        pm.add_command(label="Bandingkan Metode", command=self.bandingkan)
        menu.add_cascade(label="Proses", menu=pm)
        self.root.config(menu=menu)

    def _buat_tampilan(self):
        header = ttk.Frame(self.root, padding=12)
        header.pack(fill="x")
        ttk.Label(header, text="OPTIMASI PENJADWALAN KULIAH",
                  font=("Segoe UI", 19, "bold")).pack(anchor="w")
        ttk.Label(header, text="UAS | AG, versi UTS, eksperimen, dan pembanding",
                  font=("Segoe UI", 10)).pack(anchor="w")

        body = ttk.Frame(self.root, padding=(12, 0, 12, 8))
        body.pack(fill="both", expand=True)
        kiri = ttk.LabelFrame(body, text="Data dan Parameter", padding=8)
        kiri.pack(side="left", fill="y", padx=(0, 10))
        kanan = ttk.Frame(body)
        kanan.pack(side="left", fill="both", expand=True)

        self.info_data = tk.StringVar()
        ttk.Label(kiri, textvariable=self.info_data, justify="left",
                  wraplength=250).pack(anchor="w", pady=(0, 6))
        for teks, kode in (("Upload Mata Kuliah CSV", "mk"), ("Upload Dosen CSV", "dosen"),
                           ("Upload Ruangan CSV", "ruang")):
            ttk.Button(kiri, text=teks, command=lambda k=kode: self._upload(k)).pack(fill="x", pady=1)
        ttk.Separator(kiri).pack(fill="x", pady=6)

        parameter = [
            ("Seed", "1"), ("Ukuran populasi", "100"), ("Maks. generasi", "200"),
            ("Crossover (Pc)", "0.8"), ("Mutasi (Pm)", "0.05"), ("Elitisme", "2"),
            ("Random immigrants (0-1)", "0.0"), ("Patience (generasi)", "60"),
            ("Run eksperimen", "30"), ("Run per konfigurasi tuning", "5"),
            ("Bobot hard", "1000"), ("Bobot S1 Jumat", "2"),
            ("Bobot S2 Beban dosen", "3"), ("Bobot S3 Jeda", "1"),
            ("Maks. kelas dosen per hari", str(MAKS_SESI_DOSEN)),
            ("Menit per SKS", str(MENIT_PER_SKS)),
        ]
        for label, nilai in parameter:
            baris = ttk.Frame(kiri)
            baris.pack(fill="x", pady=1)
            ttk.Label(baris, text=label, width=24).pack(side="left")
            var = tk.StringVar(value=nilai)
            ttk.Entry(baris, textvariable=var, width=9).pack(side="right")
            self.vars[label] = var

        self.var_seleksi = tk.StringVar(value="turnamen")
        self.var_crossover = tk.StringVar(value="uniform")
        for label, var, nilai in (("Seleksi", self.var_seleksi, ["turnamen", "roulette"]),
                                  ("Crossover", self.var_crossover, ["uniform", "satu_titik"])):
            baris = ttk.Frame(kiri)
            baris.pack(fill="x", pady=1)
            ttk.Label(baris, text=label, width=14).pack(side="left")
            ttk.Combobox(baris, textvariable=var, values=nilai, state="readonly",
                         width=12).pack(side="right")

        self.var_repair = tk.BooleanVar(value=True)
        self.var_adaptif = tk.BooleanVar(value=True)
        self.var_tuning_penuh = tk.BooleanVar(value=False)
        ttk.Checkbutton(kiri, text="Repair operator", variable=self.var_repair).pack(anchor="w")
        ttk.Checkbutton(kiri, text="Mutasi adaptif", variable=self.var_adaptif).pack(anchor="w")
        ttk.Checkbutton(kiri, text="Tuning faktorial penuh (54 konfigurasi, lama)",
                        variable=self.var_tuning_penuh).pack(anchor="w")

        self.tombol = []
        for teks, cmd in (("▶ MULAI OPTIMASI", self.mulai_training),
                          ("Jalankan AG versi UTS", self.jalankan_uts),
                          ("Eksperimen 30 Run", self.eksperimen),
                          ("Tuning Parameter", self.tuning),
                          ("Bandingkan Metode", self.bandingkan)):
            b = ttk.Button(kiri, text=teks, command=cmd)
            b.pack(fill="x", pady=1)
            self.tombol.append(b)
        ttk.Button(kiri, text="Ekspor Jadwal", command=self.ekspor).pack(fill="x", pady=1)
        ttk.Button(kiri, text="Pilih Folder Output", command=self.pilih_folder).pack(fill="x", pady=1)
        self.tabs = ttk.Notebook(kanan)
        self.tabs.pack(fill="both", expand=True)
        nama_tab = ["Ringkasan", "Jadwal", "Grafik Konvergensi", "Eksperimen",
                    "Tuning", "Perbandingan", "Data"]
        frames = {}
        for nm in nama_tab:
            fr = ttk.Frame(self.tabs, padding=6)
            self.tabs.add(fr, text=nm)
            frames[nm] = fr
        self.tab_ringkas, self.tab_grafik = frames["Ringkasan"], frames["Grafik Konvergensi"]
        self.tab_eksp, self.tab_tuning = frames["Eksperimen"], frames["Tuning"]
        self.tab_bandingkan = frames["Perbandingan"]

        def teks_widget(parent, font=("Consolas", 10), wrap="none"):
            w = tk.Text(parent, wrap=wrap, font=font, state="disabled")
            w.pack(fill="both", expand=True)
            return w
        self.txt_ringkas = teks_widget(frames["Ringkasan"], wrap="word")
        self.txt_eksp = teks_widget(frames["Eksperimen"])
        self.txt_tuning = teks_widget(frames["Tuning"])
        self.txt_bandingkan = teks_widget(frames["Perbandingan"])
        self.txt_data = teks_widget(frames["Data"], font=("Consolas", 9))

        ttk.Label(
            frames["Jadwal"],
            text="Baris kuning = ada kendala; H = keras, S = lunak. S3 menandai kelas di kedua sisi jeda.",
            anchor="w").pack(fill="x", pady=(0, 4))
        kolom = ("Hari", "Waktu", "Prodi", "Mata Kuliah", "Kode", "Semester",
                 "SKS", "Dosen", "Ruang", "Kendala")
        self.kolom_tree = kolom
        self.tree = ttk.Treeview(frames["Jadwal"], columns=kolom, show="headings")
        lebar = {"Hari": 80, "Waktu": 115, "Prodi": 75, "Mata Kuliah": 260,
                 "Kode": 120, "Semester": 75, "SKS": 50, "Dosen": 220, "Ruang": 90,
                 "Kendala": 190}
        for c in kolom:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=lebar[c], anchor="w" if c in ("Mata Kuliah", "Dosen") else "center")
        self.tree.tag_configure("kendala", background="#FFF2CC")
        sy = ttk.Scrollbar(frames["Jadwal"], orient="vertical", command=self.tree.yview)
        sx = ttk.Scrollbar(frames["Jadwal"], orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sy.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")

        import matplotlib
        matplotlib.use("TkAgg")
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        self.fig = Figure(figsize=(9, 4.6), dpi=100)
        self.fig.add_subplot(111).set_title("Grafik akan tampil setelah optimasi")
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.tab_grafik)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        footer = ttk.Frame(self.root)
        footer.pack(fill="x", side="bottom")
        self.bilah_progress = ttk.Progressbar(footer, mode="determinate", maximum=100)
        self.bilah_progress.pack(fill="x", padx=8, pady=(4, 0))
        ttk.Label(footer, textvariable=self.progress, anchor="w",
                  padding=(8, 2), foreground="blue").pack(fill="x")
        ttk.Label(footer, textvariable=self.status, relief="sunken",
                  anchor="w", padding=5).pack(fill="x")

    # ---------- util ----------
    @staticmethod
    def _set_text(widget, isi):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", isi)
        widget.configure(state="disabled")

    def _kunci(self, aktif):
        for b in self.tombol:
            b.configure(state="normal" if aktif else "disabled")

    def _baca_bobot(self):
        return {"S1": float(self.vars["Bobot S1 Jumat"].get()),
                "S2": float(self.vars["Bobot S2 Beban dosen"].get()),
                "S3": float(self.vars["Bobot S3 Jeda"].get())}

    def _bangun_model(self):
        validasi_data(self.df_mk, self.df_dosen, self.df_ruang)
        bobot = self._baca_bobot()
        if any(x < 0 for x in bobot.values()):
            raise ValueError("Bobot kendala lunak tidak boleh negatif.")
        self.model = PenjadwalanGA(
            self.df_mk, self.df_dosen, self.df_ruang, bobot=bobot,
            bobot_hard=float(self.vars["Bobot hard"].get()),
            menit_per_sks=int(self.vars["Menit per SKS"].get()),
            maks_sesi_dosen=int(self.vars["Maks. kelas dosen per hari"].get()))
        self._perbarui_info_data()

    def _gunakan_data_uts(self):
        self.df_mk, self.df_dosen, self.df_ruang = muat_data_uts()
        self._bangun_model()

    def _perbarui_info_data(self):
        self.info_data.set(
            f"DATA AKTIF\nMata kuliah: {len(self.df_mk)}\nDosen: {len(self.df_dosen)}\n"
            f"Ruangan: {len(self.df_ruang)}\nSlot per minggu: {N_SLOT}\n"
            f"Nilai gen: {N_SLOT * len(self.df_ruang)}\nOutput: {self.folder_output}")
        self._set_text(self.txt_data,
                       "DATA MATA KULIAH\n" + self.df_mk.to_string(index=False) +
                       "\n\nDATA DOSEN\n" + self.df_dosen.to_string(index=False) +
                       "\n\nDATA RUANGAN\n" + self.df_ruang.to_string(index=False))

    def _upload(self, jenis):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            df = pd.read_csv(path)
            mk, ds, rg = self.df_mk, self.df_dosen, self.df_ruang
            if jenis == "mk":
                mk = df
            elif jenis == "dosen":
                ds = df
            else:
                rg = df
            validasi_data(mk, ds, rg)
            self.df_mk, self.df_dosen, self.df_ruang = mk, ds, rg
            self._bangun_model()
            self.status.set("Data berhasil diunggah.")
        except Exception as e:
            messagebox.showerror("Upload gagal", f"{type(e).__name__}: {e}")

    def pilih_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.folder_output = folder
            self._perbarui_info_data()

    def _baca_parameter(self):
        v = self.vars
        p = {"pop_size": int(v["Ukuran populasi"].get()),
             "max_gen": int(v["Maks. generasi"].get()),
             "pc": float(v["Crossover (Pc)"].get()), "pm": float(v["Mutasi (Pm)"].get()),
             "elit": int(v["Elitisme"].get()),
             "seleksi": self.var_seleksi.get(), "crossover": self.var_crossover.get(),
             "gunakan_repair": self.var_repair.get(), "adaptif": self.var_adaptif.get(),
             "imigran": float(v["Random immigrants (0-1)"].get()),
             "patience": int(v["Patience (generasi)"].get())}
        seed = int(v["Seed"].get())
        if p["pop_size"] < 2 or p["max_gen"] < 1 or seed < 0:
            raise ValueError("Seed >= 0, populasi >= 2, generasi >= 1.")
        if not (0 <= p["pc"] <= 1 and 0 <= p["pm"] <= 1 and 0 <= p["imigran"] < 1):
            raise ValueError("Pc dan Pm harus 0-1, random immigrants 0 sampai <1.")
        if not 0 <= p["elit"] < p["pop_size"]:
            raise ValueError("Elitisme harus >= 0 dan lebih kecil dari populasi.")
        return seed, p

    def _jalankan_bg(self, kerja, selesai, pesan, total=None):
        """Jalankan pekerjaan berat di thread; galat selalu dilaporkan ke GUI."""
        self._kunci(False)
        self.status.set("Sedang menjalankan proses...")
        self._progress_token += 1
        token = self._progress_token
        self._progress_started_at = time.perf_counter()
        self._progress_fraction = None
        self._progress_label = pesan
        self.progress.set(pesan)
        self.bilah_progress.stop()
        self.bilah_progress.configure(value=0)
        self.bilah_progress.configure(mode="indeterminate")
        self.bilah_progress.start(12)
        self._progress_bar_mode = "indeterminate"
        self._update_progress_clock(token)

        def worker():
            try:
                hasil = kerja()
            except Exception as e:
                msg = f"{type(e).__name__}: {e}"
                self.root.after(0, lambda m=msg: self._gagal(m))
                return
            self.root.after(0, lambda h=hasil: self._selesai(selesai, h))
        threading.Thread(target=worker, daemon=True).start()

    def _selesai(self, selesai, hasil):
        try:
            selesai(hasil)
        except Exception as e:
            self._gagal(f"{type(e).__name__}: {e}")
            return
        durasi = self._durasi_proses()
        self._progress_token += 1
        self.bilah_progress.stop()
        self.bilah_progress.configure(mode="determinate", maximum=100, value=100)
        self.progress.set(f"{self.progress.get()} | total waktu {durasi}")
        self._kunci(True)

    def _gagal(self, pesan):
        durasi = self._durasi_proses()
        self._progress_token += 1
        self.bilah_progress.stop()
        self.bilah_progress.configure(mode="determinate", maximum=100, value=0)
        self._kunci(True)
        self.progress.set(f"Proses gagal setelah {durasi}.")
        messagebox.showerror("Proses gagal", pesan)

    @staticmethod
    def _format_durasi(detik):
        detik = max(0, int(detik))
        jam, sisa = divmod(detik, 3600)
        menit, detik = divmod(sisa, 60)
        return f"{jam:02d}:{menit:02d}:{detik:02d}"

    def _progres_generasi(self, generasi, total):
        self._progres_fase(generasi, total, "Optimasi")

    def _progres_fase(self, saat, total, label, awal=0.0, akhir=1.0):
        if total <= 0:
            return
        pecahan = awal + (akhir - awal) * saat / total
        self.root.after(
            0, lambda p=pecahan, t=label: self._atur_progres(p, t))

    def _atur_progres(self, pecahan, label):
        self._progress_fraction = min(1.0, max(0.0, pecahan))
        self._progress_label = label
        self._render_progress()

    def _durasi_proses(self):
        if self._progress_started_at is None:
            return "00:00:00"
        return self._format_durasi(time.perf_counter() - self._progress_started_at)

    def _render_progress(self):
        elapsed = self._durasi_proses()
        if self._progress_fraction is None:
            self.progress.set(
                f"{self._progress_label} | berjalan {elapsed} | progres sedang dihitung")
            return

        pecahan = self._progress_fraction
        persen = int(pecahan * 100)
        if self._progress_bar_mode != "determinate":
            self.bilah_progress.stop()
            self.bilah_progress.configure(mode="determinate", maximum=100)
            self._progress_bar_mode = "determinate"
        self.bilah_progress.configure(value=persen)
        if pecahan >= 1.0:
            estimasi = "sisa 00:00:00"
        elif pecahan > 0:
            sisa = self._format_durasi(
                (time.perf_counter() - self._progress_started_at) * (1.0 - pecahan) / pecahan)
            estimasi = f"sisa ~{sisa}"
        else:
            estimasi = "sisa menghitung..."
        self.progress.set(
            f"{self._progress_label}: {persen}% | berjalan {elapsed} | {estimasi}")

    def _update_progress_clock(self, token):
        if token != self._progress_token:
            return
        self._render_progress()
        self.root.after(1000, lambda t=token: self._update_progress_clock(t))

    # ---------- aksi ----------
    def mulai_training(self):
        try:
            self._bangun_model()
            seed, param = self._baca_parameter()
        except Exception as e:
            messagebox.showerror("Parameter/data tidak valid", f"{type(e).__name__}: {e}")
            return
        model, folder = self.model, self.folder_output

        def kerja():
            h = model.jalankan(seed=seed, progres=self._progres_generasi, **param)
            model.simpan_hasil(h, folder)
            return h

        def selesai(h):
            self.hasil_aktif = h
            self._tampilkan_hasil(h)
            self.progress.set(f"Selesai | fitness {h['fitness_terbaik']:.6f}")
            self.status.set(f"Optimasi selesai dalam {h['waktu_detik']:.2f} detik.")
        self._jalankan_bg(kerja, selesai, "Optimasi sedang berjalan...",
                          total=param["max_gen"])

    def _tampilkan_hasil(self, h):
        ev = h["evaluasi"]
        teks = (
            "HASIL OPTIMASI PENJADWALAN KULIAH\n"
            "=================================\n"
            f"Metode                  : {h['metode']}\n"
            f"Seed                    : {h['seed']}\n"
            f"Fitness terbaik         : {h['fitness_terbaik']:.8f}\n"
            f"Objektif (penalti total): {ev['objektif']:.2f}\n"
            f"Generasi valid pertama  : {h['gen_valid_pertama']}\n"
            f"Generasi dijalankan     : {h['generasi_jalan']}\n"
            f"Waktu proses            : {h['waktu_detik']:.3f} detik\n"
            f"Bebas kendala keras     : {'Ya' if ev['total_hard'] == 0 else 'Belum'}\n\n"
            "KENDALA KERAS\n" + "\n".join(f"{k}: {v}" for k, v in ev["hard"].items()) +
            f"\nTotal pelanggaran keras: {ev['total_hard']}\n\n"
            "KENDALA LUNAK (jumlah pelanggaran)\n" +
            "\n".join(f"{k}: {v}" for k, v in ev["soft"].items()) +
            f"\nTotal penalti lunak berbobot: {ev['total_soft_berbobot']:.2f}\n\n"
            "Fitness = 1 / (1 + objektif). Objektif = bobot_hard x pelanggaran keras "
            "+ jumlah bobot x pelanggaran lunak.\n"
            f"Bobot hard {self.model.bobot_hard:g} dipilih jauh lebih besar daripada "
            f"bobot soft {self.model.bobot}, agar solusi memprioritaskan penghindaran "
            "pelanggaran kendala keras.")
        self._set_text(self.txt_ringkas, teks)
        for item in self.tree.get_children():
            self.tree.delete(item)
        df = self.model.dataframe_jadwal(h["kromosom"])
        for _, r in df.iterrows():
            self.tree.insert("", "end", values=(
                r["Hari"], r["Waktu"], r["Prodi"], r["Mata Kuliah"], r["Kode"],
                r["Semester"], r["SKS"], r["Dosen"], r["Ruang"], r["Kendala"]),
                tags=("kendala",) if r["Kendala"] != "-" else ())
        gambar_konvergensi(self.fig, h)
        self.canvas.draw()
        self.tabs.select(self.tab_ringkas)

    def eksperimen(self, param_override=None, judul="EKSPERIMEN ALGORITMA GENETIKA"):
        try:
            self._bangun_model()
            _, param = self._baca_parameter()
            if param_override:
                param.update(param_override)
            n_run = int(self.vars["Run eksperimen"].get())
            if n_run < 30:
                raise ValueError("Ketentuan UAS: eksperimen minimal 30 run.")
        except Exception as e:
            messagebox.showerror("Parameter tidak valid", f"{type(e).__name__}: {e}")
            return
        model, folder = self.model, self.folder_output

        def kerja():
            hs, st = jalankan_eksperimen(
                model, param, n_run,
                progress=lambda saat, total: self._progres_fase(
                    saat, total, "Eksperimen"))
            df = tabel_run(hs)
            os.makedirs(folder, exist_ok=True)
            df.to_csv(os.path.join(folder, "hasil_eksperimen.csv"), index=False,
                      encoding="utf-8-sig")
            terbaik = min(hs, key=lambda x: x["evaluasi"]["objektif"])
            model.simpan_hasil(terbaik, folder)
            return df, st, terbaik

        def selesai(res):
            df, st, terbaik = res
            self.hasil_aktif = terbaik
            self._tampilkan_hasil(terbaik)
            self._set_text(self.txt_eksp, teks_statistik(judul, n_run, st, df))
            self.tabs.select(self.tab_eksp)
            self.progress.set(f"Eksperimen selesai: {n_run} run.")
        self._jalankan_bg(kerja, selesai, f"Menjalankan {n_run} eksperimen...",
                          total=n_run)

    def jalankan_uts(self):
        try:
            self._gunakan_data_uts()
            seed, param = self._baca_parameter()
        except Exception as e:
            messagebox.showerror("Parameter tidak valid", f"{type(e).__name__}: {e}")
            return
        model = self.model
        folder = os.path.join(self.folder_output, "hasil_uts")

        def kerja():
            hasil = model.jalankan(seed=seed, mode="uts", **param)
            model.simpan_hasil(hasil, folder)
            return hasil

        def selesai(hasil):
            self.hasil_aktif = hasil
            self._tampilkan_hasil(hasil)
            self.tabs.select(self.tab_ringkas)
            self.progress.set("AG versi UTS selesai pada dataset UTS.")

        self._jalankan_bg(kerja, selesai, "Menjalankan AG versi UTS...")

    def tuning(self):
        try:
            self._bangun_model()
            _, param = self._baca_parameter()
            n_tuning = int(self.vars["Run per konfigurasi tuning"].get())
            n_run = int(self.vars["Run eksperimen"].get())
            if n_tuning < 1 or n_run < 30:
                raise ValueError("Run tuning >= 1 dan run eksperimen >= 30.")
        except Exception as e:
            messagebox.showerror("Parameter tidak valid", f"{type(e).__name__}: {e}")
            return
        model, folder, penuh = self.model, self.folder_output, self.var_tuning_penuh.get()

        def kerja():
            df, terbaik = tuning_parameter(
                model, param, n_tuning, penuh,
                progress=lambda saat, total: self._progres_fase(
                    saat, total, "Tuning parameter", 0.0, 0.75))
            os.makedirs(folder, exist_ok=True)
            df.to_csv(os.path.join(folder, "hasil_tuning.csv"), index=False,
                      encoding="utf-8-sig")
            p = dict(param)
            p.update(terbaik)
            hs, st = jalankan_eksperimen(
                model, p, n_run,
                progress=lambda saat, total: self._progres_fase(
                    saat, total, "Uji konfigurasi terbaik", 0.75, 1.0))
            tabel_run(hs).to_csv(os.path.join(folder, "hasil_konfigurasi_terbaik.csv"),
                                 index=False, encoding="utf-8-sig")
            best = min(hs, key=lambda x: x["evaluasi"]["objektif"])
            model.simpan_hasil(best, folder)
            return df, terbaik, st, best

        def selesai(res):
            df, terbaik, st, best = res
            self.hasil_aktif = best
            self._tampilkan_hasil(best)
            teks = ("TUNING PARAMETER (diurutkan dari objektif terbaik)\n" + "=" * 52 + "\n" +
                    df.to_string(index=False) + f"\n\nKonfigurasi terbaik: {terbaik}\n\n" +
                    teks_statistik("30 RUN KONFIGURASI TERBAIK", st["jumlah_run"], st, None))
            self._set_text(self.txt_tuning, teks)
            self.tabs.select(self.tab_tuning)
            self.progress.set("Tuning selesai.")
        self._jalankan_bg(kerja, selesai, "Tuning parameter berjalan (bisa lama)...",
                          total=1)

    def bandingkan(self):
        try:
            self._gunakan_data_uts()
            _, param = self._baca_parameter()
            n_run = int(self.vars["Run eksperimen"].get())
            if n_run < 30:
                raise ValueError("Gunakan minimal 30 run untuk perbandingan.")
        except Exception as e:
            messagebox.showerror("Parameter tidak valid", f"{type(e).__name__}: {e}")
            return
        model, folder = self.model, self.folder_output

        def kerja():
            ringkas, detail, _ = bandingkan_metode(
                model, param, n_run,
                progress=lambda saat, total: self._progres_fase(
                    saat, total, "Perbandingan metode"))
            ringkas.insert(0, "Dataset", "UTS")
            detail.insert(0, "Dataset", "UTS")
            os.makedirs(folder, exist_ok=True)
            ringkas.to_csv(os.path.join(folder, "perbandingan_metode.csv"), index=False,
                           encoding="utf-8-sig")
            detail.to_csv(os.path.join(folder, "detail_perbandingan.csv"), index=False,
                          encoding="utf-8-sig")
            return ringkas, detail

        def selesai(res):
            ringkas, detail = res
            self._set_text(self.txt_bandingkan,
                           "PERBANDINGAN DATASET UTS (semua metode memakai 20 mata kuliah UTS; "
                           "anggaran evaluasi sama; objektif lebih kecil = lebih baik)\n"
                           + "=" * 80 + "\n" + ringkas.to_string(index=False) +
                           "\n\nDETAIL PER RUN\n" + detail.to_string(index=False))
            self.tabs.select(self.tab_bandingkan)
            self.progress.set("Perbandingan selesai.")
        self._jalankan_bg(kerja, selesai, f"Membandingkan metode ({n_run} run)...",
                          total=n_run * 4)

    def ekspor(self):
        if not self.hasil_aktif:
            messagebox.showinfo("Belum ada hasil", "Jalankan optimasi terlebih dahulu.")
            return
        folder = filedialog.askdirectory(title="Pilih folder ekspor")
        if not folder:
            return
        try:
            self.model.simpan_hasil(self.hasil_aktif, folder)
            messagebox.showinfo("Ekspor berhasil",
                                "Jadwal (CSV, Excel) dan grafik berhasil disimpan.")
        except Exception as e:
            messagebox.showerror("Ekspor gagal", f"{type(e).__name__}: {e}")


def teks_statistik(judul, n_run, st, df):
    gv = st["generasi_valid_mean"]
    teks = (f"{judul} ({n_run} RUN)\n" + "=" * 52 + "\n"
            f"Objektif  rata-rata : {st['objektif_mean']:.4f}  (SD {st['objektif_std']:.4f})\n"
            f"Penalti lunak rata2 : {st['soft_mean']:.4f}  (SD {st['soft_std']:.4f})\n"
            f"Waktu     rata-rata : {st['runtime_mean']:.3f} dtk (SD {st['runtime_std']:.3f})\n"
            f"Run bebas hard      : {st['run_valid']} dari {n_run}\n"
            f"Gen. valid pertama  : {gv if gv is None else round(gv, 2)}\n")
    if df is not None:
        teks += "\nDETAIL SETIAP RUN\n" + df.to_string(index=False)
    return teks


def jalankan_gui():
    if tk is None:
        sys.exit("Tkinter tidak tersedia. Gunakan mode CLI: python uas_penjadwalan_ag.py --help")
    root = tk.Tk()
    Aplikasi(root)
    root.mainloop()


# ================================================================
# 6. CLI (eksperimen yang dapat direproduksi)
# ================================================================

def main(argv=None):
    ap = argparse.ArgumentParser(description="UAS - Penjadwalan kuliah dengan Algoritma Genetika")
    ap.add_argument("perintah", nargs="?", default="gui",
                    choices=["gui", "optimasi", "eksperimen", "tuning", "bandingkan", "uts"])
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--pop", type=int, default=PARAM_AG_DASAR["pop_size"])
    ap.add_argument("--gen", type=int, default=PARAM_AG_DASAR["max_gen"])
    ap.add_argument("--pc", type=float, default=PARAM_AG_DASAR["pc"])
    ap.add_argument("--pm", type=float, default=PARAM_AG_DASAR["pm"])
    ap.add_argument("--elit", type=int, default=PARAM_AG_DASAR["elit"])
    ap.add_argument("--seleksi", choices=["turnamen", "roulette"], default="turnamen")
    ap.add_argument("--crossover", choices=["uniform", "satu_titik"], default="uniform")
    ap.add_argument("--imigran", type=float, default=0.0)
    ap.add_argument("--patience", type=int, default=PARAM_AG_DASAR["patience"])
    ap.add_argument("--tanpa-repair", action="store_true")
    ap.add_argument("--tanpa-adaptif", action="store_true")
    ap.add_argument("--tuning-run", type=int, default=5)
    ap.add_argument("--tuning-penuh", action="store_true")
    ap.add_argument("--keluaran", default="hasil_uas")
    ap.add_argument("--mk"), ap.add_argument("--dosen"), ap.add_argument("--ruang")
    a = ap.parse_args(argv)

    if a.perintah == "gui":
        return jalankan_gui()

    mk, ds, rg = muat_data_awal()
    dataset_label = "UTS"
    if a.perintah in ("bandingkan", "uts"):
        mk, ds, rg = muat_data_uts()
    if a.mk:
        mk = pd.read_csv(a.mk)
        dataset_label = "Kustom"
    if a.dosen:
        ds = pd.read_csv(a.dosen)
        dataset_label = "Kustom"
    if a.ruang:
        rg = pd.read_csv(a.ruang)
        dataset_label = "Kustom"
    model = PenjadwalanGA(mk, ds, rg)
    param = {"pop_size": a.pop, "max_gen": a.gen, "pc": a.pc, "pm": a.pm, "elit": a.elit,
             "seleksi": a.seleksi, "crossover": a.crossover,
             "gunakan_repair": not a.tanpa_repair, "adaptif": not a.tanpa_adaptif,
             "imigran": a.imigran, "patience": a.patience}
    os.makedirs(a.keluaran, exist_ok=True)
    cetak = lambda t: print(t, flush=True)

    if a.perintah == "uts":
        h = model.jalankan(seed=a.seed, mode="uts", **param)
        folder_uts = os.path.join(a.keluaran, "hasil_uts")
        model.simpan_hasil(h, folder_uts)
        ev = h["evaluasi"]
        cetak(f"AG UTS | dataset {dataset_label}: {len(model.mk)} mata kuliah | "
              f"objektif {ev['objektif']:.2f} | hard {ev['total_hard']} {ev['hard']} | "
              f"soft {ev['soft']} | {h['waktu_detik']:.2f} dtk")
        cetak(f"Hasil disimpan di: {os.path.abspath(folder_uts)}")
    elif a.perintah == "optimasi":
        h = model.jalankan(seed=a.seed, **param)
        model.simpan_hasil(h, a.keluaran)
        ev = h["evaluasi"]
        cetak(f"fitness {h['fitness_terbaik']:.6f} | objektif {ev['objektif']:.2f} | "
              f"hard {ev['total_hard']} {ev['hard']} | soft {ev['soft']} | "
              f"gen valid {h['gen_valid_pertama']} | {h['generasi_jalan']} generasi | "
              f"{h['waktu_detik']:.2f} dtk")
    elif a.perintah == "eksperimen":
        hs, st = jalankan_eksperimen(model, param, a.runs, progres=cetak)
        df = tabel_run(hs)
        df.to_csv(os.path.join(a.keluaran, "hasil_eksperimen.csv"), index=False, encoding="utf-8-sig")
        model.simpan_hasil(min(hs, key=lambda x: x["evaluasi"]["objektif"]), a.keluaran)
        cetak(teks_statistik("EKSPERIMEN ALGORITMA GENETIKA", a.runs, st, df))
    elif a.perintah == "tuning":
        df, terbaik = tuning_parameter(model, param, a.tuning_run, a.tuning_penuh, progres=cetak)
        df.to_csv(os.path.join(a.keluaran, "hasil_tuning.csv"), index=False, encoding="utf-8-sig")
        cetak(df.to_string(index=False))
        cetak(f"\nKonfigurasi terbaik: {terbaik}")
        p = dict(param)
        p.update(terbaik)
        hs, st = jalankan_eksperimen(model, p, a.runs, progres=cetak)
        tabel_run(hs).to_csv(os.path.join(a.keluaran, "hasil_konfigurasi_terbaik.csv"),
                             index=False, encoding="utf-8-sig")
        cetak(teks_statistik("KONFIGURASI TERBAIK", a.runs, st, None))
    elif a.perintah == "bandingkan":
        ringkas, detail, _ = bandingkan_metode(model, param, a.runs, progres=cetak)
        ringkas.insert(0, "Dataset", dataset_label)
        detail.insert(0, "Dataset", dataset_label)
        ringkas.to_csv(os.path.join(a.keluaran, "perbandingan_metode.csv"), index=False,
                       encoding="utf-8-sig")
        detail.to_csv(os.path.join(a.keluaran, "detail_perbandingan.csv"), index=False,
                      encoding="utf-8-sig")
        cetak(ringkas.to_string(index=False))


if __name__ == "__main__":
    main()