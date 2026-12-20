"""
Reconstrucción directa de impedancia Z = |Z| ∠θ desde un volcado de ADC1 y ADC2
===============================================================================
Acepta tanto:
  - Los archivos CSV generados en results/adc_dump_*kHz.csv
  - Un volcado exportado directamente desde la GUI de LTspice
    (Plot window -> File -> Export data as text -> V(adc1), V(adc2))

Uso:
  python reconstruct_from_csv.py results/adc_dump_50kHz.csv --freq 50000 --rshunt 1007.5
  python reconstruct_from_csv.py mi_export_ltspice.txt --freq 50000 --rshunt 1007.5
"""

import argparse
from pathlib import Path
import numpy as np


def load_adc_dump(path: Path):
    """Carga un CSV (con comas) o un TXT exportado de LTspice (tabulado)."""
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    header = lines[0]
    sep = "," if "," in header else None
    cols = [c.strip().lower() for c in (header.split(",") if sep == "," else header.split())]

    # Localizar columnas de tiempo, ADC1 y ADC2
    idx_t = 0
    idx_a1 = next(i for i, c in enumerate(cols) if "adc1" in c)
    idx_a2 = next(i for i, c in enumerate(cols) if "adc2" in c)

    t_list, v1_list, v2_list = [], [], []
    for ln in lines[1:]:
        ln = ln.strip()
        if not ln:
            continue
        parts = ln.split(",") if sep == "," else ln.split()
        t_list.append(float(parts[idx_t]))
        v1_list.append(float(parts[idx_a1]))
        v2_list.append(float(parts[idx_a2]))
    return np.array(t_list), np.array(v1_list), np.array(v2_list)


def extract_phasor_iq(t: np.ndarray, y: np.ndarray, freq_hz: float) -> complex:
    """Demodulación síncrona I/Q por mínimos cuadrados (válida para paso variable SPICE)."""
    w = 2.0 * np.pi * freq_hz
    t0 = t - t[0]
    A = np.column_stack([np.cos(w * t0), np.sin(w * t0), np.ones_like(t0)])
    a, b, _ = np.linalg.lstsq(A, y, rcond=None)[0]
    return complex(a, -b)


def main():
    p = argparse.ArgumentParser(description="Calcula Z(f) desde volcado de V(ADC1) y V(ADC2).")
    p.add_argument("dump_file", type=Path, help="Ruta al CSV o TXT exportado de LTspice.")
    p.add_argument("--freq", type=float, required=True, help="Frecuencia de excitación en Hz (ej. 50000).")
    p.add_argument("--rshunt", type=float, required=True, help="Resistencia shunt efectiva en Ohm (R_nom + R_on, ej. 1007.5).")
    p.add_argument("--gain-ina", type=float, default=1.0, help="Ganancia del AD8421 (por defecto 1.0).")
    args = p.parse_args()

    t, v1, v2 = load_adc_dump(args.dump_file)
    ph1 = extract_phasor_iq(t, v1, args.freq)
    ph2 = extract_phasor_iq(t, v2, args.freq)

    # Signo negativo por la polaridad inversora del TIA AD844 (corriente entrante en pin 2 -> TZ negativo)
    z = -(ph1 / ph2) * (args.rshunt / args.gain_ina)

    print(f"Archivo       : {args.dump_file}")
    print(f"Muestras      : {len(t)}  (ventana = {(t[-1]-t[0])*1e6:.2f} us)")
    print(f"V(ADC1) pico  : {abs(ph1):.5f} V   (fase = {np.degrees(np.angle(ph1)):+7.2f} deg)")
    print(f"V(ADC2) pico  : {abs(ph2):.5f} V   (fase = {np.degrees(np.angle(ph2)):+7.2f} deg)")
    print("-" * 56)
    print(f"|Z|           : {abs(z):.2f} Ohm")
    print(f"Fase ∠Z       : {np.degrees(np.angle(z)):+.2f} deg")
    print(f"Z = R + jX    : {z.real:.2f} {z.imag:+.2f}j Ohm")


if __name__ == "__main__":
    main()
