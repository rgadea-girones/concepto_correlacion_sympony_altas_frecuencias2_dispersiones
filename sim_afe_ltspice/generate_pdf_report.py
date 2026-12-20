"""
Generador de Informe Técnico PDF Completo — Validación Analógica AFE CIAICO (ver06)
Construye HTML/CSS autocontenido con todas las figuras (300 DPI), tabla numérica real
y diagrama de bloques SVG, y renderiza a PDF A4 (6 páginas balanceadas) vía Edge headless.
"""

import base64
import csv
import subprocess
from pathlib import Path
from datetime import date

BASE_DIR = Path(__file__).resolve().parent
RES_DIR = BASE_DIR / "results"
OUT_HTML = RES_DIR / "informe_afe_ver06.html"
OUT_PDF = BASE_DIR / "Informe_Validacion_Analogica_AFE_CIAICO_ver06.pdf"

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]


def find_edge() -> Path:
    for p in EDGE_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("No se encontró msedge.exe para renderizar el PDF.")


def img_b64(filename: str) -> str:
    data = (RES_DIR / filename).read_bytes()
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def build_impedance_rows() -> str:
    rows_html = []
    with (RES_DIR / "tabla_impedancia_reconstruida.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            f_khz = float(r["freq_Hz"]) / 1e3
            sh = r["shunt_range"] + " &Omega;"
            zt_m = float(r["Z_teor_mag_Ohm"])
            zt_p = float(r["Z_teor_deg"])
            er_m = float(r["err_cruda_mag_pct"])
            er_p = float(r["err_cruda_deg"])
            ec_m = float(r["err_cal_mag_pct"])
            ec_p = float(r["err_cal_deg"])
            a1 = float(r["Vpk_ADC1_V"])
            a2 = float(r["Vpk_ADC2_V"])
            rows_html.append(
                f"<tr>"
                f"<td class='num'><b>{f_khz:g} kHz</b></td>"
                f"<td class='ctr'>{sh}</td>"
                f"<td class='num'>{zt_m:.1f} &Omega;</td>"
                f"<td class='num'>{zt_p:+.2f}&deg;</td>"
                f"<td class='num'>{er_m:+.2f}%</td>"
                f"<td class='num'>{er_p:+.2f}&deg;</td>"
                f"<td class='num'>{ec_m:+.2f}%</td>"
                f"<td class='num'>{ec_p:+.2f}&deg;</td>"
                f"<td class='num'>{a1:.3f} V</td>"
                f"<td class='num'>{a2:.3f} V</td>"
                f"</tr>"
            )
    return "\n".join(rows_html)


SVG_BLOCK_DIAGRAM = r"""
<svg viewBox="0 0 940 258" xmlns="http://www.w3.org/2000/svg" style="width:100%; height:auto; font-family: 'Segoe UI', Arial, sans-serif;">
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/>
    </marker>
    <marker id="arrBlue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#1d4ed8"/>
    </marker>
    <marker id="arrPurp" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#7c3aed"/>
    </marker>
  </defs>

  <!-- Background zones -->
  <rect x="6" y="6" width="136" height="246" rx="8" fill="#f1f5f9" stroke="#cbd5e1"/>
  <text x="74" y="23" text-anchor="middle" font-size="10.2" font-weight="700" fill="#475569">RED PITAYA GEN 2</text>

  <rect x="152" y="6" width="516" height="246" rx="8" fill="#eff6ff" stroke="#93c5fd" stroke-dasharray="4,3"/>
  <text x="410" y="23" text-anchor="middle" font-size="10.2" font-weight="700" fill="#1e40af">AFE MODULAR VER06 (±9.09 V: LT3045 / LT3094, R1=R2=90.9 kΩ)</text>

  <rect x="678" y="6" width="256" height="246" rx="8" fill="#f0fdf4" stroke="#86efac"/>
  <text x="806" y="23" text-anchor="middle" font-size="10.2" font-weight="700" fill="#166534">CARGA 4P KELVIN (Z_DUT)</text>

  <!-- DAC1 -> RC -> U7 -> Force+ -->
  <rect x="18" y="38" width="112" height="38" rx="5" fill="#ffffff" stroke="#1d4ed8" stroke-width="1.5"/>
  <text x="74" y="54" text-anchor="middle" font-size="10.2" font-weight="700" fill="#1d4ed8">DAC1 (+0°)</text>
  <text x="74" y="68" text-anchor="middle" font-size="8.8" fill="#475569">±0.5 V | Rs=50 Ω</text>

  <rect x="166" y="40" width="96" height="34" rx="4" fill="#ffffff" stroke="#64748b"/>
  <text x="214" y="55" text-anchor="middle" font-size="9.2" font-weight="600" fill="#1e293b">RC 21 MHz</text>
  <text x="214" y="67" text-anchor="middle" font-size="8.2" fill="#475569">R15 49.9Ω + C30 150p</text>

  <rect x="282" y="36" width="144" height="42" rx="5" fill="#dbeafe" stroke="#1d4ed8" stroke-width="1.5"/>
  <text x="354" y="53" text-anchor="middle" font-size="10.2" font-weight="700" fill="#1e3a8a">U7: AD845 (stock)</text>
  <text x="354" y="68" text-anchor="middle" font-size="8.2" fill="#1e40af">Seguidor G=1 (pin-a-pin ADA4610)</text>

  <rect x="446" y="40" width="98" height="34" rx="4" fill="#ffffff" stroke="#64748b"/>
  <text x="495" y="55" text-anchor="middle" font-size="9.2" font-weight="600" fill="#1e293b">Bloqueo DC</text>
  <text x="495" y="67" text-anchor="middle" font-size="8.2" fill="#475569">C25 10µF | R10 100k</text>

  <line x1="130" y1="57" x2="163" y2="57" stroke="#1d4ed8" stroke-width="1.6" marker-end="url(#arrBlue)"/>
  <line x1="262" y1="57" x2="279" y2="57" stroke="#1d4ed8" stroke-width="1.6" marker-end="url(#arrBlue)"/>
  <line x1="426" y1="57" x2="443" y2="57" stroke="#1d4ed8" stroke-width="1.6" marker-end="url(#arrBlue)"/>
  <line x1="544" y1="57" x2="692" y2="57" stroke="#1d4ed8" stroke-width="1.8" marker-end="url(#arrBlue)"/>
  <text x="615" y="50" text-anchor="middle" font-size="9.2" font-weight="700" fill="#1d4ed8">Force+ (J9)</text>

  <!-- ADC1 <- RC <- U6 AD8421 <- Sense+/- -->
  <rect x="18" y="96" width="112" height="38" rx="5" fill="#ffffff" stroke="#15803d" stroke-width="1.5"/>
  <text x="74" y="112" text-anchor="middle" font-size="10.2" font-weight="700" fill="#15803d">ADC1 (Tensión)</text>
  <text x="74" y="126" text-anchor="middle" font-size="8.8" fill="#475569">1 MΩ || 10 pF (±1 V)</text>

  <rect x="166" y="98" width="96" height="34" rx="4" fill="#ffffff" stroke="#64748b"/>
  <text x="214" y="113" text-anchor="middle" font-size="9.2" font-weight="600" fill="#1e293b">RC 21 MHz</text>
  <text x="214" y="125" text-anchor="middle" font-size="8.2" fill="#475569">R14 49.9Ω + C29 150p</text>

  <rect x="282" y="93" width="144" height="44" rx="5" fill="#dcfce7" stroke="#15803d" stroke-width="1.5"/>
  <text x="354" y="110" text-anchor="middle" font-size="10.2" font-weight="700" fill="#14532d">U6: AD8421 (G=1)</text>
  <text x="354" y="124" text-anchor="middle" font-size="8.2" fill="#166534">INA diferencial | R8,R9=100MΩ</text>

  <line x1="282" y1="115" x2="265" y2="115" stroke="#15803d" stroke-width="1.6" marker-end="url(#arr)"/>
  <line x1="166" y1="115" x2="133" y2="115" stroke="#15803d" stroke-width="1.6" marker-end="url(#arr)"/>
  <line x1="696" y1="104" x2="429" y2="104" stroke="#15803d" stroke-width="1.6" marker-end="url(#arr)"/>
  <line x1="696" y1="126" x2="429" y2="126" stroke="#15803d" stroke-width="1.6" marker-end="url(#arr)"/>
  <text x="568" y="99" text-anchor="middle" font-size="8.8" font-weight="700" fill="#15803d">Sense+ (J8)</text>
  <text x="568" y="139" text-anchor="middle" font-size="8.8" font-weight="700" fill="#15803d">Sense- (J7)</text>

  <!-- ADC2 <- RC <- U5 AD844 (OUT pin 6 | TZ pin 5 -> U2 Autoshunt) <- Force- & DAC2 -->
  <rect x="18" y="150" width="112" height="36" rx="5" fill="#ffffff" stroke="#7c3aed" stroke-width="1.5"/>
  <text x="74" y="165" text-anchor="middle" font-size="10.2" font-weight="700" fill="#6d28d9">ADC2 (Corriente)</text>
  <text x="74" y="178" text-anchor="middle" font-size="8.8" fill="#475569">1 MΩ || 10 pF (±1 V)</text>

  <rect x="18" y="200" width="112" height="38" rx="5" fill="#ffffff" stroke="#dc2626" stroke-width="1.5"/>
  <text x="74" y="216" text-anchor="middle" font-size="10.2" font-weight="700" fill="#dc2626">DAC2 (180°)</text>
  <text x="74" y="230" text-anchor="middle" font-size="8.8" fill="#475569">∓0.5 V | Rs=50 Ω</text>

  <rect x="166" y="152" width="96" height="32" rx="4" fill="#ffffff" stroke="#64748b"/>
  <text x="214" y="166" text-anchor="middle" font-size="9" font-weight="600" fill="#1e293b">RC 21 MHz</text>
  <text x="214" y="177" text-anchor="middle" font-size="8" fill="#475569">R13 49.9Ω + C28 150p</text>

  <rect x="166" y="202" width="136" height="34" rx="4" fill="#ffffff" stroke="#64748b"/>
  <text x="234" y="217" text-anchor="middle" font-size="8.8" font-weight="600" fill="#1e293b">RC 21MHz + Bloqueo DC</text>
  <text x="234" y="229" text-anchor="middle" font-size="8" fill="#475569">R12/C27 + C24 10µF / R7 100k</text>

  <rect x="330" y="154" width="142" height="50" rx="5" fill="#f3e8ff" stroke="#7c3aed" stroke-width="1.6"/>
  <text x="401" y="170" text-anchor="middle" font-size="10.2" font-weight="700" fill="#581c87">U5: AD844 (CCII+)</text>
  <text x="401" y="184" text-anchor="middle" font-size="8.2" fill="#6b21a8">Pin 5 (TZ) ≠ Pin 6 (OUT)</text>
  <text x="401" y="196" text-anchor="middle" font-size="8" fill="#6b21a8">Pin 2 (-IN): masa virtual 50 Ω</text>

  <rect x="514" y="194" width="144" height="48" rx="5" fill="#fef3c7" stroke="#d97706" stroke-width="1.4"/>
  <text x="586" y="209" text-anchor="middle" font-size="9.3" font-weight="700" fill="#92400e">U2: ADG4612 (+3.3 V)</text>
  <text x="586" y="222" text-anchor="middle" font-size="8.2" fill="#92400e">Autoshunt: 100 / 500 / 1k / 2k Ω</text>
  <text x="586" y="234" text-anchor="middle" font-size="7.8" fill="#b45309">Pasa señal negativa hasta -5.5 V</text>

  <!-- Wires Stage 3 -->
  <line x1="330" y1="168" x2="265" y2="168" stroke="#7c3aed" stroke-width="1.6" marker-end="url(#arrPurp)"/>
  <text x="297" y="163" text-anchor="middle" font-size="8.2" font-weight="700" fill="#6d28d9">OUT (p6)</text>
  <line x1="166" y1="168" x2="133" y2="168" stroke="#7c3aed" stroke-width="1.6" marker-end="url(#arrPurp)"/>
  <line x1="130" y1="219" x2="163" y2="219" stroke="#dc2626" stroke-width="1.6" marker-end="url(#arr)"/>
  <polyline points="302,219 316,219 316,192 327,192" fill="none" stroke="#dc2626" stroke-width="1.5" marker-end="url(#arr)"/>
  <text x="319" y="231" text-anchor="middle" font-size="8" fill="#b91c1c">+IN (p3)</text>
  <!-- TZ pin 5 to U2 (cleanly spaced!) -->
  <polyline points="472,190 494,190 494,218 511,218" fill="none" stroke="#d97706" stroke-width="1.6" marker-end="url(#arr)"/>
  <text x="493" y="184" text-anchor="middle" font-size="8.2" font-weight="700" fill="#b45309">TZ (p5)</text>
  <!-- Force- from DUT to U5 pin 2 -->
  <line x1="696" y1="168" x2="475" y2="168" stroke="#7c3aed" stroke-width="1.8" marker-end="url(#arrPurp)"/>
  <text x="588" y="162" text-anchor="middle" font-size="9.2" font-weight="700" fill="#6d28d9">Force- (J6) → -IN (p2)</text>

  <!-- DUT Box -->
  <rect x="696" y="42" width="76" height="28" rx="4" fill="#ffffff" stroke="#16a34a"/>
  <text x="734" y="54" text-anchor="middle" font-size="8.3" font-weight="700" fill="#166534">Electr. F+/S+</text>
  <text x="734" y="65" text-anchor="middle" font-size="7.8" fill="#475569">500 Ω / 1 kΩ</text>

  <rect x="696" y="152" width="76" height="28" rx="4" fill="#ffffff" stroke="#16a34a"/>
  <text x="734" y="164" text-anchor="middle" font-size="8.3" font-weight="700" fill="#166534">Electr. F-/S-</text>
  <text x="734" y="175" text-anchor="middle" font-size="7.8" fill="#475569">500 Ω / 1 kΩ</text>

  <rect x="788" y="42" width="134" height="138" rx="6" fill="#ffffff" stroke="#15803d" stroke-width="1.6"/>
  <text x="855" y="60" text-anchor="middle" font-size="9.8" font-weight="700" fill="#14532d">Modelo Tejido</text>
  <text x="855" y="74" text-anchor="middle" font-size="9.2" font-weight="700" fill="#15803d">Fricke / Cole</text>
  <text x="855" y="93" text-anchor="middle" font-size="8.8" fill="#1e293b">R_ext = 10 kΩ</text>
  <text x="855" y="108" text-anchor="middle" font-size="8.8" fill="#1e293b">|| (R_int = 1.5 kΩ</text>
  <text x="855" y="123" text-anchor="middle" font-size="8.8" fill="#1e293b">+ C_mem = 330 pF)</text>
  <line x1="802" y1="134" x2="908" y2="134" stroke="#bbf7d0"/>
  <text x="855" y="149" text-anchor="middle" font-size="8.4" fill="#166534">f_c ≈ 42 kHz</text>
  <text x="855" y="162" text-anchor="middle" font-size="8.4" fill="#166534">|Z|: 10 kΩ → 1.37 kΩ</text>
  <text x="855" y="174" text-anchor="middle" font-size="7.8" fill="#475569">+ Prueba Kelvin R=2 kΩ</text>

  <line x1="772" y1="56" x2="788" y2="56" stroke="#15803d" stroke-width="1.5"/>
  <line x1="772" y1="166" x2="788" y2="166" stroke="#15803d" stroke-width="1.5"/>
  <line x1="734" y1="70" x2="734" y2="104" stroke="#15803d" stroke-width="1.2" stroke-dasharray="3,2"/>
  <line x1="734" y1="126" x2="734" y2="152" stroke="#15803d" stroke-width="1.2" stroke-dasharray="3,2"/>

  <rect x="692" y="196" width="230" height="44" rx="5" fill="#dcfce7" stroke="#86efac"/>
  <text x="807" y="211" text-anchor="middle" font-size="8.8" font-weight="700" fill="#166534">Capacidad parásita U8 (OFF) incluida</text>
  <text x="807" y="224" text-anchor="middle" font-size="8.1" fill="#166534">C_u8_off = 13 pF en Sense+ y Sense-</text>
  <text x="807" y="235" text-anchor="middle" font-size="7.8" fill="#15803d">(ADG4612 de matriz de autocalibración R11)</text>
</svg>
"""


def main():
    today_str = date.today().strftime("%d/%m/%Y")
    rows_html = build_impedance_rows()

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8"/>
<title>Informe de Validación Analógica SPICE — AFE CIAICO ver06</title>
<style>
  @page {{
    size: A4;
    margin: 11mm 12mm 12mm 12mm;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
    color: #1e293b;
    font-size: 9pt;
    line-height: 1.36;
    margin: 0;
    padding: 0;
    background: #ffffff;
  }}
  .page-break {{ page-break-before: always; }}
  .avoid-break {{ break-inside: avoid; }}

  /* Header banner */
  .banner {{
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
    color: #ffffff;
    padding: 12px 18px;
    border-radius: 7px;
    margin-bottom: 8px;
  }}
  .banner .kicker {{
    font-size: 8pt;
    text-transform: uppercase;
    letter-spacing: 1.1px;
    color: #93c5fd;
    font-weight: 700;
  }}
  .banner h1 {{
    margin: 2px 0 3px 0;
    font-size: 15.2pt;
    line-height: 1.18;
    font-weight: 700;
  }}
  .banner .sub {{
    font-size: 8.7pt;
    color: #e2e8f0;
    margin: 0;
  }}
  .meta-bar {{
    display: flex;
    justify-content: space-between;
    font-size: 7.9pt;
    color: #475569;
    border-bottom: 1px solid #cbd5e1;
    padding-bottom: 4px;
    margin-bottom: 8px;
  }}

  /* KPI Cards */
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 7px;
    margin-bottom: 9px;
  }}
  .kpi {{
    border: 1px solid #cbd5e1;
    border-top: 3px solid #1d4ed8;
    border-radius: 6px;
    padding: 6px 8px;
    background: #f8fafc;
  }}
  .kpi.green {{ border-top-color: #16a34a; }}
  .kpi.amber {{ border-top-color: #d97706; }}
  .kpi.purple {{ border-top-color: #7c3aed; }}
  .kpi .lbl {{ font-size: 7.3pt; text-transform: uppercase; color: #64748b; font-weight: 700; }}
  .kpi .val {{ font-size: 11.8pt; font-weight: 800; color: #0f172a; margin: 1px 0; }}
  .kpi .desc {{ font-size: 7.4pt; color: #475569; line-height: 1.22; }}

  /* Headings */
  h2 {{
    font-size: 11.2pt;
    color: #1e3a8a;
    border-bottom: 1.8px solid #dbeafe;
    padding-bottom: 2px;
    margin: 9px 0 5px 0;
  }}
  h2.top {{ margin-top: 0; }}
  h3 {{
    font-size: 9.4pt;
    color: #0f172a;
    margin: 7px 0 4px 0;
  }}
  p {{ margin: 0 0 5px 0; text-align: justify; }}
  ul, ol {{ margin: 3px 0 6px 0; padding-left: 17px; }}
  li {{ margin-bottom: 2.5px; }}

  /* Callout boxes */
  .callout {{
    background: #eff6ff;
    border-left: 4px solid #2563eb;
    padding: 6px 10px;
    border-radius: 0 5px 5px 0;
    margin: 6px 0;
    font-size: 8.5pt;
    line-height: 1.32;
  }}
  .callout.green {{ background: #f0fdf4; border-left-color: #16a34a; }}
  .callout.amber {{ background: #fffbeb; border-left-color: #d97706; }}

  /* Tables */
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 7.9pt;
    margin: 4px 0 7px 0;
  }}
  table.compact td, table.compact th {{ padding: 2.8px 5px; font-size: 7.7pt; }}
  th {{
    background: #1e3a8a;
    color: #ffffff;
    font-weight: 600;
    padding: 4px 6px;
    text-align: left;
    border: 1px solid #1e3a8a;
  }}
  th code {{
    background: rgba(255, 255, 255, 0.2);
    color: #ffffff;
  }}
  td {{
    padding: 3.2px 6px;
    border: 1px solid #cbd5e1;
    vertical-align: top;
  }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  td.ctr, th.ctr {{ text-align: center; }}

  /* Figures */
  .fig-box {{
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 5px 7px;
    background: #ffffff;
    margin: 5px 0 7px 0;
    text-align: center;
  }}
  .fig-box img {{
    width: 100%;
    height: auto;
    display: block;
    margin: 0 auto;
    object-fit: contain;
  }}
  .fig-cap {{
    font-size: 7.9pt;
    color: #475569;
    margin-top: 4px;
    text-align: left;
    line-height: 1.28;
  }}

  /* Equations */
  .eq-box {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 7px 10px;
    margin: 6px 0 8px 0;
    font-family: "Cambria Math", "Times New Roman", serif;
    font-size: 9.6pt;
    text-align: center;
    color: #0f172a;
  }}
  code {{
    font-family: "Consolas", "Courier New", monospace;
    font-size: 7.9pt;
    background: #f1f5f9;
    padding: 0.5px 3.5px;
    border-radius: 3px;
    color: #0f172a;
  }}

  .two-col {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }}

  .page-footer {{
    margin-top: 10px;
    padding-top: 5px;
    border-top: 1px solid #cbd5e1;
    font-size: 7.5pt;
    color: #64748b;
    display: flex;
    justify-content: space-between;
  }}
</style>
</head>
<body>

<!-- ==================== PÁGINA 1 ==================== -->
<div class="banner">
  <div class="kicker">Proyecto CIAICO &bull; Validaci&oacute;n Anal&oacute;gica Pre-Layout PCB</div>
  <h1>Banco de Pruebas SPICE del AFE Kelvin de 4 Puntas (ver06)</h1>
  <p class="sub">Simulaci&oacute;n anal&oacute;gica convencional en LTspice 26.2 (&plusmn;9.09 V, AD845 / AD8421 / AD844 / ADG4612) y reconstrucci&oacute;n de impedancia compleja Z(f) desde el volcado temporal de ADC1 y ADC2</p>
</div>

<div class="meta-bar">
  <span><b>Esquem&aacute;tico de referencia:</b> <code>AFE_ver06.kicad_sch</code></span>
  <span><b>Simulador:</b> LTspice 26.2.1 (Analog Devices) + Python I/Q</span>
  <span><b>Fecha:</b> {today_str}</span>
</div>

<div class="kpi-grid">
  <div class="kpi green">
    <div class="lbl">Rechazo Kelvin 4P</div>
    <div class="val">0.05% / -0.01%</div>
    <div class="desc">Error sobre R=2 k&Omega; con electrodos asim&eacute;tricos (2P dar&iacute;a +75.0%)</div>
  </div>
  <div class="kpi">
    <div class="lbl">Banda EIS (1 kHz&ndash;1 MHz)</div>
    <div class="val">&plusmn;0.45 dB</div>
    <div class="desc">U7: &minus;0.01 dB | ADC1: +0.23 dB | ADC2: &minus;0.44 dB @ 1 MHz</div>
  </div>
  <div class="kpi purple">
    <div class="lbl">M&aacute;rgenes Din&aacute;micos</div>
    <div class="val">&lt; 0.91 V pico</div>
    <div class="desc">Dentro de &plusmn;1.0 V (Red Pitaya LV); swing &gt; &plusmn;6.5 V en &plusmn;9.09 V</div>
  </div>
  <div class="kpi amber">
    <div class="lbl">Consumo DC-DC (1 W)</div>
    <div class="val">0.45 W (45%)</div>
    <div class="desc">18.6 mA/ra&iacute;l con AD845; baja a 0.25 W (10.3 mA) con ADA4610-1</div>
  </div>
</div>

<h2>1. Objetivo y Arquitectura del Banco de Pruebas Anal&oacute;gico</h2>
<p>
  Este informe presenta una validaci&oacute;n <b>exclusivamente anal&oacute;gica en SPICE (LTspice 26.2)</b> del <i>Analog Front-End</i> (AFE) de bioimpedancia (EIS, 1 kHz&ndash;1 MHz) para Red Pitaya Gen 2. Complementa a las simulaciones mixtas previas en Questa/Symphony mostrando al equipo de dise&ntilde;o de PCB, con herramientas anal&oacute;gicas convencionales y modelos de fabricante, que el circuito es estable, opera holgado en sus ra&iacute;les y reconstruye con precisi&oacute;n <i>Z(f)</i> desde las se&ntilde;ales recibidas en <code>ADC1</code> y <code>ADC2</code>.
</p>

<div class="fig-box avoid-break" style="padding: 5px 8px;">
  {SVG_BLOCK_DIAGRAM}
  <div class="fig-cap"><b>Figura 0.</b> Diagrama de bloques del banco de pruebas anal&oacute;gico implementado en <code>AFE_CIAICO_ver06_testbench.asc</code> (correspondencia 1:1 con <code>AFE_ver06.kicad_sch</code>).</div>
</div>

<h2>2. Componentes, Alimentaci&oacute;n y Modelos SPICE Verificados</h2>
<table class="compact">
  <thead>
    <tr>
      <th style="width:15%;">Bloque / Ref.</th>
      <th style="width:23%;">Componente en <code>AFE_ver06</code></th>
      <th style="width:27%;">Modelo SPICE en LTspice 26.2</th>
      <th style="width:35%;">Par&aacute;metros clave y verificaci&oacute;n</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><b>Alimentaci&oacute;n</b> (<code>U1,U3,U4</code>)</td>
      <td><code>NKA0312SC</code> (&plusmn;12 V, 1 W) + <code>LT3045</code> / <code>LT3094</code></td>
      <td>Fuentes limpias <b>&plusmn;9.09 V</b> (<code>R1=R2=90.9 k&Omega;</code>)</td>
      <td>Disipaci&oacute;n LDO ~54 mW c/u con AD845 (~30 mW con ADA4610-1).</td>
    </tr>
    <tr>
      <td><b>Inyecci&oacute;n Force+</b> (<code>U7</code>)</td>
      <td><code>AD845</code> (stock) / pin-a-pin <code>ADA4610-1</code></td>
      <td><code>AD845_AFE.sub</code> (CBFET datasheet) + oficial <code>ADA4610.lib</code></td>
      <td>GBW 16 MHz, SR 100 V/&mu;s, I<sub>Q</sub>=10 mA. Bloqueo <code>C25=10 &mu;F</code>, <code>R10=100 k&Omega;</code>.</td>
    </tr>
    <tr>
      <td><b>Sensado V</b> (<code>U6</code>)</td>
      <td><code>AD8421</code> (G = 1, REF = GND)</td>
      <td><b>Macromodelo oficial ADI</b> (<code>AD8421.sub</code> nativo LTspice)</td>
      <td><code>R8=R9=100 M&Omega;</code> retorno DC; filtro <code>R14=49.9 &Omega; + C29=150 pF</code> &rarr; <code>ADC1</code>.</td>
    </tr>
    <tr>
      <td><b>Lectura I / TIA</b> (<code>U5</code>)</td>
      <td><code>AD844</code> (Topolog&iacute;a B, CCII+)</td>
      <td><code>AD844_AFE.sub</code> (CCII+ datasheet, 6 pines ADI)</td>
      <td><b>Pin 5 (<code>TZ</code>) separado de Pin 6 (<code>OUT</code>)</b>; R<sub>in&minus;</sub>=50 &Omega;, C<sub>TZ</sub>=4.5 pF, R<sub>out</sub>=15 &Omega;.</td>
    </tr>
    <tr>
      <td><b>Autoshunt / Cal</b> (<code>U2,U8</code>)</td>
      <td><code>ADG4612BRUZ</code> (+3.3 V) + <code>R3..R6</code> (100/500/1k/2k &Omega;)</td>
      <td><code>ADG4612_AFE.sub</code> (R<sub>on</sub>=7.5 &Omega;, C<sub>OFF</sub>=13 pF, C<sub>ON</sub>=50 pF)</td>
      <td><b>Verificado en datasheet ADI:</b> pasa se&ntilde;al negativa hasta &minus;5.5 V con +3.3 V unipolar.</td>
    </tr>
    <tr>
      <td><b>Interfaz RP Gen 2</b> (<code>J2..J5</code>)</td>
      <td>DAC1/DAC2 contrafase + ADC1/ADC2 LV (&plusmn;1 V)</td>
      <td>Fuentes &plusmn;0.5 V (R<sub>s</sub>=50 &Omega;), 4 filtros RC <code>49.9 &Omega; + 150 pF</code></td>
      <td>Cargas ADC modeladas como <code>1 M&Omega; || 10 pF</code>. Corte RC f<sub>c</sub> &approx; 21.2 MHz.</td>
    </tr>
  </tbody>
</table>

<div class="callout green avoid-break">
  <b>Correcci&oacute;n cr&iacute;tica verificada en <code>AFE_ver06</code>:</b> en <code>AFE_ver05</code> los pines 5 (<code>TZ</code>) y 6 (<code>OUT</code>) de <code>U5</code> (<code>AD844</code>) estaban puenteados en el mismo nodo. En <code>AFE_ver06</code> ya van correctamente separados: <b>pin 5 (<code>TZ</code>)</b> ataca solo al banco <i>autoshunt</i> (<code>U2 + R3..R6</code>) y <b>pin 6 (<code>OUT</code>)</b> act&uacute;a como buffer interno de baja impedancia hacia <code>R13/C28 &rarr; ADC2</code>, aislando el nodo <code>TZ</code> del cable coaxial.
</div>

<!-- ==================== PÁGINA 2 ==================== -->
<div class="page-break"></div>

<h2 class="top">3. Reconstrucci&oacute;n de Impedancia desde el Volcado de ADC1 y ADC2</h2>
<p>
  En cada frecuencia de excitaci&oacute;n <i>f</i> se aplican dos senoides contrapuestas en <code>DAC1</code> (+0&deg;) y <code>DAC2</code> (180&deg;) de amplitud &plusmn;0.5 V pico (1.0 V pico diferencial) en simulaci&oacute;n transitoria (<code>.tran</code>). Superado el asentamiento inicial, se capturan 5 ciclos completos de <code>V(ADC1)</code> y <code>V(ADC2)</code> (exportados a CSV en <code>results/adc_dump_*kHz.csv</code>) y se extraen sus fasores complejos por <b>demodulaci&oacute;n s&iacute;ncrona I/Q mediante m&iacute;nimos cuadrados</b> (id&eacute;ntica en concepto al correlador de la FPGA, y exacta incluso con el paso temporal variable de SPICE):
</p>

<div class="eq-box">
  v<sub>k</sub>(t) &approx; I<sub>k</sub> cos(2&pi;ft) + Q<sub>k</sub> sin(2&pi;ft) + c<sub>k</sub> &nbsp;&rArr;&nbsp;
  V&#771;<sub>k</sub> = I<sub>k</sub> &minus; jQ<sub>k</sub> &nbsp;&nbsp;|&nbsp;&nbsp;
  Z<sub>cruda</sub>(f) = &minus; (V&#771;<sub>ADC1</sub> / V&#771;<sub>ADC2</sub>) &middot; R<sub>shunt,eff</sub> &nbsp;&nbsp;|&nbsp;&nbsp;
  Z<sub>cal</sub>(f) = R<sub>ref</sub> &middot; (V&#771;<sub>1</sub>/V&#771;<sub>2</sub>)<sub>DUT</sub> / (V&#771;<sub>1</sub>/V&#771;<sub>2</sub>)<sub>Rref</sub>
</div>

<p>
  El signo negativo de <i>Z<sub>cruda</sub></i> refleja la polaridad inversora f&iacute;sica del <code>AD844</code>: la corriente positiva que entra por pin 2 (<code>&minus;IN</code>) es absorbida desde el pin 5 (<code>TZ</code>), produciendo <i>V<sub>ADC2</sub> = &minus;I<sub>DUT</sub> &middot; R<sub>shunt,eff</sub></i> (con <i>R<sub>shunt,eff</sub> = R<sub>nom</sub> + R<sub>on,ADG4612</sub></i>). Al calibrar con una resistencia patr&oacute;n <i>R<sub>ref</sub> = 1 k&Omega;</i> (an&aacute;loga a <code>R11</code> en la PCB), el signo, las tolerancias del shunt y los retardos sistem&aacute;ticos de los integrados y filtros RC se cancelan autom&aacute;ticamente.
</p>

<h2>4. Prueba Visual en Osciloscopio (.tran): Tejido Fricke/Cole</h2>
<p>
  Para que el funcionamiento sea inmediato y evidente a ojo, se utiliza la red pasiva cl&aacute;sica de tejido biol&oacute;gico <b>Fricke/Cole de 3 componentes</b>: <code>R_ext = 10 k&Omega; || (R_int = 1.5 k&Omega; + C_mem = 330 pF)</code> (frecuencia caracter&iacute;stica <i>f<sub>c</sub> &approx; 42 kHz</i>), con electrodos no ideales (<code>R_F&plusmn; = 500 &Omega;</code>, <code>R_S&plusmn; = 1 k&Omega;</code>) y la capacidad par&aacute;sita OFF de <code>U8</code> (<code>13 pF</code>) sobre <code>Sense&plusmn;</code>. El <i>autoshunt</i> conmuta autom&aacute;ticamente entre <code>2 k&Omega;</code> (&lt; 15 kHz), <code>1 k&Omega;</code> (15&ndash;120 kHz) y <code>500 &Omega;</code> (&ge; 120 kHz).
</p>

<div class="fig-box avoid-break">
  <img src="{img_b64('fig1_osciloscopio_3_frecuencias.png')}" alt="Osciloscopio 3 frecuencias"/>
  <div class="fig-cap">
    <b>Figura 1.</b> Formas de onda temporales en LTspice a <b>1 kHz</b>, <b>50 kHz</b> y <b>500 kHz</b>. Fila superior: est&iacute;mulo diferencial en contrafase <code>V(DAC1)</code> y <code>V(DAC2)</code> (&plusmn;0.5 V). Fila inferior: tensi&oacute;n diferencial <code>V(ADC1)</code> y corriente invertida <code>&minus;V(ADC2)</code>. Se aprecia visualmente: (i) a 1 kHz tensi&oacute;n y corriente casi en fase (|Z| &approx; 10 k&Omega;, &minus;1.2&deg;); (ii) a 50 kHz claro adelanto capacitivo de ~41&deg; debido a la membrana celular; (iii) a 500 kHz la fase vuelve a cerrarse y crece la corriente al cortocircuitarse <i>C<sub>mem</sub></i> (|Z| &approx; 1.55 k&Omega;).
  </div>
</div>

<div class="callout avoid-break">
  <b>Verificaci&oacute;n directa sobre el volcado CSV (<code>reconstruct_from_csv.py</code>):</b> leyendo directamente el archivo <code>results/adc_dump_50kHz.csv</code> (982 muestras en 100 &mu;s a 50 kHz, shunt 1007.5 &Omega;), el script independiente reconstruye <b>|Z| = 6412.1 &Omega;, &ang;Z = &minus;40.74&deg;</b> (<i>Z = 4858.4 &minus; 4184.6j &Omega;</i>) sin calibraci&oacute;n previa, frente al valor anal&iacute;tico exacto de <b>6503.6 &Omega; &ang;&minus;41.17&deg;</b> (error crudo de &minus;1.41% y +0.43&deg;). El mismo script acepta cualquier archivo <code>.txt</code> exportado manualmente desde LTspice (<i>File &rarr; Export data as text</i>).
</div>

<!-- ==================== PÁGINA 3 ==================== -->
<div class="page-break"></div>

<h2 class="top">5. Espectro Completo Reconstruido (1 kHz &ndash; 1 MHz): Bode y Nyquist</h2>

<div class="fig-box avoid-break">
  <img src="{img_b64('fig2_bode_y_nyquist_reconstruido.png')}" style="max-height: 295px;" alt="Bode y Nyquist reconstruidos"/>
  <div class="fig-cap">
    <b>Figura 2.</b> Diagramas de Bode (m&oacute;dulo y fase, izquierda) y de Nyquist / Cole-Cole (<i>&minus;X</i> frente a <i>R</i>, derecha) reconstruidos estrictamente a partir de las 14 simulaciones temporales <code>.tran</code> de <code>ADC1</code> y <code>ADC2</code>, superpuestos a la curva te&oacute;rica exacta del modelo Fricke/Cole.
  </div>
</div>

<h3>Tabla num&eacute;rica completa del barrido temporal (.tran, 1 kHz &ndash; 1 MHz)</h3>
<table class="compact">
  <thead>
    <tr>
      <th class="num">Frecuencia</th>
      <th class="ctr">Shunt</th>
      <th class="num">|Z| Te&oacute;rico</th>
      <th class="num">&ang;Z Te&oacute;r.</th>
      <th class="num">Err |Z| Cruda</th>
      <th class="num">Err &ang; Cruda</th>
      <th class="num">Err |Z| Cal.</th>
      <th class="num">Err &ang; Cal.</th>
      <th class="num">V<sub>pk</sub> ADC1</th>
      <th class="num">V<sub>pk</sub> ADC2</th>
    </tr>
  </thead>
  <tbody>
    {rows_html}
  </tbody>
</table>

<div class="callout amber avoid-break">
  <b>An&aacute;lisis f&iacute;sico de la desviaci&oacute;n residual en 500 kHz &ndash; 1 MHz:</b> hasta 200 kHz el error es &lt; 2.5% en m&oacute;dulo y &le; 2&deg; en fase. Entre 500 kHz y 1 MHz se observan dos efectos f&iacute;sicos reales:
  <ul style="margin-top:2px; margin-bottom:0;">
    <li><b>Medida cruda (+5.2&deg; @ 1 MHz):</b> los 4 canales de <code>U2</code> (<code>ADG4612</code>) suman ~93.5 pF en paralelo con el shunt de 500 &Omega; en <code>TZ</code> (polo en ~3.4 MHz), retrasando <code>ADC2</code>. La calibraci&oacute;n con <code>R11 = 1 k&Omega;</code> cancela al 100% este desfase instrumental (y usar shunt 100 &Omega; en 500 kHz&ndash;1 MHz desplaza ese polo 5&times; m&aacute;s arriba, a ~17 MHz).</li>
    <li><b>Medida calibrada (&minus;8.7&deg; @ 1 MHz):</b> queda visible el polo f&iacute;sico real de los electrodos <code>Sense&plusmn;</code> (<code>R_S = 1 k&Omega;</code> cargando <code>C_OFF,U8 = 13 pF</code> + <code>C_in,AD8421 &approx; 3 pF</code> &rArr; <i>f<sub>p</sub> &approx; 10 MHz</i>), que compensa el <i>de-embedding</i> <i>F<sub>v</sub>(&omega;)</i> en software (o puede reducirse &gt;5&times; sustituyendo solo <code>U8</code> por un switch de baja capacidad como <code>ADG1212</code>, ~1 pF OFF).</li>
  </ul>
</div>

<!-- ==================== PÁGINA 4 ==================== -->
<div class="page-break"></div>

<h2 class="top">6. Validaci&oacute;n Hardware para PCB: Rechazo Kelvin 4P y M&aacute;rgenes Din&aacute;micos</h2>
<p>
  Para demostrar el principio de 4 puntas Kelvin frente a una medida convencional de 2 puntas, se simul&oacute; una resistencia pura <b>R<sub>DUT</sub> = 2000 &Omega;</b> a 10 kHz rodeada de contactos grandes y asim&eacute;tricos (<code>R_F+ = 1000 &Omega;</code>, <code>R_F&minus; = 500 &Omega;</code>, <code>R_S+ = 2000 &Omega;</code>, <code>R_S&minus; = 1000 &Omega;</code>). Aunque el 43% de la excitaci&oacute;n cae en los electrodos <code>Force</code>, el <code>AD8421</code> mide la tensi&oacute;n exacta sobre el DUT y el <code>AD844</code> mide la corriente real, reduciendo el error de <b>+75.05% (2 puntas)</b> a <b>+0.05% crudo / &minus;0.01% calibrado</b>.
</p>

<div class="fig-box avoid-break">
  <img src="{img_b64('fig3_validacion_kelvin_y_margenes.png')}" style="max-height: 255px;" alt="Kelvin 4P y margenes dinamicos"/>
  <div class="fig-cap">
    <b>Figura 3.</b> Izquierda: rechazo de impedancias de electrodo en 4 puntas Kelvin. Derecha: excursi&oacute;n pico de los 4 nodos cr&iacute;ticos del AFE (<code>U7_out</code>, <code>ADC1</code>, <code>TZ</code>, <code>ADC2</code>) entre 1 kHz y 1 MHz: todos permanecen &lt; 0.91 V pico (dentro de &plusmn;1.0 V de la Red Pitaya LV) con enorme margen frente al swing &gt; &plusmn;6.5 V a &plusmn;9.09 V.
  </div>
</div>

<h2>7. Respuesta en Frecuencia AC y Estabilidad (1 kHz &ndash; 20 MHz)</h2>
<p>
  Barrido <code>.ac</code> continuo hasta 20 MHz sobre carga resistiva de 1 k&Omega; (shunt 500 &Omega;) verificando las 3 etapas activas y las 4 celdas RC coaxiales (<code>49.9 &Omega; + 150 pF</code>):
</p>

<div class="fig-box avoid-break">
  <img src="{img_b64('fig4_estabilidad_ac_20MHz.png')}" style="max-height: 365px;" alt="Estabilidad AC hasta 20 MHz"/>
  <div class="fig-cap">
    <b>Figura 4.</b> Respuesta en frecuencia AC entre 1 kHz y 20 MHz. En toda la banda &uacute;til EIS (zona sombreada verde, 1 kHz&ndash;1 MHz), las tres etapas son planas dentro de <b>&plusmn;0.45 dB</b> (<code>U7 AD845</code>: &minus;0.01 dB sin peaking; <code>ADC1 AD8421</code>: +0.23 dB; <code>ADC2 AD844</code>: &minus;0.44 dB sin peaking). El pico de ~11 dB en <code>ADC1</code> a ~7.1 MHz corresponde a la resonancia intr&iacute;nseca del <code>AD8421</code> a G=1 (+7.7 dB sin carga en su macromodelo oficial ADI); queda muy fuera de la banda de medida, pero confirma la importancia de un plano <code>GND</code> continuo y desacoplo pegado a los pines de alimentaci&oacute;n de <code>U6</code>.
  </div>
</div>

<!-- ==================== PÁGINA 5 ==================== -->
<div class="page-break"></div>

<h2 class="top">8. Estudio de U7: AD845 (en stock) vs ADA4610-1 vs ADA4625-1</h2>
<p>
  Dado que se dispone de unidades de <code>AD845</code> en stock (marcado por ADI como <i>NRND</i>), se simul&oacute; en LTspice el intercambio directo de <code>U7</code> frente a las alternativas modernas <code>ADA4610-1</code> y <code>ADA4625-1</code> para decidir si merece la pena sustituirlo ya o mantenerlo en el primer prototipo.
</p>

<div class="fig-box avoid-break">
  <img src="{img_b64('fig5_comparativa_U7_AD845_vs_ADA4610_vs_ADA4625.png')}" style="max-height: 385px;" alt="Comparativa U7"/>
  <div class="fig-cap">
    <b>Figura 5.</b> Comparativa directa en LTspice de <code>U7</code>: respuesta AC de la etapa seguidora, error de impedancia cruda (curvas superpuestas), consumo total del AFE y m&aacute;rgenes de operaci&oacute;n de hoja de datos.
  </div>
</div>

<table class="compact">
  <thead>
    <tr>
      <th>Criterio de decisi&oacute;n</th>
      <th>AD845 <i>(en stock, NRND)</i></th>
      <th>ADA4610-1 <i>(recomendado futuro)</i></th>
      <th>ADA4625-1 <i>(alternativa moderna)</i></th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><b>Precisi&oacute;n EIS (1 kHz&ndash;1 MHz)</b></td>
      <td>Id&eacute;ntica (medida ratiom&eacute;trica V/I)</td>
      <td>Id&eacute;ntica</td>
      <td>Id&eacute;ntica</td>
    </tr>
    <tr>
      <td><b>Consumo AFE total por ra&iacute;l</b></td>
      <td><b>18.6 mA</b> (I<sub>Q,U7</sub> = 10 mA)</td>
      <td><b>10.3 mA</b> (I<sub>Q,U7</sub> = 1.6 mA, &minus;45%)</td>
      <td><b>12.6 mA</b> (I<sub>Q,U7</sub> = 4.0 mA)</td>
    </tr>
    <tr>
      <td><b>Carga DC-DC NKA0312SC (&plusmn;12 V, 1 W)</b></td>
      <td>0.45 W (45%) &bull; ~180 mA en E1 (+3.3 V)</td>
      <td>0.25 W (25%) &bull; ~100 mA en E1 (+3.3 V)</td>
      <td>0.30 W (30%) &bull; ~122 mA en E1 (+3.3 V)</td>
    </tr>
    <tr>
      <td><b>Operaci&oacute;n a &plusmn;9.09 V (esquem&aacute;tico actual)</b></td>
      <td><b>Muy holgado</b> (V<sub>min</sub>=&plusmn;4.75 V, swing &plusmn;6.5 V)</td>
      <td>Muy holgado (swing &plusmn;8.9 V)</td>
      <td>Muy holgado (swing &plusmn;9.0 V)</td>
    </tr>
    <tr>
      <td><b>Si se bajase a &plusmn;5.0 V en rev. futura</b></td>
      <td>Justo: solo 0.25 V sobre V<sub>min</sub> (&plusmn;4.75 V)</td>
      <td>Especificado a &plusmn;5 V (0.50 V margen)</td>
      <td>Holgado (V<sub>min</sub>=&plusmn;2.5 V, 2.5 V margen)</td>
    </tr>
    <tr>
      <td><b>Huella PCB y compatibilidad</b></td>
      <td><b>SOIC-8 est&aacute;ndar</b> (sin EPAD)</td>
      <td><b>SOIC-8 est&aacute;ndar (100% pin-a-pin)</b></td>
      <td>SOIC-8 con Exposed Pad (pin 9 &rarr; GND)</td>
    </tr>
  </tbody>
</table>

<div class="callout green avoid-break">
  <b>Veredicto pr&aacute;ctico para el prototipo y futuras tiradas:</b> mantener en la PCB la huella <b>SOIC-8 est&aacute;ndar sin Exposed Pad</b> (pines 1, 5 y 8 sin conectar). Con la alimentaci&oacute;n actual de <b>&plusmn;9.09 V</b>, el <b><code>AD845</code> de stock es totalmente v&aacute;lido</b> (rinde igual en EIS, trabaja muy holgado en tensi&oacute;n y solo usa el 45% del DC-DC de 1 W). En siguientes unidades &mdash;o si se decide reducir la alimentaci&oacute;n a &plusmn;5 V&mdash; basta soldar un <b><code>ADA4610-1</code> en la misma huella sin modificar ni una pista</b>, bajando el consumo casi a la mitad.
</div>

<!-- ==================== PÁGINA 6 ==================== -->
<div class="page-break"></div>

<h2 class="top">9. Checklist de Puntos Cr&iacute;ticos para el Dise&ntilde;o de PCB</h2>
<p>
  A partir de las simulaciones SPICE y del an&aacute;lisis de <code>AFE_ver06.kicad_sch</code>, se resumen las directrices clave para garantizar en la placa real el mismo comportamiento verificado en simulaci&oacute;n:
</p>

<div class="two-col avoid-break">
  <div class="callout" style="margin:0;">
    <h3 style="margin-top:0;">A. Integridad de se&ntilde;al anal&oacute;gica (1 kHz &ndash; 1 MHz)</h3>
    <ol style="font-size:8.4pt; margin-bottom:0;">
      <li><b>Separaci&oacute;n estricta <code>TZ</code> (pin 5) vs <code>OUT</code> (pin 6) en <code>U5</code> (<code>AD844</code>):</b> ya corregida en <code>AFE_ver06</code>. Mantener el nodo <code>TZ</code> muy corto y abrir ventana en el plano <code>GND</code> bajo la pista entre pin 5 y <code>U2</code> para minimizar capacidad par&aacute;sita.</li>
      <li><b>Simetr&iacute;a y guarda en <code>Sense+</code> / <code>Sense&minus;</code>:</b> pistas cortas, pareadas y separadas de <code>Force+</code> / <code>Force&minus;</code> para evitar acoplo inductivo/capacitivo y preservar el CMRR del <code>AD8421</code> a 1 MHz.</li>
      <li><b>Filtros RC coaxiales (<code>49.9 &Omega; + 150 pF</code> NP0/C0G):</b> situar las 4 celdas pegadas a los conectores coaxiales <code>J2..J5</code>; usar diel&eacute;ctrico NP0/C0G (nunca X7R/Y5V) en <code>C27..C30</code>.</li>
      <li><b>Bloqueo DC (<code>C24, C25 = 10 &mu;F</code>):</b> preferiblemente cer&aacute;micos X7R de tensi&oacute;n holgada (&ge;16 V) o film de baja ESR; nunca electrol&iacute;ticos polarizados por tratarse de se&ntilde;al AC bipolar.</li>
    </ol>
  </div>
  <div class="callout green" style="margin:0;">
    <h3 style="margin-top:0;">B. Alimentaci&oacute;n, masas y componentes</h3>
    <ol style="font-size:8.4pt; margin-bottom:0;">
      <li><b>Desacoplo inmediato en <code>U6</code> (<code>AD8421</code>), <code>U5</code> y <code>U7</code>:</b> cer&aacute;micos de 100 nF pegados a los pines de alimentaci&oacute;n + 10 &mu;F cercanos, especialmente cr&iacute;tico en <code>U6</code> por su respuesta a 7 MHz.</li>
      <li><b>Masas segregadas y <i>Star-Ground</i>:</b> plano continuo de masa anal&oacute;gica <code>GND</code> estrictamente separado de <code>GNDD</code> (conector E1 y lado primario de <code>U1</code>), unidos en un &uacute;nico punto mediante <code>FB2</code> (600 &Omega; @ 100 MHz).</li>
      <li><b>Switches <code>ADG4612BRUZ</code> (<code>U2</code> y <code>U8</code>):</b> confirmada operaci&oacute;n correcta con <code>VDD = +3.3 V</code> unipolar para se&ntilde;ales bipolares hasta &minus;5.5 V; no necesitan ra&iacute;l negativo.</li>
      <li><b>Huella <code>U7</code>:</b> SOIC-8 est&aacute;ndar sin pad t&eacute;rmico (pines 1, 5, 8 NC) para admitir tanto el <code>AD845</code> en stock como su reemplazo futuro pin-a-pin <code>ADA4610-1</code>.</li>
    </ol>
  </div>
</div>

<h2>10. Gu&iacute;a de Reproducibilidad e Inventario del Paquete <code>sim_afe_ltspice/</code></h2>
<p>
  Todo el banco de pruebas anal&oacute;gico es autocontenido y reproducible con <b>LTspice 26.2</b> (gratuito) y Python 3. El equipo de dise&ntilde;o puede abrir directamente el esquem&aacute;tico visual, explorar cualquier nodo interno, modificar valores de carga o electrodos y verificar al instante la impedancia reconstruida:
</p>

<table class="compact">
  <thead>
    <tr>
      <th style="width:34%;">Archivo en <code>sim_afe_ltspice/</code></th>
      <th style="width:66%;">Funci&oacute;n y modo de uso</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>AFE_CIAICO_ver06_testbench.asc</code><br/><code>AFE_CIAICO_ver06_testbench.plt</code></td>
      <td><b>Esquem&aacute;tico visual de LTspice 26.2</b> listo para abrir con doble clic y pulsar <b>Run</b> (<code>Alt+R</code>). Muestra en osciloscopio <code>DAC1/2</code> y <code>ADC1/2</code>; permite cambiar frecuencia/carga en <code>.param</code> o descomentar <code>.ac dec 50 1k 20Meg</code> para ver el Bode en vivo.</td>
    </tr>
    <tr>
      <td><code>models/AD845_AFE.sub</code>, <code>AD844_AFE.sub</code>, <code>ADG4612_AFE.sub</code> + <code>*.asy</code></td>
      <td>Subcircuitos SPICE y s&iacute;mbolos LTspice fieles a hoja de datos (los modelos de <code>AD8421</code>, <code>ADA4610</code> y <code>ADA4625-1</code> se cargan directamente de la librer&iacute;a oficial instalada con LTspice 26.2).</td>
    </tr>
    <tr>
      <td><code>AFE_CIAICO_core.cir</code> + <code>run_afe_validation.py</code></td>
      <td>Netlist parametrizado y script que automatiza las 31 simulaciones <code>.tran</code>/<code>.ac</code>, exporta los volcados CSV de <code>ADC1</code>/<code>ADC2</code>, calcula la tabla de impedancias y regenera las figuras 1 a 4.</td>
    </tr>
    <tr>
      <td><code>reconstruct_from_csv.py</code></td>
      <td>Script independiente (~70 l&iacute;neas) que lee cualquier volcado CSV (o <code>.txt</code> exportado desde LTspice) y calcula <code>|Z|</code>, <code>&ang;Z</code> y <code>R + jX</code>.<br/>Ejemplo: <code>python reconstruct_from_csv.py results/adc_dump_50kHz.csv --freq 50000 --rshunt 1007.5</code></td>
    </tr>
    <tr>
      <td><code>compare_u7_opamps.py</code></td>
      <td>Ejecuta la comparativa completa <code>AD845</code> vs <code>ADA4610</code> vs <code>ADA4625-1</code> y regenera la Figura 5.</td>
    </tr>
    <tr>
      <td><code>results/tabla_impedancia_reconstruida.csv</code><br/><code>results/adc_dump_{1,50,500}kHz.csv</code></td>
      <td>Datos num&eacute;ricos completos del barrido (14 frecuencias) y volcados temporales muestra a muestra de <code>V(DAC1)</code>, <code>V(DAC2)</code>, <code>V(ADC1)</code> y <code>V(ADC2)</code>.</td>
    </tr>
  </tbody>
</table>

<div class="callout avoid-break">
  <b>Conclusi&oacute;n global de la validaci&oacute;n:</b> el dise&ntilde;o anal&oacute;gico <code>AFE_ver06</code> (con la separaci&oacute;n <code>TZ</code>/<code>OUT</code> en <code>U5</code> ya aplicada) est&aacute; <b>t&eacute;cnicamente validado para pasar a fase de layout de PCB</b>. Cumple los objetivos de banda (1 kHz&ndash;1 MHz), precisi&oacute;n Kelvin de 4 puntas, m&aacute;rgenes de se&ntilde;al (&plusmn;1 V hacia Red Pitaya, &plusmn;9.09 V internos), presupuesto de potencia (&lt; 50% del DC-DC de 1 W) y compatibilidad futura pin-a-pin en <code>U7</code>.
</div>

<div class="page-footer">
  <span>Proyecto CIAICO &mdash; Analizador Port&aacute;til de Bioimpedancia EIS (Red Pitaya Gen 2 + Edge AI)</span>
  <span>Informe generado el {today_str} &bull; Esquem&aacute;tico: <code>AFE_ver06.kicad_sch</code></span>
</div>

</body>
</html>
"""
    OUT_HTML.write_text(html, encoding="utf-8")
    edge = find_edge()
    cmd = [
        str(edge),
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={OUT_PDF}",
        OUT_HTML.resolve().as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if res.returncode != 0 or not OUT_PDF.exists():
        raise RuntimeError(f"Error generando PDF (rc={res.returncode}): {res.stderr}")
    print(f"PDF regenerado correctamente: {OUT_PDF} ({OUT_PDF.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
