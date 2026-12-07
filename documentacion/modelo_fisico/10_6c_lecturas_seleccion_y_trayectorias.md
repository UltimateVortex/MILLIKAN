# 10.6c — Lecturas, selección y trayectorias

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
La selección efectiva de lecturas es no destructiva y se propaga a reconstrucción y análisis; los filtros de visualización no equivalen a excluir observaciones. El modo ponderado registra procedencia por tramo. La inspección distingue valores puntuales provisionales de resultados resueltos. Las velocidades y residuos corresponden a observaciones, no al radio verdadero.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

## Alcance

La pestaña Lecturas usa dos paneles: tabla de hasta ocho tramos por página, con selección independiente del tramo inspeccionado; gráfica de posición relativa o residuos, con ejes, unidades y recta del método realmente aplicado. Los controles del recorrido de presentación temporal se mantienen. No cambia el motor de dinámica, el cálculo de radio o fuerza ni el esquema SQLite.

## Selección

`reading_analysis.ReadingSelection` conserva los RIDs excluidos. `Lab.results(reading_ids=...)` reconstruye radio y carga con las mismas lecturas; `spacing.observations(..., reading_ids=...)` limita las contribuciones de incertidumbre al mismo subconjunto y omite tramos atravesados por cambios de carga. Las cargas de rastreo múltiple conservan sus propios segmentos; no son filtradas por esta selección de lecturas individuales. El ajuste combinado aplica las reglas preexistentes para evitar duplicar rastreo de una gota/época ya medida. La duplicidad entre métodos individuales sigue pendiente de revisión.

Cambiar efectivamente la selección invalida la propuesta de separación anterior; se debe pulsar Ajustar separación. Los nuevos tramos se incluyen por defecto. La configuración UI contiene `excluded_readings`; abrir una sesión antigua sin ese campo equivale a incluir todas. La selección no elimina filas ni modifica las posiciones originales. El estado de la gráfica posición/residuos es temporal.

## Gráficas

Para las observaciones originales `(t_i,y_i)` en SI, la representación usa `t_i-t_0` en s y `10^6(y_i-y_0)` en µm. La regresión asistida o Tracker mantiene el intercepto libre: `b = media(Δy) - v media(Δt)`; residuos `ε_i=Δy_i-b-vΔt_i`, RMS `sqrt(sum ε_i²/N)`. El método manual usa los extremos, no una regresión de mínimos cuadrados: no se presenta RMS ni residuos OLS. La gráfica usa las muestras guardadas y no la trayectoria física de referencia. Para lectura manual antigua pueden mostrarse los dos extremos registrados; si faltan muestras verificables en los demás métodos, se informa de ello en lugar de inventar una curva. Se comprueba la pendiente contra la guardada. El cálculo utiliza todas las muestras; para el dibujo de series largas se retienen extremos por bloques cronológicos (hasta 1200 puntos).

## Exportación

`lecturas.csv`, `muestras_por_tramo.csv` y demás historiales brutos se conservan completos. `seleccion_lecturas.csv` registra RID e inclusión, `resultados.csv` usa el subconjunto individual más los resultados de rastreo, y `sesion.json` incluye `lecturas_incluidas`. Si se habilita la referencia, su tabla individual sigue la selección. El ajuste de separación puede ser manual, combinado o por rastreo; su procedencia detallada se tratará en 54F/54G. Los datos excluidos no se destruyen.

## Validación

Caso de seis velocidades previamente medidas (trayectorias rectas sintéticas construidas únicamente para comprobar los estimadores): tramos 1–3: r=0.511422 µm, q=8.739402e-19 C; tramos 4–6: r=0.549655 µm, q=9.612480e-19 C; todos: r=0.530861 µm, q=9.179516e-19 C. Se comprueba que las incertidumbres usan los tramos seleccionados y que el archivo preserva datos y selección. Sesión histórica de rastreo de 100 gotas: 100 observaciones, separación 1.587535001492711e-19 C, sin cambio.

Pendiente: validar la interfaz en Windows con datos reales, filtros avanzados (incluido estado browniano histórico cuando esté documentado), zoom y exportación gráfica. La incertidumbre de carga sigue siendo la heurística de 53X/53Z, no un presupuesto metrológico completo. No se ha ejecutado la aplicación completa con Pygame en este entorno.
