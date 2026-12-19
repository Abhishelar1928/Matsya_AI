import json
import re
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = Path(__file__).resolve().parent / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)

META = json.loads((REPO_ROOT / "backend" / "app" / "ml" / "artifacts" / "phase4_metadata.json").read_text(encoding="utf-8"))
HDR_TEXT = (REPO_ROOT / "firmware" / "src" / "phase4_grid_data.h").read_text(encoding="utf-8")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "figure.facecolor": "white",
})


def box(ax, x, y, w, h, title, subtitle="", fc="#EFF6FF", ec="#0369A1", tc="#0F172A", lw=1.4, fs=8.3):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        facecolor=fc, edgecolor=ec, linewidth=lw,
    )
    ax.add_patch(patch)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center", fontsize=fs, fontweight="bold", color=tc)
        ax.text(x + w / 2, y + h * 0.30, subtitle, ha="center", va="center", fontsize=fs - 1.3, color="#334155")
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=fs, fontweight="bold", color=tc)


def arrow(ax, x0, y0, x1, y1, color="#334155", ls="-", lw=1.3):
    ax.annotate(
        "", xy=(x1, y1), xytext=(x0, y0),
        arrowprops=dict(arrowstyle="->", color=color, lw=lw, ls=ls, shrinkA=2, shrinkB=2),
    )


