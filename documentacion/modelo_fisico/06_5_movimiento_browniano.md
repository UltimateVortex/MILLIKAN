# 06.5 — Movimiento browniano

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

**Versión auditada:** 53B. **Paso documental y de validación:** 53C.
**Implementación:** `physics.py` (`KB`, `DT`, `drag`, `velocity`, `Lab.step`, `Lab.project`, `Lab.observe`, `Lab.change`, `Lab.snapshot`, `Lab.restore`); `tracking.py` (`Tracks.sample`, `Tracks.split`); `app.py` (control `brown`).

## 1. Objetivo y alcance

Modelar las fluctuaciones térmicas en el desplazamiento de las gotas y su efecto sobre la medición. El motor utiliza dinámica sobreamortiguada en dos dimensiones, no una simulación molecular. El ruido actúa sobre las coordenadas físicas, no únicamente sobre la representación gráfica. Se conserva íntegramente el motor de 53B: la auditoría no encontró un error en la amplitud del ruido.

## 2. Fundamento físico

Sea r el radio de la gota, T la temperatura absoluta, η la viscosidad dinámica del aire, Cc el factor de Cunningham (06.4), β el coeficiente de arrastre (06.3), m la masa y F la fuerza externa neta sin arrastre. En el modelo de Langevin:

$$m\,d\mathbf v/dt=\mathbf F-\beta\mathbf v+\boldsymbol\xi(t).\tag{1}$$

Para un baño térmico ideal, el ruido tiene media cero y covarianza $\langle\xi_i(t)\xi_j(t')\rangle=2k_BT\beta\,\delta_{ij}\delta(t-t')$. La relación de fluctuación-disipación vincula ruido y resistencia. Como la relajación inercial $\tau=m/\beta$ es del orden de microsegundos (06.3), mucho menor que el paso 1/120 s, el modelo elimina la velocidad inercial. La ecuación de Langevin sobreamortiguada es

$$d\mathbf R=\frac{\mathbf F}{\beta}dt+\sqrt{2D}\,d\mathbf W_t,\qquad D=\frac{k_BT}{\beta}=\frac{k_BT C_c}{6\pi\eta r}.\tag{2}$$

Aquí $\mathbf R=(x,y)$ y las dos componentes de Wiener son independientes. El eje y positivo apunta hacia arriba. La fuerza horizontal determinista es cero; la vertical es eléctrica menos peso efectivo. En condiciones constantes, la media del desplazamiento es $(0,v_t t)$ y la covarianza del desplazamiento residual es $2Dt I_2$.

$$\langle |\Delta\mathbf R-\langle\Delta\mathbf R\rangle|^2\rangle=4Dt.\tag{3}$$

El factor 4 es para dos dimensiones; en una componente es 2. No confundir con 6Dt de difusión tridimensional.

## 3. Parámetros y unidades

| Símbolo | Código | Valor o unidad |
|---|---|---|
| kB | `KB` | 1.380649e-23 J/K (SI exacto) |
| T | `air.temperature_K` | 273.15–313.15 K |
| p | `air.pressure_Pa` | 60000–110000 Pa |
| r | `d.r` | 0.52–0.96 µm al nacer |
| β | `drag(d.r, self.air)` | kg/s |
| D | expresión implícita `KB*T/drag(...)` | m²/s |
| Δt | `DT=1/HZ`, `HZ=120` | 0.008333333 s |
| σ | `sigma` | m |
| brown | `Lab.brown` | booleano; activado por defecto |

Dimensionalmente, kBT es J = kg m²/s² y β es kg/s. Por tanto D tiene unidades m²/s; sqrt(2DΔt) tiene unidades m. El modelo de arrastre es el elegido por la atmósfera de la sesión; tanto el histórico lineal como Allen–Raabe utilizan la misma relación de Einstein sin introducir un segundo Cc.

## 4. Algoritmo histórico de 53C (antecedente; véase implementación vigente al final)

Fragmento literal de `Lab.step()` en 53B, conservado en 53C:

