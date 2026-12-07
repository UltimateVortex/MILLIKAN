# 10.6e — Resultados individuales y comparación

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Inspector y comparación vigentes
El resultado general se obtiene de la recta velocidad–voltaje; el histórico usa fuerza–voltaje con radio de caída libre. El inspector y el comparador distinguen ambos fundamentos y sus estados, no imponen la concordancia de una regresión histórica a un resultado ponderado. Se comparan cuatro estimadores en los contextos compatibles; la identificación observacional no usa etiquetas físicas ocultas para vincular resultados. El conjunto combinado prioriza lecturas individuales y, para los modos generales, selecciona la menor incertidumbre condicional por ID/época; añade rastreo si no existe una fila individual para esa clave. Radio común usa una época utilizable por identidad para cuantización. No asumir independencia entre épocas ni grupos.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

## Alcance

El cuaderno distingue las fuentes Individuales, Rastreo y Combinado. La última muestra exactamente el conjunto de cargas completas de `App.fit_measurements`, sin modificar su política de inclusión. Las reconstrucciones individuales y de rastreo incluyen resultados parciales cuando el motor los devuelve. Las lecturas sin radio reconstruible siguen consultables en Lecturas. No se fusionan mediciones de métodos diferentes en una nueva estimación de radio o carga. La vista Rastreo conserva Segmentos y Cargas por gota; Datos muestra las muestras originales del segmento en su propio panel. Se retiran saltos redundantes entre pestañas de la navegación ordinaria. Se conserva la ruta histórica de cargas para demostraciones guiadas.

## Inspector fuerza–voltaje

Con y positivo hacia arriba, el balance de velocidad terminal es `q V/d - W - beta v = 0`, con `W` el peso efectivo (gravedad menos flotación), `beta` el coeficiente de arrastre con el modelo de deslizamiento registrado, y `d` la separación de placas. Para cada tramo admisible, `F = beta(r,aire) v + W(r,aceite,aire)`. Se usan las condiciones del tramo y el radio que devolvió el motor; no se usa el valor verdadero de la carga ni e. Se representan puntos individuales en fN y círculos abiertos en las medias por voltaje. La recta `F = b + (q/d) V` se calcula con `force_voltage_fit` (ponderación igual por voltaje distinto, intercepto libre). El RMS describe los residuos de las medias por voltaje y no una incertidumbre estándar de q. Con un único voltaje no se representa una recta. El inspector rechaza una recta cuyo valor q no concuerde con el resultado reconstruido.

`source_records` respeta la selección de RIDs, el historial de cambios de carga, y los segmentos `used` de `Lab.track_results`. El radio puede provenir de caídas libres de otros estados del mismo método conforme a `Lab.results`. La selección de filas no altera datos ni resultados. El inspector mantiene una caché de la regresión visible, invalidada por selección, cambios de registros, geometría o resultado. No se recalculan regresiones para todas las filas durante el dibujo.

## Comparación y referencias

Se comparan resultados con la misma identidad física verificable y la misma época. El rastreo por observación no se vincula a identificadores físicos ocultos. No se asume que los intervalos de métodos distintos coincidan. La referencia opcional de lecturas individuales usa la carga registrada del tramo (no la carga actual) y el radio de la gota si todavía está disponible. No se muestra referencia histórica de rastreo sin evidencia suficiente. Los resultados no revelan referencias por defecto.

## Limitaciones

La vista Combinado conserva la política anterior: evita duplicar una gota/época de rastreo si ya existe una reconstrucción individual, pero puede incluir más de un método individual de la misma gota/época. No es un conjunto de observaciones necesariamente independientes; se revisará antes de interpretar incertidumbres colectivas. No se modifica la exportación CSV, ni el formato de sesión, ni las ecuaciones del motor. El gráfico no incorpora barras de incertidumbre metrológica. Los filtros avanzados, zoom y ejes de graduación redonda quedan pendientes. Se centra el eje de residuos en cero. La validación gráfica en Windows queda pendiente.

## Comprobación

En la sesión histórica de 100 gotas, las 100 reconstrucciones de fuerza–voltaje concuerdan con la carga del motor. Para ID 1: r = 0.5788325913 µm, q = 8.9540949423e-19 C, b = -0.682640249 fN, RMS = 0.482699549 fN. Puntos (V, fN): (-300, -34.601816407), (0, aproximadamente 0), (300, 32.553895660). Se verificaron también selección parcial, falta de voltajes, signo, independencia de la referencia, coherencia de los diagnósticos y rutas del cuaderno mediante pruebas unitarias y dobles de dibujo.
