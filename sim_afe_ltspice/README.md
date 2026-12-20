# Banco de Pruebas Analógico SPICE — AFE CIAICO (`ver06`)

Validación exclusivamente analógica en **LTspice 26.2** del *Analog Front-End* (AFE) de 4 puntas Kelvin, alineada 1:1 con `AFE_ver06.kicad_sch` (alimentación **$\pm 9.09\text{ V}$** desde `LT3045`/`LT3094` con `R1 = R2 = 90.9 kΩ` y `U7 = AD845` en stock, 100 % pin-a-pin compatible con `ADA4610-1`), pensada para revisión con ingenieros analógicos y diseñadores de PCB.

---

## 1. Arquitectura simulada

- **Estímulo diferencial en contrafase (`DAC1` / `DAC2`):** dos fuentes senoidales de $\pm 0.5\text{ V}$ pico ($1\text{ V}$ diferencial) con impedancia de salida de $50\ \Omega$ (modo LV de Red Pitaya Gen 2).
- **Filtros RC coaxiales (4 celdas):** `49.9 Ω + 150 pF` ($f_c \approx 21.2\text{ MHz}$) en `DAC1`, `DAC2`, `ADC1` y `ADC2`.
- **Bloqueo DC y polarización:** `C24 = C25 = 10 µF`, `R7 = R10 = 100 kΩ`, `R8 = R9 = 100 MΩ`.
- **Integrados:**
  - `U7 = AD845` (`models/AD845_AFE.sub`, en stock; 100 % pin-a-pin intercambiable en SOIC-8 estándar con el `ADA4610-1` incluido nativamente en LTspice): seguidor de tensión en `Force+`.
  - `U6 = AD8421` (*macromodelo oficial de Analog Devices incluido en LTspice 26.2*): amplificador de instrumentación ($G = 1$, `REF = GND`) hacia `ADC1`.
  - `U5 = AD844` (`models/AD844_AFE.sub`, macromodelo CCII+ fiel al datasheet): `Force-` en pin 2 (`-IN`, $50\ \Omega$), `DAC2` en pin 3 (`+IN`), **pin 5 (`TZ`) separado del pin 6 (`OUT`)** tal como se corrigió en `AFE_ver06.kicad_sch`.
  - `U2 = ADG4612BRUZ` (`models/ADG4612_AFE.sub`, fiel al datasheet a $+3.3\text{ V}$ unipolar con capacidad de señal negativa hasta $-5.5\text{ V}$, $R_{\text{on}} \approx 7.5\ \Omega$, $C_{\text{OFF}} = 13\text{ pF}$, $C_{\text{ON}} = 50\text{ pF}$) sobre banco shunt `100 / 500 / 1k / 2k Ω`.
- **Cargas ADC:** `1 MΩ || 10 pF` en `ADC1` y `ADC2` (Red Pitaya Gen 2 modo LV).

---

## 2. Cómo abrir y usar este paquete

### A. Revisión visual interactiva en LTspice (para colegas analógicos)
1. Abrir **`AFE_CIAICO_ver06_testbench.asc`** con doble clic en LTspice 26.2.
2. Pulsar **Run** (`Alt+R`). El archivo `.plt` adjunto muestra automáticamente `V(DAC1)`, `V(DAC2)`, `V(ADC1)` y `V(ADC2)`.
3. Para cambiar frecuencia, carga o rango de shunt, editar la directiva `.param` en la parte superior del esquemático.
4. Para ver el diagrama de Bode completo (`1 kHz – 20 MHz`), comentar `.tran` y descomentar `.ac dec 50 1k 20Meg`.

### B. Reconstrucción de impedancia desde cualquier volcado de `ADC1` y `ADC2`
Desde LTspice (*Plot window → File → Export data as text*, seleccionando `V(adc1)` y `V(adc2)`) o usando los volcados CSV ya generados en `results/adc_dump_*kHz.csv`:

```powershell
python reconstruct_from_csv.py results\adc_dump_50kHz.csv --freq 50000 --rshunt 1007.5
```

