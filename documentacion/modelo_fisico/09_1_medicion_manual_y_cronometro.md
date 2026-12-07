# 09.1 — Medición manual y cronómetro

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
La duración mínima es 0.25 s; el cronómetro utiliza ticks físicos. Clock Up/Down congela la lectura y el cronómetro durante la técnica y conserva los extremos. El modo General ponderado utiliza el presupuesto por extremos de 09.6, cuando existe procedencia nativa suficiente y Browniano está activo. El cambio de carga en el tick de inicio se distingue por época (08.5).

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**Versión:** 53P. **Base:** 53O. Archivos: `physics.py` (`Lab.project`, `observe`, `select`, `begin`, `finish`, `add_reading`, `regress`), `app.py` (`App.act`, `instrument`, reloj experimental), `simulation_clock.py`, `optical_details.py`, `archive.py`. Pruebas nuevas: `bench3d/test_manual_measurement.py`.

## 1. Procedimiento

En el ocular seleccionar una gota luminosa y distinguible con el ratón. Pulsar M (Por extremos), observar el movimiento y pulsar M (Cerrar extremos). Repetir a distintos voltajes manteniendo la identidad de la gota y, para las fuerzas eléctricas, su época de carga. La selección se realiza sobre las posiciones visibles con tolerancia de 19 píxeles lógicos en `App.act`; no equivale a una medida del radio. No se requiere marcar manualmente dos alturas de la retícula: el programa registra automáticamente la posición óptica de la gota seleccionada al accionar el cronómetro.

## 2. Calibración

`PX=230000` px lógicos/m, `HZ=120` s⁻¹, `DT=1/HZ`. Las observaciones periódicas se generan cada dos ticks (60 Hz). El cronómetro se basa en `Lab.time=tick/HZ`, no en el tiempo de pared. Pausas sin avance del motor no incrementan este reloj. El inicio y cierre explícito Manual actualizan la observación sin insertar muestras periódicas, por lo que pueden usar cualquier tick. No se reclama una precisión de los eventos de ratón inferior a un tick.

La retícula tiene 0.20 mm por división principal (46 px) y 0.04 mm por subdivisión (9.2 px antes del redondeo). Si $c$ es la altura del centro del ocular, la coordenada vertical lógica es $j=\operatorname{round}[PX(c-y)]$. La observación en SI es $\widehat y=c-j/PX$. El eje físico es positivo hacia arriba, el eje gráfico positivo hacia abajo. El tamaño de pantalla y los sprites no son instrumentos de medida. Brillo insuficiente, salida de apertura y superposición impiden obtener posiciones distinguibles según `Lab.observe`.

## 3. Estimador

$$\widehat v_y=\frac{\widehat y_f-\widehat y_i}{t_f-t_i},\quad t_f-t_i\geq0.25\ \mathrm{s}.\tag{1}$$

`regress(points,manual=True)` utiliza exclusivamente los extremos; la fila almacena también las posiciones intermedias y su número. `rms_m=None` porque no se realiza un ajuste de mínimos cuadrados. No se usa el radio, la carga verdadera, la velocidad terminal calculada ni el valor de e para obtener la pendiente manual. El estimador asistido se auditará en 09.2. Aceptar una duración exactamente de 0.25 s incluso si la resta de números de punto flotante la representa ligeramente por debajo (tolerancia absoluta 1e-12 s); rechazar extremos no finitos o tramos menores. No se exige una distancia mínima ni que la velocidad sea distinta de cero: la suspensión también es una observación legítima.

## 4. Corrección 53P: sincronización del cierre

53O actualizaba la observación al iniciar, pero el cierre mediante M usaba siempre el último punto periódico. En un tick impar podía terminar 8.333 ms antes del instante elegido. Si la gota dejaba de ser visible, incluso podía guardar un tramo que acabó antes de la acción del operador sin informarlo.

