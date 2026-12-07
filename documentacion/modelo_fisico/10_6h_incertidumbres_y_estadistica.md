# 10.6h — Incertidumbres y estadística

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Interfaz y conjunto de datos
Estadística reúne Resumen, Convergencia, Bootstrap y Sensibilidad. Trabaja con el conjunto seleccionado de Cuantización, usa `observations()` y ajusta únicamente datos finitos con u_q>0 y |q|>2u_q. El análisis automático no depende de la propuesta manual ni del valor SI de e. General ponderado usa el presupuesto condicional por tramo; General y Radio común usan sus covarianzas residuales; el histórico usa heurísticas. Las réplicas utilizan grupos de identidad verificable cuando existen; no se vinculan etiquetas observacionales con identificadores físicos ocultos.

## Ejecución y límites
Se prepara el conjunto en el hilo principal y las réplicas se calculan sobre datos inmutables en un hilo de trabajo, con progreso por ajustes concluidos y cancelación. Un cambio de selección invalida resultados obsoletos. El panel ordinario simplificado no muestra necesariamente semilla y número de réplicas; los parámetros del análisis siguen existiendo en `statistics_view.py` y `spacing_validation.py`. Los límites de trabajo y el muestreo no garantizan rendimiento de Windows. No interpretar los ajustes como mediciones independientes de una misma gota repetida.

## Interpretación
Resumen presenta separación, incertidumbre condicional, niveles y compatibilidad; convergencia estudia tamaño de muestra, bootstrap remuestrea grupos, sensibilidad añade perturbaciones y omite grupos. Se contabilizan fallos, no se sustituyen por ceros. Las dos cohortes 60R y sus diagnósticos están documentados en 10.5. El cambio frecuente a Δ/2 con ruido adicional debe comunicarse; no restringir la búsqueda a e. La interfaz y exportación se validaron localmente en 60R; no se certifica toda la suite Windows en 60S.
