from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT_DIR = Path(__file__).resolve().parent / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PLACEHOLDERS = [
    (
        "photo_01_esp32_breadboard_setup.png",
        "REAL PHOTO PLACEHOLDER 1",
        "Complete DOIT ESP32 DEVKIT V1 Breadboard Circuit",
        "Replace this image with a top-down photo showing:\n"
        "• DOIT ESP32 DEVKIT V1 + shared 3.3V (+) & GND (−) breadboard rails\n"
        "• 2.8\" ST7789 SPI TFT display & U.FL ceramic patch antenna on NEO-6M GPS\n"
        "• SmartElex MLX90393 compass module & 4 tactile buttons (GPIO 32/33/25/26)",
        (8.0, 4.6),
    ),
    (
        "photo_02_tft_home_screen.png",
        "REAL PHOTO PLACEHOLDER 2",
        "ST7789 Display — Animated MATSYA AI Boot Home Page (MSCR_HOME)",
        "Replace this image with a straight-on photo of the powered 2.8\" screen:\n"
        "• Deep Arabian Sea backdrop (#061624) with swimming fish & waves\n"
        "• Centered geometric emblem, MATSYA AI wordmark & ENTER PLATFORM > button\n"
        "• Live hardware readiness bar (GPS / MAG / SD / 97 Cells | 18 PFZ)",
        (6.4, 4.6),
    ),
    (
        "photo_03_tft_dark_nautical_map.png",
        "REAL PHOTO PLACEHOLDER 3",
        "ST7789 Display — Dark Mode 51-Vertex Nautical Chart (MSCR_MARINE_CHART)",
        "Replace this image with a close-up photo of the Marine Map screen:\n"
        "• 51-vertex Maharashtra coastline, islands & shaded 10/20/50/100m depth bands\n"
        "• See-through hatched high-activity Phase 4 cells, PFZ markers & harbours\n"
        "• Dotted lat/lon graticule, North arrow, scale bar & vessel heading chevron",
        (6.4, 4.6),
    ),
    (
        "photo_04_tft_nav_and_safety.png",
        "REAL PHOTO PLACEHOLDER 4",
        "ST7789 Display — Compass Navigation HUD / SafetyGate / MOB Overlay",
        "Replace this image with a photo showing one or side-by-side views of:\n"
        "• Rotating compass rose with heading, SAT/HDOP, IST/UTC & steering vector\n"
        "• SafetyGate overlay (16 rules + history) or red MOB alert (PREV+NEXT 1.5s)",
        (6.4, 4.6),
    ),
    (
        "photo_05_webapp_live_dashboard.png",
        "REAL PHOTO PLACEHOLDER 5",
        "MatsyaAI Web Platform — HomePage / MarineMap / Community Portal",
        "Replace this image with a desktop browser screenshot showing:\n"
        "• Live React 19 dashboard at https://localhost:5173/ (Overview / MarineMap)\n"
        "• Active Phase 4 grid, live Open-Meteo weather & INCOIS PFZ markers",
        (8.0, 4.5),
    ),
]


def render_placeholder(fname, badge, title, notes, figsize):
    fig, ax = plt.subplots(figsize=figsize, dpi=300)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")

    outer = FancyBboxPatch(
        (0.25, 0.25), 9.5, 5.5,
        boxstyle="round,pad=0.05,rounding_size=0.18",
        facecolor="#F8FAFC", edgecolor="#64748B", linewidth=1.8, linestyle="--",
    )
    ax.add_patch(outer)

    # Camera icon
    cam_body = FancyBboxPatch(
        (4.35, 3.95), 1.3, 0.85,
        boxstyle="round,pad=0.02,rounding_size=0.1",
        facecolor="#E2E8F0", edgecolor="#0F2B46", linewidth=1.4,
    )
    ax.add_patch(cam_body)
    ax.add_patch(plt.Rectangle((4.72, 4.80), 0.56, 0.16, facecolor="#E2E8F0", edgecolor="#0F2B46", lw=1.2))
    ax.add_patch(plt.Circle((5.0, 4.37), 0.26, facecolor="#FFFFFF", edgecolor="#0369A1", lw=1.5))
    ax.add_patch(plt.Circle((5.0, 4.37), 0.10, facecolor="#0369A1", edgecolor="none"))

    pill = FancyBboxPatch(
        (3.25, 3.25), 3.5, 0.42,
        boxstyle="round,pad=0.02,rounding_size=0.16",
        facecolor="#0F2B46", edgecolor="#0369A1", linewidth=1.0,
    )
    ax.add_patch(pill)
    ax.text(5.0, 3.46, badge, ha="center", va="center", fontsize=8.5, fontweight="bold", color="#FFFFFF")

    ax.text(5.0, 2.75, title, ha="center", va="center", fontsize=10.5, fontweight="bold", color="#0F2B46")
    ax.text(5.0, 1.55, notes, ha="center", va="center", fontsize=8.2, color="#334155", linespacing=1.6)
    ax.text(5.0, 0.58, f"File slot: figures/{fname}", ha="center", va="center", fontsize=7.6, family="monospace", color="#64748B")

    fig.tight_layout(pad=0.1)
    fig.savefig(OUT_DIR / fname, dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    for item in PLACEHOLDERS:
        render_placeholder(*item)
    print(f"Generated {len(PLACEHOLDERS)} photo placeholders in {OUT_DIR}")