def make_system_architecture():
    fig, ax = plt.subplots(figsize=(10.5, 5.8), dpi=300)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")
    ax.set_title("MatsyaAI Maharashtra — End-to-End System Architecture", pad=12, fontsize=12.5, fontweight="bold", color="#0F2B46")

    # Data Sources
    box(ax, 0.25, 4.45, 2.0, 1.0, "GFW v3 AIS Effort", "5-yr (2020-2024)\n97 cells @ 0.25 deg", fc="#E0F2FE", ec="#0284C7")
    box(ax, 2.65, 4.45, 2.1, 1.0, "Ocean & Bathymetry", "SST, Chl-a, Currents\n30 arc-sec GEBCO", fc="#E0F2FE", ec="#0284C7")
    box(ax, 5.15, 4.45, 2.1, 1.0, "Open-Meteo Marine", "Wave, Swell, Period\n10m Wind Forecast", fc="#E0F2FE", ec="#0284C7")
    box(ax, 7.65, 4.45, 2.1, 1.0, "INCOIS PFZ / IMD", "Official Advisories\n& District Warnings", fc="#FEF3C7", ec="#D97706")

    # Backend Core
    box(ax, 0.45, 2.45, 2.75, 1.25, "Phase 4 ML Engine", "Stage 1 Habitat (32 feats)\nStage 2 XGB (50 feats) + Platt", fc="#EEF2FF", ec="#4338CA")
    box(ax, 3.60, 2.45, 2.75, 1.25, "FastAPI + PostGIS 3.4", "/api/v1/* & /marine_bundle\nRBAC + k-Anonymity", fc="#F0FDF4", ec="#15803D")
    box(ax, 6.75, 2.45, 2.80, 1.25, "Independent SafetyGate", "Decoupled from ML\nNO_WARN_DATA / SEVERE", fc="#FEF2F2", ec="#B91C1C")

    # Clients
    box(ax, 0.35, 0.45, 2.85, 1.25, "React 19 Web Platform", "MarineMap, Overview, Zones\nCommunity Portal (EN/MR)", fc="#F8FAFC", ec="#0F2B46")
    box(ax, 3.58, 0.45, 2.85, 1.25, "Offline Expedition PWA", "Workbox SW + IndexedDB\nPMTiles & GeoJSON Layers", fc="#F8FAFC", ec="#0F2B46")
    box(ax, 6.80, 0.45, 2.85, 1.25, "ESP32 Chartplotter", "ST7789 240x320, NEO-6M\nMLX90393, MOB, SafetyGate", fc="#0F2B46", ec="#38BDF8", tc="#FFFFFF")
    ax.text(8.225, 0.72, "Core 0 TLS Sync -> WIFI_OFF", ha="center", va="center", fontsize=6.9, color="#BAE6FD")

    # Arrows
    for x in (1.25, 3.70):
        arrow(ax, x, 4.45, 1.82, 3.72)
    arrow(ax, 6.20, 4.45, 5.00, 3.72)
    arrow(ax, 6.20, 4.45, 8.10, 3.72, color="#B91C1C")
    arrow(ax, 8.70, 4.45, 8.15, 3.72, color="#B91C1C")
    arrow(ax, 3.20, 3.07, 3.58, 3.07)
    arrow(ax, 6.75, 3.07, 6.37, 3.07, color="#B91C1C")

    arrow(ax, 4.97, 2.45, 1.77, 1.72)
    arrow(ax, 4.97, 2.45, 5.00, 1.72)
    arrow(ax, 4.97, 2.45, 8.22, 1.72, color="#0284C7", ls="--")

    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_system_architecture.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_phase4_pipeline():
    fig, ax = plt.subplots(figsize=(10.5, 4.3), dpi=300)
    ax.set_xlim(0, 10.6)
    ax.set_ylim(0, 4.4)
    ax.axis("off")
    ax.set_title("Phase 4 SpatioOcean Two-Stage Architecture & Dual Platt Calibration", pad=10, fontsize=12, fontweight="bold", color="#0F2B46")

    box(ax, 0.2, 2.45, 2.1, 1.3, "Pure Ocean Inputs", "32 features (Zero AIS)\nSST, Chl-a, Bathy,\nCurrents, Calendar", fc="#E0F2FE", ec="#0284C7")
    box(ax, 2.7, 2.45, 2.2, 1.3, "Stage 1: XGBClassifier", "Habitat Suitability\n6-Fold Expanding-Window\nChronological OOF", fc="#EEF2FF", ec="#4338CA")
    box(ax, 0.2, 0.55, 2.1, 1.3, "Causal AIS + Context", "1/2/3/7/14d Lags\n1-Ring & 2-Ring Spatial\nNeighbor Effort", fc="#ECFDF5", ec="#059669")
    box(ax, 5.3, 1.45, 2.2, 1.5, "Stage 2: XGBClassifier", "50 Features Total\nFuses Habitat Prior +\nAIS + Ocean + Weather", fc="#F5F3FF", ec="#6D28D9")
    box(ax, 7.9, 2.40, 2.45, 1.25, "Daily Platt Calibrator", "a = 1.0005, b = -2.4474\nThreshold = 0.23", fc="#FFF7ED", ec="#C2410C")
    box(ax, 7.9, 0.60, 2.45, 1.25, "Seasonal Calibrator", "a = 0.5171, b = -2.8197\nThreshold = 0.12", fc="#FFFBEB", ec="#B45309")

    arrow(ax, 2.32, 3.10, 2.68, 3.10)
    arrow(ax, 4.92, 3.10, 5.28, 2.45)
    arrow(ax, 2.32, 1.20, 5.28, 1.95)
    arrow(ax, 7.52, 2.42, 7.88, 2.95)
    arrow(ax, 7.52, 1.98, 7.88, 1.25)

    ax.text(5.3, 0.16, "Output: P(next-day apparent fishing activity > 1.0 h)  |  NOT fish presence or guaranteed catch  |  SafetyGate independent",
            ha="center", va="center", fontsize=7.8, style="italic", color="#475569")

    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_phase4_ml_pipeline.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_phase4_metrics_and_reliability():
    val = META["validation_metrics"]
    tst = META["test_metrics"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.4), dpi=300)

    # Panel A: Summary Metrics Bar Chart
    labels = ["ROC-AUC", "PR-AUC", "Precision", "Recall", "F1 Score", "P@5\n(Act. Days)"]
    val_vals = [val["roc_auc"], val["pr_auc"], val["precision"], val["recall"], val["f1"], val["precision_at_k_active_days"]["p@5"]]
    tst_vals = [tst["roc_auc"], tst["pr_auc"], tst["precision"], tst["recall"], tst["f1"], tst["precision_at_k_active_days"]["p@5"]]
    x = range(len(labels))
    w = 0.36
    b1 = ax1.bar([i - w / 2 for i in x], val_vals, w, label="Val 2023 (n=28,033)", color="#0284C7")
    b2 = ax1.bar([i + w / 2 for i in x], tst_vals, w, label="Test 2024 (n=35,405)", color="#0F2B46")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(labels, fontsize=8)
    ax1.set_ylim(0, 1.05)
    ax1.set_ylabel("Score")
    ax1.set_title("Phase 4 Performance: 2023 Val vs. 2024 Test")
    ax1.grid(axis="y", alpha=0.3, linestyle="--")
    ax1.legend(fontsize=8, loc="upper right")
    for bars in (b1, b2):
        for bar in bars:
            hv = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, hv + 0.018, f"{hv:.2f}", ha="center", va="bottom", fontsize=6.8)

    # Panel B: 7-Bin Reliability Diagram
    v_bins = val["reliability"]["bins"]
    t_bins = tst["reliability"]["bins"]
    ax2.plot([0, 1], [0, 1], "k--", lw=1.1, label="Perfect Calibration")
    ax2.plot([b["mean_predicted"] for b in v_bins], [b["observed_rate"] for b in v_bins],
             "o-", color="#0284C7", lw=1.8, markersize=5.5, label=f"Val 2023 (ECE={val['reliability']['ece']:.4f})")
    ax2.plot([b["mean_predicted"] for b in t_bins], [b["observed_rate"] for b in t_bins],
             "s-", color="#0F2B46", lw=1.8, markersize=5.5, label=f"Test 2024 (ECE={tst['reliability']['ece']:.4f})")
    ax2.set_xlim(0, 0.95)
    ax2.set_ylim(0, 0.95)
    ax2.set_xlabel("Mean Predicted Probability")
    ax2.set_ylabel("Observed Positive Rate")
    ax2.set_title("7-Bin Reliability Diagram (Post-Platt)")
    ax2.grid(alpha=0.3, linestyle="--")
    ax2.legend(fontsize=8, loc="upper left")

    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_phase4_calibration_metrics.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_persistence_shift():
    p3 = META["persistence_shift_analysis"]["phase3_baseline"]
    p4 = META["persistence_shift_analysis"]["phase4_stage2"]

    labels = [
        "Self AIS\nPersistence",
        "Spatial Neighbor\nAIS (1/2-Ring)",
        "Direct Ocean &\nBathymetry",
        "Stage 1\nHabitat Score",
        "Total Non-AIS\nSignal Share",
    ]
    v3 = [p3["self_ais_persistence_share"] * 100, p3["spatial_neighbor_ais_share"] * 100,
          p3["direct_ocean_bathymetry_share"] * 100, p3["stage1_habitat_score_share"] * 100,
          p3["non_ais_signal_share"] * 100]
    v4 = [p4["self_ais_persistence_share"] * 100, p4["spatial_neighbor_ais_share"] * 100,
          p4["direct_ocean_bathymetry_share"] * 100, p4["stage1_habitat_score_share"] * 100,
          p4["non_ais_signal_share"] * 100]

    fig, ax = plt.subplots(figsize=(8.8, 4.1), dpi=300)
    x = range(len(labels))
    w = 0.36
    b1 = ax.bar([i - w / 2 for i in x], v3, w, label="Phase 3 Baseline", color="#94A3B8")
    b2 = ax.bar([i + w / 2 for i in x], v4, w, label="Phase 4 Stage 2 (SpatioOcean)", color="#0284C7")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("Signal Attribution Share (%)")
    ax.set_ylim(0, 108)
    ax.set_title("Feature-Signal Attribution Shift: Phase 3 Baseline vs. Phase 4 SpatioOcean")
    ax.grid(axis="y", alpha=0.3, linestyle="--")
    ax.legend(fontsize=8.5)
    for bars in (b1, b2):
        for bar in bars:
            hv = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, hv + 1.5, f"{hv:.1f}%", ha="center", va="bottom", fontsize=7.5)

    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_persistence_shift.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_maharashtra_grid_map():
    cells = re.findall(r"\{\s*([0-9.]+)f,\s*([0-9.]+)f,\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\s*\}", HDR_TEXT)
    landings = re.findall(r'\{\s*"([^"]+)",\s*"([^"]+)",\s*([0-9.]+)f,\s*([0-9.]+)f\s*\}', HDR_TEXT)
    pfz = re.findall(r'\{\s*"([^"]+)",\s*([0-9.]+)f,\s*([0-9.]+)f\s*\}', HDR_TEXT)

    c_lats = [float(c[0]) for c in cells]
    c_lons = [float(c[1]) for c in cells]
    c_probs = [int(c[2]) / 10.0 for c in cells]

    coast_lat = [20.30, 19.97, 19.62, 19.34, 19.04, 18.89, 18.65, 18.30, 17.98, 17.68, 17.32, 16.99, 16.64, 16.30, 16.06, 15.86, 15.58, 15.30]
    coast_lon = [72.73, 72.71, 72.74, 72.79, 72.82, 72.81, 72.87, 72.96, 73.02, 73.15, 73.22, 73.28, 73.33, 73.38, 73.46, 73.61, 73.74, 73.85]

    fig, ax = plt.subplots(figsize=(7.6, 6.2), dpi=300)
    ax.set_facecolor("#EAF4FB")
    ax.fill_betweenx(coast_lat, coast_lon, 74.2, color="#F3EFE6", zorder=1)
    ax.plot(coast_lon, coast_lat, color="#64748B", lw=1.6, zorder=2, label="Maharashtra Coastline")

    sc = ax.scatter(c_lons, c_lats, c=c_probs, cmap="YlGnBu", s=165, marker="s", edgecolors="#475569", linewidths=0.45, alpha=0.92, zorder=3)
    cb = fig.colorbar(sc, ax=ax, shrink=0.82, pad=0.02)
    cb.set_label("Calibrated Activity Probability (%) — Seasonal Anchor 2024-11-25")

    ax.scatter([float(p[2]) for p in pfz], [float(p[1]) for p in pfz], c="#0F8A66", s=28, marker="o", edgecolors="white", linewidths=0.6, zorder=4, label="INCOIS PFZ Markers (18)")
    ax.scatter([float(l[3]) for l in landings], [float(l[2]) for l in landings], c="#DC2626", s=38, marker="^", edgecolors="white", linewidths=0.6, zorder=5, label="Landing Centres (9)")

    for name, _, lat, lon in landings:
        short = name.split(" - ")[-1]
        ax.text(float(lon) + 0.04, float(lat), short, fontsize=6.4, color="#1E293B", va="center", zorder=6)

    ax.set_xlim(71.85, 74.15)
    ax.set_ylim(15.35, 20.32)
    ax.set_xlabel("Longitude (°E)")
    ax.set_ylabel("Latitude (°N)")
    ax.set_title("Maharashtra Shelf: 97 Phase 4 Grid Cells, 18 PFZ & 9 Harbours")
    ax.grid(True, linestyle=":", color="#94A3B8", alpha=0.6)
    ax.legend(loc="lower left", fontsize=7.6, framealpha=0.95)

    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_maharashtra_grid_map.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_esp32_hardware_diagram():
    fig, ax = plt.subplots(figsize=(10.2, 5.2), dpi=300)
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 5.2)
    ax.axis("off")
    ax.set_title("DOIT ESP32 DEVKIT V1 Marine Chartplotter — Hardware Bus & Pinout Architecture", pad=10, fontsize=12, fontweight="bold", color="#0F2B46")

    box(ax, 3.65, 1.45, 2.9, 2.45, "DOIT ESP32 DEVKIT V1", "ESP32-D0WD-V3 (240 MHz)\n320 KB RAM | 4 MB Flash\nhuge_app.csv (3 MB App)\nCore 0: Async TLS Sync\nCore 1: UI + Sensors", fc="#0F2B46", ec="#38BDF8", tc="#FFFFFF", fs=8.8)

    box(ax, 0.25, 3.25, 2.6, 1.25, "2.8\" ST7789 SPI TFT", "240x320 RGB565 (2-strip)\nMOSI:23 MISO:19 SCK:18\nCS:15 DC:2 RST:4 | 3.3V", fc="#E0F2FE", ec="#0284C7")
    box(ax, 0.25, 1.60, 2.6, 1.15, "FAT32 MicroSD (Opt.)", "Shared VSPI (4 MHz)\nSD_CS: GPIO 5\nSpiBusGuard Mutex", fc="#FEF3C7", ec="#D97706")
    box(ax, 0.25, 0.25, 2.6, 0.95, "Power Supply Rails", "3.3V Logic Only (3V3)\nShared (+) / (-) Rails", fc="#DCFCE7", ec="#15803D")

    box(ax, 7.35, 3.25, 2.6, 1.25, "u-blox NEO-6M GPS", "GY-GPS6MV2 + U.FL Patch\nUART2 @ 9600 bps\nTX->RX2(16)  RX<-TX2(17)", fc="#EEF2FF", ec="#4338CA")
    box(ax, 7.35, 1.65, 2.6, 1.15, "SmartElex MLX90393", "3-Axis Magnetometer\nI2C: SDA(21) / SCL(22)\nNVS Cal | -0.5 deg Decl.", fc="#F5F3FF", ec="#6D28D9")
    box(ax, 7.35, 0.25, 2.6, 0.98, "4 Tactile Buttons", "INPUT_PULLUP Active LOW\nPREV:32 NEXT:33\nLOCK:25 PAGE:26", fc="#FEF2F2", ec="#B91C1C")

    arrow(ax, 3.65, 3.45, 2.87, 3.80, color="#0284C7")
    arrow(ax, 3.65, 2.25, 2.87, 2.18, color="#D97706")
    arrow(ax, 2.87, 0.72, 3.65, 1.65, color="#15803D")
    arrow(ax, 7.33, 3.80, 6.57, 3.45, color="#4338CA")
    arrow(ax, 7.33, 2.22, 6.57, 2.25, color="#6D28D9")
    arrow(ax, 7.33, 0.74, 6.57, 1.65, color="#B91C1C")

    ax.text(5.1, 0.28, "Future Optional Buses (ext_interfaces.h): Depth Sounder | AIS | Barometer | Buzzer  [Reported as NOT CONNECTED]",
            ha="center", va="center", fontsize=7.6, style="italic", color="#475569")

    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_esp32_hardware_wiring.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    make_system_architecture()
    make_phase4_pipeline()
    make_phase4_metrics_and_reliability()
    make_persistence_shift()
    make_maharashtra_grid_map()
    make_esp32_hardware_diagram()
    print("Generated 6 figures in", OUT_DIR)
    for p in sorted(OUT_DIR.glob("*.png")):
        print(f" - {p.name}: {p.stat().st_size:,} bytes")
