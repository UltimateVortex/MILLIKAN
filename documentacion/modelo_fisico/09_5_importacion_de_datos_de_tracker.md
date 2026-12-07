# 09.5 — Importación de datos de Tracker

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
Las posiciones de Tracker se convierten a SI y se contrastan con la toma, el tiempo, voltaje y época de carga registrados. Desde 60P se distingue el orden de un pulso y el inicio de un tramo en el mismo tick. No se atribuye automáticamente el presupuesto browniano/píxel nativo a observaciones externas: General ponderado conserva valores provisionales si falta procedencia suficiente. Para datos externos elegir un método compatible y documentar calibración e incertidumbres.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

## 1. Alcance

MILLIKAN incorpora posiciones externas de una trayectoria calibrada, vinculada a una lectura seleccionada del cuaderno. No abre proyectos `.trk`/`.trz`, no procesa imágenes ni detecta gotas desde un vídeo. Tracker permite exportar las coordenadas físicas de una trayectoria en texto delimitado, con selección de columnas y precisión. Referencia: [Tracker Help — Tracker Files, sección 7](https://opensourcephysics.github.io/tracker-website/help/datafile.html). Usar una sola trayectoria y las columnas `t`, `y`, preferiblemente con precisión completa. La calibración temporal y espacial debe realizarse previamente en Tracker.

## 2. Unidades y orientación

Sea `a` el factor a metros (1, 1e-3 o 1e-6) y `s` el signo del eje (1 arriba, -1 abajo). El importador transforma `y_SI = s*a*y_ext`. El origen vertical externo puede diferir del físico: una constante añadida a todas las posiciones no altera la velocidad ajustada. No se trata de una transformación completa de coordenadas; un eje inclinado, una escala variable o un origen móvil sí pueden afectar la pendiente.

Cabeceras reconocidas: `t`, `time`, `tiempo`, `t_s`, `t (s)` y equivalentes; `y`, `y_m`, `y_mm`, `y_um`, `y [μm]`, etc. Tiempo en segundos; no convierte automáticamente otras unidades temporales. Si la cabecera declara una unidad vertical, debe coincidir con el selector. Con cabecera genérica se asume la unidad elegida. Acepta UTF-8 con o sin BOM y delimitadores tabulación, punto y coma o coma. Puede haber preámbulo de hasta 24 líneas. Admite punto decimal, notación científica y coma decimal dentro de un campo (preferir tabulación o punto y coma; no usar separadores de miles).

## 3. Alineación temporal

Para tiempo relativo: `t_lab = t_ext - t_ext_inicial + t_ref_inicial`. El primer dato externo debe corresponder al inicio del tramo de referencia. Para tiempo absoluto: `t_lab = t_ext`; la columna ya debe contener tiempo experimental del simulador. No se deduce la relación entre reloj de vídeo y reloj experimental, ni se ajusta una escala temporal.

Se conservan solamente muestras dentro de `[t_ref_inicial, t_ref_final]`. Tolerancia histórica de 1e-7 s para errores de representación de los extremos; las muestras dentro de esta tolerancia se limitan a los límites del tramo. No se interpolan extremos. Se informa de la cantidad de muestras fuera y se conserva dicha cantidad en la procedencia. Deben quedar dos o más muestras, estrictamente crecientes, y una duración mínima de 0.25 s según `regress()`.

## 4. Correcciones de integridad

Antes de 53T se omitían filas no numéricas/no finitas y tiempos duplicados silenciosamente, y se elegía la primera columna t e y si había varias. Ahora se rechazan:

- Cabeceras ambiguas con múltiples columnas reconocidas como tiempo o posición vertical.
- Filas de longitud incompatible, celdas t/y vacías, datos no numéricos, NaN o infinitos (se ignoran líneas realmente vacías).
- Tiempos repetidos o decrecientes, incluso fuera del intervalo seleccionado. No se reordenan ni se descartan automáticamente.
- Archivos con más de un grupo en columnas reconocidas (`id`, `gota`, `lectura`, `toma`, `segmento`, `track`, `epoch`), o identificadores vacíos.
- Referencia temporal inválida, cambio de carga detectable en la lectura de referencia, ausencia de suficientes muestras dentro del tramo o duración insuficiente.

No se modifica el cuaderno al rechazar una importación. `Lab.add_reading` vuelve a comprobar los cambios de carga en el intervalo utilizado. Se conservan las restricciones del 08.5 sobre los límites de los eventos históricos. No se puede detectar un cambio de gota no etiquetado, una desaparición que no figure como celda ausente, ni comprobar si un archivo externo corresponde realmente a la lectura seleccionada. Se permiten intervalos de muestreo desiguales; no se presupone una frecuencia de vídeo. El usuario debe verificar continuidad, identidad y condiciones constantes.

## 5. Reconstrucción experimental

La lectura queda etiquetada como `Tracker`; utiliza `regress` (09.2), con tiempos alineados y posiciones convertidas a SI. Los metadatos de id, época, aceite, atmósfera, separación y voltaje se heredan de la lectura vinculada. Los valores de referencia n_ref no intervienen en la pendiente ni en la reconstrucción individual. `Lab.results()` mantiene separados los métodos de medida; para obtener carga con Tracker se requieren lecturas importadas de la misma gota, una caída a 0 V para inferir el radio y por lo menos dos valores distintos de V en la época estudiada. No cambia el estimador de radio/carga ni el colectivo de e.

En el ensayo sintético (radio 0.74 µm, aceite mineral, carga +3e), tres archivos de deriva ideal a 0, +300 y -300 V recuperan 0.74 µm y +3e. Alterar el radio y la carga internos después de importar no cambia el resultado. No equivale a una validación con vídeo real.

## 6. Procedencia y exportación

`archive.import_track` añade `tracker_import` a la nueva lectura mediante `Lab.add_reading`. Se guarda con la sesión SQLite y se exporta a `tracker_importaciones.csv`: identificador de lectura nueva/origen, nombre base del archivo (no ruta completa), SHA-256 de los bytes originales, unidad, signo, modo temporal, tiempo externo inicial, límites de referencia, número de muestras del archivo/usadas/fuera. El hash permite comprobar una copia del archivo, no autenticar su contenido ni demostrar su correspondencia con la gota. No se almacena el archivo original completo. Los CSV `tracker_importado.csv` y `muestras_por_tramo.csv` mantienen su estructura y contienen las posiciones transformadas de las lecturas aceptadas. Importaciones anteriores sin procedencia no se alteran ni se reconstruye su información ausente.

## 7. Procedimiento práctico

1. Seleccionar una grabación continua, sin pausas ni cambios de carga o condiciones, y calibrar escala con la retícula o barra de referencia del ocular; comprobar que el eje vertical está alineado.
2. Verificar el tiempo de los cuadros en Tracker. Una grabación de pantalla puede no reproducir exactamente el reloj experimental de MILLIKAN; no asumir equivalencia automática.
3. Seguir una gota, recortar al tramo de referencia y exportar datos físicos `t` e `y` con precisión completa, no coordenadas de imagen ni número de cuadro como tiempo.
4. En el cuaderno de MILLIKAN, seleccionar la lectura correspondiente y abrir Importar Tracker. Elegir unidad, orientación y tiempo relativo o absoluto. Importar por selector o arrastrar archivo.
5. Revisar el conteo de muestras, pendiente, residuos y unidades. Repetir para caída libre y campo aplicado dentro de las condiciones correspondientes.

## 8. Pruebas y límites

`bench3d/test_tracker_import.py`: 12 pruebas nuevas (preámbulo y tabulación/decimal local, recorte absoluto y relativo, metadatos, filas inválidas, tiempos, cabeceras, grupos, duración, codificación/referencia, cambios de carga, reconstrucción independiente, persistencia y exportación). La suite reconstruida ejecutó 326 pruebas: 325 correctas, 1 omitida, 0 fallos. Compilación sintáctica de los tres módulos modificados. No se ejecutó Tracker ni la interfaz de Windows; queda pendiente una prueba de interoperabilidad con un archivo exportado por el usuario. No se corrige la sincronización de una grabación externa, no se detecta la identidad por imágenes, no se impide importar dos veces el mismo archivo y no se estima la incertidumbre de calibración. Esta última y el tratamiento de lecturas correlacionadas pertenecen a 09.6 y 10. Se mantienen física y estimadores sin cambios.
