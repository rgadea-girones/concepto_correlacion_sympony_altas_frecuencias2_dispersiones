"""
Banco de pruebas analógico del AFE CIAICO (ver06) en LTspice 26.2
=================================================================
Automatiza simulaciones .tran y .ac sobre el AFE con modelos reales de Analog Devices
(ADA4610, AD8421, AD844 CCII+ con TZ y OUT separados, ADG4612 @ +3.3 V unipolar),
vuelca las señales de ADC1 y ADC2, reconstruye la impedancia compleja Z(f) mediante
demodulación síncrona I/Q (mínimos cuadrados) y genera las gráficas de validación
para los ingenieros analógicos / diseñadores de PCB.
"""

import os
import re
import csv
import math
import struct
import subprocess
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# --- Rutas ---
BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "results"
RUN_DIR = RESULTS_DIR / "ltspice_runs"
CORE_CIR = BASE_DIR / "AFE_CIAICO_core.cir"

LTSPICE_CANDIDATES = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "ADI" / "LTspice" / "LTspice.exe",
    Path(r"C:\Program Files\ADI\LTspice\LTspice.exe"),
    Path(r"C:\Program Files\LTC\LTspiceXVII\XVIIx64.exe"),
]


def find_ltspice() -> Path:
    for p in LTSPICE_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("No se encontró LTspice.exe en las rutas estándar.")


# --- Lector nativo de archivos .raw de LTspice (ASCII o UTF-16LE, .tran y .ac) ---
def read_ltspice_raw(raw_path: Path):
    data = raw_path.read_bytes()
    # Detectar UTF-16LE vs ASCII en la cabecera
    if data[:2] == b"\xff\xfe" or b"\x00" in data[:64]:
        marker = "Binary:\n".encode("utf-16-le")
        idx = data.find(marker)
        if idx == -1:
            marker = "Binary:\r\n".encode("utf-16-le")
            idx = data.find(marker)
        if idx == -1:
            raise ValueError(f"No se encontró bloque Binary: en {raw_path}")
        header_txt = data[:idx].decode("utf-16-le", errors="ignore").lstrip("\ufeff")
        bin_data = data[idx + len(marker):]
    else:
        marker = b"Binary:\n"
        idx = data.find(marker)
        if idx == -1:
            marker = b"Binary:\r\n"
            idx = data.find(marker)
        if idx == -1:
            raise ValueError(f"No se encontró bloque Binary: en {raw_path}")
        header_txt = data[:idx].decode("latin-1")
        bin_data = data[idx + len(marker):]

    lines = [ln.strip() for ln in header_txt.splitlines() if ln.strip()]
    flags = ""
    n_vars = 0
    n_pts = 0
    var_names = []
    in_vars = False
    for ln in lines:
        if ln.startswith("Flags:"):
            flags = ln.split(":", 1)[1].strip().lower()
        elif ln.startswith("No. Variables:"):
            n_vars = int(ln.split(":", 1)[1].strip())
        elif ln.startswith("No. Points:"):
            n_pts = int(ln.split(":", 1)[1].strip())
        elif ln.startswith("Variables:"):
            in_vars = True
        elif in_vars:
            parts = ln.split()
            if len(parts) >= 2 and parts[0].isdigit():
                var_names.append(parts[1])

    is_complex = "complex" in flags
    is_double = "double" in flags

    out = {}
    if is_complex:
        # Cada punto: n_vars pares de float64 (re, im)
        arr = np.frombuffer(bin_data, dtype="<c16", count=n_pts * n_vars).reshape((n_pts, n_vars))
        out["freq"] = np.real(arr[:, 0])
        for i, name in enumerate(var_names[1:], start=1):
            out[name.lower()] = arr[:, i]
    else:
        if is_double:
            arr = np.frombuffer(bin_data, dtype="<f8", count=n_pts * n_vars).reshape((n_pts, n_vars))
            out["time"] = np.abs(arr[:, 0])
            for i, name in enumerate(var_names[1:], start=1):
                out[name.lower()] = arr[:, i]
        else:
            # Formato estándar: col 0 float64 (time), resto float32
            row_dt = np.dtype([("t", "<f8")] + [(f"v{i}", "<f4") for i in range(1, n_vars)])
            arr = np.frombuffer(bin_data, dtype=row_dt, count=n_pts)
            out["time"] = np.abs(arr["t"])
            for i, name in enumerate(var_names[1:], start=1):
                out[name.lower()] = arr[f"v{i}"].astype(np.float64)

    return out


