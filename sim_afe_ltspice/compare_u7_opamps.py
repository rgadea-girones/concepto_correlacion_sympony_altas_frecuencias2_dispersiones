"""
Comparativa directa en LTspice 26.2 de U7 en el AFE CIAICO ver06 (+/-5 V):
  - AD845     (en stock, NRND, Iq=10 mA, Vmin=+/-4.75 V)
  - ADA4610   (moderno en AFE_ver06, SOIC-8 sin EPAD, Iq=1.6 mA)
  - ADA4625-1 (moderno, SOIC-8 con EPAD, Iq=4.0 mA)
"""

import re
import subprocess
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from run_afe_validation import (
    BASE_DIR, RESULTS_DIR, RUN_DIR, CORE_CIR,
    find_ltspice, read_ltspice_raw, extract_phasor_iq,
    cole_impedance, choose_shunt_for_freq, effective_shunt,
)

OPAMPS = {
    "AD845 (stock, NRND)": {
        "lib": f'"{(BASE_DIR / "models" / "AD845_AFE.sub").resolve()}"',
        "model": "AD845_AFE",
        "color": "#d62728",
        "ls": "-",
        "iq_spec_mA": 10.0,
    },
    "ADA4610 (AFE_ver06)": {
        "lib": "ADA4610.lib",
        "model": "ADA4610",
        "color": "#1f77b4",
        "ls": "--",
        "iq_spec_mA": 1.6,
    },
    "ADA4625-1 (moderno)": {
        "lib": "ADA4625-1.lib",
        "model": "ADA4625-1",
        "color": "#2ca02c",
        "ls": "-.",
        "iq_spec_mA": 4.0,
    },
}


def run_variant_deck(ltspice_exe: Path, deck_name: str, opamp_cfg: dict, params: dict,
                     analysis_cmd: str, save_nodes: list):
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    cir_path = RUN_DIR / f"{deck_name}.cir"
    raw_path = RUN_DIR / f"{deck_name}.raw"

    core_txt = CORE_CIR.read_text(encoding="utf-8")
    core_txt = core_txt.replace("models/AD844_AFE.sub", f'"{(BASE_DIR / "models" / "AD844_AFE.sub").resolve()}"')
    core_txt = core_txt.replace("models/ADG4612_AFE.sub", f'"{(BASE_DIR / "models" / "ADG4612_AFE.sub").resolve()}"')
    # Sustituir libreria y subcircuito de U7
    core_txt = core_txt.replace(".lib models/AD845_AFE.sub", f".lib {opamp_cfg['lib']}")
    core_txt = core_txt.replace("XU7     u7_inp   u7_out  VP VN u7_out AD845_AFE",
                                f"XU7     u7_inp   u7_out  VP VN u7_out {opamp_cfg['model']}")

    for k, v in params.items():
        pat = re.compile(rf"^(\.param\s+{re.escape(k)}\s*=\s*).*$", re.MULTILINE)
        if pat.search(core_txt):
            core_txt = pat.sub(rf"\g<1>{v}", core_txt)

    save_line = ".save " + " ".join(save_nodes)
    for opt_line in [
        ".options plotwinsize=0 numdgt=7 trtol=7",
        ".options plotwinsize=0 numdgt=7 trtol=7 reltol=0.005 vntol=1e-4 abstol=1e-9",
    ]:
        deck = f"* {deck_name}\n{core_txt}\n{opt_line}\n{save_line}\n{analysis_cmd}\n.end\n"
        cir_path.write_text(deck, encoding="utf-8")
        try:
            res = subprocess.run([str(ltspice_exe), "-b", str(cir_path)], capture_output=True, text=True, timeout=25)
        except subprocess.TimeoutExpired:
            continue
        if res.returncode == 0 and raw_path.exists() and raw_path.stat().st_size > 0:
            return read_ltspice_raw(raw_path)
    raise RuntimeError(f"LTspice falló en {deck_name}")


