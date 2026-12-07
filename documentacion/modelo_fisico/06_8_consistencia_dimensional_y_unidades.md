# 06.8 — Consistencia dimensional y unidades

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
El SI se conserva hasta la proyección óptica. PX=230000 px/m es una calibración lógica, no el DPI de pantalla; los cambios de tamaño de ventana no alteran la unidad física. El tiempo experimental es tick/120, independiente del tiempo real y del factor Clock. El presupuesto de incertidumbre nativo registra escala de píxel y estado browniano por tramo (09.6, 10.8).

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**Versión auditada:** 53E. **Versión de cierre:** 53F.  
**Archivos:** `physics.py`, `tracking.py`, `optical_details.py`, `simulation_clock.py`, `archive.py`, `app.py` y `bench3d/test_units.py`.

## 1. Convención de unidades

El motor utiliza números reales en SI (no una biblioteca de magnitudes con unidades). El eje físico y es positivo hacia arriba. La carga se representa mediante un entero n y q = ne; el reloj experimental usa ticks enteros. Las escalas gráficas y las unidades de entrada/salida no deben entrar en las fórmulas físicas sin conversión.

| Magnitud | Unidad interna | Conversión de presentación |
|---|---|---|
| Radio, posición, separación | m | r × 10⁶ en µm; posición o separación × 10³ en mm |
| Tiempo | tick/HZ en s | HZ = 120 s⁻¹, DT = 1/120 s |
| Velocidad | m/s | × 10⁶ en µm/s |
| Carga | C (n entero adimensional) | n en unidades de e |
| Tensión | V | sin conversión |
| Campo eléctrico | V/m | dividir entre 1000 para kV/m |
| Temperatura | K | °C + 273.15 para entrada en K |
| Presión | Pa | dividir entre 1000 para kPa |
| Densidad | kg/m³ | sin conversión |
| Viscosidad | Pa·s | × 10⁶ en µPa·s |
| Volumen | m³ | 1 pL = 10⁻¹⁵ m³ |
| Difusión | m²/s | × 10¹² en µm²/s |

Constantes: e = 1.602176634×10⁻¹⁹ C; k_B = 1.380649×10⁻²³ J/K; g = 9.80665 m/s² (convencional); R = 8.31446261815324 J/(mol·K); M_air = 0.02897 kg/mol (aproximación de aire seco). Densidades de aceite mineral 886, silicona 960, ricino 955 kg/m³. T entre 273.15 y 313.15 K, p entre 60 000 y 110 000 Pa, d entre 0.004 y 0.008 m. Referencia de viscosidad 1.81×10⁻⁵ Pa·s a 293.15 K. Los valores de referencia y las propiedades empíricas no equivalen a calibración de un aparato real.

## 2. Ecuaciones y auditoría dimensional

M, L, T, I, Θ, N_m denotan masa, longitud, tiempo, corriente, temperatura y cantidad de sustancia. V representa tensión; V_g es volumen. El código llama `E` a la carga elemental y `weight` al peso efectivo positivo.

| Expresión | Dimensión | Unidad |
|---|---|---|
| q = ne | IT | C |
| V_g = 4πr³/3 | L³ | m³ |
| ρ_a = p M_air/(R T_abs) | ML⁻³ | kg/m³ |
| η(T_abs) = η_ref (T_abs/T_ref)^(3/2)(T_ref+110.4 K)/(T_abs+110.4 K) | ML⁻¹T⁻¹ | Pa·s |
| λ(T_abs,p) (ecuación de 06.4) | L | m |
| Kn_r = λ/r; C_c(Kn_r) | 1 | adimensional |
| b/(pr), modelo histórico, b = 8.2×10⁻³ Pa·m | 1 | adimensional |
| β = 6πηr/C_c | MT⁻¹ | kg/s |
| W_eff = V_g(ρ_o−ρ_a)g | MLT⁻² | N |
| E_y = V/d | MLT⁻³I⁻¹ | V/m |
| F_e = qV/d | MLT⁻² | N |
| v_t = (F_e−W_eff)/β | LT⁻¹ | m/s |
| τ = ρ_o V_g/β | T | s |
| D = k_B T_abs/β | L²T⁻¹ | m²/s |
| σ = √(2D DT) | L | m |
| P_contacto = exp(−ab/(D DT)) | 1 | adimensional |
| r²C_c = −9ηv_0/[2(ρ_o−ρ_a)g] | L² | m² |
| q = d × pendiente de fuerza frente a tensión | IT | C |
| rate × DT (ionización) | 1 | adimensional |
| x_f = (V_1 x_1 + V_2 x_2)/(V_1+V_2) | L | m |

