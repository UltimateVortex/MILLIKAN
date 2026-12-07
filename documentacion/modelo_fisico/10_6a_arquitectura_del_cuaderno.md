# 10.6a — Arquitectura del cuaderno

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Arquitectura vigente de MILLIKAN
Python y pygame-ce 2.5.8 (requirements.txt); App coordina navegación y eventos, `physics.Lab` mantiene el estado y `simulation_clock.FixedClock` agenda los pasos. `bench3d/`, `optics.py`, `visual.py` y `native_render.py` representan el montaje y el ocular. `tracking.py` adquiere posiciones; `session_reconstruction.py`, `general_uncertainty.py`, `shared_reconstruction.py`, `weighted_audit.py`, `spacing.py` y `spacing_validation.py` realizan análisis. `archive.py` conserva sesiones SQLite; `figure_export.py` exporta figuras. `education/` gestiona guía, experiencias y presentaciones; `clock_cinema.py` y `chronos_launcher.py` conectan efectos/reproductor Chronos. Cine Studio es una herramienta de autoría separada. El código de Chronos y algunos recursos no se incluyeron en la exportación auditada. El cuaderno distingue datos, reconstrucción, cuantización y diagnóstico estadístico: navegar o cambiar el aspecto de una figura no cambia las observaciones.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

## Alcance
Reorganización de la interfaz, sin cambiar la física, la reconstrucción, la búsqueda de la separación ni los formatos de datos. Se conservan las fuentes, colores y coordenadas lógicas 1280×720; el escalado existente adapta el diseño a la pantalla de 1920×1080.

## Navegación y datos
`book_navigation.py` define cinco pestañas principales y sus rutas. `charges` sigue siendo una vista interna de Resultados para conservar `TrackNotebook.draw_charges()` y el recorrido guiado. Rastreo tiene un acceso directo a esa vista; se puede regresar al resultado individual. Ctrl+Tab y Ctrl+Mayús+Tab recorren las cinco pestañas; Tab sin modificadores conserva su acción anterior. Al cambiar la vista, se invalidan las zonas clicables anteriores. La rueda cambia tramos solamente en Lecturas/Resultados y mantiene la paginación de rastreo; no altera la selección en Cuantización o Estadística.

- Lecturas: tabla histórica, gráfica, selección de tramo, resumen individual, referencia opcional, comparación, REC, importación y exportación.
- Rastreo: reutiliza `TrackNotebook.draw()` sin alterar el registro. `notebook.py` fue recuperado de Paso37D y coincide con el manifiesto del 53Z; no se distribuye nuevamente.
- Resultados: selección por ID, época y método; usa `ReadingMotion.observe()` y el estimador `Lab.results()` sin filtrar. La pestaña muestra cantidades de reconstrucciones completas, no un número de gotas independientes.
- Cuantización: reutiliza `fit_measurements()`, `book_spacing()` y las acciones de ajuste del 53Y. El conjunto combinado conserva la deduplicación original entre rastreo y lecturas; aún puede contener diferentes métodos/épocas de una misma gota. El contador es anterior a la exclusión de cargas no resueltas. La propuesta guardada puede proceder de un ajuste anterior o del rastreo; el botón Ajustar separación en esta vista utiliza el conjunto combinado actual.
- Estadística: contadores reales; no ejecuta ni presenta bootstrap, Monte Carlo o barras de incertidumbre ficticias. Su integración queda en 54F.

El modo de demostración temporal conserva el panel combinado anterior de Lecturas y sus controles de ajuste, con la misma ruta histórica de cargas de rastreo. Se reubica el acceso REC para no superponerlo con las nuevas pestañas. La interfaz normal separa resultados individuales de cuantización.

## Decisiones y límites
No se añaden todavía casillas para excluir lecturas, ejes/zoom de gráficas ni barras de error; corresponden a 54B–54F. Los resultados actuales siguen utilizando todas las lecturas válidas del grupo. No se modifica ninguna medición al navegar. Los botones de exportación conservan las reglas de las sesiones temporales.

## Validación
Pruebas sin SDL: rutas, geometría de pestañas, ciclo de teclado, selección por grupo, contadores, despacho de las seis vistas (cinco pestañas y la subvista histórica), estados vacíos, conservación de la demo, referencia oculta y limpieza de zonas clicables. Se verifica la compilación de los módulos. No se dispone de Pygame ni del árbol gráfico íntegro en el entorno de auditoría; las pruebas de despacho usan dobles de las superficies y controles. Se requiere verificación real en Windows, incluyendo textos, escalado y recorrido de presentación.
