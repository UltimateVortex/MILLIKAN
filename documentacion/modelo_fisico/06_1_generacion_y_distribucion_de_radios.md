# 06.1 — Generación y distribución de radios

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
`uniform_stop_v1` permanece como generador de radios: candidatos uniformes entre 0.52 y 0.96 µm; se detiene si un candidato supera el presupuesto disponible, sin reducir artificialmente su radio. La distribución de las gotas admitidas y visibles puede diferir de la distribución candidata. Las opciones uniforme, gaussiana y clásica en Ajustes se refieren a la carga inicial, no al radio. La admisión diferida no modifica el radio ni la carga asignados. Validación 60N: revisión de la implementación y de sus hipótesis, sin calibración externa del atomizador.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**Proyecto:** MILLIKAN · Modelo físico  
**Implementación de referencia:** 52F1  
**Identificador del algoritmo:** `uniform_stop_v1`  
**Estado:** auditoría computacional completada; calibración experimental del atomizador no realizada.

## 1. Objetivo y alcance

Generar gotas de aceite esféricas de tamaños adecuados para observar y medir su movimiento en el experimento de Millikan. Se representa la pulverización mediante un presupuesto finito de volumen y un muestreo estadístico de radios candidatos. No se resuelve la atomización hidrodinámica de la boquilla.

El motor utiliza el SI: las longitudes se guardan en metros, los tiempos en segundos (o ticks de 1/120 s) y los volúmenes en m³. El radio es una propiedad física de cada gota, distinta del tamaño aparente de su imagen en el ocular.

## 2. Hipótesis y parámetros

| Parámetro | Símbolo / identificador | Valor | Naturaleza |
|---|---|---|---|
| Radio mínimo candidato | a / `R_MIN` | 0.52 × 10⁻⁶ m | Límite fenomenológico |
| Radio máximo candidato | b / `R_MAX` | 0.96 × 10⁻⁶ m | Límite fenomenológico |
| Radio de referencia | `R_REF` | (a+b)/2 = 0.74 µm | Media de candidatos; referencia para ionización |
| Volumen máximo retenido | V_max | 60 × 10⁻¹⁵ m³ = 60 pL | Parámetro del bulbo simulado |
| Fracción de admisión | f | Uniforme entre 0.00032 y 0.00048 (0.032–0.048 %) | Fenomenológica, por pulverización |
| Frecuencia de integración | `HZ` | 120 Hz | Parámetro numérico |
| Tiempo de cebado inicial | `PRIME_TICKS` | 24 ticks = 0.20 s | Parámetro del bulbo |
| Tiempo nominal del recorrido |  | 0.95 s | Parámetro del bulbo |

Se supone geometría esférica, radio constante durante la vida de la gota, ausencia de evaporación y coalescencia, y una población observada limitada a la pequeña fracción de aceite que se admite en el modelo. Los radios no se ajustan mediante las mediciones de carga.

## 3. Distribución de candidatos

\[
r\sim\mathcal U(a,b),\qquad p(r)=\begin{cases}1/(b-a)&a\leq r\leq b,\\0&\text{en otro caso}.\end{cases}\tag{1}
\]

La densidad tiene unidades de m⁻¹. Para radios expresados en µm, su valor dentro del intervalo es 2.272727 µm⁻¹.

\[
\langle r\rangle=(a+b)/2=0.74\ \mu\mathrm m,\qquad
\sigma_r=(b-a)/\sqrt{12}=0.127017\ \mu\mathrm m.\tag{2}
\]

El diámetro físico es 2r, entre 1.04 y 1.92 µm. Las ecuaciones (1) y (2) describen **candidatos**, no garantizan una población admitida exactamente uniforme: la restricción de volumen introduce selección.

## 4. Presupuesto de aceite y control del bulbo

`Lab.press()` reinicia `dose`, `suction` y `compression` cuando comienza una nueva pulsación; si el bulbo no está cebado, activa el contador de cebado. En `Lab.step()`, una vez cebado y mientras está presionado, se actualizan:

\[
\Delta t=1/120\ \mathrm s,\quad c_{j+1}=\min(1,c_j+\Delta t/0.95\ \mathrm s),\quad \delta c=c_{j+1}-c_j,\tag{3}
\]
\[
s_j=\left(\frac{\delta c}{\Delta t/0.95\ \mathrm s}\right)^2,\qquad
V_{j+1}=\min(V_{\max},V_j+V_{\max}\delta c\sqrt{s_j}).\tag{4}
\]

