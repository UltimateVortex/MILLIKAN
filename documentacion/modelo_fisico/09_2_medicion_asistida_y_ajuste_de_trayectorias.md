# 09.2 — Medición asistida y ajuste de trayectorias

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
La pendiente del tramo continúa siendo OLS de posición contra tiempo; el ajuste ponderado se hace después, entre velocidades y voltajes. El RMS de posición no es la incertidumbre de la pendiente. General ponderado usa las marcas temporales reales, la correlación browniana y la resolución lógica (09.6). Clock conserva la lectura abierta y REC no la modifica. El resultado provisional no entra en cuantización si no tiene presupuesto admisible.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**Versión:** 53Q. **Base:** 53P. Archivos: `physics.py` (`regress`, `Lab.begin`, `Lab.observe`, `Lab.finish`, `Lab.add_reading`), `app.py` (`App.book`, `App.act`), `archive.py` (`export`, `import_track`). Pruebas: `bench3d/test_assisted_measurement.py`.

## 1. Procedimiento y muestras

Seleccionar una gota visible, pulsar G (Por ajuste), esperar y pulsar G (Cerrar ajuste). El registro utiliza el reloj experimental (120 Hz), posiciones ópticas cuantizadas (230000 px lógicos/m), observaciones periódicas cada dos ticks (60 Hz) y extremos explícitos actualizados. El límite de duración sigue siendo 0.25 s. En condiciones normales 1 s con extremos en ticks pares produce 61 muestras. No se imputa una posición si la gota es invisible. Se admiten tiempos irregulares y huecos si se conserva la identidad y el contexto físico; no se garantiza ausencia de sesgo por visibilidad. Los cierres automáticos conservan las observaciones anteriores; no toman muestras de un estado físico intermedio. Cambiar la época de carga, voltaje, condiciones atmosféricas u ópticas separa las lecturas según las reglas previas. La revisión REC y Tracker reutilizan `regress` en modo no manual; su auditoría específica corresponde a 09.4 y 09.5.

## 2. Ajuste lineal ordinario

Minimizar $S(b,v)=\sum_i[y_i-(b+vt_i)]^2$. Derivar respecto a b y v, igualar a cero y eliminar b:

$$\widehat v=\frac{\sum_i(t_i-\bar t)(y_i-\bar y)}{\sum_i(t_i-\bar t)^2},\qquad \widehat b=\bar y-\widehat v\bar t.\tag{1}$$

La pendiente tiene unidades m/s y conserva el signo físico ascendente positivo. Se utiliza exclusivamente tiempo y posición observada, no radio, carga, velocidad terminal ni e. Los puntos no se ponderan por brillo ni por tiempo. El ajuste ordinario es descriptivo; no presupone que los errores físicos sean independientes. En 53Q se comprueba que todos los tiempos y posiciones sean finitos y los tiempos estrictamente crecientes; no se permiten duplicados. Se traslada el origen al primer punto y se centra con `math.fsum` para reducir cancelación y error acumulado. Desbordamientos o resultados no finitos generan `UserError`. No se cambia la fórmula del estimador. El camino manual permanece intacto.

## 3. Residuos y cuaderno

$$r_i=y_i-\bar y-\widehat v(t_i-\bar t),\qquad \mathrm{RMS}=\sqrt{\frac1N\sum_i r_i^2}.\tag{2}$$

RMS se almacena en metros (`rms_m`) y ahora se muestra en micrómetros junto con N en el cuaderno, para la lectura seleccionada, cuando existe ajuste. Las lecturas manuales conservan RMS nulo (`None`, no cero). El divisor es N, no N-2: es una descripción del residuo, no una estimación insesgada de varianza de errores independientes, ni un error estándar de la pendiente. No se introduce un umbral arbitrario de aceptación, R² ni filtro de valores atípicos. Un tramo horizontal puede ser legítimo. La gráfica existente de y(t) se conserva. No se cambia el formato CSV ni se recalculan lecturas históricas.

## 4. Sincronización del cierre

En 53P el extremo explícito se actualizaba solo para Manual. G podía terminar en la muestra periódica anterior. 53Q aplica la misma actualización óptica a M y G (`finish(observe_end=True)`), sin insertar observaciones periódicas adicionales. Si ya existe un punto en ese tick no se duplica. Si al cierre explícito la gota no es visible o ha perdido su selección, se descarta el tramo con aviso; se conservan los cierres automáticos con las muestras anteriores. Una ausencia intermedia no invalida automáticamente el tramo si identidad y condiciones se conservan. Esta decisión unifica la semántica del cierre explícito; no altera el motor dinámico.

