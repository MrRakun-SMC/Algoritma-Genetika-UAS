import io
import os
import time

import pandas as pd
import streamlit as st
from matplotlib.figure import Figure

from Uas_Ag import (
    MAKS_SESI_DOSEN,
    MENIT_PER_SKS,
    PenjadwalanGA,
    bandingkan_metode,
    gambar_konvergensi,
    jalankan_eksperimen,
    muat_data_awal,
    tabel_run,
    teks_statistik,
    tuning_parameter,
    validasi_data,
)
from versi_uts import muat_data_uts


st.set_page_config(
    page_title="Optimasi Penjadwalan Kuliah",
    page_icon=":books:",
    layout="wide",
)


def init_state():
    os.makedirs("hasil_uas", exist_ok=True)
    if "df_mk" not in st.session_state:
        mk, dosen, ruang = muat_data_awal()
        st.session_state.df_mk = mk
        st.session_state.df_dosen = dosen
        st.session_state.df_ruang = ruang
        st.session_state.dataset_label = "Data Awal"
    if "hasil" not in st.session_state:
        st.session_state.hasil = None


@st.cache_resource(show_spinner=False)
def build_model_cached(df_mk, df_dosen, df_ruang, s1, s2, s3, hard,
                       menit_per_sks, maks_sesi_dosen):
    return PenjadwalanGA(
        df_mk,
        df_dosen,
        df_ruang,
        bobot={"S1": s1, "S2": s2, "S3": s3},
        bobot_hard=hard,
        menit_per_sks=menit_per_sks,
        maks_sesi_dosen=maks_sesi_dosen,
    )


def build_model():
    return build_model_cached(
        st.session_state.df_mk,
        st.session_state.df_dosen,
        st.session_state.df_ruang,
        st.session_state.param_s1,
        st.session_state.param_s2,
        st.session_state.param_s3,
        st.session_state.param_hard,
        st.session_state.param_menit_sks,
        st.session_state.param_maks_sesi,
    )


def get_parameters():
    return {
        "pop_size": st.session_state.param_pop,
        "max_gen": st.session_state.param_gen,
        "pc": st.session_state.param_pc,
        "pm": st.session_state.param_pm,
        "elit": st.session_state.param_elit,
        "seleksi": st.session_state.param_seleksi,
        "crossover": st.session_state.param_crossover,
        "gunakan_repair": st.session_state.param_repair,
        "adaptif": st.session_state.param_adaptif,
        "imigran": st.session_state.param_imigran,
        "patience": st.session_state.param_patience,
    }


def validate_parameters(param, n_run=None, n_tuning=None):
    seed = st.session_state.param_seed
    if seed < 0:
        raise ValueError("Seed harus >= 0.")
    if param["pop_size"] < 2 or param["max_gen"] < 1:
        raise ValueError("Populasi harus >= 2 dan generasi >= 1.")
    if not 0 <= param["pc"] <= 1 or not 0 <= param["pm"] <= 1:
        raise ValueError("Pc dan Pm harus berada pada rentang 0 sampai 1.")
    if not 0 <= param["imigran"] < 1:
        raise ValueError("Random immigrants harus berada pada rentang 0 sampai < 1.")
    if not 0 <= param["elit"] < param["pop_size"]:
        raise ValueError("Elitisme harus >= 0 dan lebih kecil dari ukuran populasi.")
    if n_run is not None and n_run < 30:
        raise ValueError("Eksperimen minimal 30 run.")
    if n_tuning is not None and n_tuning < 1:
        raise ValueError("Run per konfigurasi tuning minimal 1.")
    return seed