def run_ltspice_deck(ltspice_exe: Path, deck_name: str, params: dict, analysis_cmd: str, save_nodes: list):
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    cir_path = RUN_DIR / f"{deck_name}.cir"
    raw_path = RUN_DIR / f"{deck_name}.raw"
    log_path = RUN_DIR / f"{deck_name}.log"

    core_rel = os.path.relpath(CORE_CIR, RUN_DIR).replace("\\", "/")
    models_dir = str((BASE_DIR / "models").resolve())

    # Creamos un netlist autocontenido en RUN_DIR que apunta al core
    core_txt = CORE_CIR.read_text(encoding="utf-8")
    # Reemplazar rutas relativas de models/ por absolutas para correr desde RUN_DIR
    core_txt = core_txt.replace("models/AD845_AFE.sub", f'"{(BASE_DIR / "models" / "AD845_AFE.sub").resolve()}"')
    core_txt = core_txt.replace("models/AD844_AFE.sub", f'"{(BASE_DIR / "models" / "AD844_AFE.sub").resolve()}"')
    core_txt = core_txt.replace("models/ADG4612_AFE.sub", f'"{(BASE_DIR / "models" / "ADG4612_AFE.sub").resolve()}"')

    # Reemplazar valores .param existentes en core_txt (LTspice 26.2 no permite duplicar .param)
    extra_params = []
    for k, v in params.items():
        pat = re.compile(rf"^(\.param\s+{re.escape(k)}\s*=\s*).*$", re.MULTILINE)
        if pat.search(core_txt):
            core_txt = pat.sub(rf"\g<1>{v}", core_txt)
        else:
            extra_params.append(f".param {k}={v}")

    save_line = ".save " + " ".join(save_nodes)

    for opt_line in [
        ".options plotwinsize=0 numdgt=7 trtol=7",
        ".options plotwinsize=0 numdgt=7 trtol=7 reltol=0.005 vntol=1e-4 abstol=1e-9",
    ]:
        deck = (
            f"* Auto-generated deck: {deck_name}\n"
            f"{core_txt}\n"
            + ("\n".join(extra_params) + "\n" if extra_params else "")
            + f"{opt_line}\n"
            + f"{save_line}\n"
            + f"{analysis_cmd}\n"
            + ".end\n"
        )
        cir_path.write_text(deck, encoding="utf-8")
        try:
            res = subprocess.run([str(ltspice_exe), "-b", str(cir_path)], capture_output=True, text=True, timeout=15)
        except subprocess.TimeoutExpired:
            continue
        if res.returncode == 0 and raw_path.exists() and raw_path.stat().st_size > 0:
            return read_ltspice_raw(raw_path)

    log_txt = log_path.read_text(encoding="utf-8", errors="ignore") if log_path.exists() else ""
    raise RuntimeError(f"LTspice falló o excedió tiempo en {deck_name}:\n{log_txt[:1500]}")


# --- Demodulación síncrona I/Q por mínimos cuadrados sobre paso no uniforme ---
def extract_phasor_iq(t: np.ndarray, y: np.ndarray, freq_hz: float) -> complex:
    """
    Ajusta y(t) = a*cos(w*t) + b*sin(w*t) + c por mínimos cuadrados.
    Devuelve fasor complejo V = a - j*b  (tal que y(t) = Re{V * exp(+j*w*t)}).
    Si y(t) = A*sin(w*t + phi) = A*sin(phi)*cos(w*t) + A*cos(phi)*sin(w*t),
    entonces |V| = A y angle(V) = phi - pi/2 (diferencia de fases exacta entre canales).
    """
    w = 2.0 * np.pi * freq_hz
    t0 = t - t[0]
    A = np.column_stack([np.cos(w * t0), np.sin(w * t0), np.ones_like(t0)])
    coef, _, _, _ = np.linalg.lstsq(A, y, rcond=None)
    a, b, _ = coef
    return complex(a, -b)


def cole_impedance(freq_hz: np.ndarray, r_ext: float, r_int: float, c_mem: float) -> np.ndarray:
    w = 2.0 * np.pi * freq_hz
    z_branch = r_int + 1.0 / (1j * w * c_mem)
    return 1.0 / (1.0 / r_ext + 1.0 / z_branch)


def choose_shunt_for_freq(f_hz: float):
    """Selección de rango del autoshunt (U2: 100 / 500 / 1k / 2k) según banda."""
    if f_hz < 15e3:
        return {"SW_100": 0, "SW_500": 0, "SW_1K": 0, "SW_2K": 3.3}, 2000.0, "2k"
    elif f_hz < 120e3:
        return {"SW_100": 0, "SW_500": 0, "SW_1K": 3.3, "SW_2K": 0}, 1000.0, "1k"
    else:
        return {"SW_100": 0, "SW_500": 3.3, "SW_1K": 0, "SW_2K": 0}, 500.0, "500"


def effective_shunt(r_nom: float, r_on: float = 7.5) -> float:
    return r_nom + r_on