```python
dy=velocity(d.r,d.oil,d.n,self.voltage,self.air,self.gap)*DT
dx=0.
if self.brown:
    sigma=math.sqrt(2*KB*self.air.temperature_K/drag(d.r,self.air)*DT)
    dx=self.rng.gauss(0,sigma);dy+=self.rng.gauss(0,sigma)
```

En el interior de la cámara, sin contacto, se actualiza `d.x+=dx;d.y+=dy`. Es decir,

$$x_{j+1}=x_j+\sigma Z_x,\quad y_{j+1}=y_j+v_t\Delta t+\sigma Z_y,\quad \sigma=\sqrt{2D\Delta t}.\tag{4}$$

Zx, Zy son normales estándar pseudoaleatorias independientes en el modelo. Euler–Maruyama coincide con la ley de transición exacta libre cuando deriva y difusión son constantes durante el intervalo. No implica exactitud para cruces de pared dentro del paso, ni para el instante de ionización. La ionización se procesa antes del desplazamiento. Hasta 53D, el contacto se detectaba por el extremo del paso y se interpolaba linealmente. Desde 53E se utiliza radio finito y puente browniano para resolver contactos entre extremos; véase 06.7. No se modela la coordenada de profundidad como difusión dinámica: `depth` controla el enfoque.

Al apagar `brown`, el código omite ambas extracciones gaussianas: el movimiento pasa a ser determinista si no hay ionización ni otros eventos. Es un modo de control educativo, no una condición térmica real. `Lab.change('brown', ...)` cierra la lectura activa, divide las trazas y registra el cambio en `events`. Durante pulsos cinematográficos `Lab.step` ejecuta `pulse_step()` y retorna antes de avanzar el reloj experimental o generar ruido de difusión. Una cinemática que modifica cargas puede consumir otros números aleatorios. La película de pulverización tiene una lógica distinta; no extender esta afirmación a todas las animaciones.

## 5. Resultados numéricos históricos

Aire estándar del 53B (293.15 K, 101325 Pa, Allen–Raabe):

| r (µm) | D (µm²/s) | σ por paso (µm) | σ a 1 s (µm) |
|---:|---:|---:|---:|
| 0.52 | 26.191818 | 0.660704 | 7.237654 |
| 0.74 | 17.693782 | 0.543044 | 5.948745 |
| 0.96 | 13.344782 | 0.471607 | 5.166194 |

## 6. Medición y resolución óptica

El motor conserva posiciones de punto flotante en metros. `Lab.project` devuelve `round(d.x*PX), round((self.center-d.y)*PX)` con PX=230000 píxeles lógicos/m; un píxel corresponde a 4.347826 µm. Para la gota de referencia el ruido por paso es 0.125 píxeles lógicos RMS, de modo que no todos los incrementos son observables individualmente. No aumentar artificialmente D para que el efecto sea más visible. `Lab.observe` se ejecuta cada dos ticks (60 Hz) en régimen normal y guarda coordenadas observadas cuantizadas; `Tracks.sample` registra trazas cada 12 ticks (10 Hz). `reference_track` registra posiciones físicas de la gota seleccionada, como referencia de validación, no como observación experimental. Oclusión/visibilidad y enfoque afectan la observación.

Para una estimación ideal de velocidad mediante dos extremos separados por t, descontando la deriva:

$$\widehat v=(y(t)-y(0))/t,\qquad \operatorname{Var}(\widehat v)=2D/t.\tag{5}$$

En la gota de referencia, la desviación estándar de velocidad debida solo al ruido térmico es 5.949 µm/s a 1 s, 2.660 µm/s a 5 s y 1.881 µm/s a 10 s. Estos no son errores totales del instrumento. Los desplazamientos brownianos integrados generan posiciones temporalmente correlacionadas; no tratar todos los residuos de un ajuste de trayectoria como observaciones independientes. El cálculo de incertidumbre de las lecturas reales se revisará en el bloque 09; la ecuación (5) no describe exactamente la incertidumbre de una regresión con múltiples puntos, cuantización o selección por visibilidad.

## 7. Reproducibilidad

