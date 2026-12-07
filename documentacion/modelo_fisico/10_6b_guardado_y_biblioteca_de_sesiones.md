# 10.6b — Guardado y biblioteca de sesiones

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Persistencia vigente
SQLite v3 separa `session`, `history` y `takes`. El guardado incremental utiliza bloques comprimidos, transacciones y revisión de concurrencia. Desde 60S se exigen metadatos de longitud de historiales, tomas y lectura pendiente; se rechazan inconsistencias sin intentar inventar información perdida. Los lectores v1/v2 se conservan. Las dos sesiones 60R se recuperaron con 14204 y 14533 posiciones. El método y los metadatos de incertidumbre permanecen guardados. La integridad de sesiones no equivale a una garantía de recuperación ante fallo de disco; hacer copias de seguridad.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

## Alcance

El 54A mostró que la biblioteca se llenaba de experimentos sin mediciones, porque `App.new()` reservaba una ruta y ejecutaba inmediatamente un guardado. El nuevo paso mantiene la ruta reservada para conservar la lógica de navegación y reloj, pero separa su existencia lógica de la existencia del archivo.

## Política de persistencia

- Una sesión nueva ordinaria o guiada sin datos no se escribe al disco. Una sesión de demostración que ya contiene datos sí puede guardarse al iniciar; las demostraciones temporales (`LiveSession`) siguen excluidas del guardado.
- `has_experimental_data(lab)` considera lecturas terminadas, lecturas en curso, filas de rastreo y cuadros REC (incluidos los cuadros sin gotas). La observación pasiva, los ajustes, la pulverización y los eventos sin medición no crean archivos por sí solos.
- El primer registro experimental habilita el guardado silencioso en el bucle de la aplicación. Si falla, el ciclo periódico puede reintentarlo. Se mantienen los 35 s entre guardados periódicos y el guardado al salir/cambiar de sesión. Un guardado manual fuerza la creación aun sin datos.
- Una sesión existente se actualiza en su misma ruta. Abrir explícitamente un archivo externo conserva la política anterior: se crea una copia local, sin sobrescribir el original.
- Las lecturas en curso se protegen para evitar perder observaciones; aunque después se invalide un tramo demasiado corto, una sesión ya creada se conserva.
- No se cambia el formato SQLite v3 ni las ecuaciones físicas, estimadores o exportaciones. Solo se añade el metadato UI opcional `session_kind` (`regular`, `guided`, `demo`, `unknown`). Las sesiones antiguas sin ese metadato se clasifican como guiadas si `lab.guided` es verdadero y como desconocidas en los demás casos.

## Biblioteca

`session_library.py` lee las cabeceras SQLite en modo solo lectura, con compatibilidad de formatos 1–3; en v3 aprovecha los contadores de los historiales y las tomas. No deserializa todas las trayectorias para mostrar la lista. La lectura de la cabecera no sustituye la comprobación de integridad que hace `archive.load()` al abrir un archivo.

La biblioteca se actualiza al entrar, regresar de los detalles, administrar una sesión o pulsar Actualizar, no en cada fotograma. Filtros: Con datos (predeterminado), Todas, Sin mediciones, Guiadas / demo. Las cabeceras ilegibles permanecen visibles en Todas. La vista de detalles presenta lecturas, muestras de rastreo, cuadros REC, observaciones pasivas, tiempo experimental y lectura en curso. El filtro de demostraciones no puede identificar demostraciones antiguas no etiquetadas.

Renombrar conserva el contenido y no sobrescribe nombres existentes. El diálogo usa PowerShell/Windows Forms mediante Microsoft.VisualBasic en Windows y tkinter fuera de Windows. La opción Archivar sin mediciones requiere confirmación explícita y mueve un único archivo local a `Sesiones_archivadas`, sin borrarlo. Antes de moverlo se comprueba su cabecera, se carga el contenido completo y se verifica otra vez que no tiene mediciones; no se permite archivar archivos ilegibles, con datos, activos en la aplicación, enlaces simbólicos o archivos con sidecars de SQLite. No se gestionan sesiones simultáneamente abiertas por otras instancias: cerrar las otras copias antes de administrar archivos.

Para recuperar una sesión archivada, mover el `.millikan` de vuelta a `Sesiones` con MILLIKAN cerrado (sin sobrescribir otros archivos), o arrastrarlo a la ventana para abrir una copia local. No se realiza ninguna eliminación ni migración masiva automática. La búsqueda textual y el archivado por lotes quedan fuera de este parche.

## Validación

Pruebas con SQLite temporal real: guardado vacío omitido, guardado manual y actualización, lectura completa y pendiente, rastreo/REC, observaciones pasivas, importación explícita y demostraciones temporales, filtros y cabeceras dañadas, versión 1, renombrado sin colisiones, archivado reversible, protección de datos y archivos externos, consulta de cabeceras sin modificación. La sesión histórica Rastreo_100_gotas.millikan se reconoce con 8822 muestras de rastreo. No se incluyen sesiones del usuario en el ZIP. La validación de la interfaz, el diálogo de renombrado y el comportamiento con archivos abiertos en Windows debe realizarse en el equipo del usuario.

## Cierre seguro (54N)

El menú de pausa, Salir, Alt+F4 y el cierre de ventana comparten la confirmación. Con cambios persistentes sin guardar: Guardar y salir, Salir sin guardar o Cancelar. El reloj y el autoguardado se suspenden en el diálogo. Descartar conserva el último archivo guardado; un error de escritura mantiene la aplicación abierta. Se conserva el formato SQLite y no se guardan sesiones temporales de demostración.
