from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Analisis Tiket Helpdesk TI", layout="wide")
PINK = "#FF5FA2"
SHADES = [PINK, "#FFC1DA", "#C2185B", "#FF8CC0", "#7A1040"]
DATA = Path(__file__).parent / "data"
HARI = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

st.markdown("""<style>
.block-container {padding-top: 3rem;}
h1 {letter-spacing: .02em;}
[data-testid="stMetric"] {background:#181818; border:1px solid #FF5FA255; border-radius:16px; padding:14px 18px;}
[data-testid="stMetricValue"] {color:#FF5FA2;}
[data-testid="stSidebar"] {border-right:1px solid #FF5FA2;}
</style>""", unsafe_allow_html=True)

@st.cache_data
def muat():
    t = pd.read_excel(DATA / "tiket.xlsx")
    p = pd.read_excel(DATA / "perubahan.xlsx")
    t["prioritas"] = t["prioritas"].replace({"Kri": "Kritis"})
    # durasi dihitung ulang dari kolom waktu (angka desimal di file ada yang rusak)
    for kol in ["waktu_buka", "waktu_tutup"]:
        t[kol] = pd.to_datetime(t[kol])
    t["hari_selesai"] = (t["waktu_tutup"] - t["waktu_buka"]).dt.total_seconds() / 86400
    t.loc[t["hari_selesai"] < 0, "hari_selesai"] = None
    dinilai = (t["status"] != "DIBATALKAN") & t["hari_selesai"].notna()
    t["sla"] = (t["hari_selesai"] * 24 <= t["sla_jam"] + 1e-9).astype(float).where(dinilai)
    for kol in ["waktu_ajukan", "waktu_selesai"]:
        p[kol] = pd.to_datetime(p[kol])
    p["hari_selesai"] = (p["waktu_selesai"] - p["waktu_ajukan"]).dt.total_seconds() / 86400
    p["sla"] = (p["hari_selesai"] <= p["sla_hari"]).astype(float).where(
        (p["status"] == "SELESAI") & p["hari_selesai"].notna())
    nama = pd.concat([t[["waktu_buka", "kode_unit", "nama_unit"]].rename(columns={"waktu_buka": "w"}),
                      p[["waktu_ajukan", "kode_unit", "nama_unit"]].rename(columns={"waktu_ajukan": "w"})])
    terbaru = nama.sort_values("w").groupby("kode_unit")["nama_unit"].last()
    for d in (t, p):
        d["nama_unit"] = d["kode_unit"].map(terbaru)
    return t, p

def gaya(fig, tinggi=300):
    fig.update_layout(height=tinggi, template="plotly_dark", margin=dict(l=50, r=10, t=10, b=40), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font_color="#FFFFFF", coloraxis_showscale=False)
    fig.update_xaxes(automargin=True, gridcolor="#333333")
    fig.update_yaxes(automargin=True, gridcolor="#333333")
    return fig

def grafik(fig, tinggi=300):
    st.plotly_chart(gaya(fig, tinggi), use_container_width=True, theme=None)

t, p = muat()
with st.sidebar:
    halaman = st.radio("Halaman", ["Tiket", "Permintaan perubahan"])
    tahun = st.radio("Tahun", ["Semua", 2024, 2025])
    tiket = halaman == "Tiket"
    df, waktu = (t, "waktu_buka") if tiket else (p, "waktu_ajukan")
    unit = st.multiselect("Unit", sorted(df["nama_unit"].unique()), placeholder="Semua")
    kat = st.multiselect("Kategori", sorted(df["nama_kategori"].unique()), placeholder="Semua")

if tahun != "Semua":
    df = df[df[waktu].dt.year == tahun]
if unit:
    df = df[df["nama_unit"].isin(unit)]
if kat:
    df = df[df["nama_kategori"].isin(kat)]

st.title("ANALISIS TIKET HELPDESK TI" if tiket else "ANALISIS PERMINTAAN PERUBAHAN")
if df.empty:
    st.info("Tidak ada data untuk filter ini. Longgarkan filternya.")
    st.stop()

