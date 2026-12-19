import os
import re
import subprocess
from pathlib import Path
import markdown

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = REPO_ROOT / "docs"
OUTPUT_MD = DOCS_DIR / "reports" / "MatsyaAI_Complete_100Page_Technical_Documentation.md"
OUTPUT_HTML = REPO_ROOT / "tools" / "docs-builder" / "documentation_render_v2.html"
OUTPUT_PDF = DOCS_DIR / "reports" / "MatsyaAI_Complete_100Page_Technical_Documentation.pdf"
EDGE_EXE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

DOCS_ORDER = [
    ("1. Project Overview", "guides/PROJECT_OVERVIEW.md"),
    ("2. Technology Stack Analysis", "architecture/TECHNOLOGY_STACK.md"),
    ("3. System Architecture", "architecture/SYSTEM_ARCHITECTURE.md"),
    ("4. Algorithms and Core Logic", "science/ALGORITHMS_AND_LOGIC.md"),
    ("5. Database Analysis and Design", "architecture/DATABASE_DESIGN.md"),
    ("6. API Documentation", "api/API_DOCUMENTATION.md"),
    ("7. Project Folder Structure", "architecture/FOLDER_STRUCTURE.md"),
    ("8. Feature-by-Feature Technical Explanation", "guides/FEATURE_IMPLEMENTATION.md"),
    ("9. Security Analysis", "security/SECURITY_ANALYSIS.md"),
    ("10. Installation and Execution Guide", "guides/INSTALLATION_GUIDE.md"),
    ("11. Testing, Performance, and Observability", "guides/TESTING_AND_PERFORMANCE.md"),
    ("12. Technical Strengths and Improvement Recommendations", "science/IMPROVEMENT_RECOMMENDATIONS.md"),
    ("13. Phase 4 SpatioOcean Machine Learning & Probability Audit", "science/PHASE4_SPATIOOCEAN_SPECIFICATION.md"),
    ("14. Offline Expedition Mode PWA & Marine Geospatial Layers", "architecture/OFFLINE_EXPEDITION_AND_LAYERS.md"),
    ("15. Community Intelligence Network — Architecture & ML Isolation", "architecture/COMMUNITY_NETWORK_DEEP_DIVE.md"),
    ("16. React 19 Frontend & Public Editorial Website Architecture", "guides/FRONTEND_AND_WEBSITE_ARCHITECTURE.md"),
    ("17. DOIT ESP32 DEVKIT V1 Marine Chartplotter Hardware & Firmware", "hardware/ESP32_CHARTPLOTTER_SPECIFICATION.md"),
    ("18. Production Deployment, Verification Matrix & Appendices", "reports/PRODUCTION_AND_VERIFICATION_SPEC.md"),
]


