# 10.6d — Rastreo múltiple y segmentos

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
Los segmentos conservan contexto de adquisición, época, condiciones y procedencia de ruido. Seleccionar tramos modifica la reconstrucción, no las posiciones almacenadas. El modo general exige dos voltajes distintos y condiciones compatibles; el modo histórico necesita caída independiente. Se evita reutilizar intervalos en el ajuste general y muestras compartidas en el ponderado. REC es independiente desde 60OA.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

## Registro y análisis

Se conservan las observaciones de rastreo óptico a 10 Hz y sus fronteras históricas. No se unen segmentos ni se interpolan pérdidas de visibilidad. Cada ID de segmento es único en la sesión; el filtro de ID opera sobre la etiqueta registrada (asistida o por observación), no sobre el ID físico oculto.

El usuario puede inspeccionar un segmento independientemente de su inclusión. Las casillas modifican exclusivamente el subconjunto analítico. Incluir/excluir filtro actúa sobre todas las páginas de ese filtro. Nuevos segmentos quedan incluidos por defecto. Una gota sin ningún segmento incluido no aparece en la tabla de reconstrucciones; sus muestras permanecen en la tabla de rastreo.

## Gráfica

Para cada segmento, se representan tiempos locales t_i=(tick_i-tick_0)/120 y desplazamientos y_i-y_0 en micrómetros. El ajuste OLS usa todas las muestras, con intercepto libre: b=media(y)-v_y media(t), v_y=cov(t,y)/var(t). Se representan residuos y_i-b-v_y t_i y RMS=sqrt(sum(residuo_i²)/N). Se exige un mínimo de cuatro muestras y continuidad temporal y eléctrica conforme a segment_slopes. No se presenta ajuste para segmentos cortos o inconsistentes. La pendiente cinemática puede existir sin que el contexto histórico autorice reconstruir la carga. El estado de inclusión y aptitud se distingue de la disponibilidad de la regresión.

Los datos de dibujo se reducen a un máximo de 1200 puntos por curva, preservando extremos locales y extremos temporales; el ajuste y RMS no se reducen. El índice de segmentos, pendientes y gráfica seleccionada se almacenan en caché, renovada al cambiar de propietario o número de muestras. El rendimiento gráfico en Windows no se ha medido.

## Reconstrucción, persistencia y exportación

Lab.set_track_excluded cambia un conjunto privado de segmentos y elimina una propuesta de separación que pertenecía al conjunto anterior. Lab.track_results aplica esa selección antes de construir los grupos de ID/época. Se mantienen los criterios originales de contexto, cambio de carga, continuidad y caída libre. Las incertidumbres de spacing.observations se calculan con los segmentos efectivamente usados. La selección se guarda en metadatos UI de las sesiones SQLite, sin cambiar su versión. Las sesiones anteriores incluyen todos sus segmentos por defecto. El CSV rastreo_multiple.csv conserva todas las muestras, seleccion_segmentos.csv registra la inclusión, y resultados.csv y cargas_rastreo.csv reflejan el subconjunto; sesion.json registra segmentos_excluidos.

## Validación

Sesión histórica Rastreo_100_gotas: 8822 muestras, 322 segmentos, 100 cargas completas, separación 1.587535001492711e-19 C. Excluir los segmentos 1, 13 y 27 (ID 1) deja 99 cargas completas. Restaurar la selección reproduce exactamente las 100 reconstrucciones. No se incluye la sesión en el parche. Diez pruebas específicas verifican selección, reconstrucción, continuidad, persistencia, exportación, incertidumbre y navegación sin SDL. No se ha ejecutado la aplicación gráfica completa en Windows. La vista conjunta de varias trayectorias, filtros adicionales y zoom se dejan para refinamiento posterior.