def main():
    lt = find_ltspice()
    RON_SW = 7.5
    R_EXT, R_INT, C_MEM = 10000.0, 1500.0, 330e-12
    freqs = np.array([1e3, 10e3, 50e3, 200e3, 500e3, 1e6])
    z_th = cole_impedance(freqs, R_EXT, R_INT, C_MEM)

    ac_res = {}
    tran_res = {}
    pwr_res = {}
    fullscale_res = {}

    print("=== COMPARATIVA U7: AD845 vs ADA4610 vs ADA4625-1 (+/-5 V) ===")
    for label, cfg in OPAMPS.items():
        tag_safe = re.sub(r"[^A-Za-z0-9]+", "_", label).strip("_")
        # 1. AC 1 kHz - 20 MHz
        ac_p = {
            "V_AMP": 0.5, "USE_COLE": 0, "R_PURE": 1000.0,
            "R_FP": 500.0, "R_FN": 500.0, "R_SP": 1000.0, "R_SN": 1000.0,
            "SW_100": 0, "SW_500": 3.3, "SW_1K": 0, "SW_2K": 0,
            "RON_SW": RON_SW, "C_U8_OFF": 13e-12,
        }
        raw_ac = run_variant_deck(
            lt, f"cmp_ac_{tag_safe}", cfg, ac_p,
            ".ac dec 80 1k 20Meg",
            ["V(DAC1)", "V(u7_out)", "V(ADC1)", "V(ADC2)"],
        )
        f_ac = raw_ac["freq"]
        g_u7 = raw_ac["v(u7_out)"] / raw_ac["v(dac1)"]
        g_db = 20.0 * np.log10(np.abs(g_u7) / np.abs(g_u7[0]))
        ph_u7 = np.degrees(np.unwrap(np.angle(g_u7)))
        ph_u7 -= ph_u7[0]
        i1m = int(np.argmin(np.abs(f_ac - 1e6)))
        # -3 dB bandwidth
        idx_3db = np.where(g_db <= -3.0)[0]
        bw_mhz = f_ac[idx_3db[0]] / 1e6 if len(idx_3db) else 20.0
        ac_res[label] = (f_ac, g_db, ph_u7, float(np.max(g_db)), float(g_db[i1m]), float(ph_u7[i1m]), float(bw_mhz))

        # 2. Consumo en reposo / operación + plena escala +/-1 V en DAC1/DAC2 @ 50 kHz
        fs_p = {
            "F_EXC": 50e3, "V_AMP": 1.0, "USE_COLE": 1,
            "R_EXT": R_EXT, "R_INT": R_INT, "C_MEM": C_MEM,
            "R_FP": 500.0, "R_FN": 500.0, "R_SP": 1000.0, "R_SN": 1000.0,
            "SW_100": 0, "SW_500": 3.3, "SW_1K": 0, "SW_2K": 0,
            "RON_SW": RON_SW, "C_U8_OFF": 13e-12,
        }
        T50 = 1.0 / 50e3
        raw_fs = run_variant_deck(
            lt, f"cmp_fs_{tag_safe}", cfg, fs_p,
            f".tran 0 {13*T50:.9e} {8*T50:.9e} {T50/100:.9e}",
            ["V(DAC1)", "V(u7_out)", "V(ADC1)", "V(ADC2)", "I(VP)", "I(VN)"],
        )
        i_vp_mA = float(np.mean(np.abs(raw_fs["i(vp)"]))) * 1e3
        i_vn_mA = float(np.mean(np.abs(raw_fs["i(vn)"]))) * 1e3
        # Potencia total en +/-5 V y corriente estimada en +3.3 V (LDO desde +/-6V + DC-DC 75% efic.)
        p_afe_mw = 5.0 * (i_vp_mA + i_vn_mA)
        i_3v3_est_mA = (6.0 * (i_vp_mA + i_vn_mA)) / (3.3 * 0.75)
        pwr_res[label] = (i_vp_mA, i_vn_mA, p_afe_mw, i_3v3_est_mA)

        # THD aproximada de u7_out a +/-1.0 V pico @ 50 kHz
        t_fs = raw_fs["time"]
        u7_fs = raw_fs["v(u7_out)"]
        ph_fs = extract_phasor_iq(t_fs, u7_fs, 50e3)
        w = 2.0 * np.pi * 50e3
        t0 = t_fs - t_fs[0]
        fund = np.real(ph_fs * np.exp(1j * w * t0))
        resid_pct = float(np.sqrt(np.mean((u7_fs - fund) ** 2)) / np.sqrt(np.mean(fund ** 2)) * 100.0)
        fullscale_res[label] = (float(np.max(np.abs(u7_fs))), resid_pct)

        # 3. Precisión de impedancia .tran en 6 frecuencias (1 kHz - 1 MHz)
        err_mag_raw, err_ph_raw, err_mag_cal, err_ph_cal = [], [], [], []
        for idx, f in enumerate(freqs):
            sw_dict, r_nom, _ = choose_shunt_for_freq(f)
            r_eff = effective_shunt(r_nom, RON_SW)
            T = 1.0 / f
            cmd = f".tran 0 {13*T:.9e} {8*T:.9e} {T/100:.9e}"
            dp = {
                "F_EXC": f, "V_AMP": 0.5, "USE_COLE": 1,
                "R_EXT": R_EXT, "R_INT": R_INT, "C_MEM": C_MEM,
                "R_FP": 500.0, "R_FN": 500.0, "R_SP": 1000.0, "R_SN": 1000.0,
                "RON_SW": RON_SW, "C_U8_OFF": 13e-12, **sw_dict,
            }
            rd = run_variant_deck(lt, f"cmp_d_{tag_safe}_{idx}", cfg, dp, cmd, ["V(ADC1)", "V(ADC2)"])
            ph1_d = extract_phasor_iq(rd["time"], rd["v(adc1)"], f)
            ph2_d = extract_phasor_iq(rd["time"], rd["v(adc2)"], f)

            rp = dict(dp)
            rp.update({"USE_COLE": 0, "R_PURE": 1000.0, "R_FP": 1e-3, "R_FN": 1e-3, "R_SP": 1e-3, "R_SN": 1e-3})
            rr = run_variant_deck(lt, f"cmp_r_{tag_safe}_{idx}", cfg, rp, cmd, ["V(ADC1)", "V(ADC2)"])
            ph1_r = extract_phasor_iq(rr["time"], rr["v(adc1)"], f)
            ph2_r = extract_phasor_iq(rr["time"], rr["v(adc2)"], f)

            zr = -(ph1_d / ph2_d) * r_eff
            zc = 1000.0 * (ph1_d / ph2_d) / (ph1_r / ph2_r)
            err_mag_raw.append((abs(zr) / abs(z_th[idx]) - 1.0) * 100.0)
            err_ph_raw.append(np.degrees(np.angle(zr) - np.angle(z_th[idx])))
            err_mag_cal.append((abs(zc) / abs(z_th[idx]) - 1.0) * 100.0)
            err_ph_cal.append(np.degrees(np.angle(zc) - np.angle(z_th[idx])))

        tran_res[label] = (np.array(err_mag_raw), np.array(err_ph_raw), np.array(err_mag_cal), np.array(err_ph_cal))

        print(
            f"\n[{label}]\n"
            f"  AC U7: BW(-3dB)={bw_mhz:.2f} MHz | Peaking={ac_res[label][3]:+.2f} dB | @1MHz: {ac_res[label][4]:+.2f} dB, {ac_res[label][5]:+.2f} deg\n"
            f"  Consumo AFE total (+/-5V): I(+5V)={i_vp_mA:.2f} mA, I(-5V)={i_vn_mA:.2f} mA | P_AFE={p_afe_mw:.1f} mW | I_3.3V(E1 est)={i_3v3_est_mA:.1f} mA\n"
            f"  Plena escala V_DAC=+/-1.0 V @ 50kHz: Vpk(U7)={fullscale_res[label][0]:.4f} V | Distorsion resid={fullscale_res[label][1]:.4f}%\n"
            f"  Error Z(1MHz) cruda: {err_mag_raw[-1]:+.2f}%, {err_ph_raw[-1]:+.2f} deg | cal: {err_mag_cal[-1]:+.2f}%, {err_ph_cal[-1]:+.2f} deg"
        )

    # --- FIGURA 5: Comparativa 2x2 AD845 vs ADA4610 vs ADA4625-1 ---
    plt.rcParams.update({"font.size": 9.8, "axes.grid": True, "grid.alpha": 0.3, "figure.facecolor": "white"})
    fig, axes = plt.subplots(2, 2, figsize=(14, 8.2))
    fig.suptitle(
        "Comparativa en LTspice de U7 (Buffer Force+ a ±5 V): AD845 (stock) vs ADA4610 vs ADA4625-1",
        fontsize=13, fontweight="bold",
    )

    # Panel 1: Bode U7
    ax = axes[0, 0]
    ax.axvspan(1.0, 1000.0, color="#e8f5e9", alpha=0.45)
    for label, cfg in OPAMPS.items():
        f_ac, g_db, _, _, _, _, bw = ac_res[label]
        ax.semilogx(f_ac / 1e3, g_db, color=cfg["color"], ls=cfg["ls"], lw=2.0, label=f"{label} (BW={bw:.1f} MHz)")
    ax.axvline(1000.0, color="red", ls=":", lw=1.2)
    ax.set_title("Respuesta AC de la etapa U7 (V_u7 / V_DAC1)", fontweight="bold")
    ax.set_xlabel("Frecuencia (kHz)")
    ax.set_ylabel("Ganancia relativa (dB)")
    ax.set_ylim(-6, 3)
    ax.legend(loc="lower left", fontsize=8.4)

    # Panel 2: Error de módulo Z cruda (1 kHz - 1 MHz)
    ax = axes[0, 1]
    for label, cfg in OPAMPS.items():
        em_r, ep_r, em_c, ep_c = tran_res[label]
        ax.semilogx(freqs / 1e3, em_r, "o-", color=cfg["color"], ls=cfg["ls"], lw=1.8, ms=5.5, label=label)
    ax.axhline(0, color="k", lw=0.8)
    ax.set_title("Error en |Z| (cruda, 1 kHz – 1 MHz): prácticamente idéntico", fontweight="bold")
    ax.set_xlabel("Frecuencia (kHz)")
    ax.set_ylabel("Error |Z| (%)")
    ax.legend(loc="upper left", fontsize=8.4)

    # Panel 3: Consumo total del AFE en +5V y corriente estimada en +3.3V (conector E1)
    ax = axes[1, 0]
    names_short = ["AD845\n(stock, NRND)", "ADA4610\n(AFE_ver06)", "ADA4625-1\n(moderno)"]
    x = np.arange(len(names_short))
    i_rail = [pwr_res[k][0] for k in OPAMPS]
    i_e1 = [pwr_res[k][3] for k in OPAMPS]
    colors = [OPAMPS[k]["color"] for k in OPAMPS]
    bars = ax.bar(x - 0.18, i_rail, width=0.34, color=colors, alpha=0.9, edgecolor="black", label="Corriente por raíl ±5 V (mA)")
    bars2 = ax.bar(x + 0.18, i_e1, width=0.34, color=colors, alpha=0.45, edgecolor="black", hatch="//", label="Corriente est. en +3.3 V E1 (mA)")
    for b, v in zip(bars, i_rail):
        ax.text(b.get_x() + b.get_width()/2, v + 3, f"{v:.1f} mA", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    for b, v in zip(bars2, i_e1):
        ax.text(b.get_x() + b.get_width()/2, v + 3, f"{v:.0f} mA", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(names_short)
    ax.set_ylim(0, max(i_e1) * 1.22)
    ax.set_ylabel("Corriente (mA)")
    ax.set_title("Impacto en consumo real del AFE (±5 V y raíl +3.3 V E1)", fontweight="bold")
    ax.legend(loc="upper right", fontsize=8.2)

    # Panel 4: Margen de tensión mínima de alimentación y swing a ±5 V (datos datasheet)
    ax = axes[1, 1]
    vmin_margin = [5.0 - 4.75, 5.0 - 4.5, 5.0 - 2.5]  # Margen sobre V_min datasheet en ±5 V (AD845=4.75, ADA4610=4.5, ADA4625=2.5)
    swing_5v = [2.7, 4.8, 4.9]  # Swing salida típico a ±5 V (V pico)
    b1 = ax.bar(x - 0.18, vmin_margin, width=0.34, color="#ff7f0e", edgecolor="black", alpha=0.88, label="Margen sobre V_min a ±5 V (V)")
    b2 = ax.bar(x + 0.18, swing_5v, width=0.34, color="#1f77b4", edgecolor="black", alpha=0.88, label="Swing salida típico a ±5 V (±V)")
    for b, v in zip(b1, vmin_margin):
        ax.text(b.get_x() + b.get_width()/2, v + 0.1, f"{v:.2f} V", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    for b, v in zip(b2, swing_5v):
        ax.text(b.get_x() + b.get_width()/2, v + 0.1, f"±{v:.1f} V", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.axhline(1.0, color="red", ls="--", lw=1.2, label="Señal pico máx. Red Pitaya LV (±1.0 V)")
    ax.set_xticks(x)
    ax.set_xticklabels(names_short)
    ax.set_ylim(0, 5.8)
    ax.set_ylabel("Tensión (V)")
    ax.set_title("Margen operativo a ±5 V (V_min y swing de salida, datasheet)", fontweight="bold")
    ax.legend(loc="upper left", fontsize=8.0)

    fig.tight_layout(rect=[0, 0, 1, 0.93])
    out_png = RESULTS_DIR / "fig5_comparativa_U7_AD845_vs_ADA4610_vs_ADA4625.png"
    fig.savefig(out_png, dpi=300)
    plt.close(fig)
    print(f"\nGráfica comparativa guardada en: {out_png}")


if __name__ == "__main__":
    main()