def build_appendix_a_from_header() -> str:
    hdr_path = REPO_ROOT / "firmware" / "src" / "phase4_grid_data.h"
    if not hdr_path.exists():
        return ""
    text = hdr_path.read_text(encoding="utf-8")

    cells = re.findall(
        r"\{\s*([0-9.]+)f,\s*([0-9.]+)f,\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\s*\}",
        text,
    )
    landings = re.findall(
        r'\{\s*"([^"]+)",\s*"([^"]+)",\s*([0-9.]+)f,\s*([0-9.]+)f\s*\}',
        text,
    )
    pfz = re.findall(
        r'\{\s*"([^"]+)",\s*([0-9.]+)f,\s*([0-9.]+)f\s*\}',
        text,
    )

    tier_map = {3: "High", 2: "Moderate", 1: "Low", 0: "Trace"}
    lines = [
        "\n\n---\n\n# Appendix A — Complete Embedded Maharashtra Reference Data\n",
        "> Auto-extracted directly from `firmware/src/phase4_grid_data.h` (source snapshot: `data/snapshots/phase4_predictions_latest.json`).\n",
        "\n## A.1 All 97 Phase 4 SpatioOcean `0.25°` Grid Cells\n",
        "| Rank | Latitude (°N) | Longitude (°E) | Activity Prob | Habitat Suit. | Tier | Dist. to Coast |",
        "|---:|---:|---:|---:|---:|---|---:|",
    ]
    for idx, (lat, lon, prob_t, hab, tier, dist_x10) in enumerate(cells, 1):
        lines.append(
            f"| {idx} | `{lat}` | `{lon}` | `{int(prob_t)/10:.1f}%` | `{hab}%` | {tier_map.get(int(tier), tier)} | `{int(dist_x10)/10:.1f} km` |"
        )

    lines.extend([
        "\n## A.2 Embedded Maharashtra Landing Centres (`9` Harbours)\n",
        "| # | Harbour / Landing Centre | District | Latitude (°N) | Longitude (°E) |",
        "|---:|---|---|---:|---:|",
    ])
    for idx, (name, dist, lat, lon) in enumerate(landings, 1):
        lines.append(f"| {idx} | {name} | {dist} | `{lat}` | `{lon}` |")

    lines.extend([
        "\n## A.3 Embedded INCOIS PFZ Reference Markers (`18` Points)\n",
        "| # | Reference Location | Latitude (°N) | Longitude (°E) |",
        "|---:|---|---:|---:|",
    ])
    for idx, (name, lat, lon) in enumerate(pfz, 1):
        lines.append(f"| {idx} | {name} | `{lat}` | `{lon}` |")

    return "\n".join(lines) + "\n"


def build_appendix_c_repo_index() -> str:
    lines = [
        "\n\n---\n\n# Appendix C — Verbatim Repository Source File Index\n",
        "> Generated directly from the active `Matsya_AI` repository tree (excluding `.git`, `node_modules`, `.pio`, `__pycache__`, and `data/gfw_bulk`).\n",
    ]
    groups = [
        ("Backend API & Core (`backend/app`)", REPO_ROOT / "backend" / "app"),
        ("Backend Tests (`backend/tests`)", REPO_ROOT / "backend" / "tests"),
        ("ESP32 Firmware (`firmware`)", REPO_ROOT / "firmware"),
        ("ML Pipelines & Evaluation (`ml`)", REPO_ROOT / "ml"),
        ("Frontend Source (`frontend/src`)", REPO_ROOT / "frontend" / "src"),
        ("Dev Server & Tools (`scripts`, `docker`)", REPO_ROOT / "scripts"),
    ]
    for title, root in groups:
        if not root.exists():
            continue
        lines.append(f"\n## {title}\n")
        lines.append("| Relative Path | Bytes | Extension |")
        lines.append("|---|---:|---|")
        files = []
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(REPO_ROOT).as_posix()
            if any(skip in rel for skip in ("/.pio/", "__pycache__", "node_modules", "/artifacts/")):
                continue
            files.append((rel, p.stat().st_size, p.suffix or "—"))
        for rel, sz, ext in files:
            lines.append(f"| `{rel}` | `{sz:,}` | `{ext}` |")
    return "\n".join(lines) + "\n"


def build_appendix_d_firmware_code_reference() -> str:
    lines = [
        "\n\n---\n\n# Appendix D — ESP32 Firmware Interface Headers Reference\n",
        "> Verbatim header contracts from `firmware/src/` documenting structures, enums, pin definitions, and public APIs.\n",
    ]
    headers = [
        "firmware/src/config.h",
        "firmware/src/safety_gate.h",
        "firmware/src/marine_features.h",
        "firmware/src/marine_store.h",
        "firmware/src/nav_engine.h",
        "firmware/src/settings_store.h",
        "firmware/src/ext_interfaces.h",
    ]
    for rel in headers:
        fpath = REPO_ROOT / rel
        if not fpath.exists():
            continue
        code = fpath.read_text(encoding="utf-8", errors="replace").strip()
        lines.append(f"\n## `{rel}`\n")
        lines.append("```cpp\n" + code + "\n```\n")
    return "\n".join(lines)


