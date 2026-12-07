# 07.3 — Equilibrio electrostático

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
Para q distinto de cero, V_eq=Wd/q. En la malla 60N el máximo de equilibrio para cargas ordinarias no neutras fue 1740.891 V. Es una condición de deriva nula, no una trampa estable: no hay fuerza restauradora vertical y el movimiento browniano puede continuar. No se sustituye por cero una velocidad medida solo por ser pequeña.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**Paso 53I · Base 53H.** Auditoría del motor físico; no cambia las ecuaciones ni la interfaz. Las magnitudes internas están en SI; el voltaje efectivo tiene signo y el eje vertical positivo apunta hacia arriba.

## 1. Hipótesis

Gotas esféricas de radio constante; aire medio en reposo; placas paralelas ideales; campo uniforme; peso corregido por flotación; arrastre lineal de Stokes con Cunningham; régimen sobreamortiguado. La carga `n` es entera en unidades de `E` (carga elemental). La fuerza externa no depende de la altura dentro de la cámara. Los contactos se tratan según 06.7. No se incluyen fuerzas de imagen ni gradientes de campo cerca del orificio.

## 2. Ecuaciones y condiciones

(1) W = (4π/3) r³ (ρ_o − ρ_a) g.

(2) β = 6πηr/Cc.

(3) v_t = (n e V/d − W)/β.

(4) V_eq = W d/(n e), si n ≠ 0. Para n = 0 no hay solución, pues W > 0 en todos los escenarios admitidos. La polaridad debe tener el mismo signo que n. |V_eq| crece como r³ y d, y decrece como |n|. No depende de β ni de Cc, aunque la velocidad residual y la difusión sí dependen de ambos. El equilibrio exige campo activo y voltaje no nulo.

(5) v_t = n e (V − V_eq)/(β d). Para voltajes con la polaridad correcta, reducir la magnitud respecto a |V_eq| produce descenso; aumentarla produce ascenso.

## 3. Implementación exacta en 53H

`physics.py`: `weight(r, rho, air)` devuelve W; `drag(r, air)` devuelve β; `velocity(r, oil, n, voltage, air, gap)` calcula `(n * E * voltage / gap - weight(r, OILS[oil], air)) / drag(r, air)`. `Lab.voltage` devuelve `volts*sign` con el interruptor activo o 0 si está apagado. `Lab.change('volts', ...)` redondea y limita la magnitud a 0–2000 V; `sign` es ±1. `Lab.step()` utiliza `velocity(...)*DT` con DT = 1/120 s y añade ruido si `brown` está activo. No existe una condición especial de inmovilización: las gotas evolucionan con la misma ecuación a cualquier voltaje. No se añadieron funciones al motor para calcular o mostrar el voltaje ideal: los cálculos de esta ficha se emplean solo en las pruebas, no en las mediciones.

## 4. Resolución del voltaje y equilibrio observable

Si |V_eq| está dentro del intervalo, el entero más cercano deja un error máximo de 0.5 V. La cota de la rapidez residual es |n| e/(2βd). La resolución fina de 1 V se selecciona con Mayús; el incremento ordinario es 10 V (véase 07.2).

Aceite mineral (886 kg/m³), `STANDARD` (293.15 K, 101325 Pa, Allen–Raabe), d = 8 mm:

| r (µm) | V_eq para +1e (V) | +5e | +10e | +30e |
|---:|---:|---:|---:|---:|
| 0.52 | 255.177 | 51.035 | 25.518 | 8.506 |
| 0.74 | 735.406 | 147.081 | 73.541 | 24.514 |
| 0.96 | 1605.630 | 321.126 | 160.563 | 53.521 |

Los voltajes para cargas negativas tienen signo opuesto. En las esquinas de los intervalos de radio, temperatura, presión y separación, y para todos los aceites disponibles, el máximo |V_eq| para |n| = 1 es 1740.891 V (silicona, r = 0.96 µm, d = 8 mm, T = 313.15 K, p = 60000 Pa). Como W aumenta con r y d y disminuye con densidad del aire, esta cota cubre los estados ordinarios de nacimiento no neutros dentro del dominio. No implica que el equilibrio sea exacto con voltaje entero.

Ejemplo r = 0.74 µm, n = +5: V_eq = 147.08115367 V; ajustar 147 V produce v_t = −0.035526 µm/s, y una variación de 1 V cambia v_t en 0.437762 µm/s. El error por redondeo es menor que la resolución óptica por segundo (4.348 µm por píxel lógico), pero puede acumularse. No corresponde a un criterio implementado de clasificación de las gotas.

## 5. Estabilidad y ruido térmico

Con campo uniforme y carga fija, ∂(n e V/d − W)/∂y = 0. El equilibrio es indiferente en posición: una perturbación de altura no genera una fuerza restauradora. En el modelo inercial una perturbación de velocidad se amortigua con τ = m/β; la posición no regresa necesariamente a su valor original. Con ruido térmico, la posición difunde incluso si la deriva se anula.

(6) D = k_B T/β; Var[y(t) − y(0) − v_t t] = 2Dt antes de alcanzar fronteras, bajo condiciones constantes.

Para el ejemplo anterior D = 17.693782 µm²/s; la desviación estándar de cada componente es 5.949 µm tras 1 s y 18.812 µm tras 10 s. En diez segundos a 147 V la deriva prevista es −0.355 µm, considerablemente menor que la dispersión térmica. Estos valores describen difusión libre; las fronteras absorbentes modifican la estadística a tiempos largos. Ionización, cambios de voltaje y condiciones ambientales también modifican la deriva. No es una trampa electrostática.

## 6. Interpretación experimental

Si el radio se ha inferido de una caída libre, la condición de suspensión permite estimar q = Wd/V. La suspensión por sí sola no determina simultáneamente r y q. Una velocidad visualmente nula durante un intervalo corto no demuestra equilibrio exacto, por ruido, resolución de observación y cuantización del voltaje. No se añade un estimador de carga a partir de la suspensión; `charge_from_velocities()` sigue utilizando la caída libre y al menos dos voltajes distintos para ajustar la fuerza. Evitar mostrar n, r verdadero o V_eq calculado a partir de ellos en el modo de medición experimental sin referencia. El minijuego «Gota en equilibrio» queda para el bloque 13: su implementación interna no está disponible en la reconstrucción de fuentes auditada, aunque sus llamadas desde app.py sí están presentes.

## 7. Validación automatizada

`bench3d/test_electrostatic_equilibrium.py` contiene siete pruebas: balance continuo y sentido de la deriva (432 combinaciones); gotas neutras y polaridad incorrecta; alcanzabilidad en los extremos del dominio; cota de error por voltaje entero; independencia de la corrección de deslizamiento; ausencia de fuerza restauradora en `Lab.step()`; difusión en 1500 gotas durante un segundo cerca de la compensación, con tolerancias estadísticas explícitas. Las siete pasan. No son calibración del aparato real ni pruebas gráficas.