Aquí c y s_j (`suction`) son adimensionales. La última fracción de recorrido puede tener una contribución inferior a la de un paso completo. El tiempo nominal desde un bulbo no cebado hasta la saturación de la compresión es aproximadamente 1.15 s (discretizado en ticks); un bulbo ya cebado no repite esa espera.

Al soltarlo (`Lab.release()`), se captura el volumen retenido y se reinician los acumuladores. Si no estaba presionado o no hubo compresión efectiva, la función retorna sin generar gotas. En una pulverización efectiva:

\[
V_B=fV_{\mathrm{retenido}},\quad V(r)=\frac{4\pi}{3}r^3,\quad V_{\min}=V(a).\tag{5}
\]

La fracción f se extrae una sola vez por descarga. El presupuesto restante empieza en V_B. Como ejemplo, para un volumen retenido de 60 pL y f = 0.0004, V_B = 2.4 × 10⁻¹⁷ m³ = 24 µm³. Los volúmenes de gotas de radios a, 0.74 µm y b son aproximadamente 0.589, 1.697 y 3.706 µm³, respectivamente.

## 5. Algoritmo implementado

Archivo `physics.py`, clase `Lab`, método `release(entry_delay=0)`. El fragmento siguiente reproduce la selección física del radio; se omite la construcción de los demás atributos, no la condición de admisión:

```python
budget = dose * self.rng.uniform(.00032, .00048)
available = budget
min_volume = 4 * math.pi * R_MIN**3 / 3
while available >= min_volume:
    r = self.rng.uniform(R_MIN, R_MAX)
    volume = 4 * math.pi * r**3 / 3
    if volume > available:
        break
    available -= volume
    # Construir y registrar la gota con el radio r sin modificar.
```

Secuencia: obtener presupuesto → comprobar volumen mínimo → extraer candidato → calcular volumen esférico → admitir si cabe, o terminar si no cabe → repetir. **No se recorta el radio, no se vuelve a muestrear tras un rechazo y no se transfiere el sobrante a la pulverización siguiente.**

Se garantiza, salvo redondeo de punto flotante:

\[
a\leq r_i\leq b,\qquad V_{\rm asignado}=\sum_i \frac{4\pi r_i^3}{3},\qquad
V_{\rm restante}=V_B-V_{\rm asignado}\geq 0.\tag{6}
\]

Si V_B < V_min, no se intenta extraer ningún candidato. Si V_min ≤ V_B < V(b), la primera extracción puede no caber. Esto explica por qué pulsaciones muy breves pueden generar cero gotas. No se impone un número fijo de gotas.

### Diferencia respecto a 52E7

Antes se utilizaba `min(r_candidato, (3*available/(4*math.pi))**(1/3))`: al agotar el presupuesto, el radio podía reducirse artificialmente. 52F1 sustituye esa regla por una parada al primer candidato que no cabe. La selección por presupuesto persiste, pero ningún radio admitido se deforma para aprovechar el sobrante.

## 6. Integración con el resto del simulador

Cada radio admitido se almacena como `Drop.r` en metros, tanto si la gota entra inmediatamente como si se serializa en `Lab.inlet` durante una transición cinematográfica. `Lab.admit_inlet()` recupera la gota sin remuestrear su radio; `_admit_drop()` registra el nacimiento. `Lab.spray_radius(i)` permite consultar el radio de una gota admitida o en tránsito. `app.py`, método `App.release()`, transmite algunos radios a la animación: la imagen no determina el radio físico.

El radio se utiliza posteriormente en el cálculo de la velocidad terminal, el arrastre, la corrección de deslizamiento, el movimiento browniano y las fuentes con escalado de área; esas implementaciones se documentarán en sus subbloques respectivos. `R_REF` también es referencia de escalado para ionización y corona. Cambiar los límites en el futuro implica revisar esas dependencias.

