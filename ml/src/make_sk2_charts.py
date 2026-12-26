"""Generate 3 publication-ready SK-2 figures for ResNeXt50-UNet seed123."""

import csv
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SK2_DIR = Path(r"c:\kuliah\random\test\ml\experiments\sk2")
FIG_DIR = SK2_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
    }
)

# 1. SK-2a scatter plot: Area GT vs Area AI (ResNeXt50-UNet seed 123)
rows_a = list(csv.DictReader((SK2_DIR / "sk2a_per_image.csv").open(encoding="utf-8")))
a_gt = np.array([float(r["a_gt_pct"]) for r in rows_a])
a_ai = np.array([float(r["prod_seed123_a_pred_pct"]) for r in rows_a])
groups = [r["size_group"] for r in rows_a]
r_val = float(np.corrcoef(a_gt, a_ai)[0, 1])

fig, ax = plt.subplots(figsize=(6.4, 5.2), dpi=200)
colors = {"<2%": "#c0392b", "2-20%": "#1f6f8b", ">20%": "#2e8b57"}
for grp in ("<2%", "2-20%", ">20%"):
    mask = [g == grp for g in groups]
    ax.scatter(
        a_gt[mask],
        a_ai[mask],
        c=colors[grp],
        label=f"{grp} (n={sum(mask)})",
        s=58,
        alpha=0.9,
        edgecolors="white",
        linewidths=0.6,
    )
lim = max(float(np.max(a_gt)), float(np.max(a_ai))) * 1.08
ax.plot([0, lim], [0, lim], "--", color="#555555", linewidth=1.2, label="Garis ideal y = x")
ax.set_xlim(0, lim)
ax.set_ylim(0, lim)
ax.set_xlabel("Luas Relatif Acuan Dokter (%)")
ax.set_ylabel("Luas Relatif Prediksi ResNeXt50-UNet (%)")
ax.set_title(f"SK-2a: Perbandingan Luas Luka (27 Citra Uji, r = {r_val:.4f})")
ax.legend(frameon=True, fontsize=9)
fig.tight_layout()
fig.savefig(FIG_DIR / "sk2a_scatter_area_resnext50.png")
plt.close(fig)

# 2. SK-2c scale sensitivity: Median |ΔPAC| vs factor k
rows_c = list(csv.DictReader((SK2_DIR / "sk2c_per_pair.csv").open(encoding="utf-8")))
ks = sorted({float(r["k"]) for r in rows_c})
med_gt1, med_semu_ai, med_ge1 = [], [], []
for k in ks:
    sub = [r for r in rows_c if float(r["k"]) == k]
    sub_ge1 = [r for r in sub if r["a0_gt_ge_1"] == "True"]
    med_gt1.append(float(np.median([float(r["abs_dpac_vs_gt1"]) for r in sub])))
    med_semu_ai.append(float(np.median([float(r["abs_dpac_vs_semu_ai"]) for r in sub])))
    med_ge1.append(float(np.median([float(r["abs_dpac_vs_gt1"]) for r in sub_ge1])))

fig, ax = plt.subplots(figsize=(6.8, 4.4), dpi=200)
ax.plot(ks, med_gt1, marker="o", linewidth=2.1, color="#c0392b", label="Semua pasangan (vs GT k=1)")
ax.plot(ks, med_ge1, marker="s", linewidth=2.1, color="#1f6f8b", label="Subset A₀ ≥ 1% (vs GT k=1)")
ax.plot(ks, med_semu_ai, marker="^", linewidth=1.8, linestyle="--", color="#2e8b57", label="Selisih vs PAC semu AI")
ax.axvline(1.0, color="#777777", linestyle=":", linewidth=1.1)
ax.set_xticks(ks)
ax.set_xlabel("Faktor Skala Foto Kunjungan Lanjutan (k)")
ax.set_ylabel("Median |ΔPAC| (poin persentase)")
ax.set_title("SK-2c: Sensitivitas Nilai PAC terhadap Variasi Skala Foto")
ax.legend(frameon=True, fontsize=8.8)
fig.tight_layout()
fig.savefig(FIG_DIR / "sk2c_scale_pac_resnext50.png")
plt.close(fig)

# 3. SK-2d distance simulation: Relative (%) vs Calibrated (cm²) drift
rows_d = list(csv.DictReader((SK2_DIR / "sk2d_simulasi_jarak.csv").open(encoding="utf-8")))
dks = [0.8, 0.9, 1.1, 1.2]
med_rel_drift = [float(np.median([float(r["drift_rel_pp"]) for r in rows_d if float(r["k"]) == k])) for k in dks]
med_cm2_drift = []
cm2_valid_counts = []
for k in dks:
    vals = [float(r["drift_cm2_pp"]) for r in rows_d if float(r["k"]) == k and r["drift_cm2_pp"] != ""]
    med_cm2_drift.append(float(np.median(vals)) if vals else 0.0)
    cm2_valid_counts.append(len(vals))

x = np.arange(len(dks))
bw = 0.36
fig, ax = plt.subplots(figsize=(6.8, 4.4), dpi=200)
b1 = ax.bar(x - bw / 2, med_rel_drift, bw, color="#c0392b", label="Mode A: Relatif (%)")
b2 = ax.bar(x + bw / 2, med_cm2_drift, bw, color="#1f6f8b", label="Mode B: Terkalibrasi (cm²)")
for bar in b1:
    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5, f"{bar.get_height():.1f}", ha="center", va="bottom", fontsize=8.5)
for idx, bar in enumerate(b2):
    if cm2_valid_counts[idx] == 0:
        ax.text(bar.get_x() + bar.get_width() / 2, 0.8, "N/A*", ha="center", va="bottom", fontsize=7.5, color="#555555")
    else:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5, f"{bar.get_height():.1f}", ha="center", va="bottom", fontsize=8.5)
ax.set_ylim(0, max(max(med_rel_drift), max(med_cm2_drift)) * 1.18)
ax.set_xticks(x)
ax.set_xticklabels([f"k = {k:.1f}\n(n_cm²={cm2_valid_counts[idx]})" for idx, k in enumerate(dks)])
ax.set_xlabel("Faktor Skala Foto Kunjungan Kedua (T₂)")
ax.set_ylabel("Median Pergeseran |ΔPAC| (poin persentase)")
ax.set_title("SK-2d: Stabilitas PAC Relatif vs Terkalibrasi Penggaris (P15, P17, P18)")
ax.legend(frameon=True, fontsize=9)
fig.text(0.99, 0.01, "*k=1,2: titik penggaris keluar bingkai (divalidasi ditolak sistem)", ha="right", va="bottom", fontsize=7.5, color="#555555")
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(FIG_DIR / "sk2d_rel_vs_cm2_resnext50.png")
plt.close(fig)

print("Generated 3 SK-2 figures in", FIG_DIR)
