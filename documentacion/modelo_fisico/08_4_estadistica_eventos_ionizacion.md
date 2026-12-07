# 08.4 — Estadística de los eventos de ionización

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
Rayos X y UV usan esperas exponenciales y permiten varios eventos en un tick; las posiciones se integran por subintervalos de carga constante. El evento de contacto puede preceder al salto. Corona es un pulso discreto, no otro proceso Poisson. En 60P los seis ensayos (9000 gotas) satisficieron el criterio de cinco errores estándar; discrepancia máxima 2.761. No se valida una fuente física externa.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**Versión:** 53N, sobre 53M; parámetros vigentes desde 54K. **Archivos:** `physics.py`, `archive.py`, `bench3d/test_poisson_ionization.py` y pruebas 08.1/08.2 actualizadas.

## 1. Hipótesis y parámetros

Las fuentes continuas X y UV generan saltos unitarios de carga de una gota viva mediante un proceso de Poisson homogéneo durante cada intervalo de exposición a condiciones constantes. No es un modelo microscópico de radiación ni una calibración experimental. Tasas de referencia: X 0.38 s⁻¹, UV 0.12 s⁻¹; escalamiento fijo o (r/R_REF)², R_REF=0.74 µm. Probabilidad condicional de signo positivo a=0.5 (X) o 0.9 (UV). El radio no cambia al ionizar. Corona, Ultima y Magical no usan este reloj de saltos continuos. Paso global DT=1/120 s. El tiempo de las cinemáticas que congelan el experimento no cuenta como exposición.

## 2. Modelo estadístico

Para λ constante, J(t)~Poisson(λt), P(J=k)=exp(−λt)(λt)^k/k!, E[J]=Var(J)=λt, P(J≥1)=1−exp(−λt). Las esperas son exponenciales, P(W>w)=exp(−λw), E[W]=1/λ. La propiedad de falta de memoria permite volver a sortear una espera al iniciar cada tick; no se requiere guardar una cola ni una espera residual. Las tasas pueden cambiar en los límites de tick por controles de usuario. Estas fórmulas corresponden a exposición sin absorción durante el intervalo completo; no son la distribución de una población seleccionada por supervivencia.

Por marcación independiente, J+ y J− son Poisson independientes con medias aλt y (1−a)λt. La variación Δn=J+−J− sigue una distribución de Skellam, con media (2a−1)λt y varianza λt. Por tanto E[Δq]=e(2a−1)λt y Var(Δq)=e²λt. Con los valores predeterminados, X tiene deriva cero y UV positiva; el usuario puede modificar ambas. La carga de nacimiento n0 no se altera. No se modela saturación ni dependencia del estado previo.

Antes de 53N, el número de saltos por tick era Bernoulli con p=λDT. El modelo mantenía la media correcta pero excluía saltos múltiples y colocaba el salto antes del desplazamiento completo. Con Poisson, P(J≥2)=1−(1+λDT)exp(−λDT). Para X a r=0.96 µm es aproximadamente 1.415×10⁻⁵ por tick; la diferencia es pequeña pero el tratamiento temporal es más consistente.

## 3. Algoritmo implementado

`Lab.step()` conserva su tick global y la observación a 60 Hz. Para una gota viva sin fuente continua se llama `advance_drop(d,DT,0.)`. Si la fuente está activa, `advance_ionizing(d)`:

1. Obtiene λ mediante `ion_rate(d)` y define `elapsed=0`.
2. Extrae `wait=rng.expovariate(rate)` (s).
3. Integra la gota con su carga actual durante el menor de la espera y el tiempo restante. Si toca una placa, registra el primer contacto, la elimina y cancela los saltos futuros de ese tick.
4. Si la espera es menor que el tiempo restante y la gota sobrevive, aplica `set_charge` con el signo correspondiente, registra `ion_t_s` y `ion_model='poisson_v1'` e incrementa `epoch`.
5. Repite hasta completar DT. Pueden ocurrir varios eventos en un tick. El caso extremo de espera cero se comprueba también contra la frontera. El evento exactamente en el límite derecho queda fuera del tick (probabilidad nula en el modelo continuo).

