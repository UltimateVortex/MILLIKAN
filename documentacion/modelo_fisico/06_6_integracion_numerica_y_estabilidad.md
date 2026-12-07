# 06.6 — Integración numérica y estabilidad

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Ecuación estocástica y paso
Aproximación sobreamortiguada: deriva v_t=(qV/d−W)/β, D=k_BT/β. Para cada subintervalo h de coeficientes constantes, Δx=√(2Dh)Z_x y Δy=v_t h+√(2Dh)Z_y, con normales estándar independientes. Sin Browniano, los términos aleatorios se anulan. Es Euler–Maruyama, exacto en distribución de transición libre con coeficientes constantes, no exactitud global ante fronteras. Los saltos Poisson subdividen el tick; el primer contacto con una placa puede interrumpir el subintervalo (06.7, 08.4).

## Relojes independientes
| Subsistema | Cadencia |
|---|---|
| Integración | 120 Hz simulados, DT=1/120 s |
| Observación óptica | 60 Hz simulados |
| Rastreo múltiple | 10 Hz simulados |
| Interfaz | objetivo 60 FPS (menú 30) |
| Cronómetro | tick/120 s |
| REC | como máximo una muestra por tick dibujado |

`FixedClock.advance()` acumula ms aceptados × Hz × factor temporal. Para cada 1000 unidades ejecuta un paso y comprueba si el objetivo continúa activo. α=2^k, k entero de −4 a 4. Se admite como máximo 250 ms reales por cuadro y, cuando α>1, 500 ms escalados: hasta 60 pasos, no siempre 30. El multiplicador es nominal: la tasa real puede quedar limitada por FPS/bloqueos. El tiempo descartado no forma parte del experimento.

## Pausa y técnicas (60OA)
Clock Up/Down congelan integración, ruido, ionización continua, cronómetro, rastreo y REC; audio y cinemática continúan. `App.clock_pending` conserva el cambio pendiente hasta el final natural. Se descarta el tiempo congelado y se aplica el nuevo factor al reanudar. Esc cancela conservando el factor; Reset cancela y vuelve a ×1; pulsaciones adicionales se ignoran y pérdida de foco cancela. Se conserva la pausa manual previa. Ultima/Magical/Oblivion tienen relojes de efecto propios y pueden alterar cargas o retirar gotas sin avanzar el tiempo físico. La pulverización y las etapas guiadas poseen sus propias políticas de avance.

## Evidencia
60O: 27 combinaciones de nueve factores y tres cadencias produjeron estados idénticos tras 16 s simulados, sin REC; 1920 ticks, 160 muestras de rastreo y 960 observaciones. 60OA: 168 pruebas automatizadas y validación local 10/10. El reloj mantiene el paso, no garantiza FPS ni exactitud de pulsaciones humanas. Rendimiento audiovisual prolongado y certificación completa de Windows pendientes en 60S/60W.