def build_consolidated_markdown() -> str:
    print("Building consolidated 100-page master markdown...")
    toc_lines = []
    for idx, (title, _) in enumerate(DOCS_ORDER, 1):
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        toc_lines.append(f"{idx}. [{title}](#{slug})")
    toc_lines.extend([
        "- [Appendix A — Complete Embedded Maharashtra Reference Data](#appendix-a-complete-embedded-maharashtra-reference-data)",
        "- [Appendix C — Verbatim Repository Source File Index](#appendix-c-verbatim-repository-source-file-index)",
        "- [Appendix D — ESP32 Firmware Interface Headers Reference](#appendix-d-esp32-firmware-interface-headers-reference)",
    ])

    header = f"""# MatsyaAI Maharashtra — Complete Technical Monograph (v2.0)

> **Platform:** MatsyaAI Maharashtra (Web Decision-Support Platform, Offline Expedition PWA, Community Intelligence Network & DOIT ESP32 DEVKIT V1 Marine Chartplotter)  
> **Repository:** `https://github.com/Abhishelar1928/Matsya_AI`  
> **Target Region:** Maharashtra Coast & Arabian Sea Shelf (`15.40°N – 20.25°N`, `70.75°E – 74.45°E`)  
> **Edition:** Version 2.0.0 — December 2026  

---

# Master Table of Contents

{chr(10).join(toc_lines)}

---
"""
    sections = [header]
    for title, rel in DOCS_ORDER:
        fpath = DOCS_DIR / rel
        if fpath.exists():
            content = fpath.read_text(encoding="utf-8").strip()
            sections.append(f"\n\n---\n\n{content}")
        else:
            print(f"Warning: Missing chapter {fpath}")

    sections.append(build_appendix_a_from_header())
    sections.append(build_appendix_c_repo_index())
    sections.append(build_appendix_d_firmware_code_reference())

    full_md = "".join(sections)
    OUTPUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MD.write_text(full_md, encoding="utf-8")
    print(f"Consolidated markdown written to {OUTPUT_MD} ({len(full_md):,} characters)")
    return full_md


