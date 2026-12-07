# 07.2 — Voltaje, polaridad y conmutación

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
Cambiar voltaje, polaridad o estado del campo delimita tramos y conserva el tiempo físico. Una inversión simétrica permite recuperar el intercepto de v(V) sin una caída independiente a 0 V con los estimadores generales (10.7). Clock Up/Down no equivale a una conmutación eléctrica y conserva las mediciones abiertas.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**MILLIKAN · Auditoría 53H · Base 53G**

## 1. Alcance e hipótesis

Se revisan los controles de tensión, la conmutación del campo ideal, la respuesta de la gota y la separación temporal de las observaciones. Se mantiene el campo uniforme, el límite sobreamortiguado y el paso fijo de 1/120 s (fichas 06.3–06.6 y 07.1). No se simula la electrónica transitoria de la fuente, la capacitancia, la descarga de los electrodos ni el tiempo de actuación del relé.

## 2. Estado eléctrico y unidades

| Parámetro | Símbolo | Código | Unidad y valores |
|---|---|---|---|
| Tensión ajustada | V₀ | `Lab.volts` | V; enteros de 0 a 2000 |
| Polaridad | p | `Lab.sign` | adimensional; −1 o +1 |
| Interruptor | s | `Lab.field` | booleano; OFF/ON |
| Tensión efectiva | V | `Lab.voltage` | V; −2000 a +2000 |
| Separación | d | `Lab.gap` | m; 0.004–0.008 |

Estado de un laboratorio nuevo: 300 V ajustados, polaridad +1 y campo OFF. El voltaje representa la diferencia de potencial inferior menos superior; no el potencial absoluto de un electrodo.

$$V=s p V_0.\tag{1}$$

$$\mathcal E_y=V/d,\qquad F_e=neV/d.\tag{2}$$

Con campo OFF o tensión ajustada cero, la fuerza eléctrica es cero. El interruptor ON a 0 V es un estado distinto del interruptor OFF, aunque ambos producen la misma dinámica ideal. Cambiar el ajuste o la polaridad mientras el campo está OFF no altera la fuerza eléctrica.

## 3. Control del voltaje

`app.py`: `slider_voltage` transforma una fracción t del recorrido, limitada a [0,1], en un entero de voltios. `voltage_position` es su inversa para los valores enteros admitidos.

$$V_0=\begin{cases}\operatorname{round}(600t/0.7),&t\le0.7,\\\operatorname{round}[600+1400(t-0.7)/0.3],&t>0.7.\end{cases}\tag{3}$$

El 70% del recorrido se destina a 0–600 V. Las teclas de flecha y la rueda del ratón modifican el ajuste en pasos de 10 V, o 1 V con Mayús (`App.nudge_voltage`). F conmuta el campo, P invierte la polaridad. `Lab.change` normaliza la tensión entera y la limita a 0–2000 V. No se modifica el diseño de controles en 53H.

## 4. Conmutación y dinámica

Para una carga constante q, mismo radio, aceite, atmósfera, separación y magnitud de voltaje, las velocidades terminales firmadas son

$$v_+=(qV_0/d-W_{\rm ef})/\beta,\qquad v_-=(-qV_0/d-W_{\rm ef})/\beta.\tag{4}$$

$$\frac{v_++v_-}{2}=v_0=-W_{\rm ef}/\beta,\qquad v_+-v_-=2qV_0/(\beta d).\tag{5}$$

Para V₀>0 y β conocido,

$$q=\frac{\beta d}{2V_0}(v_+-v_-).\tag{6}$$

Estas son identidades teóricas, no una descripción de un nuevo estimador. El estimador `charge_from_velocities` vigente requiere al menos una caída a V=0 para inferir el radio y utiliza fuerzas reconstruidas frente al voltaje; la auditoría de estimación queda para los bloques 09–10. La identidad (5) exige que las condiciones no cambien entre las dos lecturas. La conmutación modifica directamente la deriva del siguiente paso; el ruido browniano permanece activo cuando está seleccionado. No cambia la carga de la gota ni el radio por sí sola. La inversión de polaridad se aproxima como instantánea en la escala del motor (justificación de relajación en 06.3).