`Lab.begin` al alternar una lectura llama a `finish(observe_end=True)`. Al cambiar de método mediante los botones M/G, `App.act` utiliza el mismo cierre explícito; no inicia simultáneamente otro tramo, como antes. En el cierre explícito Manual, `finish` separa primero el registro activo, llama a `observe(False)` y comprueba que el ID seleccionado siga siendo visible. Si no, descarta ese tramo con el mensaje «Tramo no guardado: la gota no es visible al cerrar». Si el instante es posterior al último punto, añade el extremo actualizado; si coincide, no duplica el punto. Los registros periódicos tampoco duplican un timestamp de la misma lectura. La observación extra no cambia el paso físico, la semilla ni el muestreo periódico.

Los cierres automáticos (ionización, cambios eléctricos o atmosféricos, posición del ocular, luz/enfoque, contacto, purga, selección, etc.) conservan exclusivamente las muestras válidas ya registradas. No deben tomar una nueva observación de un estado intermedio del motor mientras se integra un tick. El tiempo final de estos tramos es el de la última muestra, no necesariamente el tick de cierre. La lógica de épocas e historial de ionización del 53O sigue vigente. Un intervalo con pérdida intermedia de visibilidad puede ser válido para el estimador por extremos si la identidad y las condiciones son las mismas; no se inventan posiciones intermedias. El rastreo por observación tiene además su propia regla de cierre al perder selección visible.

## 5. Resolución y fluctuaciones

En condiciones de centro constante y redondeo ideal, cada extremo tiene error absoluto no superior a $1/(2PX)=2.173913$ µm. Por desigualdad triangular, el error de la diferencia de posiciones no supera $1/PX=4.347826$ µm. El límite de error de pendiente debido exclusivamente a redondeo espacial es

$$|\widehat v-v_{\rm desplazamiento}|\leq\frac{1}{PX(t_f-t_i)}.\tag{2}$$

| Duración (s) | Límite espacial (µm/s) |
|---:|---:|
| 0.25 | 17.3913 |
| 0.5 | 8.6957 |
| 1 | 4.3478 |
| 2 | 2.1739 |
| 4 | 1.0870 |

El movimiento browniano es una fluctuación física adicional, no un error de redondeo. Para coeficiente D constante y sin condicionar la trayectoria a la visibilidad/supervivencia, la desviación estándar de la pendiente por extremos es $\sqrt{2D/\Delta t}$. La tabla no constituye una incertidumbre total ni un intervalo de confianza. La selección de trayectorias visibles puede sesgar una muestra. Se recomienda medir durante varios segundos cuando la gota permanece visible y sin cambios de condiciones; no se cambia el mínimo de 0.25 s. El análisis de incertidumbre completo se reserva para 09.6.

## 6. Registros y validación

`lecturas.csv` conserva ID, época, método, voltaje efectivo, tiempos y posiciones extremos SI, número de puntos, pendiente, RMS cuando aplica, atmósfera, separación y modelo Cunningham. `Lab.add_reading` conserva `observed` en los registros internos no externos. No cambia el formato de exportación ni se reescriben lecturas antiguas. La estimación colectiva de e permanece pendiente del bloque 10.

Ejecutar `python -m unittest bench3d.test_manual_measurement -q` y `python -m unittest discover -s bench3d -t . -q`. Diez pruebas nuevas: uso de extremos, umbral exacto, datos no finitos, cierre impar, cierre par sin duplicados, cierre automático impar, extremo invisible, límite de cuantización con movimiento determinista, timestamps sin duplicar y pausa sin avance del reloj. Validación gráfica en Windows pendiente: seleccionar una gota, iniciar M, finalizar M, verificar duración, velocidad firmada y registro; repetir con pérdida de visibilidad y cambio de polaridad. No se cambian los gráficos ni la física.

Resultado de la suite reconstruida: 282 ejecutadas, 281 correctas, 0 fallos, 1 omitida. Las diez nuevas pruebas pasaron. Los archivos base auditados coinciden con el manifiesto 53O.

**Actualización 53Q:** el cierre explícito mediante G aplica ahora la misma observación final que M; véase 09.2.