La corrección dimensional no garantiza por sí sola exactitud física. Los supuestos, validez empírica y métodos de integración se documentan en 06.1–06.7. Se conserva la corrección Cunningham histórica al recuperar las sesiones que la usan. El control de montaje impide modificar la separación después de iniciar una pulverización o registrar datos.

## 3. Calibración óptica y temporal

`PX = 230000` píxeles lógicos/m; `RIM = 229` píxeles lógicos. En `Lab.project`, u = round(PX x), v = round(PX (center − y)). En `Lab.observe`, x_obs = u/PX, y_obs = center − v/PX. Una división mayor de 0.20 mm equivale exactamente a 46 píxeles lógicos; una menor de 0.04 mm a 9.2 antes del redondeo. Radio de apertura 0.995652 mm; diámetro 1.991304 mm. La numeración es relativa a la retícula, no la altura absoluta de la cámara. Un píxel lógico equivale a 4.347826 µm; el error máximo de redondeo por eje es 2.173913 µm en aritmética ideal. Los píxeles del monitor y el tamaño de los sprites no son medidas físicas del radio. `depth`/`focus`, `light` y los parámetros de efectos visuales son controles normalizados, no longitudes ni unidades fotométricas calibradas.

El motor integra a 120 Hz, observa cada dos ticks y el rastreo registra cada 12 ticks (10 Hz). `segment_slopes` usa tiempos en segundos; su constante 120 coincide con HZ vigente. Cambiar HZ en el futuro exigiría revisar ese módulo y el formato histórico de sesiones. El reloj limita a 250 ms la recuperación por fotograma, como se documenta en 06.6.

## 4. Frontera de datos: Tracker y CSV

En 53E la importación usaba la unidad seleccionada incluso si la columna declaraba una unidad diferente. Ejemplo: interpretar y_mm como m multiplica la posición y la velocidad por 1000. 53F valida antes de registrar la lectura:

- `t`, `time`, `tiempo` sin unidad significan segundos; `t_s`, `t (s)` y equivalentes son válidos. Tiempo explícito distinto de segundos se rechaza con mensaje; no se convierte automáticamente.
- `y` sin unidad utiliza el selector de la interfaz (m, mm o µm). `y_m`, `y_mm`, `y_um`, `y_µm`, `y (mm)`, `y [μm]` y equivalentes declaran la unidad. Si no coincide con el selector, se rechaza la importación hasta corregirlo. No se infieren unidades de los números.
- Factores verticales 1, 10⁻³, 10⁻⁶ y orientación ±1. Se exige tiempo creciente; se conserva el modo relativo o absoluto y el recorte al tramo.
- Las exportaciones conservan su formato: `t_s`, `x_m`, `y_m`, `r_m`, `v_m_s`, `vx_m_s`, `vy_m_s`, `rms_m`, `q_C`, `placas_m`, `temperatura_K`, `presion_Pa`, `rho_aire_kg_m3`, `eta_Pa_s`. `V` es tensión aplicada con signo; `V_ajustado` es magnitud de la tensión seleccionada. `sesion.json` registra también Hz, px_logicos_m y el modelo Cunningham. Los campos de carga verdadera se reservan según las opciones de referencia existentes; la auditoría integral de exportaciones corresponde al bloque 11.

Ejemplo de equivalencia probado: una variación de −0.0002 m, −0.2 mm o −200 µm en 1 s se transforma en −2×10⁻⁴ m/s en los tres casos. Una cabecera contradictoria provoca `UserError`. La importación no puede verificar las unidades de un archivo con cabeceras genéricas ni corregir datos mal etiquetados por su origen.

**Actualización 53T:** se rechazan duplicados, datos inválidos y grupos ambiguos en vez de omitirlos; el recorte y la procedencia quedan documentados en [09.5](09_5_importacion_de_datos_de_tracker.md).

## 5. Pruebas y límites

`bench3d/test_units.py`: nueve pruebas específicas; presión/densidad/viscosidad, fuerza y velocidad SI, ida y vuelta de proyección, retícula, reloj y pendientes, importación equivalente m/mm/µm, signo y tiempo absoluto, rechazo de unidades incompatibles, metadatos de exportación. No se modifica `physics.py`, `tracking.py` ni la interfaz. La corrección es local a `archive.py`. Las fichas 06.1–06.8 constituyen la documentación técnica de referencia. No se ha realizado calibración experimental ni comprobación gráfica en Windows en esta auditoría. Las unidades de ionización, medición y almacenamiento se revisarán además en sus bloques específicos.
