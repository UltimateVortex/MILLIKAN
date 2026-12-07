# 06.7 — Colisiones y depósitos

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

**Base auditada:** 53D. **Implementación:** 53E.
**Código:** `physics.py` (`plate_hit`, `bridge_hit_fraction`, `Lab.step`, `_purge_active_drops`, `Drop`), `archive.py` (`export`), `visual.py` (manchas de aceite), `bench3d/test_plate_contacts.py`.

## 1. Alcance e hipótesis

Gotas esféricas de radio constante en aire medio en reposo. Eje y ascendente; placas planas en y=0 y y=d. Las dos placas son fronteras perfectamente absorbentes: al primer contacto la gota deja de estar suspendida y su volumen se transfiere a un depósito. No se resuelve el impacto hidrodinámico, el rebote, la deformación, la humectación, las fuerzas de imagen, el arrastre cerca de la pared ni la interacción entre gotas. No hay pared lateral absorbente en el modelo; salir del ocular no equivale a salir de la cámara. La profundidad es un parámetro óptico, no una coordenada dinámica.

## 2. Geometría y paso determinista

La región admisible para el centro es $r<y<d-r$ (1). Antes del 53E se usaba $0<y<d$, aproximación de punto material. Para el desplazamiento vertical propuesto $\delta y=v_t\Delta t$, con $\Delta t=1/120$ s, si el extremo cruza una frontera de centro $y_c$, la fracción del paso es $f=(y_c-y_j)/\delta y$ (2) y el instante de contacto es $t_h=(j+f)\Delta t$ (3). El evento se emite al procesar el tick j+1; se almacena aparte el instante fraccional. Una gota previamente solapada con la placa, por ejemplo de una sesión anterior, se deposita al principio del siguiente paso, f=0. No se reescriben los impactos históricos.

## 3. Contactos brownianos entre extremos

El incremento libre vertical sigue una normal de media $v_t\Delta t$ y varianza $s^2=2D\Delta t$ (4), con $D=k_BT/\beta$. La deriva y difusión son constantes dentro del paso. Para una sola frontera, dadas las distancias inicial $a>0$ y final $b>0$, el principio de reflexión da

$$P(\text{contacto}\mid a,b)=\exp(-2ab/s^2)=\exp[-ab/(D\Delta t)].\tag{5}$$

Si b<=0 el contacto es seguro. Si ambos extremos están dentro, `plate_hit` calcula las probabilidades para las dos placas y realiza un sorteo categórico (inferior, superior o ninguno); cuando ambas probabilidades son numéricamente cero no consume un número aleatorio adicional. La suma de probabilidades de frontera individual aproxima el problema de dos fronteras: se desprecian las trayectorias que podrían cruzar ambas durante un paso. La separación milimétrica frente a las fluctuaciones submicrométricas hace despreciable esta corrección en el régimen usual. No es una solución general para dos barreras arbitrariamente próximas.

### Tiempo de primer contacto condicionado

Sea $f\in(0,1)$ la fracción de primer contacto. La densidad condicionada al extremo libre y a que haya contacto es proporcional al producto de la densidad de primer paso desde a hasta cero y la densidad normal de transición desde cero hasta b en el tiempo restante. Por Markov y cancelación de la deriva al condicionar, para $u=f/(1-f)$ resulta

$$p(u)\propto u^{-3/2}\exp[-(a^2/u+b^2u)/(2s^2)].\tag{6}$$

Por identificación con la densidad de una inversa gaussiana, $u\sim IG(a/|b|,a^2/s^2)$ (7) para b distinto de cero; si b=0, $u=(a^2/s^2)/Z^2$, con Z normal estándar. `bridge_hit_fraction` usa el muestreo de inversa gaussiana con forma algebraicamente estable y devuelve $f=u/(1+u)$. La posición horizontal en ese instante también se condiciona al incremento horizontal libre $\delta x$:

$$x_h=x_j+f\delta x+\sqrt{s^2 f(1-f)}Z_x.\tag{8}$$

El ruido extra es independiente del puente vertical. Esto preserva la distribución de la posición horizontal para el tiempo de primer paso de una única placa. Se mantiene la hipótesis de movilidad constante hasta la frontera; no se integran fuerzas o difusión dependientes de la distancia a la pared. La ionización sigue discretizada al comienzo del paso y queda pendiente del bloque 08.

## 4. Registro y conservación del volumen