Para cada subintervalo h, el desplazamiento libre es Δx=√(2Dh)Zx, Δy=v(n)h+√(2Dh)Zy. Las gaussianas son independientes y D=kBT/β. `plate_hit` recibe varianza 2Dh, no la del tick completo. El tiempo de impacto es (tick−1)DT+elapsed+fh, donde f es la fracción de primer contacto. Los depósitos conservan el mismo criterio de agrupación y volumen del 53E. La separación de lecturas/segmentos mediante `set_charge` se conserva; no se fabrican muestras ópticas en los subpasos. La revisión de toda la estimación de carga queda para 08.5 y bloques 09/10.

## 4. Persistencia y exportaciones

`tick` conserva la convención de fin de paso. `ion_t_s` (s) es el instante físico simulado dentro de ese paso y `ion_model` identifica el nuevo modelo. Los eventos de contacto conservan `impact_t_s`. Los eventos dentro de un tick se insertan por gota, no necesariamente en orden temporal global; para reconstrucción cronológica se debe ordenar por tiempo subpaso cuando esté disponible. En `eventos.csv` y `eventos_captura.csv`, `t_s` sigue siendo tick/HZ por compatibilidad; los campos de tiempo subpaso están en `datos_json`. El modo sin referencia sigue suprimiendo n y dn. `sesion.json` añade `modelo_ionizacion_vigente` (no implica que todo el historial de una sesión migrada se haya generado con dicho modelo). Las sesiones anteriores conservan sus eventos y pasan a Poisson para su evolución futura; no se pretende reproducir la secuencia de Bernoulli anterior. Guardar y restaurar con 53N reproduce la secuencia del RNG. No se agrega un selector de modelo ni se cambia la interfaz.

## 5. Validación ejecutada

Ocho pruebas nuevas: saltos múltiples y deriva por tramos; contacto antes y después del evento; fuente OFF sin consumo de RNG (sin Browniano); momentos y tiempos del proceso Poisson; restauración reproducible; privacidad de referencia en exportación; difusión de subpasos. Las pruebas históricas X/UV se actualizan a la predicción de Poisson. Ensayo sintético acelerado: semilla 53, 10000 gotas, λ=120 s⁻¹ temporalmente inyectada solo en prueba, un tick, campo/ruido apagados. Resultado: 10181 saltos, media 1.0181 y varianza poblacional 1.01557239 (teoría 1); 3597 sin salto (35.97%, teoría 36.79%), 2697 con dos o más (26.97%, teoría 26.42%); media de tiempos normalizados 0.499528 (teoría 0.5).

Ensayos a tasas ordinarias: X, semilla 5311, 3000 gotas, 1 s: 1168 saltos (1140 esperados), 598 positivos, 2027 sin salto, varianza neta 0.387246 e² (teoría 0.38). UV, semilla 5312, 6000 gotas, 2 s: 1475 saltos (1440 esperados), 1328 positivos, 4687 sin salto, media +0.196833e y varianza 0.241423 e² (teoría +0.192e y 0.24 e²).

## 6. Limitaciones

Tasas y signos fenomenológicos; no hay saturación, dependencia de la carga anterior, transporte de iones, dosimetría ni calibración de la lámpara. Se conserva la aproximación sobreamortiguada, incluso tras un salto de carga; la escala de relajación es de microsegundos. Cerca de placas se mantiene la aproximación de frontera aislada del puente browniano. Se comparte RNG con otros fenómenos. Las entradas y observaciones mantienen su resolución por tick/fotograma; no se interpretan los tiempos internos como mediciones ópticas de alta frecuencia. Verificación gráfica y rendimiento en Windows pendientes. No se modifican tasas, efectos gráficos ni frecuencias de muestreo.

## Actualización de parámetros (54K)

Cada fuente dispone de su propia tasa λ₀ (0–2 Hz), probabilidad a de signo positivo (0–1 en el motor) y escalamiento fijo o por área. `Lab.ion_parameters(kind)` resuelve valores heredados o personalizados. La tasa cero produce avance sin ionización. El algoritmo de esperas, la subdivisión de ticks y las ecuaciones estadísticas permanecen vigentes; los ensayos históricos conservan los parámetros utilizados. La frecuencia visual del borde no es una tasa física.