class ThrottledProgress:
    """Limit Streamlit redraws; frequent frontend updates slow tuning and comparisons."""
    def __init__(self, progress_bar, text_prefix, interval=0.25, percent_step=1):
        self.progress_bar = progress_bar
        self.text_prefix = text_prefix
        self.interval = interval
        self.percent_step = percent_step
        self.last_update = 0.0
        self.last_percent = -1

    def __call__(self, current, total):
        if total <= 0:
            return
        fraction = min(max(current / total, 0.0), 1.0)
        percent = int(fraction * 100)
        now = time.perf_counter()
        if (
            fraction < 1.0
            and now - self.last_update < self.interval
            and percent - self.last_percent < self.percent_step
        ):
            return
        self.last_update = now
        self.last_percent = percent
        self.progress_bar.progress(
            fraction,
            text=f"{self.text_prefix}: {current}/{total}",
        )


def save_outputs(model, hasil, folder="hasil_uas"):
    os.makedirs(folder, exist_ok=True)
    model.simpan_hasil(hasil, folder)
    return folder


def schedule_downloads(model, hasil):
    df = model.dataframe_jadwal(hasil["kromosom"])
    grid = model.dataframe_grid(hasil["kromosom"])

    st.download_button(
        "Unduh jadwal detail (CSV)",
        df.to_csv(index=False).encode("utf-8-sig"),
        "jadwal_detail.csv",
        "text/csv",
    )
    st.download_button(
        "Unduh jadwal mingguan (CSV)",
        grid.to_csv().encode("utf-8-sig"),
        "jadwal_mingguan.csv",
        "text/csv",
    )

    try:
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Daftar Jadwal", index=False)
            grid.to_excel(writer, sheet_name="Jadwal Mingguan")
            pd.DataFrame([hasil["evaluasi"]["hard"]]).to_excel(
                writer, sheet_name="Kendala Keras", index=False
            )
            pd.DataFrame([hasil["evaluasi"]["soft"]]).to_excel(
                writer, sheet_name="Kendala Lunak", index=False
            )
        st.download_button(
            "Unduh jadwal (Excel)",
            buffer.getvalue(),
            "hasil_penjadwalan.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except ImportError:
        st.caption("openpyxl belum terpasang, ekspor Excel tidak tersedia.")


init_state()

st.title("Optimasi Penjadwalan Kuliah")
st.caption("Algoritma Genetika dengan kendala keras dan lunak")

with st.sidebar:
    st.header("Data")
    st.write(f"Dataset aktif: **{st.session_state.dataset_label}**")

    mk_file = st.file_uploader("Upload mata kuliah CSV", type=["csv"], key="upload_mk")
    dosen_file = st.file_uploader("Upload dosen CSV", type=["csv"], key="upload_dosen")
    ruang_file = st.file_uploader("Upload ruangan CSV", type=["csv"], key="upload_ruang")

    if st.button("Gunakan data awal"):
        mk, dosen, ruang = muat_data_awal()
        st.session_state.df_mk = mk
        st.session_state.df_dosen = dosen
        st.session_state.df_ruang = ruang
        st.session_state.dataset_label = "Data Awal"
        st.success("Data awal berhasil dimuat.")

    if st.button("Gunakan dataset UTS"):
        mk, dosen, ruang = muat_data_uts()
        st.session_state.df_mk = mk
        st.session_state.df_dosen = dosen
        st.session_state.df_ruang = ruang
        st.session_state.dataset_label = "Dataset UTS"
        st.success("Dataset UTS berhasil dimuat.")

    if mk_file is not None or dosen_file is not None or ruang_file is not None:
        mk = pd.read_csv(mk_file) if mk_file is not None else st.session_state.df_mk
        dosen = pd.read_csv(dosen_file) if dosen_file is not None else st.session_state.df_dosen
        ruang = pd.read_csv(ruang_file) if ruang_file is not None else st.session_state.df_ruang
        try:
            validasi_data(mk, dosen, ruang)
            st.session_state.df_mk = mk
            st.session_state.df_dosen = dosen
            st.session_state.df_ruang = ruang
            st.session_state.dataset_label = "Data Upload"
        except Exception as exc:
            st.error(f"{type(exc).__name__}: {exc}")

    st.divider()
    st.header("Parameter AG")
    st.number_input("Seed", min_value=0, value=1, key="param_seed")
    st.number_input("Ukuran populasi", min_value=2, value=100, key="param_pop")
    st.number_input("Maks. generasi", min_value=1, value=200, key="param_gen")
    st.slider("Crossover (Pc)", 0.0, 1.0, 0.8, 0.05, key="param_pc")
    st.slider("Mutasi (Pm)", 0.0, 1.0, 0.05, 0.01, key="param_pm")
    st.number_input("Elitisme", min_value=0, value=2, key="param_elit")
    st.number_input("Random immigrants (0 sampai < 1)", min_value=0.0,
                    max_value=0.99, value=0.0, step=0.05, key="param_imigran")
    st.number_input("Patience (generasi)", min_value=0, value=60, key="param_patience")
    st.selectbox("Seleksi", ["turnamen", "roulette"], key="param_seleksi")
    st.selectbox("Crossover", ["uniform", "satu_titik"], key="param_crossover")
    st.checkbox("Repair operator", value=True, key="param_repair")
    st.checkbox("Mutasi adaptif", value=True, key="param_adaptif")

    st.divider()
    st.header("Bobot dan Konfigurasi")
    st.number_input("Bobot hard", min_value=1.0, value=1000.0, key="param_hard")
    st.number_input("Bobot S1 Jumat", min_value=0.0, value=2.0, key="param_s1")
    st.number_input("Bobot S2 Beban dosen", min_value=0.0, value=3.0, key="param_s2")
    st.number_input("Bobot S3 Jeda", min_value=0.0, value=1.0, key="param_s3")
    st.number_input("Maks. kelas dosen per hari", min_value=1, value=MAKS_SESI_DOSEN,
                    key="param_maks_sesi")
    st.number_input("Menit per SKS", min_value=1, value=MENIT_PER_SKS,
                    key="param_menit_sks")
    st.number_input("Run eksperimen", min_value=30, value=30, key="param_n_run")
    st.number_input("Run per konfigurasi tuning", min_value=1, value=5,
                    key="param_n_tuning")
    st.checkbox("Tuning faktorial penuh", value=False, key="param_tuning_penuh")

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    action_optimize = st.button("Mulai Optimasi", use_container_width=True)
with col2:
    action_uts = st.button("AG Versi UTS", use_container_width=True)
with col3:
    action_experiment = st.button("Eksperimen", use_container_width=True)
with col4:
    action_tuning = st.button("Tuning", use_container_width=True)
with col5:
    action_compare = st.button("Bandingkan", use_container_width=True)

info = st.columns(3)
info[0].metric("Mata Kuliah", len(st.session_state.df_mk))
info[1].metric("Dosen", len(st.session_state.df_dosen))
info[2].metric("Ruangan", len(st.session_state.df_ruang))

tab_result, tab_schedule, tab_graph, tab_experiment, tab_tuning, tab_compare, tab_data = st.tabs(
    ["Ringkasan", "Jadwal", "Grafik", "Eksperimen", "Tuning", "Perbandingan", "Data"]
)

if action_optimize:
    try:
        model = build_model()
        param = get_parameters()
        seed = validate_parameters(param)
        progress = st.progress(0, text="Menjalankan optimasi...")
        update_progress = ThrottledProgress(progress, "Generasi")

        hasil = model.jalankan(seed=seed, progres=update_progress, **param)
        st.session_state.hasil = hasil
        save_outputs(model, hasil)
        st.success("Optimasi selesai.")
    except Exception as exc:
        st.error(f"{type(exc).__name__}: {exc}")

if action_uts:
    try:
        mk, dosen, ruang = muat_data_uts()
        st.session_state.df_mk = mk
        st.session_state.df_dosen = dosen
        st.session_state.df_ruang = ruang
        st.session_state.dataset_label = "Dataset UTS"
        model = build_model()
        param = get_parameters()
        seed = validate_parameters(param)
        progress = st.progress(0, text="Menjalankan AG versi UTS...")
        update_progress = ThrottledProgress(progress, "Generasi")

        hasil = model.jalankan(seed=seed, mode="uts", progres=update_progress, **param)
        st.session_state.hasil = hasil
        save_outputs(model, hasil, os.path.join("hasil_uas", "hasil_uts"))
        st.success("AG versi UTS selesai.")
    except Exception as exc:
        st.error(f"{type(exc).__name__}: {exc}")

if action_experiment:
    try:
        model = build_model()
        param = get_parameters()
        seed = validate_parameters(param, n_run=st.session_state.param_n_run)
        progress = st.progress(0, text="Menjalankan eksperimen...")
        experiment_progress = ThrottledProgress(progress, "Run")

        hs, stats = jalankan_eksperimen(
            model,
            param,
            st.session_state.param_n_run,
            seed_awal=seed,
            progress=experiment_progress,
        )
        df_run = tabel_run(hs)
        best = min(hs, key=lambda item: item["evaluasi"]["objektif"])
        st.session_state.hasil = best
        st.session_state.result_experiment = (df_run, stats)
        df_run.to_csv("hasil_uas/hasil_eksperimen.csv", index=False, encoding="utf-8-sig")
        save_outputs(model, best)
        st.success("Eksperimen selesai.")
    except Exception as exc:
        st.error(f"{type(exc).__name__}: {exc}")

if action_tuning:
    try:
        model = build_model()
        param = get_parameters()
        seed = validate_parameters(
            param,
            n_run=st.session_state.param_n_run,
            n_tuning=st.session_state.param_n_tuning,
        )
        progress = st.progress(0, text="Menjalankan tuning...")
        tuning_progress = ThrottledProgress(progress, "Tuning")

        tuning_df, best_params = tuning_parameter(
            model,
            param,
            st.session_state.param_n_tuning,
            st.session_state.param_tuning_penuh,
            seed_awal=1001,
            progress=tuning_progress,
        )
        tuned_param = dict(param)
        tuned_param.update(best_params)
        final_progress = ThrottledProgress(progress, "Uji konfigurasi terbaik")
        hs, stats = jalankan_eksperimen(
            model,
            tuned_param,
            st.session_state.param_n_run,
            seed_awal=seed,
            progress=final_progress,
        )
        best = min(hs, key=lambda item: item["evaluasi"]["objektif"])
        os.makedirs("hasil_uas", exist_ok=True)
        tuning_df.to_csv("hasil_uas/hasil_tuning.csv", index=False, encoding="utf-8-sig")
        tabel_run(hs).to_csv(
            "hasil_uas/hasil_konfigurasi_terbaik.csv",
            index=False,
            encoding="utf-8-sig",
        )
        st.session_state.hasil = best
        st.session_state.result_tuning = (tuning_df, best_params, stats)
        save_outputs(model, best)
        st.success("Tuning selesai.")
    except Exception as exc:
        st.error(f"{type(exc).__name__}: {exc}")

if action_compare:
    try:
        mk, dosen, ruang = muat_data_uts()
        st.session_state.df_mk = mk
        st.session_state.df_dosen = dosen
        st.session_state.df_ruang = ruang
        st.session_state.dataset_label = "Dataset UTS"
        model = build_model()
        param = get_parameters()
        seed = validate_parameters(param, n_run=st.session_state.param_n_run)
        progress = st.progress(0, text="Membandingkan metode...")
        compare_progress = ThrottledProgress(progress, "Perbandingan")

        summary, detail, all_results = bandingkan_metode(
            model,
            param,
            st.session_state.param_n_run,
            seed_awal=seed,
            progress=compare_progress,
        )
        summary.insert(0, "Dataset", "UTS")
        detail.insert(0, "Dataset", "UTS")
        os.makedirs("hasil_uas", exist_ok=True)
        summary.to_csv("hasil_uas/perbandingan_metode.csv", index=False, encoding="utf-8-sig")
        detail.to_csv("hasil_uas/detail_perbandingan.csv", index=False, encoding="utf-8-sig")
        st.session_state.result_compare = (summary, detail)
        st.success("Perbandingan metode selesai.")
    except Exception as exc:
        st.error(f"{type(exc).__name__}: {exc}")

hasil = st.session_state.hasil
model_result = None

with tab_result:
    if hasil is None:
        st.info("Belum ada hasil optimasi.")
    else:
        model_result = build_model()
        ev = hasil["evaluasi"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Fitness terbaik", f"{hasil['fitness_terbaik']:.8f}")
        c2.metric("Objektif", f"{ev['objektif']:.2f}")
        c3.metric("Kendala keras", ev["total_hard"])

        st.subheader("Ringkasan")
        st.write({
            "Metode": hasil["metode"],
            "Seed": hasil["seed"],
            "Generasi valid pertama": hasil["gen_valid_pertama"],
            "Generasi dijalankan": hasil["generasi_jalan"],
            "Waktu (detik)": round(hasil["waktu_detik"], 3),
            "Bebas kendala keras": ev["total_hard"] == 0,
        })
        st.write("**Kendala keras**")
        st.json(ev["hard"])
        st.write("**Kendala lunak**")
        st.json(ev["soft"])
        st.caption(
            f"Penalti lunak berbobot: {ev['total_soft_berbobot']:.2f}"
        )
        schedule_downloads(model_result, hasil)

with tab_schedule:
    if hasil is None:
        st.info("Belum ada jadwal.")
    else:
        model_result = model_result or build_model()
        df_schedule = model_result.dataframe_jadwal(hasil["kromosom"])
        st.dataframe(df_schedule, use_container_width=True, hide_index=True)

        st.subheader("Jadwal Mingguan")
        st.dataframe(
            model_result.dataframe_grid(hasil["kromosom"]),
            use_container_width=True,
        )

with tab_graph:
    if hasil is None:
        st.info("Belum ada grafik konvergensi.")
    elif "riwayat_terbaik" in hasil:
        fig = Figure(figsize=(10, 4.2), dpi=100)
        gambar_konvergensi(fig, hasil)
        st.pyplot(fig)

with tab_experiment:
    if "result_experiment" not in st.session_state:
        st.info("Belum ada hasil eksperimen.")
    else:
        df_run, stats = st.session_state.result_experiment
        st.write(teks_statistik(
            "EKSPERIMEN ALGORITMA GENETIKA",
            stats["jumlah_run"],
            stats,
            None,
        ))
        st.dataframe(df_run, use_container_width=True, hide_index=True)

with tab_tuning:
    if "result_tuning" not in st.session_state:
        st.info("Belum ada hasil tuning.")
    else:
        tuning_df, best_params, stats = st.session_state.result_tuning
        st.write("Konfigurasi terbaik:", best_params)
        st.dataframe(tuning_df, use_container_width=True, hide_index=True)
        st.write(teks_statistik(
            "30 RUN KONFIGURASI TERBAIK",
            stats["jumlah_run"],
            stats,
            None,
        ))

with tab_compare:
    if "result_compare" not in st.session_state:
        st.info("Belum ada hasil perbandingan.")
    else:
        summary, detail = st.session_state.result_compare
        st.dataframe(summary, use_container_width=True, hide_index=True)
        st.subheader("Detail per run")
        st.dataframe(detail, use_container_width=True, hide_index=True)

with tab_data:
    st.subheader("Mata Kuliah")
    st.dataframe(st.session_state.df_mk, use_container_width=True, hide_index=True)
    st.subheader("Dosen")
    st.dataframe(st.session_state.df_dosen, use_container_width=True, hide_index=True)
    st.subheader("Ruangan")
    st.dataframe(st.session_state.df_ruang, use_container_width=True, hide_index=True)
