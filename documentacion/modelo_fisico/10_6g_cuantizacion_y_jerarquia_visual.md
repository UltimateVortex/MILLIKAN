# 10.6g — Cuantización y jerarquía visual

**Referencia vigente:** documentación 61B sobre la implementación 61A. Los ensayos anteriores conservan su versión.

## Lectura vigente
Cuantización usa las cargas admitidas por el estimador activo (10.3); las barras de los modos generales proceden de su incertidumbre condicional y las históricas de una heurística. Las opciones gráficas y la cantidad de intervalos del histograma no modifican Δ. No confundir entero asignado con verdadero ni la separación compatible con una demostración de fundamentalidad.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

## Interfaz histórica (54F–60T)
Se mantiene el encabezado y la geometría del 54F. Las pestañas principales conservan el botón turquesa con borde; las subpestañas de Rastreo y Resultados son texto con subrayado turquesa activo; los modos de representación de Lecturas, Rastreo, Resultados y Cuantización son selectores segmentados sobre fondo oscuro. Se mantienen los identificadores, las zonas clicables y los estados de bloqueo existentes. El dorado se reserva para las acciones principales y los ajustes; las referencias conservan su control independiente.

Cuantización usa un panel gráfico de 837 × 470 unidades lógicas y un inspector de 369 × 470. Las tres vistas son Distribución, Histograma y Residuos. La primera contiene las magnitudes de las cargas reconstruidas (incluidas las neutras); la coordenada vertical solo separa puntos próximos. El histograma usa entre 8 y 40 intervalos uniformes (regla de presentación, no estimación de la separación). Ambas presentan los múltiplos positivos de la propuesta en dorado; si exceden 40, se omiten las líneas y se informa de ello. Los residuos se muestran para el subconjunto apto: |q|/Δ − n, n entero positivo más cercano. No se presenta un residuo de ajuste cuando falta una propuesta. Las graduaciones de frecuencia son enteras.

## Diagnóstico y alcance
Los datos aptos son exactamente los que devuelve observations() con incertidumbre finita positiva y |q| > 2σ, respetando las selecciones de lecturas y segmentos. La reconstrucción de incertidumbres se guarda en caché por sesión, selección, número de registros, eventos, separación de placas y valores reconstruidos. Mover el deslizador no recalcula las trayectorias. Se informa de cargas totales y aptas, piso heurístico de resolución 4 mediana(σ), número de niveles ocupados, MCD de enteros, χ²/N descriptivo de la propuesta (no χ² reducido ni prueba de significancia), y si Δ/2 queda sobre el piso. Una escala manual no se declara compatible automáticamente. La existencia algebraica de submúltiplos no demuestra cuantización fundamental. Se conserva el estimador y el formato de sesiones; no se usa E para calcular estos diagnósticos.

La política combinada anterior se conserva para no cambiar el resultado de la cuantización: puede incluir mediciones correlacionadas de varios métodos. Su tratamiento estadístico y el presupuesto de incertidumbres se reservan para 54H. El usuario debe reajustar tras cambios de datos. Los efectos de aparición gradual se mantienen en las vistas guiadas históricas, no en las nuevas gráficas estáticas.

## Validación
En Rastreo_100_gotas.millikan: 100 cargas reconstruidas, 100 aptas, Δ=1.587535001492711e−19 C, piso=1.2928354046761408e−19 C, χ²=52.932598197865545, niveles 1–7 con frecuencias 14,22,28,13,8,14,1. El histograma suma 100. El submúltiplo Δ/2 queda debajo del piso, no refutado físicamente. Pruebas de diagnósticos, caché, geometría y estilos sin SDL. Pygame y parte de los recursos de ejecución no están disponibles en la reconstrucción local; la apariencia en Windows requiere comprobación.

## Organización vigente 61A–61B

Las cuatro pestañas de Cuantización ocupan el ancho del panel izquierdo: Distribución, Histograma, Residuos y Fourier. Fourier incorpora Espectro, Comparación, Plano complejo, Construcción, Barrido, Picos A/B y Validación. El panel derecho Explorador espectral contiene los métodos Directo, Dif. simétricas y Dif. absolutas en una fila, pico principal, referencia compatible, candidatos, cursor, filtro y banda libre. Seleccionar un método conserva la vista; renueva el cursor. En Espectro de diferencias absolutas, módulo, Re e Im son selectores independientes (al menos uno activo). En las vistas de espectro, plano y construcción, Frecuencia/Separación identifica el eje, no cambia la frecuencia física. Los controles de límites se refieren a f aunque se muestre Δ. Comparación usa la misma muestra y banda. Picos A/B permite asignar los candidatos al destino A o B y comparar trayectorias de suma parcial. El pico principal no es el cursor; ninguno reemplaza la propuesta compatible. Los estilos de la experiencia guiada anterior se preservan. Véase Guia/FOURIER_61B.md para una ruta de uso y 10.6i para exportar.