## 5. Separación de observaciones y registros

`Lab.change(k,v)` compara el valor normalizado con el actual. Si es igual, retorna sin cerrar mediciones ni emitir eventos. Si k es `volts`, `sign` o `field` y hay un cambio:

1. `finish()` cierra la lectura individual usando sus puntos y el voltaje efectivo anterior almacenado en `record['V']`; si el tramo es insuficiente (menos de 0.25 s o menos de dos puntos), no genera una lectura válida.
2. `tracks.split()` termina los identificadores de segmentos activos del rastreo múltiple. Los datos anteriores se conservan.
3. Se asigna el nuevo estado y se registra el evento con `tick`, `event` y `value`.
4. Los pasos físicos posteriores usan el nuevo voltaje; el rastreo asigna segmentos nuevos al tomar muestras. La lectura individual debe iniciarse otra vez manualmente.

El criterio es conservador: también separa segmentos al cambiar el ajuste o la polaridad con el campo apagado. Los segmentos conservan su contexto instrumental, aunque la deriva física no haya cambiado. El muestreo del ocular se realiza a 60 Hz y el rastreo a 10 Hz; el último punto de una lectura puede preceder al evento de conmutación. No se inventa una posición en el instante de cambio.

`rastreo_multiple.csv`: `V` efectivo firmado, `campo` (0/1), `V_ajustado`, `polaridad`, `segmento`, `t_s`, `placas_m`. `lecturas.csv`: `V` efectivo firmado y tiempos de inicio y fin. Los eventos de voltaje, campo y signo se registran en ticks físicos. La revisión de sincronización de indicadores y exportaciones queda para 07.4.

## 6. Corrección 53H: validación del estado

Antes de 53H, `clean` limitaba `volts` pero no validaba `sign` ni `field`; `Lab.restore` tampoco los comprobaba. Un estado inválido (por ejemplo `sign=2` o `field='false'`) podía duplicar el voltaje efectivo o mantener el campo activo debido a la evaluación booleana de Python.

Desde 53H:

```python
if k == 'sign':
    if type(v) is not int or v not in (-1, 1):
        raise UserError('Polaridad inválida: debe ser +1 o -1.')
    return v
if k == 'field':
    if type(v) is bool or (type(v) is int and v in (0, 1)):
        return bool(v)
    raise UserError('Estado del campo inválido: debe ser ON u OFF.')
```

Se ejecuta la misma validación al cambiar un control y al restaurar una sesión. Los interruptores históricos codificados como enteros 0/1 se convierten a booleanos. Se rechaza una polaridad booleana o distinta de los enteros −1/+1; no se corrigen silenciosamente estados corruptos. Una solicitud inválida no altera la sesión activa ni sus lecturas. Se conserva el tratamiento anterior de `volts` y no se cambian las ecuaciones, el reloj ni las mediciones guardadas en sesiones válidas.

## 7. Pruebas computacionales

Archivo `bench3d/test_voltage_switching.py`: ocho pruebas que verifican saturación y redondeo de voltaje, estados eléctricos válidos, rechazo de cambios inválidos sin alterar el estado, restauración y compatibilidad de interruptores 0/1, respuesta de gotas de carga −10e, 0 y +10e, cierre y separación de lecturas Manual/Asistida y rastreo, conservación de segmentos ante cambios sin efecto en el estado, correspondencia del deslizador para los 2001 voltajes enteros y pasos de teclado/rueda.

Suite reconstruida: 221 pruebas ejecutadas, 220 correctas, 0 fallos y 1 omitida. Pruebas del motor real y extracción de funciones de interfaz mediante AST sin requerir SDL; no constituyen una prueba gráfica en Windows ni una calibración experimental de la fuente.

## 8. Limitaciones y próximos pasos

No se modelan tiempos de subida, ondulación de tensión, transitorios RC, incertidumbre del voltímetro ni campos residuales. Las acciones del usuario se procesan a resolución de fotograma; el estado nuevo afecta al siguiente paso físico. Se mantiene la aproximación ideal para el experimento virtual. El bloque 07.3 examinará la condición de equilibrio y la región accesible con los voltajes permitidos; 07.4 revisará los indicadores eléctricos.