## 5. Comparación estadística con el método por extremos

Para errores independientes de posición con varianza $\sigma_y^2$, la varianza de la pendiente OLS es $\sigma_y^2/S_{tt}$, frente a $2\sigma_y^2/T^2$ para los extremos. La cuantización real no tiene necesariamente errores independientes, por lo que este resultado no constituye una garantía experimental.

Para un movimiento browniano libre con deriva constante, $y(t)=y(0)+vt+\sqrt{2D}W(t)$, los errores de posición están correlacionados: $\operatorname{Cov}(y_i,y_j)=2D\min(t_i,t_j)$, para origen temporal cero. El estimador por extremos tiene varianza $2D/T$. Para N muestras equiespaciadas, sea m=N-1, h=T/m y $\xi_j=y_j-y_{j-1}-vh$. La pendiente OLS fluctúa como $\sum_{j=1}^m c_j\xi_j$ con $c_j=6j(m-j+1)/[hm(m+1)(m+2)]$. Como los incrementos tienen varianza $2Dh$ y son independientes,

$$\operatorname{Var}(\widehat v_{OLS})=\frac{2D}{T}\frac{6(N^2+1)}{5N(N+1)}.\tag{3}$$

En el límite de muestreo denso, OLS tiene 20% más varianza que los extremos, o aproximadamente 9.54% más desviación estándar. Para difusión pura y deriva constante sin error de posición, los extremos son el estimador de máxima verosimilitud. Esta comparación supone trayectoria no condicionada por visibilidad o supervivencia, D constante, tiempos fijos, sin saltos de carga y sin cuantización; no sustituye el análisis de incertidumbres 09.6.

### Ensayo reproducible

Semilla 53017 (`random.Random`), 10000 trayectorias por condición, T=1 s, N=61, v=-100 µm/s, $D=k_BT/\beta=1.769378177688237\times10^{-11}$ m²/s (radio de referencia, aire estándar). Se generan incrementos gaussianos independientes de varianza $2D/60$; segunda tanda cuantiza cada posición a la escala PX; se usan directamente ambos caminos de `regress`. No es una simulación de visibilidad, ni un ensayo experimental con gotas reales. La desviación estándar muestral usa N-1 para el conjunto de trayectorias.

| Condición | Media manual (µm/s) | Media asistida (µm/s) | Desv. manual (µm/s) | Desv. asistida (µm/s) |
|---|---:|---:|---:|---:|
| Browniano sin cuantizar | -100.0843 | -100.0611 | 5.9213 | 6.4461 |
| Browniano cuantizado | -99.9283 | -99.9734 | 6.0671 | 6.4716 |
| Predicción sin cuantizar | -100 | -100 | 5.9487 | 6.4646 |

Conservar ambos métodos: G ofrece ajuste descriptivo, residuos y menor sensibilidad potencial a errores independientes de localización, pero no se afirma que sea universalmente más preciso. No se introduce GLS ni filtrado sin una evaluación de incertidumbre y objetivos explícitos.

## 6. Pruebas y límites

Once pruebas nuevas: recta exacta irregular, residuo conocido, muestra interior no finita, tiempos duplicados/decrecientes, orígenes grandes, desbordamiento, cierre explícito impar, cierre par sin duplicado, extremo invisible, cierre automático por carga y pendiente obtenida de muestras ópticas del motor. Ejecutar `python -m unittest bench3d.test_assisted_measurement -q` y `python -m unittest discover -s bench3d -t . -q`. Comprobar en Windows el uso de G, el mensaje de rechazo cuando corresponda, la etiqueta RMS/N y su alineación en el cuaderno. Sin cambios en física, controles de teclado, formato de exportación ni gráficos de trayectoria. La simulación gráfica y la calibración experimental no se validaron en este entorno.

Resultado de la suite reconstruida: 293 ejecutadas, 292 correctas, 0 fallos, 1 omitida. Las once nuevas pruebas pasaron y `physics.py` y `app.py` compilan. El ensayo estadístico anterior se ejecutó aparte.