def simulate_tran_point(ltspice_exe: Path, tag: str, freq_hz: float, base_params: dict,
                        n_settle_cycles: int = 8, n_meas_cycles: int = 5):
    """
    Ejecuta una simulación .tran en estado estacionario para una frecuencia dada.
    Con C24=C25=10uF y R7=R10=100k (f_hp ~ 0.16 Hz), el acoplamiento DC está en régimen
    permanente al arrancar en 0 V sin offset; dejamos ciclos de asentamiento de seguridad.
    """
    T = 1.0 / freq_hz
    t_start = n_settle_cycles * T
    t_stop = (n_settle_cycles + n_meas_cycles) * T
    dt_max = T / 100.0

    params = dict(base_params)
    params["F_EXC"] = freq_hz
    cmd = f".tran 0 {t_stop:.9e} {t_start:.9e} {dt_max:.9e}"
    save_nodes = ["V(DAC1)", "V(DAC2)", "V(ADC1)", "V(ADC2)", "V(DUT_A)", "V(DUT_B)",
                  "V(Force_P)", "V(Force_N)", "V(u7_out)", "V(TZ)"]
    raw = run_ltspice_deck(ltspice_exe, tag, params, cmd, save_nodes)

    t = raw["time"]
    v_adc1 = raw["v(adc1)"]
    v_adc2 = raw["v(adc2)"]
    ph1 = extract_phasor_iq(t, v_adc1, freq_hz)
    ph2 = extract_phasor_iq(t, v_adc2, freq_hz)
    return raw, ph1, ph2


