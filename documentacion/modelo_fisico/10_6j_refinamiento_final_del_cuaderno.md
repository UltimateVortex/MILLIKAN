# 10.6j — Refinamiento final del cuaderno

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
La revisión posterior 57M reorganizó el registro y sus filtros. El método General ponderado es predeterminado desde 60R; se conservan los cuatro métodos y sesiones previas. El resultado histórico de 8822 muestras que figura en esta ficha no es el ensayo de referencia vigente (10.5). Los controles de exportación y las preferencias visuales no cambian la inferencia.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

## Alcance
Correcciones de interacción y exportación posteriores a la validación del 54I en Windows. No cambia la dinámica, el cálculo de radio y carga, el algoritmo de separación, ni el formato de sesión. No altera la política de agrupación del conjunto combinado.

## Lecturas y rastreo
- En Lecturas, seleccionar una fila y pulsar Filtrar ID, Método o Voltaje limita la tabla al valor de esa lectura. Los filtros se combinan con AND; pulsar nuevamente el filtro activo lo elimina. Anterior/Siguiente recorre las filas visibles. El contador distingue el total incluido en el análisis del total visible.
- Incluir/Excluir filtro opera sobre todas las filas del filtro, no solo las ocho de la página. Sin filtros equivale a incluir/excluir todas. El filtro visual por sí solo no cambia la selección, no invalida estadísticas y no altera los resultados. Los cambios explícitos de selección conservan la invalidación anterior.
- En Rastreo se puede filtrar por ID de la etiqueta y voltaje aplicado del segmento activo. Se conserva el límite de cuatro muestras para la reconstrucción y los criterios históricos de validez. No se altera ningún segmento.
- Los filtros son temporales y se reinician al abrir/iniciar una sesión. La exclusión efectiva conserva la persistencia del 54C/54D.

## Gráficas
- En Posición y Residuos de Lecturas/Rastreo: rueda sobre la gráfica = zoom horizontal anclado al cursor, Mayús+rueda = desplazamiento horizontal, botón derecho = restablecer. Fuera de la gráfica se conserva la navegación anterior. El intervalo visible se reinicia al cambiar de tramo o tipo de gráfica. El eje vertical conserva el rango del conjunto original.
- El cursor identifica una muestra registrada próxima (tiempo desde el inicio y desplazamiento/residuo). No se interpola una observación ficticia. Para dibujar el ajuste dentro del intervalo visible se recorta su recta; la pendiente original no se recalcula.
- Los puntos del segmento se conservan completos en la caché y se reducen únicamente al dibujar, preservando extremos locales. La exportación siempre representa el registro completo, no el zoom.
- Las graduaciones de trayectorias, residuos, fuerza-voltaje y eje horizontal de cuantización utilizan pasos redondos 1, 2, 2.5, 5 por potencias de diez. Los residuos mantienen límites simétricos.
- El histograma de cargas ofrece Auto, 10, 20, 30, 40 y 60 intervalos; la exportación usa la misma cantidad de intervalos y registra la opción en los metadatos. El número de barras no modifica el ajuste. La figura de niveles etiqueta los enteros ocupados explícitamente cuando hay hasta veinte niveles.

## Exportador
- Se acorta el título de la columna izquierda a Configuración. Siete selectores abren un panel temporal de opciones a la derecha, en lugar de recorrer valores por clic. Se conserva la vista previa al elegir o cancelar.
- Además del estilo, formato, ancho, DPI, título, leyenda y cuadrícula, se pueden elegir factores de grosor de las líneas de datos/ajuste (1, 1.5, 2), tamaño de marcadores (0.75, 1, 1.5) y tamaño de texto (0.85, 1, 1.15). Los factores se aplican a la escena compartida por PNG/SVG/PDF y quedan en configuracion.json. No cambia la familia tipográfica base.
- El resumen del informe conserva dos decimales en la temperatura final. No sustituye las condiciones de cada tramo por esas condiciones finales.

## Validación y límites
- Nueve pruebas específicas: zoom, anclaje y reinicio, desplazamiento, recorte y muestra real, filtros de lecturas/rastreo, histogramas y etiquetas, tamaños exportados y geometría de selector.
- Sesión histórica original Rastreo_100_gotas: 8822 muestras, 322 segmentos, 100 resultados, 7 niveles, separación 1.587535001492711e-19 C sin cambios.
- Validación geométrica y estadística sin SDL. Pendiente comprobación de gestos, modal, PNG y rendimiento real en Windows. El zoom y tooltip de este parche se limitan a las trayectorias y sus residuos, no a todas las figuras estadísticas ni a fuerza-voltaje. La exportación continúa siendo síncrona. La correlación entre métodos y el presupuesto metrológico completo del 53U permanecen como limitaciones científicas documentadas.