### C. Relanzar toda la batería de validación y regenerar las 4 gráficas
```powershell
python run_afe_validation.py
```

---

## 3. Resultados principales de validación (`results/`)

1. **Rechazo de electrodos Kelvin de 4 puntas (`fig3_validacion_kelvin_y_margenes.png`):**
   - Carga: $R_{\text{DUT}} = 2000\ \Omega$ con electrodos grandes y asimétricos ($R_{F+}=1\text{ k}\Omega$, $R_{F-}=500\ \Omega$, $R_{S+}=2\text{ k}\Omega$, $R_{S-}=1\text{ k}\Omega$) a $10\text{ kHz}$.
   - Una medida a 2 puntas daría **$3501.7\ \Omega$ ($+75.1\ \%$ de error)**.
   - El AFE de 4 puntas recupera **$2000.9\ \Omega\ \angle +0.15^\circ$ ($+0.05\ \%$)** en crudo y **$1999.8\ \Omega\ \angle -0.17^\circ$ ($-0.01\ \%$)** tras calibrar con $R_{\text{ref}} = 1\text{ k}\Omega$.

2. **Barrido temporal `.tran` ($1\text{ kHz} – 1\text{ MHz}$) sobre modelo de tejido Fricke/Cole (`fig1` y `fig2`):**
   - Modelo: $10\text{ k}\Omega \parallel (1.5\text{ k}\Omega + 330\text{ pF})$ ($f_c \approx 42\text{ kHz}$) con electrodos no ideales ($500\ \Omega$ / $1\text{ k}\Omega$) y *autoshunt* activo (`2k` / `1k` / `500 Ω`).
   - En osciloscopio (`fig1`) se aprecia a simple vista: en fase a $1\text{ kHz}$, desfase capacitivo de $\approx -41^\circ$ a $50\text{ kHz}$ y aumento de corriente / cierre de fase a $500\text{ kHz}$.
   - El diagrama de Bode y el semicírculo de Nyquist (`fig2`) reconstruidos desde `ADC1` y `ADC2` coinciden con la curva teórica en toda la banda; en $500\text{ kHz} – 1\text{ MHz}$ se observa con transparencia el efecto real del polo de contacto $R_S \cdot (C_{\text{OFF,U8}} + C_{\text{in,INA}})$ ($\sim 16\text{ pF} \times 1\text{ k}\Omega$), que el software compensa mediante *de-embedding* $F_v(\omega)$ (y que se puede reducir sustituyendo `U8` por un switch de baja capacidad como `ADG1212` de $\sim 2.5\text{ pF}$ si se desea).

3. **Márgenes dinámicos y respuesta AC hasta $20\text{ MHz}$ (`fig3` y `fig4`):**
   - Todos los nodos internos (`U7_out`, `ADC1`, `TZ`, `ADC2`) permanecen por debajo de $0.91\text{ V}$ pico (dentro de los $\pm 1\text{ V}$ de la Red Pitaya y con amplísimo margen frente al swing útil $> \pm 6.5\text{ V}$ en raíles de $\pm 9.09\text{ V}$).
   - En la banda útil EIS ($1\text{ kHz} – 1\text{ MHz}$), las 3 etapas son planas dentro de **$\pm 0.45\text{ dB}$** (`U7: -0.01 dB`, `ADC1: +0.23 dB`, `ADC2: -0.44 dB`).
   - Fuera de banda ($\sim 7.1\text{ MHz}$), el `AD8421` a $G=1$ presenta su pico intrínseco de hoja de datos (no afecta al rango de medida $\le 1\text{ MHz}$, aunque conviene mantener el plano `GND` limpio y un buen desacoplo en los pines de alimentación de `U6` en la PCB).
   - La comparativa `AD845` vs `ADA4610-1` vs `ADA4625-1` (consumo, márgenes y precisión) puede relanzarse en cualquier momento con `python compare_u7_opamps.py` (ver `fig5_comparativa_U7_AD845_vs_ADA4610_vs_ADA4625.png`).
