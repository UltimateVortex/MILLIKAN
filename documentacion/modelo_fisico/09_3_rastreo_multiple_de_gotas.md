# 09.3 — Rastreo múltiple de gotas

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
Observación periódica a 60 Hz simulados, rastreo a 10 Hz; mínimo de cuatro muestras por segmento. La identificación asistida utiliza la identidad del motor, mientras que la observacional puede perderla y asignar etiquetas nuevas. REC ya no ejecuta `observe(False)` para capturar: usa `optical_projection()` sin efectos sobre el rastreo. La reconstrucción predeterminada es General ponderado (10.7–10.8), no el estimador histórico.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

## Alcance y observaciones

`physics.Lab.observe` proyecta cada gota viva a coordenadas ópticas enteras: u=round(PX x), v=round(PX(c-y)), con PX=230000 px/m, c el centro vertical. Se exige u²+v²≤229² y brillo≥0.12. Dos candidatos ópticos separados por menos de 4 px lógicos se excluyen ambos; la comparación se hace mediante celdas espaciales de 5 px. La distancia nominal de exclusión es 17.3913 µm en coordenadas proyectadas, no una medición de la resolución de difracción. El criterio se aplica sobre posiciones redondeadas; la superposición de imágenes no representa una colisión física.

El motor avanza a 120 Hz, la observación periódica se realiza a 60 Hz y `Tracks.sample` guarda filas únicamente cuando tick es múltiplo de 12 (10 Hz). También se comprueba visibilidad en observaciones sin registro, por ejemplo al mover el foco o variar la luz. Una desaparición entre observaciones no se detecta necesariamente. No hay detección automática a partir de imágenes: la proyección y asociación se realizan usando las gotas del motor. Las coordenadas guardadas son x=u/PX, y=c-v/PX, en m; el tiempo es tick/120 s.

## Identidad, selección y segmentos

En modo asistido el ID físico se conserva incluso si la gota desaparece; al reaparecer se abre otro segmento. En modo por observación, la pérdida de visibilidad retira la etiqueta y la selección en modo de gotas elegidas; al reaparecer se asigna una nueva etiqueta (si se selecciona otra vez, cuando corresponda). El ID interno sigue disponible para verificar integridad, pero no se muestra como etiqueta. No se cambia el modo de identificación una vez existen filas de rastreo. En modo todas se registran todas las visibles; en modo elegidas solamente las seleccionadas. Ocultar o fijar etiquetas en el panel es un estado de presentación, no una medición adicional.

`Tracks.context` asocia segmento con (ID físico, época de carga, aceite, atmósfera). Las filas conservan tick, etiqueta, x, y, voltaje efectivo, campo, segmento, voltaje ajustado y polaridad. El cambio de carga divide solamente el segmento afectado. Cambio de tensión, polaridad, campo, centro óptico, browniano o atmósfera divide todos; la pérdida de visibilidad y contacto terminan el segmento individual. Cambios de foco/luz actualizan visibilidad; no dividen un segmento si sigue visible. Apagar rastreo o cambiar su alcance termina los segmentos activos. El historial permanece disponible aunque las trazas recientes se purguen. El intervalo visible reciente abarca aproximadamente 12 s experimentales.

## Ajuste y reconstrucción

Para z=x o y, v_z = Σ(t_i−t̄)(z_i−z̄)/Σ(t_i−t̄)². `segment_slopes` usa covarianza centrada en línea, con t_i=(tick_i−tick_inicial)/120. Requiere dos muestras como mínimo para informar una pendiente; `Lab.track_results` exige cuatro (0.3 s continuos) para reconstruir cargas. El RMS y el análisis estadístico de las incertidumbres se tratan por separado. No se interpreta v_x como fuerza eléctrica: el modelo no impone deriva horizontal.

Los resultados se agrupan por etiqueta, época e ID físico de contexto, nunca combinando dos gotas. Se requieren velocidades descendentes promedio sin campo y tramos con campo para recuperar r y q mediante `charge_from_velocities`. Para el radio, se invierte v0=−W/β con corrección de Cunningham y atmósfera correspondiente. Para la carga se ajusta la fuerza βv+W frente a V, siendo q=d por la pendiente. Se conserva el estimador del 53Q, sin introducir e ni r verdadero en esta reconstrucción. El rastreo exige caída sin campo en la misma época y etiqueta; en modo por observación, una reaparición no recupera la identidad anterior. El análisis colectivo de e corresponde al bloque 10.

## Correcciones 53R

- Un segmento activo no vuelve a guardar una muestra del mismo tick. La protección se reconstruye al cargar una sesión y se limpia al cerrar el segmento.
- Los contadores de etiquetas de observación y segmentos no retroceden por debajo de los identificadores históricos al restaurar.
- El ajuste rechaza segmentos que mezclan etiquetas o estados eléctricos, contienen valores no finitos, ticks duplicados, desordenados o separados por una distancia distinta de 12 ticks. No se interpolan huecos ni se borran filas históricas. Las pendientes válidas mantienen la fórmula anterior.
- En modo asistido se rechazan contextos cuyo ID físico contradice la etiqueta. En modo por observación la agrupación también incorpora el ID físico interno. Se conserva la comprobación de saltos de carga del 53O.
- La recuperación de contexto antiguo sin metadatos deja sin contexto los segmentos que abarcan un cambio de atmósfera, incluidos extremos ambiguos. No se asigna la atmósfera usando solamente el punto medio cuando existe una transición. Se invalida la caché al recuperar contexto.

## Validación y límites

`bench3d/test_multiple_tracking.py`: diez pruebas, incluidas superposición óptica, reaparición y nueva etiqueta, selección individual, divisiones por campo/atmósfera, persistencia del control de duplicados y contadores, rechazo de incoherencias, recuperación histórica conservadora y reconstrucción de dos gotas independientes. En el caso sintético ideal, r=0.74 µm en ambas, q=+3e y −2e, V=0,+300,−300 V y 11 muestras por tramo; se recuperan los valores dentro de la tolerancia numérica de las pruebas, incluso tras modificar los valores verdaderos del motor. No equivale a una prueba con datos experimentales ruidosos.

No se modifica el modelo de visibilidad, la calibración óptica, la interfaz, la frecuencia ni el formato CSV. La validación visual del cuaderno y las etiquetas en Windows sigue pendiente: `notebook.py` no está presente en la reconstrucción auditada. Los segmentos históricos inconsistentes se conservan pero no producen pendientes válidas; no se reparan mediante interpolación. La simulación no modela errores de asociación de visión artificial, ni garantiza detectar ocultamientos submuestreados. Las incertidumbres y el sesgo por selección de trayectorias se tratarán en 09.6.
