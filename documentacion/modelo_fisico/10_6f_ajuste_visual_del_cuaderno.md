# 10.6f — Ajuste visual del cuaderno

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
Los ajustes de estilo, formato y composición no deben modificar la adquisición ni el cálculo. La validación de Windows de 60S está pendiente; no se presenta una prueba de coordenadas como certificación gráfica.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

## Motivación
En la captura de Resultados del 54E, la cadena de contadores y «reloj en pausa» invade el botón Lecturas. Las subpestañas de fuente de datos miden solo 25 unidades de altura y tienen anchos desiguales.

## Diseño
En el lienzo lógico de 1280 × 720, las pestañas principales se colocan en y=82–120, al lado del título. Los contadores ocupan x=35–735, y=130–150; el texto se mide con la fuente real y se reduce o acorta solo si no cabe. La nota guiada tiene una franja propia. El estado de pausa se conserva en el pie de página, sin duplicación. Las subpestañas se sitúan en y=129–165, con 8 unidades de separación horizontal y anchos iguales (156 en Resultados, 196 en Rastreo). Los paneles siguen comenzando en y=170. Se amplían también los controles locales de Lecturas, Rastreo e inspector de Resultados, manteniendo sus límites y los eventos de selección originales.

## Validación
Pruebas automatizadas de no intersección entre zonas del encabezado, altura mínima y anchura uniforme, ajuste de textos largos, rutas de navegación y conservación de la selección. No se necesita una dependencia nueva. La prueba gráfica con el renderizador nativo de Windows sigue pendiente; las pruebas geométricas no la sustituyen.

## Alcance
No se modifican los estimadores, la física, los registros de las sesiones ni la persistencia. Se reserva el 54G para cuantización; 54H para estadística, 54I para exportación y 54J para el refinamiento final.