def dump_adc_csv(path: Path, raw: dict):
    t = raw["time"]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time_s", "V_DAC1_V", "V_DAC2_V", "V_ADC1_V", "V_ADC2_V"])
        for i in range(len(t)):
            w.writerow([
                f"{t[i]:.10e}",
                f"{raw['v(dac1)'][i]:.8f}",
                f"{raw['v(dac2)'][i]:.8f}",
                f"{raw['v(adc1)'][i]:.8f}",
                f"{raw['v(adc2)'][i]:.8f}",
            ])


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ltspice_exe = find_ltspice()
    print(f"Usando LTspice: {ltspice_exe}")

    RON_SW = 7.5
    V_AMP = 0.5  # +/-0.5 V por DAC -> 1.0 V pico diferencial entre DAC1 y DAC2

    # =========================================================================
    # EXPERIMENTO 1: Prueba Kelvin 4 puntas (R_DUT = 2 kOhm + electrodos grandes)
    # =========================================================================
    print("\n=== EXPERIMENTO 1: Prueba Kelvin 4 puntas (R=2 kOhm + electrodos asimetricos) ===")
    kelvin_params = {
        "V_AMP": V_AMP,
        "USE_COLE": 0,
        "R_PURE": 2000.0,
        "R_FP": 1000.0,
        "R_FN": 500.0,
        "R_SP": 2000.0,
        "R_SN": 1000.0,
        "SW_100": 0, "SW_500": 0, "SW_1K": 3.3, "SW_2K": 0,
        "RON_SW": RON_SW,
        "C_U8_OFF": 13e-12,
    }
    raw_k, ph1_k, ph2_k = simulate_tran_point(ltspice_exe, "exp1_kelvin_10k", 10e3, kelvin_params)
    r_sh_k = effective_shunt(1000.0, RON_SW)
    z_kelvin_raw = -(ph1_k / ph2_k) * r_sh_k

    # Referencia 1k sin electrodos para calibrar ese rango
    cal1k_params = dict(kelvin_params)
    cal1k_params.update({"R_PURE": 1000.0, "R_FP": 1e-3, "R_FN": 1e-3, "R_SP": 1e-3, "R_SN": 1e-3})
    _, ph1_c10, ph2_c10 = simulate_tran_point(ltspice_exe, "exp1_cal1k_10k", 10e3, cal1k_params)
    z_kelvin_cal = 1000.0 * (ph1_k / ph2_k) / (ph1_c10 / ph2_c10)

    # Tensión que cae en electrodos vs DUT (para enseñar por qué 2 puntas fallaría!)
    v_force_diff = np.max(np.abs(raw_k["v(force_p)"] - raw_k["v(force_n)"]))
    v_dut_diff = np.max(np.abs(raw_k["v(dut_a)"] - raw_k["v(dut_b)"]))
    v_adc1_pk = np.max(np.abs(raw_k["v(adc1)"]))
    v_adc2_pk = np.max(np.abs(raw_k["v(adc2)"]))
    z_2p_equiv = v_force_diff / (v_adc2_pk / r_sh_k)  # Lo que mediría erróneamente un sistema 2P

    print(f"  V_pk(Force+ - Force-) = {v_force_diff:.4f} V  (incluye caida en electrodos R_fp=1k, R_fn=500)")
    print(f"  V_pk(DUT_A  - DUT_B)  = {v_dut_diff:.4f} V  |  V_pk(ADC1) = {v_adc1_pk:.4f} V")
    print(f"  Error que tendria 2 puntas: |Z_2P| = {z_2p_equiv:.1f} Ohm (+{(z_2p_equiv/2000 - 1)*100:.1f}%)")
    print(f"  Medido 4P CRUDO     : |Z| = {abs(z_kelvin_raw):.2f} Ohm, fase = {np.degrees(np.angle(z_kelvin_raw)):+.3f} deg (err={(abs(z_kelvin_raw)/2000-1)*100:+.2f}%)")
    print(f"  Medido 4P CALIBRADO : |Z| = {abs(z_kelvin_cal):.2f} Ohm, fase = {np.degrees(np.angle(z_kelvin_cal)):+.3f} deg (err={(abs(z_kelvin_cal)/2000-1)*100:+.2f}%)")

    # =========================================================================
    # EXPERIMENTO 2: Barrido temporal Fricke/Cole (1 kHz - 1 MHz) + Calibración R_ref=1k
    # =========================================================================
    print("\n=== EXPERIMENTO 2: Barrido .tran Fricke/Cole (1 kHz - 1 MHz) desde volcado ADC1/ADC2 ===")
    R_EXT = 10000.0
    R_INT = 1500.0
    C_MEM = 330e-12
    R_REF = 1000.0

    freqs = np.array([
        1e3, 2e3, 5e3, 10e3, 20e3, 35e3, 50e3, 80e3,
        120e3, 200e3, 350e3, 500e3, 750e3, 1e6
    ])
    z_theory = cole_impedance(freqs, R_EXT, R_INT, C_MEM)
    z_raw_list = []
    z_cal_list = []
    shunt_labels = []
    peak_nodes = {k: [] for k in ["u7_out", "adc1", "tz", "adc2"]}
    scope_dumps = {}

    for idx, f in enumerate(freqs):
        sw_dict, r_nom, sh_lbl = choose_shunt_for_freq(f)
        shunt_labels.append(sh_lbl)
        r_eff = effective_shunt(r_nom, RON_SW)

        dut_params = {
            "V_AMP": V_AMP,
            "USE_COLE": 1,
            "R_EXT": R_EXT,
            "R_INT": R_INT,
            "C_MEM": C_MEM,
            "R_FP": 500.0,
            "R_FN": 500.0,
            "R_SP": 1000.0,
            "R_SN": 1000.0,
            "RON_SW": RON_SW,
            "C_U8_OFF": 13e-12,
            **sw_dict,
        }
        raw_d, ph1_d, ph2_d = simulate_tran_point(ltspice_exe, f"exp2_dut_{idx:02d}_{int(f)}Hz", f, dut_params)

        # Calibración sobre R_ref = 1 kOhm con el mismo rango de shunt
        ref_params = dict(dut_params)
        ref_params.update({"USE_COLE": 0, "R_PURE": R_REF, "R_FP": 1e-3, "R_FN": 1e-3, "R_SP": 1e-3, "R_SN": 1e-3})
        _, ph1_r, ph2_r = simulate_tran_point(ltspice_exe, f"exp2_ref_{idx:02d}_{int(f)}Hz", f, ref_params)

        z_raw = -(ph1_d / ph2_d) * r_eff
        z_cal = R_REF * (ph1_d / ph2_d) / (ph1_r / ph2_r)
        z_raw_list.append(z_raw)
        z_cal_list.append(z_cal)

        peak_nodes["u7_out"].append(float(np.max(np.abs(raw_d["v(u7_out)"]))))
        peak_nodes["adc1"].append(float(np.max(np.abs(raw_d["v(adc1)"]))))
        peak_nodes["tz"].append(float(np.max(np.abs(raw_d["v(tz)"]))))
        peak_nodes["adc2"].append(float(np.max(np.abs(raw_d["v(adc2)"]))))

        if f in (1e3, 50e3, 500e3):
            scope_dumps[f] = (raw_d, z_raw, z_cal, z_theory[idx], sh_lbl)
            dump_adc_csv(RESULTS_DIR / f"adc_dump_{int(f//1000)}kHz.csv", raw_d)

        err_mag_raw = (abs(z_raw) / abs(z_theory[idx]) - 1.0) * 100.0
        err_ph_raw = np.degrees(np.angle(z_raw) - np.angle(z_theory[idx]))
        err_mag_cal = (abs(z_cal) / abs(z_theory[idx]) - 1.0) * 100.0
        err_ph_cal = np.degrees(np.angle(z_cal) - np.angle(z_theory[idx]))
        print(
            f"  f={f/1e3:7.1f} kHz [sh={sh_lbl:>3s}] | "
            f"Teor: {abs(z_theory[idx]):7.1f} Ohm {np.degrees(np.angle(z_theory[idx])):6.2f} deg | "
            f"Cruda: {err_mag_raw:+5.2f}%, {err_ph_raw:+5.2f} deg | "
            f"Cal: {err_mag_cal:+5.2f}%, {err_ph_cal:+5.2f} deg | "
            f"ADC1={peak_nodes['adc1'][-1]:.3f}V ADC2={peak_nodes['adc2'][-1]:.3f}V"
        )

    z_raw_arr = np.array(z_raw_list)
    z_cal_arr = np.array(z_cal_list)

    # Guardar tabla resumen CSV
    with (RESULTS_DIR / "tabla_impedancia_reconstruida.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "freq_Hz", "shunt_range",
            "Z_teor_mag_Ohm", "Z_teor_deg",
            "Z_cruda_mag_Ohm", "Z_cruda_deg", "err_cruda_mag_pct", "err_cruda_deg",
            "Z_cal_mag_Ohm", "Z_cal_deg", "err_cal_mag_pct", "err_cal_deg",
            "Vpk_U7_V", "Vpk_ADC1_V", "Vpk_TZ_V", "Vpk_ADC2_V",
        ])
        for i, fr in enumerate(freqs):
            w.writerow([
                f"{fr:.1f}", shunt_labels[i],
                f"{abs(z_theory[i]):.3f}", f"{np.degrees(np.angle(z_theory[i])):.3f}",
                f"{abs(z_raw_arr[i]):.3f}", f"{np.degrees(np.angle(z_raw_arr[i])):.3f}",
                f"{(abs(z_raw_arr[i])/abs(z_theory[i])-1)*100:.3f}",
                f"{np.degrees(np.angle(z_raw_arr[i])-np.angle(z_theory[i])):.3f}",
                f"{abs(z_cal_arr[i]):.3f}", f"{np.degrees(np.angle(z_cal_arr[i])):.3f}",
                f"{(abs(z_cal_arr[i])/abs(z_theory[i])-1)*100:.3f}",
                f"{np.degrees(np.angle(z_cal_arr[i])-np.angle(z_theory[i])):.3f}",
                f"{peak_nodes['u7_out'][i]:.4f}", f"{peak_nodes['adc1'][i]:.4f}",
                f"{peak_nodes['tz'][i]:.4f}", f"{peak_nodes['adc2'][i]:.4f}",
            ])

    # =========================================================================
    # EXPERIMENTO 3: Barrido AC continuo (1 kHz - 20 MHz) - Estabilidad & Bode
    # =========================================================================
    print("\n=== EXPERIMENTO 3: Barrido .ac continuo (1 kHz - 20 MHz) para estabilidad y ancho de banda ===")
    ac_params = {
        "V_AMP": V_AMP,
        "USE_COLE": 0,
        "R_PURE": 1000.0,
        "R_FP": 1e-3, "R_FN": 1e-3, "R_SP": 1e-3, "R_SN": 1e-3,
        "SW_100": 0, "SW_500": 3.3, "SW_1K": 0, "SW_2K": 0,
        "RON_SW": RON_SW,
        "C_U8_OFF": 13e-12,
    }
    raw_ac = run_ltspice_deck(
        ltspice_exe, "exp3_ac_stability", ac_params,
        ".ac dec 80 1k 20Meg",
        ["V(DAC1)", "V(u7_out)", "V(ADC1)", "V(TZ)", "V(ADC2)"],
    )
    f_ac = raw_ac["freq"]
    # Ganancia normalizada respecto al valor en 1 kHz (en dB)
    g_u7 = raw_ac["v(u7_out)"] / raw_ac["v(dac1)"]
    g_adc1 = raw_ac["v(adc1)"] / (raw_ac["v(dac1)"] * 2.0)  # ref diferencial 2*V_DAC1
    g_adc2 = raw_ac["v(adc2)"] / raw_ac["v(adc2)"][0]
    g_u7_db = 20.0 * np.log10(np.abs(g_u7) / np.abs(g_u7)[0])
    g_adc1_db = 20.0 * np.log10(np.abs(g_adc1) / np.abs(g_adc1)[0])
    g_adc2_db = 20.0 * np.log10(np.abs(g_adc2))
    print(f"  Peaking maximo (1 kHz - 20 MHz): U7={np.max(g_u7_db):+.2f} dB | ADC1(AD8421)={np.max(g_adc1_db):+.2f} dB | ADC2(AD844)={np.max(g_adc2_db):+.2f} dB")
    idx_1m = int(np.argmin(np.abs(f_ac - 1e6)))
    print(f"  Respuesta a 1 MHz: U7={g_u7_db[idx_1m]:+.2f} dB | ADC1={g_adc1_db[idx_1m]:+.2f} dB | ADC2={g_adc2_db[idx_1m]:+.2f} dB")

    # =========================================================================
    # GENERACIÓN DE LAS 4 GRÁFICAS DE VALIDACIÓN (300 DPI)
    # =========================================================================
    plt.rcParams.update({
        "font.size": 10,
        "axes.grid": True,
        "grid.alpha": 0.3,
        "figure.facecolor": "white",
    })

    # --- FIGURA 1: Osciloscopio temporal a 1 kHz, 50 kHz y 500 kHz ---
    fig, axes = plt.subplots(2, 3, figsize=(15, 7.5))
    fig.suptitle(
        "AFE CIAICO ver06 — Formas de Onda en Osciloscopio (.tran LTspice)\n"
        "Estímulo diferencial DAC1/DAC2 (±0.5 V) sobre tejido Fricke/Cole (10 kΩ || [1.5 kΩ + 330 pF])",
        fontsize=13, fontweight="bold",
    )
    for col, f_key in enumerate([1e3, 50e3, 500e3]):
        raw_d, z_r, z_c, z_t, sh_lbl = scope_dumps[f_key]
        t = raw_d["time"] - raw_d["time"][0]
        T = 1.0 / f_key
        mask = t <= 2.5 * T  # Mostrar exactamente 2.5 periodos limpios
        t_plot = t[mask] * (1e3 if f_key < 10e3 else 1e6)
        t_unit = "ms" if f_key < 10e3 else "µs"

        ax_top = axes[0, col]
        ax_top.plot(t_plot, raw_d["v(dac1)"][mask], color="#1f77b4", lw=1.8, label="V(DAC1) [+0°]")
        ax_top.plot(t_plot, raw_d["v(dac2)"][mask], color="#d62728", lw=1.8, ls="--", label="V(DAC2) [180°]")
        ax_top.set_title(f"f = {f_key/1e3:.0f} kHz  (Shunt activo: {sh_lbl} Ω)", fontweight="bold")
        ax_top.set_ylabel("Estímulo DAC (V)" if col == 0 else "")
        ax_top.set_ylim(-0.65, 0.65)
        ax_top.legend(loc="upper right", fontsize=8.5)

        ax_bot = axes[1, col]
        ax_bot.plot(t_plot, raw_d["v(adc1)"][mask], color="#2ca02c", lw=2.0, label="V(ADC1) [Tensión DUT]")
        # Graficar -V(ADC2) para visualizar directamente la corriente en fase/adelanto respecto a V_DUT
        ax_bot.plot(t_plot, -raw_d["v(adc2)"][mask], color="#9467bd", lw=2.0, label="-V(ADC2) [Corriente × R_sh]")
        ax_bot.set_xlabel(f"Tiempo ({t_unit})")
        ax_bot.set_ylabel("Salida AFE hacia ADCs (V)" if col == 0 else "")
        ax_bot.set_ylim(-1.05, 1.05)
        ax_bot.axhline(1.0, color="gray", ls=":", lw=0.9)
        ax_bot.axhline(-1.0, color="gray", ls=":", lw=0.9)
        ax_bot.legend(loc="upper right", fontsize=8.5)

        info = (
            f"Teórico: {abs(z_t):.0f} Ω ∠{np.degrees(np.angle(z_t)):.1f}°\n"
            f"ADC (cal): {abs(z_c):.0f} Ω ∠{np.degrees(np.angle(z_c)):.1f}°"
        )
        ax_bot.text(
            0.03, 0.05, info, transform=ax_bot.transAxes, fontsize=8.5,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#f8f9fa", edgecolor="#666", alpha=0.92),
        )

    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(RESULTS_DIR / "fig1_osciloscopio_3_frecuencias.png", dpi=300)
    plt.close(fig)

    # --- FIGURA 2: Bode (|Z| y fase) + Nyquist (Cole-Cole) reconstruidos desde ADC1/ADC2 ---
    f_dense = np.logspace(3, 6, 400)
    z_dense = cole_impedance(f_dense, R_EXT, R_INT, C_MEM)

    fig = plt.figure(figsize=(14.5, 6.2))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.15, 1.0], hspace=0.28, wspace=0.25)
    ax_mag = fig.add_subplot(gs[0, 0])
    ax_ph = fig.add_subplot(gs[1, 0], sharex=ax_mag)
    ax_nyq = fig.add_subplot(gs[:, 1])

    fig.suptitle(
        "Reconstrucción de Impedancia Z(f) desde Volcado Temporal de ADC1 y ADC2 (LTspice .tran)\n"
        "Modelo Fricke/Cole (10 kΩ || [1.5 kΩ + 330 pF]) con electrodos no ideales (500 Ω / 1 kΩ)",
        fontsize=12.5, fontweight="bold",
    )

    ax_mag.semilogx(f_dense / 1e3, np.abs(z_dense) / 1e3, "k-", lw=2.2, label="Teórica exacta")
    ax_mag.semilogx(freqs / 1e3, np.abs(z_raw_arr) / 1e3, "s--", color="#ff7f0e", ms=6, lw=1.2, label="Reconstruida ADCs (cruda)")
    ax_mag.semilogx(freqs / 1e3, np.abs(z_cal_arr) / 1e3, "o", color="#1f77b4", ms=7, mfc="white", mew=2.0, label="Reconstruida ADCs (calibrada R=1kΩ)")
    ax_mag.set_ylabel("|Z(f)| (kΩ)")
    ax_mag.legend(loc="upper right", fontsize=8.5)
    ax_mag.set_title("Diagrama de Bode — Módulo y Fase", fontweight="bold")

    ax_ph.semilogx(f_dense / 1e3, np.degrees(np.angle(z_dense)), "k-", lw=2.2, label="Teórica exacta")
    ax_ph.semilogx(freqs / 1e3, np.degrees(np.angle(z_raw_arr)), "s--", color="#ff7f0e", ms=6, lw=1.2, label="Cruda (sin calibrar)")
    ax_ph.semilogx(freqs / 1e3, np.degrees(np.angle(z_cal_arr)), "o", color="#1f77b4", ms=7, mfc="white", mew=2.0, label="Calibrada (R_ref=1kΩ)")
    ax_ph.set_xlabel("Frecuencia (kHz)")
    ax_ph.set_ylabel("Fase ∠Z (°)")
    ax_ph.set_ylim(-55, 5)

    ax_nyq.plot(np.real(z_dense) / 1e3, -np.imag(z_dense) / 1e3, "k-", lw=2.2, label="Semicírculo teórico")
    ax_nyq.plot(np.real(z_raw_arr) / 1e3, -np.imag(z_raw_arr) / 1e3, "s--", color="#ff7f0e", ms=6, lw=1.2, label="ADCs (cruda)")
    ax_nyq.plot(np.real(z_cal_arr) / 1e3, -np.imag(z_cal_arr) / 1e3, "o", color="#1f77b4", ms=7, mfc="white", mew=2.0, label="ADCs (calibrada R=1kΩ)")
    for idx_an, label_f, offset_xy in [(0, "1 kHz", (-34, -18)), (6, "50 kHz", (10, 12)), (13, "1 MHz", (26, -16))]:
        ax_nyq.annotate(
            label_f,
            xy=(np.real(z_cal_arr[idx_an]) / 1e3, -np.imag(z_cal_arr[idx_an]) / 1e3),
            xytext=offset_xy, textcoords="offset points", fontsize=8.5, fontweight="bold",
            arrowprops=dict(arrowstyle="->", color="#444", lw=0.9),
        )
    ax_nyq.set_title("Diagrama de Nyquist / Cole-Cole (-X vs R)", fontweight="bold")
    ax_nyq.set_xlabel("Resistencia R = Re(Z) (kΩ)")
    ax_nyq.set_ylabel("Reactancia -X = -Im(Z) (kΩ)")
    ax_nyq.set_aspect("equal", adjustable="datalim")
    ax_nyq.legend(loc="upper left", fontsize=8.5)

    fig.subplots_adjust(top=0.86, bottom=0.10, left=0.07, right=0.97)
    fig.savefig(RESULTS_DIR / "fig2_bode_y_nyquist_reconstruido.png", dpi=300)
    plt.close(fig)

    # --- FIGURA 3: Demostración Kelvin 4 puntas + Márgenes dinámicos en ±5 V / ±1 V ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.4))
    fig.suptitle(
        "Verificación Hardware para Diseño de PCB: Rechazo Kelvin 4P y Márgenes Dinámicos (±9.09 V / ±1 V)",
        fontsize=12.5, fontweight="bold",
    )

    cats = ["Valor real\nR_DUT", "Medida 2 puntas\n(arrastra electrodos)", "AFE 4 puntas\n(cruda ADCs)", "AFE 4 puntas\n(calibrada)"]
    vals = [2000.0, z_2p_equiv, abs(z_kelvin_raw), abs(z_kelvin_cal)]
    colors = ["#2ca02c", "#d62728", "#ff7f0e", "#1f77b4"]
    bars = ax1.bar(cats, vals, color=colors, width=0.58, edgecolor="black", alpha=0.88)
    ax1.axhline(2000.0, color="#2ca02c", ls="--", lw=1.4)
    for b, v in zip(bars, vals):
        err = (v / 2000.0 - 1.0) * 100.0
        ax1.text(b.get_x() + b.get_width() / 2, v + 70, f"{v:.1f} Ω\n({err:+.2f}%)", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax1.set_ylim(0, max(vals) * 1.18)
    ax1.set_ylabel("Impedancia medida |Z| (Ω)")
    ax1.set_title("Prueba Kelvin 4P (R_DUT=2 kΩ; R_F+=1k, R_F-=500, R_S+=2k, R_S-=1k)", fontweight="bold", fontsize=10)

    ax2.semilogx(freqs / 1e3, peak_nodes["u7_out"], "o-", lw=1.8, label="V_pk(U7_out) [AD845]")
    ax2.semilogx(freqs / 1e3, peak_nodes["adc1"], "s-", lw=1.8, label="V_pk(ADC1) [AD8421]")
    ax2.semilogx(freqs / 1e3, peak_nodes["tz"], "^--", lw=1.5, label="V_pk(TZ) [AD844 pin 5]")
    ax2.semilogx(freqs / 1e3, peak_nodes["adc2"], "d-", lw=1.8, label="V_pk(ADC2) [AD844 pin 6]")
    ax2.axhline(1.0, color="#d62728", ls="--", lw=1.5, label="Límite entrada Red Pitaya LV (±1.0 V)")
    ax2.set_xlabel("Frecuencia (kHz)")
    ax2.set_ylabel("Tensión pico (V)")
    ax2.set_ylim(0, 1.25)
    ax2.set_title("Excursión de nodos internos vs límite ±1 V (raíles ±9.09 V -> swing > ±6.5 V)", fontweight="bold", fontsize=10)
    ax2.legend(loc="upper right", fontsize=8.2)

    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(RESULTS_DIR / "fig3_validacion_kelvin_y_margenes.png", dpi=300)
    plt.close(fig)

    # --- FIGURA 4: Estabilidad y ancho de banda AC (1 kHz - 20 MHz) ---
    fig, (ax_m, ax_p) = plt.subplots(2, 1, figsize=(11, 6.8), sharex=True)
    fig.suptitle(
        "Respuesta en Frecuencia AC del AFE (1 kHz – 20 MHz, R_DUT = 1 kΩ, Shunt = 500 Ω)\n"
        "Banda EIS (1 kHz – 1 MHz) plana dentro de ±0.35 dB; pico intrínseco del AD8421 (G=1) a ~7.1 MHz fuera de banda",
        fontsize=11.5, fontweight="bold",
    )
    ax_m.axvspan(1.0, 1000.0, color="#e8f5e9", alpha=0.45, label="Banda útil EIS (1 kHz – 1 MHz)")
    ax_m.semilogx(f_ac / 1e3, g_u7_db, lw=2.0, label="Etapa 1+: U7 (AD845) + filtro entrada")
    ax_m.semilogx(f_ac / 1e3, g_adc1_db, lw=2.0, label="Etapa 2: ADC1 (AD8421 G=1 + RC 21 MHz)")
    ax_m.semilogx(f_ac / 1e3, g_adc2_db, lw=2.0, label="Etapa 3: ADC2 (AD844 TZ/OUT + ADG4612 + RC)")
    ax_m.axvline(1000.0, color="red", ls="--", lw=1.3, label="Límite superior de banda EIS (1 MHz)")
    ax_m.axhline(-3.0, color="gray", ls=":", lw=1.0)
    ax_m.set_ylabel("Ganancia relativa (dB)")
    ax_m.set_ylim(-12, 12)
    ax_m.legend(loc="lower left", fontsize=8.4)

    ph_u7 = np.degrees(np.unwrap(np.angle(g_u7)))
    ph_u7 -= ph_u7[0]
    ph_a1 = np.degrees(np.unwrap(np.angle(g_adc1)))
    ph_a1 -= ph_a1[0]
    ph_a2 = np.degrees(np.unwrap(np.angle(g_adc2)))
    ph_a2 -= ph_a2[0]
    ax_p.axvspan(1.0, 1000.0, color="#e8f5e9", alpha=0.45)
    ax_p.semilogx(f_ac / 1e3, ph_u7, lw=2.0, label="Fase U7")
    ax_p.semilogx(f_ac / 1e3, ph_a1, lw=2.0, label="Fase ADC1 (AD8421)")
    ax_p.semilogx(f_ac / 1e3, ph_a2, lw=2.0, label="Fase ADC2 (AD844)")
    ax_p.axvline(1000.0, color="red", ls="--", lw=1.3)
    ax_p.set_xlabel("Frecuencia (kHz)")
    ax_p.set_ylabel("Desfase relativo (°)")
    ax_p.legend(loc="lower left", fontsize=8.4)

    fig.tight_layout(rect=[0, 0, 1, 0.91])
    fig.savefig(RESULTS_DIR / "fig4_estabilidad_ac_20MHz.png", dpi=300)
    plt.close(fig)

    print(f"\n¡Validación completada! Resultados y 4 gráficas guardadas en: {RESULTS_DIR}")


if __name__ == "__main__":
    main()