jumlah_hari = {"Semua": 731, 2024: 366, 2025: 365}[tahun]
rata_hari = df["hari_selesai"].mean()
breach = (1 - df["sla"].mean()) * 100
prio = "prioritas" if tiket else "dampak"

k = st.columns(5)
k[0].metric("Jumlah tiket" if tiket else "Jumlah permintaan", f"{len(df):,}")
k[1].metric("Rata-rata per hari", f"{len(df) / jumlah_hari:.2f}")
k[2].metric("Rata-rata hari selesai", "-" if pd.isna(rata_hari) else f"{rata_hari:.2f}")
k[3].metric("Prioritas tinggi + kritis" if tiket else "Dampak tinggi",
            f"{df[prio].isin(['Tinggi', 'Kritis']).sum():,}")
k[4].metric("Pelanggaran SLA", "-" if pd.isna(breach) else f"{breach:.1f}%")

kiri, kanan = st.columns([1.15, 1])
with kiri, st.container(border=True):
    ukuran = st.radio("Ukuran", ["Jumlah", "Rata-rata per hari", "Rata-rata hari selesai"], horizontal=True)

    def ringkas(kolom):
        g = df.groupby(kolom)
        if ukuran == "Jumlah":
            s = g.size()
        elif ukuran == "Rata-rata per hari":
            s = g.size() / jumlah_hari
        else:
            s = g["hari_selesai"].mean()
        return s.dropna().sort_values().rename("nilai").reset_index()

    a, b = st.columns(2)
    with a:
        dim = st.selectbox("Batang menurut", ["Kategori", "Unit"])
        kol = "nama_kategori" if dim == "Kategori" else "nama_unit"
        fig = px.bar(ringkas(kol), x="nilai", y=kol, orientation="h", text_auto=".3~f",
                     color_discrete_sequence=[PINK], labels={"nilai": "", kol: ""})
        fig.update_xaxes(visible=False)
        fig.update_layout(bargap=.35)
        grafik(fig, min(500, 90 + 50 * fig.data[0].y.size))
    with b:
        for kolom, judul in [(prio, "Prioritas" if tiket else "Dampak"), ("kelompok_layanan", "Kelompok layanan")]:
            st.markdown(f"**{judul}**")
            d = ringkas(kolom)
            fig = px.pie(d, names=kolom, values="nilai", hole=.62, color_discrete_sequence=SHADES)
            # rata-rata tidak bisa dijumlahkan, jadi tampilkan nilainya, bukan persen
            fig.update_traces(textinfo="label+value" if ukuran == "Rata-rata hari selesai" else "label+percent",
                              texttemplate="%{label}<br>%{value:.2f}" if ukuran == "Rata-rata hari selesai" else None)
            fig.update_layout(showlegend=False)
            grafik(fig, 235)

with kanan, st.container(border=True):
    st.markdown("**Jumlah per bulan**")
    m = df.groupby([df[waktu].dt.year.rename("tahun"), df[waktu].dt.month.rename("bulan")]).size()
    m = m.unstack(fill_value=0).reindex(columns=range(1, 13), fill_value=0).stack().rename("jumlah").reset_index()
    m["tahun"] = m["tahun"].astype(str)
    m["bulan"] = m["bulan"].map(lambda i: BULAN[i - 1])
    fig = px.line(m, x="bulan", y="jumlah", color="tahun", markers=True, category_orders={"bulan": BULAN},
                  color_discrete_map={"2024": "#FFC1DA", "2025": PINK}, labels={"bulan": "", "jumlah": ""})
    grafik(fig, 270)
    st.markdown("**Hari × bulan**")
    h = pd.crosstab(df[waktu].dt.dayofweek, df[waktu].dt.month)
    h = h.reindex(index=range(7), columns=range(1, 13), fill_value=0)
    h.index, h.columns = HARI, BULAN
    fig = px.imshow(h, aspect="auto", color_continuous_scale=["#2A0815", "#C2185B", PINK, "#FFD6E7"])
    fig.update_traces(xgap=2, ygap=2)
    grafik(fig, 270)