def convert_md_to_html(md_text: str) -> Path:
    print("Converting Markdown to print-styled HTML...")
    html_content = markdown.markdown(
        md_text,
        extensions=["extra", "tables", "fenced_code", "toc", "nl2br", "sane_lists"],
    )
    html_content = re.sub(
        r'<pre><code class="language-mermaid">([\s\S]*?)</code></pre>',
        r'<div class="mermaid">\1</div>',
        html_content,
    )

    template = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>MatsyaAI Maharashtra — Complete Technical Monograph v2.0</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.8/dist/katex.min.css">
  <script src="https://cdn.jsdelivr.net/npm/katex@0.16.8/dist/katex.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/katex@0.16.8/dist/contrib/auto-render.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <style>
    @page {{
      size: A4 portrait;
      margin: 18mm 16mm 18mm 16mm;
      @bottom-right {{
        content: "Page " counter(page);
        font-family: 'Segoe UI', Arial, sans-serif;
        font-size: 8.5pt;
        color: #64748b;
      }}
      @bottom-left {{
        content: "MatsyaAI Maharashtra — Complete Technical Monograph (v2.0)";
        font-family: 'Segoe UI', Arial, sans-serif;
        font-size: 8.5pt;
        color: #64748b;
      }}
    }}
    body {{
      font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;
      font-size: 9.8pt;
      line-height: 1.54;
      color: #1e293b;
      background: #ffffff;
      margin: 0;
      padding: 0;
    }}
    .cover-page {{
      text-align: center;
      padding: 110px 28px 60px 28px;
      page-break-after: always;
      background: linear-gradient(180deg, #061624 0%, #0b2540 60%, #0f3557 100%);
      color: #f8fafc;
      min-height: 245mm;
      box-sizing: border-box;
    }}
    .cover-badge {{
      display: inline-block;
      border: 1px solid #49B8D5;
      color: #49B8D5;
      font-size: 9pt;
      font-weight: 700;
      letter-spacing: 2px;
      padding: 6px 14px;
      border-radius: 999px;
      margin-bottom: 24px;
      text-transform: uppercase;
    }}
    .cover-title {{
      font-size: 36pt;
      font-weight: 900;
      color: #ffffff;
      margin: 0 0 8px 0;
      letter-spacing: 2px;
    }}
    .cover-title span {{ color: #49B8D5; }}
    .cover-subtitle {{
      font-size: 15pt;
      font-weight: 600;
      color: #bae6fd;
      margin: 0 0 28px 0;
    }}
    .cover-desc {{
      font-size: 10.5pt;
      color: #cbd5e1;
      max-width: 580px;
      margin: 0 auto 48px auto;
      line-height: 1.65;
    }}
    .cover-meta {{
      display: inline-block;
      text-align: left;
      background: rgba(6, 22, 36, 0.72);
      border: 1px solid #2b6cb0;
      border-radius: 10px;
      padding: 20px 28px;
      font-size: 9.5pt;
      color: #e2e8f0;
      max-width: 580px;
    }}
    .cover-meta div {{ margin: 6px 0; }}
    .cover-meta strong {{ color: #7dd3fc; }}
    h1 {{
      font-size: 18.5pt;
      font-weight: 800;
      color: #0369a1;
      border-bottom: 2px solid #0284c7;
      padding-bottom: 6px;
      margin-top: 28px;
      margin-bottom: 14px;
      page-break-before: always;
      page-break-after: avoid;
    }}
    h2 {{
      font-size: 13pt;
      font-weight: 700;
      color: #0f172a;
      border-bottom: 1px solid #e2e8f0;
      padding-bottom: 3px;
      margin-top: 20px;
      margin-bottom: 10px;
      page-break-after: avoid;
    }}
    h3 {{
      font-size: 11pt;
      font-weight: 700;
      color: #1e293b;
      margin-top: 16px;
      margin-bottom: 6px;
      page-break-after: avoid;
    }}
    p {{ margin: 0 0 9px 0; text-align: justify; }}
    blockquote {{
      margin: 12px 0;
      padding: 10px 14px;
      background: #f0f9ff;
      border-left: 4px solid #0284c7;
      color: #0c4a6e;
      font-size: 9.2pt;
      border-radius: 0 6px 6px 0;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin: 12px 0;
      font-size: 8.1pt;
    }}
    thead {{ display: table-header-group; }}
    tr {{ page-break-inside: avoid; }}
    th {{
      background: #0f2b46;
      color: #ffffff;
      font-weight: 700;
      text-align: left;
      padding: 6px 8px;
      border: 1px solid #1e3a5f;
    }}
    td {{
      padding: 5px 8px;
      border: 1px solid #cbd5e1;
      vertical-align: top;
      word-break: break-word;
    }}
    tr:nth-child(even) td {{ background: #f8fafc; }}
    pre {{
      background: #0b1623;
      color: #e2e8f0;
      padding: 10px 12px;
      border-radius: 6px;
      font-family: 'Consolas', 'Courier New', monospace;
      font-size: 7.4pt;
      line-height: 1.38;
      overflow-x: hidden;
      white-space: pre-wrap;
      word-wrap: break-word;
      margin: 10px 0;
    }}
    code {{
      font-family: 'Consolas', 'Courier New', monospace;
      font-size: 8.2pt;
      background: #f1f5f9;
      color: #0f172a;
      padding: 1px 4px;
      border-radius: 3px;
    }}
    pre code {{
      background: transparent;
      color: inherit;
      padding: 0;
      font-size: 7.4pt;
    }}
    .mermaid {{
      text-align: center;
      margin: 16px auto;
      background: #ffffff;
      padding: 10px;
      border-radius: 8px;
      border: 1px solid #e2e8f0;
      page-break-inside: avoid;
      max-width: 96%;
    }}
    .mermaid svg {{ max-height: 440px !important; width: auto !important; height: auto !important; }}
    ul, ol {{ margin: 0 0 10px 0; padding-left: 20px; }}
    li {{ margin-bottom: 3px; }}
    hr {{ border: none; border-top: 1px solid #e2e8f0; margin: 18px 0; }}
  </style>
</head>
<body>
  <div class="cover-page">
    <div class="cover-badge">Complete Engineering Monograph · v2.0</div>
    <div class="cover-title">MATSYA<span>AI</span></div>
    <div class="cover-subtitle">Maharashtra Marine Decision-Support &amp; ESP32 Chartplotter Platform</div>
    <div class="cover-desc">
      End-to-end technical specification covering Phase 4 SpatioOcean Machine Learning, Dual Platt Calibration,
      PostGIS Geospatial Architecture, Offline Expedition PWA, Community Intelligence Network,
      React 19 Web Platform, DOIT ESP32 DEVKIT V1 Marine Chartplotter Hardware &amp; Firmware (Milestones 0–10),
      and Production Deployment.
    </div>
    <div class="cover-meta">
      <div><strong>Chapters:</strong> 18 Core Engineering Chapters + 3 Verbatim Reference Appendices</div>
      <div><strong>Coverage:</strong> Maharashtra Shelf &amp; EEZ (15.40°N – 20.25°N, 70.75°E – 74.45°E)</div>
      <div><strong>Software Stack:</strong> FastAPI · React 19 · Vite 8 · Leaflet · PostgreSQL 16 / PostGIS 3.4 · XGBoost</div>
      <div><strong>Hardware Stack:</strong> DOIT ESP32 DEVKIT V1 · ST7789 2.8" TFT · NEO-6M GPS · MLX90393 Compass</div>
      <div><strong>Repository:</strong> https://github.com/Abhishelar1928/Matsya_AI</div>
      <div><strong>Edition Date:</strong> December 2026</div>
    </div>
  </div>
  <div class="main-content">{html_content}</div>
  <script>
    mermaid.initialize({{
      startOnLoad: true,
      theme: 'neutral',
      flowchart: {{ useMaxWidth: true, htmlLabels: true, curve: 'basis' }},
      sequence: {{ useMaxWidth: true, showSequenceNumbers: true }},
      er: {{ useMaxWidth: true }},
      securityLevel: 'loose'
    }});
    document.addEventListener("DOMContentLoaded", function() {{
      if (typeof renderMathInElement !== 'undefined') {{
        renderMathInElement(document.body, {{
          delimiters: [
            {{left: "$$", right: "$$", display: true}},
            {{left: "$", right: "$", display: false}},
            {{left: "\\\\(", right: "\\\\)", display: false}},
            {{left: "\\\\[", right: "\\\\]", display: true}}
          ],
          throwOnError: false
        }});
      }}
    }});
  </script>
</body>
</html>
"""
    OUTPUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_HTML.write_text(template, encoding="utf-8")
    print(f"Renderable HTML written to {OUTPUT_HTML} ({len(template):,} characters)")
    return OUTPUT_HTML


def generate_pdf(html_path: Path) -> None:
    print("Rendering PDF via Microsoft Edge headless...")
    file_url = html_path.resolve().as_uri()
    args = [
        EDGE_EXE,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--virtual-time-budget=12000",
        "--run-all-compositor-stages-before-draw",
        f"--print-to-pdf={OUTPUT_PDF}",
        file_url,
    ]
    res = subprocess.run(args, capture_output=True, text=True)
    if OUTPUT_PDF.exists():
        size_mb = OUTPUT_PDF.stat().st_size / (1024.0 * 1024.0)
        print(f"SUCCESS: PDF created at {OUTPUT_PDF} ({size_mb:.2f} MB)")
        try:
            import PyPDF2
            reader = PyPDF2.PdfReader(str(OUTPUT_PDF))
            print(f"Total Pages in PDF: {len(reader.pages)}")
        except Exception as exc:
            print("PyPDF2 page check skipped:", exc)
    else:
        print(f"ERROR: PDF was not created. Return={res.returncode} Stderr={res.stderr}")


if __name__ == "__main__":
    md = build_consolidated_markdown()
    html = convert_md_to_html(md)
    generate_pdf(html)
