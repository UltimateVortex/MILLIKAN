# 10.6i — Exportación de figuras e informes

**Referencia vigente:** documentación 61B sobre la implementación 61A. Los ensayos anteriores conservan su versión.

## Exportación vigente
La exportación guarda condiciones, posiciones, velocidades y resultados de la selección efectiva; el modo ponderado añade `procedencia_incertidumbre.csv` y presupuestos por tramo. Las imágenes PNG/SVG/PDF son representaciones, no datos originales ni una certificación de incertidumbre. La opción sin referencia evita exponer directamente campos de verdad seleccionados; no es una barrera de seguridad. Los archivos `.millikan` guardan estado y procedencia. La exportación se validó localmente en 60Q y 60R.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

## Alcance
El cuaderno ofrece «Exportar figura» desde Lecturas, Segmentos de rastreo, Resultados y Cuantización, y «Exportar análisis» desde Estadística. Las exportaciones se generan con las observaciones, estimadores y selección existentes, no a partir de capturas del programa. No cambia el motor físico, ni el formato de sesión, ni se modifica la estimación de e.

## Opciones
- Estilos Académico (fondo claro, azul/ocre), MILLIKAN (oscuro, turquesa/dorado) y Monocromático (grises).
- PNG, SVG o PDF; anchuras de 8, 12, 16 o 20 cm. Relación de aspecto fija 8:5. En PNG: 150, 300 o 600 DPI y metadato pHYs. En vector: dimensiones físicas independientes del DPI. La tipografía escala con el ancho, por lo que para una figura pequeña conviene comprobar su legibilidad en el informe final.
- Título, leyenda y cuadrícula activables de forma independiente; previsualización local. Las opciones se mantienen durante la ejecución, no se guardan como preferencia global.
- Los formatos SVG y PDF se implementan con una escena vectorial compartida. PDF usa Helvetica estándar (WinAnsi; equivalencias para algunos símbolos griegos). PNG usa Pygame ya incluido; no requiere Matplotlib, Tkinter ni Python en PATH.

## Figuras
Trayectorias y residuos de la lectura y segmento seleccionados, regresión fuerza-voltaje del resultado seleccionado, distribución absoluta de cargas, histograma, residuos de cuantización, niveles ocupados, convergencia, histogramas bootstrap y Monte Carlo, recuentos de sensibilidad y omisión de grupos. Se preservan todos los puntos originales en la salida y se reduce solamente una previsualización excesivamente densa. Las trayectorias manuales no producen residuos de regresión ficticios. La distribución apila puntos visualmente sin significado físico vertical. La incertidumbre estadística permanece heurística y condicional; la propuesta manual y el ajuste automático se distinguen.

## Archivos
Cada operación crea una carpeta nueva dentro de `MillikanLab/Exportaciones`, usando un directorio temporal hasta completar todos los archivos. No se sobreescriben exportaciones anteriores. La figura actual contiene su archivo gráfico, CSV con los datos de la representación y configuración JSON con unidades en los títulos de ejes. El informe añade todas las figuras disponibles de los registros actualmente seleccionados (no un barrido de todas las gotas/segmentos), los CSV experimentales y de selección de archive.export sin referencias físicas, estadística JSON, réplicas CSV (valor vacío y estado «sin solución» para intentos fallidos), un resumen Markdown, informe PDF vectorial y fuente LaTeX compilable por separado. Si se elige PNG o SVG, se añaden copias PDF para LaTeX. El informe PDF contiene una portada/resumen de condiciones finales, modelos y limitaciones, seguida de las figuras. La preparación toma una instantánea del análisis; se rechaza un intento de guardado si cambia la sesión, selección o revisión del cálculo. Solo se exporta el resultado estadístico vigente y terminado.

## Pruebas y limitaciones
15 pruebas nuevas: opciones, series originales, histogramas, graduaciones, SVG/PDF, metadatos PNG, réplicas fallidas, no sobrescritura, limpieza de exportación incompleta, geometría del diálogo y rechazo de instantánea obsoleta. Prueba histórica separada: 8,822 muestras, 100 cargas, siete niveles; semilla 53 y 300 réplicas; 300 bootstrap y 247 Monte Carlo exitosos. Se generaron 12 figuras y un informe PDF de 13 páginas, renderizado e inspeccionado. La salida PNG real y el modal Pygame deben probarse en Windows; las pruebas de metadatos PNG no sustituyen esa validación. El informe es un resumen automático, no un manuscrito revisado ni un presupuesto completo de incertidumbres. La exportación se ejecuta de forma sincrónica; los PNG grandes o sesiones muy extensas pueden tardar. El código de LaTeX se entrega como fuente, sin requerir una instalación LaTeX en el equipo del simulador.

## Extensión de Fourier (60Z)

Exportar vista / informe incluye el estado actual del explorador, no modifica su selección ni el estimador. `fourier_explorador.json` registra método, filtro, banda, eje, frecuencia y separación del cursor, componentes y fase, fuentes aceptadas, progreso, orden y trayectorias. `fourier_fuentes.csv` contiene magnitudes y u en 10⁻¹⁹ C, índice de fila y gota física cuando la identidad es verificable. `fourier_*_suma.csv` registra índice acumulado, Re, Im y módulo; a partir de 2000 segmentos, se guardan extremos exactos de bloques, no todos los pares. La figura actual es estática; en Picos A/B se superponen las dos trayectorias con ejes isotrópicos, y el informe incluye las figuras individuales a la misma escala. Las réplicas de validación solo se incluyen cuando corresponden a los datos y ajustes vigentes. SVG/PDF son vectoriales; PNG requiere la ejecución gráfica. No se introduce una prueba estadística nueva.

## Estado de representación (61A–61B)
En Espectro absoluto se guarda `visible_components`, que distingue |H|, Re e Im. Las siete combinaciones no vacías son admisibles; ocultar el módulo no cambia los candidatos. La figura actual y el informe conservan el cursor, selección, banda y estado parcial vigentes; en A/B ambas trayectorias tienen la misma escala. Se guardan hasta 2000 segmentos (2001 extremos) por trayectoria, con índices acumulados, no un CSV de todos los pares. El espectro completo y las fuentes permiten reconstruir las sumas. Los archivos del estado no certifican exactitud física, ni contienen un video de la animación. Las pruebas 60Z y 61A verificaron SVG/PDF/CSV/JSON y componentes visibles; PNG en Windows sigue sujeto a comprobación local. Ver Guia/FOURIER_61B.md.
