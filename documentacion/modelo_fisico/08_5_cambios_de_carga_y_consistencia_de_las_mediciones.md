# 08.5 — Cambios de carga y consistencia de las mediciones

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Épocas y eventos
Cada gota nace con una carga entera n y época 0. Un cambio efectivo mediante `Lab.set_charge` cierra la lectura de esa gota, divide su segmento, incrementa `epoch` y registra `ionizacion` con `epoch_after`. Las operaciones idealizadas Ultima y Magical usan el mismo principio al cambiar efectivamente la carga. Un cambio n→n no abre época; volver a una carga anterior sí abre una nueva. La época distingue estados aunque tengan la misma carga.

## Integridad temporal
`Lab.charge_history` y `crosses_charge` validan las lecturas, segmentos, REC, importación y análisis. Un evento Poisson con tiempo subpaso precede a la observación al final del tick; un pulso manual posterior a una observación puede compartir su marca temporal. Desde 60P el identificador de época resuelve el empate: una lectura comenzada inmediatamente después de Corona es válida; una que atraviesa el cambio se rechaza. El final anterior al pulso se admite; ante datos históricos ambiguos no se inventa el orden. Los eventos con espera cero se ordenan respecto de la muestra del tick anterior.

## Reconstrucción
La regresión general agrupa por ID, método y época con aceite, atmósfera y separación compatibles. La carga permanece constante en el tramo; no se mezcla con otras épocas. Radio común ajusta un intercepto compartido y pendientes independientes entre épocas compatibles. El histórico puede reutilizar caída a 0 V de la misma identidad y método para estimar r sin fuerza eléctrica. El modo ponderado exige procedencia de ruido y evita tramos que compartan muestras. Ningún estimador necesita la carga o el radio verdaderos. Identificación asistida y eventos internos son ayudas del simulador, no detección experimental de saltos ocultos.

## REC y exportación
Desde 60OA, `App.capture()` usa `Lab.optical_projection()` sin modificar `visible`, las lecturas ni el rastreo. Los cuadros registran ID, coordenadas, época y estado de carga; los offsets de eventos y las condiciones permiten verificar la consistencia. La exportación sin referencia omite campos de verdad seleccionados, no impide reconstruirlos a quien tenga código/semilla. Los datos antiguos desincronizados no se reparan retroactivamente.

## Validación
60P reprodujo el fallo de inicio en el mismo tick y corrigió las rutas en physics, archive, estimator_comparison, result_inspector y spacing. 253 pruebas seleccionadas pasaron. No se cambiaron las leyes de ionización ni el modelo de deriva.