Por contacto se marca `alive=False`, se elimina el ID de `live`, se cierra la lectura seleccionada (sin añadir muestras de referencia) y se limpia la selección/visibilidad y segmento activo. El centro queda en r o d-r. El registro `contacto` conserva `tick`, `id`, `y_m` (plano de la placa, no centro), `x_m`; añade `center_y_m`, `impact_t_s`, `volume_m3`, `boundary_model=finite_radius_bridge_v1`. Los CSV conservan la columna temporal histórica tick/HZ; el tiempo fraccional está en datos_json. `center_y_m` y `volume_m3` solo se exportan si se solicita referencia, pues permitirían deducir directamente el radio verdadero. No se afirma que toda la exportación histórica sea ciega: se auditará en bloques 09–11.

El volumen $V_g=4\pi r^3/3$ (9) se suma una sola vez a la mancha de la placa correspondiente. `deposits` conserva el formato `[edge,x_m,volume_m3]`. Se fusiona con la primera mancha de la misma placa a menos de 100 µm horizontalmente; se actualiza su centro mediante $x'= (V_1x_1+V_gx_h)/(V_1+V_g)$ (10). Esta regla es una agregación visual, no coalescencia de gotas suspendidas ni un modelo de película líquida. El render 2D representa manchas mediante elipses de ancho limitado; no se cambia su aspecto. La suma de los volúmenes depositados es la suma de los volúmenes de las gotas que contactaron, salvo redondeo. La purga no crea manchas: es una extracción idealizada, no un contacto. El aceite no admitido en pulverización, el aerosol en tránsito y la extracción deben contabilizarse aparte si se hace un balance global; no se afirma conservación de masa de todo el aparato.

## 5. Pruebas

`python -m unittest discover -s bench3d -t . -q`: 198 pruebas ejecutadas, 197 correctas, 1 omitida (gráfica). Nueve nuevas pruebas de contacto: ambas placas y tiempo determinista, solapamiento inicial, ausencia de contacto y de RNG extra en el centro, probabilidad condicionada, CDF de primer paso, extremo cero, fusión y conservación de volumen, purga/serialización, exportación con/sin referencia. Se actualiza una aserción de 06.1 óptica que esperaba centro en el plano superior.

Dos ensayos de 30 000 realizaciones sintéticas, semillas 3 y 6, con varianza libre unitaria, frontera inferior aislada:

| Ensayo | Teoría | Simulación |
|---|---:|---:|
| Extremos a=b=0.5; contacto | 0.606531 | 0.607433 |
| a=1; primer paso antes de 0.25 del intervalo | 0.045500 | 0.045667 |
| a=1; primer paso antes de 0.50 | 0.157299 | 0.156633 |
| a=1; primer paso antes de 1 | 0.317311 | 0.313433 |
| a=1; extremo fuera al final (sin puente) | 0.158655 | 0.157467 |

La CDF de referencia es $\mathrm{erfc}[a/\sqrt{2s^2 f}]$ para deriva nula (11). Estas pruebas verifican el método en la frontera aislada y no calibran el depósito real. Las nuevas extracciones aleatorias al acercarse a una placa pueden cambiar la secuencia de resultados respecto a 53D, aunque guardar/restaurar el estado preserva la continuación con el algoritmo vigente. Las sesiones anteriores conservan mediciones, manchas y eventos; se aplica el nuevo algoritmo a pasos futuros. Pendiente prueba gráfica en Windows.

## 6. Referencias

- Stanford, A. Montanari, *Stat310B Notes*, sección 10.1, principio de reflexión y tiempos de primer paso: https://web.stanford.edu/~montanar/TEACHING/Stat310B/NOTES/amir_notes.pdf
- D. A. Steck, *Stochastic Processes*, sección de tiempos de primer paso de puentes brownianos: https://atomoptics.uoregon.edu/~dsteck/teaching/stochastic-processes/stochastic-notes.pdf
- Fichas internas 06.3, 06.4, 06.5 y 06.6.


**Actualización 53N:** con ionización continua, el tick físico puede subdividirse en intervalos de carga constante, usando varianza 2Dh y el mismo puente browniano en cada intervalo h. El impacto se fecha con el desplazamiento temporal del subintervalo. Se conserva DT global y la frecuencia de observación. Véase [08.4](08_4_estadistica_eventos_ionizacion.md).

## Validación 60O
Se contrastaron 180000 realizaciones de primer contacto de frontera aislada. Probabilidad teórica/simulada: hacia la placa 58.083/58.033 %, sin deriva 31.731/31.667 %, alejándose 12.960/12.992 %. Desviación máxima de nueve comparaciones 1.555 errores estándar binomiales. El modelo aproxima dos placas como fronteras aisladas dentro de un subintervalo; no es una solución exacta general de dos barreras. Se mantiene la conservación de volumen depositado.