El generador es `random.Random(self.seed)`. La semilla se conserva y `Lab.snapshot()` guarda su estado junto con las gotas y los registros; `Lab.restore()` reconstruye los objetos con sus radios guardados. Reproducibilidad significa misma versión, semilla y secuencia de acciones y consumo de números aleatorios; no se garantiza reproducir la trayectoria de 52E7 con 52F1.

## 7. Trazabilidad de resultados

`Lab.log()` añade el tick y el tipo de evento. Una pulverización efectiva genera `pulverizacion` con:

| Campo | Significado | Unidad |
|---|---|---|
| `compression` | Compresión al soltar | 1 |
| `retained_m3` | Volumen retenido | m³ |
| `count` | Gotas generadas, incluidas las pendientes de admisión | 1 |
| `admitted_budget_m3` | Presupuesto de volumen | m³ |
| `allocated_m3` | Volumen asignado a gotas | m³ |
| `unused_budget_m3` | Presupuesto sin asignar | m³ |
| `radius_model` | `uniform_stop_v1` | texto |

Cada evento `gota` se registra al entrar en la cámara e incluye `id`, `oil`, `r_m`, `n`, `x_m`, `y_m`. En una admisión diferida, el tick de `gota` puede no coincidir con el de `pulverizacion`. Los campos anteriores pertenecen a los eventos del modelo; no se afirma que todos aparezcan automáticamente en cada exportación CSV.

## 8. Validación computacional

Pruebas específicas en `bench3d/test_radius_generation.py`, clase `TestRadiusGeneration`:

| Prueba | Qué comprueba |
|---|---|
| `test_budget_and_radius_range` | 60 semillas × 4 dosis; límites de radio, conservación de volumen y consistencia del registro, incluso con admisión diferida. |
| `test_candidate_is_not_resized_or_resampled` | Un candidato demasiado grande no se admite, reduce ni sustituye por otro. |
| `test_accepted_candidate_unchanged` | El candidato que cabe conserva su radio exacto. |
| `test_reproducible` | Igualdad de snapshots para dos laboratorios con igual semilla y acciones. |

Desde la raíz del proyecto:

```bash
python -m unittest bench3d.test_radius_generation -v
```

La suite de referencia 52F1 registró 151 pruebas en total, 150 correctas y una gráfica omitida. No equivale a una validación del atomizador real. La comprobación documental no modifica ni vuelve a calibrar el motor.

## 9. Limitaciones y decisión de modelado

- La distribución uniforme se conserva por ser sencilla, reproducible y cubrir el intervalo de trabajo elegido. No se deduce de una ley de atomización.
- Una lognormal truncada sería una alternativa plausible, pero su mediana, dispersión y límites requerirían calibración para atribuirles significado experimental. No se implementó.
- La restricción de presupuesto sesga potencialmente los radios admitidos, sobre todo en descargas pequeñas. El número de gotas y su distribución admitida no son estrictamente independientes de la dosis.
- El volumen retenido, la fracción de admisión y los tiempos del bulbo son fenomenológicos; no representan una medición del flujo real de aceite.
- Se omiten la distribución espacial y temporal real de tamaños a la salida del atomizador, evaporación, fragmentación, coalescencia y otros fenómenos de formación del aerosol.

Si se dispone de datos de radios medidos, se podrá comparar la distribución de candidatos y la de gotas observadas (teniendo en cuenta la selección por visibilidad y volumen), estimar parámetros y justificar una modificación.

## 10. Referencia de implementación y control de versiones

- `physics.py`: constantes `R_MIN`, `R_MAX`, `R_REF`; `Drop`, `Lab.press`, `Lab.step`, `Lab.release`, `Lab._admit_drop`, `Lab.admit_inlet`, `Lab.spray_radius`, `Lab.snapshot`, `Lab.restore`.
- `app.py`: `App.release`, transición entre pulverización y ocular.
- `bench3d/test_radius_generation.py`: pruebas de este subbloque.
- `CAMBIOS_PASO52F1.md`: justificación de la modificación.
- SHA-256 de `physics.py` en 52F1: `140c0c3a24ecc53c7926f5d6467e9ee7900f0953e232cceca3f22b002eac995f`.

Esta ficha describe el comportamiento de 52F1, no una especificación de todas las versiones futuras. Si se modifica el algoritmo, actualizar esta ficha, su identificador de referencia, las pruebas y el manifiesto del proyecto en el mismo parche.
