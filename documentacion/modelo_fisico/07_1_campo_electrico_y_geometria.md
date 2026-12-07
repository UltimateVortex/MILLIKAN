# 07.1 — Campo eléctrico y geometría de placas

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
V es potencial inferior menos superior; E_y=V/d. El campo apagado equivale a V efectivo cero. El modelo no calcula campos de borde. La geometría se fija durante la sesión de medición; los estimadores generales requieren condiciones compatibles y no mezclan tramos con distintas separaciones. El intervalo ordinario de d es 4–8 mm.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**MILLIKAN · Auditoría 53G · Base 53F**

## 1. Alcance

Se verifica el modelo de placas paralelas, su convención de signos, la separación variable, la geometría paramétrica del banco y la calibración espacial. No se resuelve un problema electrostático tridimensional. La ficha describe el código de 53F, conservado en 53G. Véanse también 06.3, 06.4, 06.7 y 06.8.

## 2. Hipótesis y ecuaciones

La placa inferior está en y=0 y la superior en y=d; el eje físico positivo apunta hacia arriba. Se considera un medio homogéneo, campo uniforme vertical, placas ideales equipotenciales y se desprecian bordes, perforación, campo de las gotas y cargas de imagen. El voltaje firmado representa la diferencia de potencial inferior menos superior, no el potencial absoluto de ninguna placa.

$$\mathcal E_y=-\partial_y\phi=\frac{\phi_{\rm inf}-\phi_{\rm sup}}{d}=\frac{V}{d}.\tag{1}$$

$$V=\begin{cases}sV_{\rm ajuste},&\text{campo ON},\\0,&\text{campo OFF},\end{cases}\qquad s\in\{-1,1\}.\tag{2}$$

$$q=ne,\qquad F_e=q\mathcal E_y,\qquad v_t=\frac{neV/d-W_{\rm ef}}{\beta}.\tag{3}$$

Unidades internas: V en voltios, d en m, campo en V/m, carga en C, fuerza en N. La etiqueta ocular muestra magnitud en kV/m y flecha según signo. Para campo apagado la magnitud aplicada es cero aunque se conserve el ajuste de voltaje.

## 3. Parámetros y conversiones

| Magnitud | Valor | Procedencia |
|---|---|---|
| Separación inicial | 0.008 m | `physics.GAP` |
| Separación mínima | 0.004 m | `physics.GAP_MIN` |
| Paso del deslizador | 0.00001 m = 0.01 mm | `app.py`, rama `gap` |
| Voltaje máximo ajustable | 2000 V | `physics.VMAX` |
| Radio exterior de electrodos 3D | 25 mm | `bench3d.geometry.build` |
| Espesor de cada electrodo 3D | 2 mm | ídem |
| Radio de perforación superior 3D | 0.5 mm | ídem |
| Radio de apertura del ocular | 229/230000 m | `physics.RIM/PX` |
| Margen del centro óptico a placa | 1.05 mm | `physics.OPTICAL_MARGIN` |

| d (mm) | Campo a 300 V (kV/m) | Campo a 2000 V (kV/m) |
|---:|---:|---:|
| 4 | 75 | 500 |
| 6 | 50 | 333.333… |
| 8 | 37.5 | 250 |

Valores de magnitud con campo activo. A voltaje fijo, disminuir d de 8 a 4 mm duplica la fuerza eléctrica; no duplica necesariamente la velocidad total porque el peso efectivo no cambia.

## 4. Implementación

