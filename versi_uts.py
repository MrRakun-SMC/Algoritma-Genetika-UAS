from pathlib import Path

code = r'''"""Dataset dan CLI eksperimen AG versi UTS + Verifikasi Klaim Fitness 1,0000."""

import argparse
import json
import math
import time
from pathlib import Path

import pandas as pd


DOSEN = {
    "LHH": "Liyando Hermawan Hasibuan, S.T., M.Kom.",
    "ASS": "Abertun Sagit Sahay, S.T., M.Eng.",
    "FS": "Felicia Sylviana, S.T., M.M.",
    "WDR": "Widiatry, S.T., M.T.",
    "JDP": "Drs. Jadiaman Parhusip, M.Kom.",
    "LCK": "Licantik, S.Kom., M.Kom.",
    "NVK": "Novera Kristianti, S.T., M.T.",
    "ARL": "Ariesta Lestari, S.Kom., M.Cs., Ph.D.",
}

MATAKULIAH = [
    ("Kalkulus I", 1, 3, "ASS", 40),
    ("Pengantar Teknik Informatika", 1, 3, "FS", 40),
    ("Logika Diskrit", 1, 3, "WDR", 40),
    ("Algoritma dan Pemrograman I", 1, 3, "WDR", 40),
    ("Aljabar Vektor dan Matriks", 1, 3, "FS", 40),
    ("Arsitektur dan Organisasi Komputer", 1, 3, "JDP", 40),
    ("Sistem Digital", 1, 3, "LHH", 40),
    ("Basis Data I", 3, 3, "LCK", 35),
    ("Pemrograman Berorientasi Objek", 3, 3, "WDR", 35),
    ("Jaringan Komputer", 3, 3, "LHH", 35),
    ("Kecerdasan Buatan", 3, 3, "ARL", 35),
    ("Kompleksitas Algoritma", 3, 3, "ARL", 35),
    ("Interaksi Manusia dan Komputer", 3, 3, "LCK", 35),
    ("Analisis dan Desain Perangkat Lunak", 3, 3, "ASS", 35),
    ("Metodologi Penelitian", 5, 3, "FS", 30),
    ("Technopreneurship", 5, 3, "JDP", 30),
    ("Keamanan Data dan Informasi", 5, 3, "LHH", 30),
    ("Jaringan Syaraf Tiruan", 5, 3, "NVK", 30),
    ("Pengolahan Citra Digital", 5, 3, "NVK", 30),
    ("Data Mining", 5, 3, "ARL", 30),
]

RUANG = [
    ("FT-1", 45),
    ("FT-2", 40),
    ("FT-3", 35),
    ("FT-4", 30),
    ("FT-5", 30),
]


def muat_data_uts():
    """Memuat dataset UTS ke format yang digunakan Uas_Ag.py."""
    mata_kuliah = pd.DataFrame(
        [
            {
                "id": f"UTS{nomor:03d}",
                "mata_kuliah": nama,
                "kode": f"UTS{nomor:03d}",
                "semester": semester,
                "sks": sks,
                "prodi": "S-1 TI",
                "dosen": DOSEN[kode_dosen],
                "jumlah_mahasiswa": jumlah_mahasiswa,
            }
            for nomor, (nama, semester, sks, kode_dosen, jumlah_mahasiswa)
            in enumerate(MATAKULIAH, start=1)
        ]
    )
    dosen = pd.DataFrame(
        [{"id_dosen": kode, "nama_dosen": nama} for kode, nama in DOSEN.items()]
    )
    ruang = pd.DataFrame(RUANG, columns=["ruang", "kapasitas"])
    return mata_kuliah, dosen, ruang


def buat_model_uts(**kwargs):
    """Membuat model penjadwalan dengan dataset UTS."""
    from Uas_Ag import PenjadwalanGA
    return PenjadwalanGA(*muat_data_uts(), **kwargs)


def jalankan_satu(args, seed):
    """Menjalankan satu eksperimen dan mengembalikan metriknya."""
    model = buat_model_uts()
    mulai = time.perf_counter()

    hasil = model.jalankan(
        seed=seed,
        pop_size=args.pop,
        max_gen=args.gen,
        pc=args.pc,
        pm=args.pm,
        elit=args.elit,
        seleksi=args.seleksi,
        crossover=args.crossover,
        mode="uts",
    )

    runtime_wall = time.perf_counter() - mulai
    evaluasi = hasil["evaluasi"]
    objektif = float(evaluasi["objektif"])
    total_hard = int(evaluasi["total_hard"])

    soft = evaluasi.get("soft", 0)
    if isinstance(soft, dict):
        soft_total = sum(float(v) for v in soft.values())
        soft_detail = json.dumps(soft, ensure_ascii=False)
    else:
        soft_total = float(soft)
        soft_detail = str(soft)

    runtime = float(hasil.get("waktu_detik", runtime_wall))

    # Fitness versi UTS (hanya kendala keras: 1 / (1 + total_hard))
    fitness_uts = float(hasil.get("fitness_terbaik", 1.0 / (1.0 + total_hard)))
    # Fitness model penuh (hard + soft: 1 / (1 + objektif))
    fitness_global = 1.0 / (1.0 + objektif)

    baris = {
        "seed": seed,
        "objektif": objektif,
        "fitness_uts": fitness_uts,
        "fitness_global": fitness_global,
        "is_fitness_uts_1": math.isclose(fitness_uts, 1.0, abs_tol=1e-9),
        "is_fitness_global_1": math.isclose(fitness_global, 1.0, abs_tol=1e-9),
        "total_hard": total_hard,
        "hard_detail": json.dumps(evaluasi.get("hard", {}), ensure_ascii=False),
        "soft": soft_total,
        "soft_detail": soft_detail,
        "valid": total_hard == 0,
        "generasi_jalan": int(hasil.get("generasi_jalan", args.gen)),
        "runtime_detik": runtime,
    }
    return baris, model, hasil


def analisis_klaim_fitness(df):
    """Menentukan apakah fitness 1,0000 berasal dari 1 run terbaik atau seluruh 30 run."""
    n = int(len(df))
    n_uts_1 = int(df["is_fitness_uts_1"].sum())
    n_global_1 = int(df["is_fitness_global_1"].sum())

    def buat_status(jumlah_1):
        if n == 1:
            if jumlah_1 == 1:
                return "OPSI_1_SATU_RUN_TERBAIK (Hanya diuji 1 run dan mencapai fitness 1,0000)"
            return "TIDAK_TERCAPAI (1 run tidak mencapai fitness 1,0000)"
        if jumlah_1 == n:
            return f"OPSI_2_SELURUH_RUN (Semua {n}/{n} run memperoleh fitness 1,0000)"
        if jumlah_1 > 0:
            seeds_ok = df.loc[df["is_fitness_uts_1"], "seed"].tolist()
            return (
                f"OPSI_1_SEBAGIAN_RUN (Hanya {jumlah_1}/{n} run mencapai fitness 1,0000, "
                f"bukan seluruh {n} run; seed sukses: {seeds_ok})"
            )
        return f"TIDAK_TERCAPAI (0/{n} run mencapai fitness 1,0000)"

    return {
        "jumlah_run_diuji": n,
        "jumlah_run_fitness_uts_1": n_uts_1,
        "jumlah_run_fitness_global_1": n_global_1,
        "kesimpulan_fitness_uts": buat_status(n_uts_1),
        "kesimpulan_fitness_global": buat_status(n_global_1),
    }


def simpan_rekap(df, args, pasta):
    """Menyimpan data mentah, ringkasan statistik, dan verifikasi klaim fitness 1,0000."""
    csv_path = pasta / "hasil_per_run.csv"
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")

    verifikasi = analisis_klaim_fitness(df)

    ringkasan = {
        "metode": "AG UTS",
        "jumlah_run": int(len(df)),
        "seed_awal": int(df["seed"].min()),
        "seed_akhir": int(df["seed"].max()),
        "verifikasi_klaim_fitness_1": verifikasi,
        "parameter": {
            "populasi": args.pop,
            "generasi_maksimum": args.gen,
            "crossover_probability": args.pc,
            "mutation_probability": args.pm,
            "elitisme": args.elit,
            "seleksi": args.seleksi,
            "crossover": args.crossover,
        },
        "objektif_rata_rata": float(df["objektif"].mean()),
        "objektif_sd": float(df["objektif"].std(ddof=1)) if len(df) > 1 else 0.0,
        "fitness_uts_rata_rata": float(df["fitness_uts"].mean()),
        "fitness_uts_sd": float(df["fitness_uts"].std(ddof=1)) if len(df) > 1 else 0.0,
        "fitness_uts_maks": float(df["fitness_uts"].max()),
        "fitness_global_rata_rata": float(df["fitness_global"].mean()),
        "fitness_global_sd": float(df["fitness_global"].std(ddof=1)) if len(df) > 1 else 0.0,
        "fitness_global_maks": float(df["fitness_global"].max()),
        "soft_rata_rata": float(df["soft"].mean()),
        "soft_sd": float(df["soft"].std(ddof=1)) if len(df) > 1 else 0.0,
        "run_valid": int(df["valid"].sum()),
        "runtime_rata_rata_detik": float(df["runtime_detik"].mean()),
        "runtime_sd_detik": float(df["runtime_detik"].std(ddof=1)) if len(df) > 1 else 0.0,
    }

    json_path = pasta / "ringkasan.json"
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(ringkasan, f, indent=4, ensure_ascii=False)

    txt_path = pasta / "ringkasan.txt"
    with txt_path.open("w", encoding="utf-8") as f:
        f.write("REKAP EKSPERIMEN AG VERSI UTS & VERIFIKASI FITNESS 1,0000\n")
        f.write("=" * 56 + "\n")
        f.write(f"Jumlah run             : {ringkasan['jumlah_run']}\n")
        f.write(f"Seed                   : {ringkasan['seed_awal']}–{ringkasan['seed_akhir']}\n")
        f.write(f"Status Fitness UTS = 1 : {verifikasi['kesimpulan_fitness_uts']}\n")
        f.write(f"Status Fitness Glob = 1: {verifikasi['kesimpulan_fitness_global']}\n")
        f.write("-" * 56 + "\n")
        f.write(f"Fitness UTS rata-rata  : {ringkasan['fitness_uts_rata_rata']:.4f} (Maks: {ringkasan['fitness_uts_maks']:.4f})\n")
        f.write(f"Fitness UTS SD         : {ringkasan['fitness_uts_sd']:.4f}\n")
        f.write(f"Fitness Glob rata-rata : {ringkasan['fitness_global_rata_rata']:.4f} (Maks: {ringkasan['fitness_global_maks']:.4f})\n")
        f.write(f"Objektif rata-rata     : {ringkasan['objektif_rata_rata']:.4f} (SD: {ringkasan['objektif_sd']:.4f})\n")
        f.write(f"Soft rata-rata         : {ringkasan['soft_rata_rata']:.4f} (SD: {ringkasan['soft_sd']:.4f})\n")
        f.write(f"Run valid (hard=0)     : {ringkasan['run_valid']}/{ringkasan['jumlah_run']}\n")
        f.write(
            f"Runtime                : {ringkasan['runtime_rata_rata_detik']:.2f} "
            f"+/- {ringkasan['runtime_sd_detik']:.2f} detik\n"
        )
        f.write("\nParameter:\n")
        for nama, nilai in ringkasan["parameter"].items():
            f.write(f"- {nama}: {nilai}\n")

    return ringkasan


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Verifikasi apakah fitness 1,0000 AG UTS berasal dari 1 run atau seluruh 30 run."
    )
    parser.add_argument("--runs", type=int, default=30,
                        help="Default 30 run (seed 1-30) untuk menguji konsistensi seluruh run.")
    parser.add_argument("--seed", type=int, default=1,
                        help="Seed awal; run berikutnya memakai seed berurutan.")
    parser.add_argument("--pop", type=int, default=100)
    parser.add_argument("--gen", type=int, default=200)
    parser.add_argument("--pc", type=float, default=0.8)
    parser.add_argument("--pm", type=float, default=0.05)
    parser.add_argument("--elit", type=int, default=2)
    parser.add_argument("--seleksi", choices=["turnamen", "roulette"], default="turnamen")
    parser.add_argument("--crossover", choices=["uniform", "satu_titik"], default="uniform")
    parser.add_argument("--keluaran", default="hasil_uts_verifikasi")
    args = parser.parse_args(argv)

    if args.runs < 1:
        parser.error("--runs minimal 1")

    pasta = Path(args.keluaran)
    pasta.mkdir(parents=True, exist_ok=True)

    semua_hasil = []
    hasil_terbaik = None
    model_terbaik = None
    kunci_terbaik = None

    print(f"Memulai {args.runs} run AG UTS (seed {args.seed}–{args.seed + args.runs - 1})...")
    for nomor in range(args.runs):
        seed = args.seed + nomor
        baris, model, hasil = jalankan_satu(args, seed)
        semua_hasil.append(baris)

        kunci = (baris["total_hard"], baris["objektif"], baris["soft"])
        if kunci_terbaik is None or kunci < kunci_terbaik:
            kunci_terbaik = kunci
            hasil_terbaik = hasil
            model_terbaik = model

        status = "VALID (Fit_UTS=1.0000)" if baris["valid"] else f"BELUM VALID (hard={baris['total_hard']})"
        print(
            f"[{nomor + 1:02d}/{args.runs:02d}] seed={seed:02d} | "
            f"fit_uts={baris['fitness_uts']:.4f} | fit_glob={baris['fitness_global']:.4f} | "
            f"obj={baris['objektif']:.2f} | {status} | {baris['runtime_detik']:.2f} dtk"
        )

    df = pd.DataFrame(semua_hasil)
    ringkasan = simpan_rekap(df, args, pasta)
    v = ringkasan["verifikasi_klaim_fitness_1"]

    if hasil_terbaik is not None:
        folder_jadwal = pasta / "jadwal_run_terbaik"
        folder_jadwal.mkdir(exist_ok=True)
        model_terbaik.simpan_hasil(hasil_terbaik, str(folder_jadwal))

    print("\n=== HASIL VERIFIKASI KLAIM FITNESS 1,0000 ===")
    print(f"1. Fitness UTS (1/(1+hard))   : {v['kesimpulan_fitness_uts']}")
    print(f"2. Fitness Global (1/(1+obj)) : {v['kesimpulan_fitness_global']}")
    print(f"   - Rata-rata Fitness UTS    : {ringkasan['fitness_uts_rata_rata']:.4f} (SD {ringkasan['fitness_uts_sd']:.4f})")
    print(f"   - Rata-rata Fitness Global : {ringkasan['fitness_global_rata_rata']:.4f} (SD {ringkasan['fitness_global_sd']:.4f})")
    print(f"   - Run valid                : {ringkasan['run_valid']}/{ringkasan['jumlah_run']}")
    print(f"\nDetail lengkap tersimpan di: {pasta.resolve()}")


if __name__ == "__main__":
    main()
'''
out = Path(__file__).with_name("versi_uts_cli.py")
out.write_text(code, encoding="utf-8")
print(f"Berhasil membuat: {out}")