`Lab.rng=random.Random(self.seed)` es un único generador para el ruido y otros procesos aleatorios (radios, carga inicial, ionización, etc.). `snapshot` guarda el estado completo de `rng` y `restore` lo recupera con `setstate`, incluyendo conversiones de listas JSON a tuplas. La continuación del ruido para una misma secuencia de acciones se verifica en las pruebas. Activar/desactivar ruido cambia el número de llamadas al generador y puede alterar las realizaciones futuras de otras variables; una comparación con la misma semilla no garantiza que las pulverizaciones posteriores sean idénticas. No separar flujos aleatorios en este paso, para preservar la implementación y evitar alterar la reproducibilidad histórica. La semilla no equivale a una muestra experimental independiente real.

## 8. Validación automatizada

`bench3d/test_brownian.py`: ocho pruebas. Semilla 5305. Conjunto artificial de gotas en el interior de la cámara, con ionización apagada, sin interacciones ni depósitos; las pruebas estadísticas usan posiciones físicas y restan la deriva calculada. Las gotas coincidentes son réplicas del proceso libre, no una pulverización real. Cuatro combinaciones (R_MIN/estándar, R_REF/histórico, R_MAX/313.15 K y 60 kPa, R_REF/273.15 K y 110 kPa) de 6000 gotas a un paso. Se verifican media, varianza y correlación con tolerancia 6.5% sobre desviación estándar teórica para la media, varianza relativa y correlación absoluta. Con 2000 gotas se comprueba crecimiento temporal a 0.1, 0.5 y 1 s (tolerancia 11%). Los márgenes son criterios de regresión estadística, no intervalos de confianza formales.

| t (s) | σ teórica (µm) | σx muestral (µm) | σy muestral (µm) |
|---:|---:|---:|---:|
| 0.0083333 | 0.543044 | 0.553769 | 0.544727 |
| 0.1 | 1.881158 | 1.888869 | 1.896866 |
| 0.5 | 4.206398 | 4.238112 | 4.198627 |
| 1 | 5.948745 | 6.097794 | 6.016260 |

Correlación x-y a 1 s: -0.00193493. Pruebas adicionales: equilibrio de deriva conserva difusión, desactivar ruido no consume RNG en ausencia de otros eventos, recuperación de estado JSON reproduce posiciones futuras, cambio de control divide trazas, pulso visual conserva tiempo y ruido, cuantización de coordenadas proyectadas. Las ocho pruebas específicas pasan. Las pruebas no constituyen una calibración experimental del ruido ni una validación de todo el proceso de observación.

## 9. Limitaciones y decisión

Aire medio en reposo, ruido blanco, difusión isotrópica en plano, radio fijo, sin correlaciones hidrodinámicas entre gotas, sin difusión perpendicular al plano, sin dependencia espacial de movilidad cerca de paredes, sin memoria inercial ni colisiones moleculares explícitas. Válido como modelo sobreamortiguado en el interior de la cámara, sujeto a la validez de la corrección de arrastre y al intervalo temporal. Conservar el algoritmo y la amplitud de ruido. Revisar la detección de depósitos (06.7) y las incertidumbres de medición (09) independientemente.


**Actualización 53N:** con ionización continua, el tick físico puede subdividirse en intervalos de carga constante, usando varianza 2Dh y el mismo puente browniano en cada intervalo h. El impacto se fecha con el desplazamiento temporal del subintervalo. Se conserva DT global y la frecuencia de observación. Véase [08.4](08_4_estadistica_eventos_ionizacion.md).

## Implementación vigente
`Lab.advance_drop` aplica la varianza 2Dh por coordenada en cada subintervalo entre saltos de ionización y usa puente browniano para los contactos. El tick global sigue siendo 1/120 s. Clock Up/Down congela el ruido durante la técnica. 60O: 9000 gotas, tres radios y un segundo simulado; desviaciones teóricas 7.2377, 5.9487 y 5.3659 µm, medidas x 7.1852, 5.9009 y 5.3764 µm, y 7.3022, 5.9270 y 5.4387 µm. Las correlaciones entre x e y fueron pequeñas; el modelo no añade ruido artificial para visibilidad.