- `physics.Lab.voltage`: devuelve `self.volts*self.sign if self.field else 0`.
- `physics.velocity`: `return (n * E * voltage / gap - weight(r, OILS[oil], air)) / drag(r, air)`. La constante `E` de Python es la carga elemental, no el campo. `Lab.step()` proporciona `self.voltage`, `self.air` y `self.gap`.
- `Lab.set_gap`: rechaza cambios si `mounting_locked` (pulverizaciones, gotas, bulbo presionado o lecturas), verifica el intervalo 4–8 mm, desplaza el centro óptico conservando su altura relativa a la placa superior cuando es posible y lo limita al intervalo permitido. Registra `montaje` con `placas_m`. Un disparo que no produce gotas puede fijar igualmente el montaje al incrementar `shots`.
- `Lab.snapshot/restore`: preserva la separación y rechaza una separación fuera del rango admitido. Las lecturas guardan `placas_m`; la reconstrucción usa la separación fija de la sesión. Los detalles del historial de voltaje se auditarán en 07.2 y 07.4.
- `app.py`: modal `mount` permite ajustar antes de fijar montaje; muestra la magnitud hipotética con la tensión ajustada. El ocular muestra la magnitud realmente aplicada. Cambiar d desde el deslizador cierra la captura abierta. El nuevo experimento desde una sesión existente vuelve al valor inicial de 8 mm; una configuración previa sin sesión puede conservarse.

## 5. Correspondencia geométrica

`bench3d.controller` convierte `Lab.gap` de m a mm al construir `geometry.Params(d=...)`; la clave de caché incluye d. En el sistema 3D, centrado en el plano medio, las caras interiores se sitúan en z=−d_mm/2 y z=+d_mm/2. La transformación de una altura física es z_mm=1000(y−d/2). Esta relación es geométrica; los trazadores visuales del aerosol 3D no son gotas medibles del motor.

`geometry.build` construye el electrodo inferior como disco y el superior como anillo con perforación central. Con `z=(p.d+2)/2`, los intervalos de las mallas son [−z−1,−z+1] y [z−1,z+1], cuya distancia entre caras internas es exactamente p.d. El banco 2D usa `yb = yt + (base_y-yt)*lab.gap/GAP`, dejando fija la cara superior de su esquema. La posición de las gotas usa y/gap; es una representación esquemática, no una escala de medición.

`Animation.read` toma el signo del voltaje aplicado y calcula una ganancia gráfica `round(clamp(sqrt(abs(voltage)/gap/500000)),2)`. `field_mesh` restringe las líneas a la separación con un pequeño margen. El brillo, las flechas y los pulsos son indicadores, no líneas calculadas por un solucionador de Laplace. El banco 3D usa cables de colores fijos; su interpretación junto con los indicadores de polaridad se deja a 07.4. No se identifica automáticamente el cable rojo con un potencial positivo en toda conmutación.

La escala óptica es independiente de d: 0.20 mm/división. El intervalo admisible del centro es [0.00105, d−0.00105] m; toda la apertura circular queda dentro del espacio entre electrodos.

## 6. Límites de validez

Las dimensiones 3D implican d/R entre 0.16 y 0.32. No son placas infinitas. El orificio superior rompe la condición de una superficie equipotencial plana continua: el campo local puede desviarse del valor V/d especialmente cerca de la entrada del aerosol (15–40 µm por debajo de la placa). La frontera superior absorbente del motor abarca toda la superficie ideal, incluso donde se dibuja el orificio. No se modela la salida por la perforación. No se puede deducir un error porcentual fiable a partir de d/R solamente. Una corrección cuantitativa requeriría condiciones de frontera, geometría medida y solución de Laplace, además de adaptar la reconstrucción de carga. Se conserva el modelo idealizado por coherencia con los objetivos didácticos y el estimador actual. No implica calibración electrostática real.

## 7. Verificación

`bench3d/test_field_geometry.py`: seis pruebas de fuerza firmada (120 combinaciones de separación, voltaje, carga y signo), persistencia y límites del montaje, bloqueo del ajuste, desplazamiento real de un paso, caras internas y perforación de las mallas, y límites y ganancia de la visualización 3D. Se añaden a las pruebas anteriores de geometría, óptica, colisiones y balance de fuerzas. Pruebas CPU, sin necesidad de ejecutar el renderizador OpenGL. Suite general: 213 ejecutadas, 212 correctas, 1 omitida, 0 fallos (18.759 s). Comprobación visual en Windows pendiente.

## 8. Decisión

No se cambia el motor ni la interfaz en 53G. Se añaden pruebas y documentación. El campo uniforme se mantiene como hipótesis explícita; el estudio de polaridad, equilibrio e indicadores se continúa en los subbloques 07.2–07.4.
