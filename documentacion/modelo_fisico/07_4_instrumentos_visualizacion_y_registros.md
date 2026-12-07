# 07.4 — Instrumentos, visualización y registros eléctricos

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
Los instrumentos representan el estado eléctrico efectivo y su polaridad. El registro conserva las condiciones por tramo; una representación de campo, halo o animación no es una medición. Clock cambia la cadencia de integración, no V, d o el campo. REC tiene una proyección independiente del rastreo desde 60OA. Los cambios de condiciones se documentan en 08.5 y 09.4.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**Versión:** 53J (base 53I). **Alcance:** coherencia del estado eléctrico público, representación 2D/3D y trazabilidad de los cambios. No modifica la dinámica, la calibración ni las ecuaciones de medida.

## 1. Variables y ecuaciones

`Lab.volts` es la magnitud entera ajustada (0–2000 V); `Lab.sign` vale ±1; `Lab.field` es un interruptor booleano. `Lab.voltage` devuelve `volts*sign if field else 0` en V. El voltaje firmado corresponde al potencial de la placa inferior menos el de la superior; con y positivo hacia arriba:

$$V_{\rm ef}=s p V_0,\qquad \mathcal E_y=V_{\rm ef}/d,\qquad F_{e,y}=ne\mathcal E_y.$$

El campo está en V/m y se divide entre 1000 para presentarlo en kV/m. El estado del interruptor puede ser ON con tensión ajustada de 0 V; en ese caso no hay campo ni fuerza eléctrica.

## 2. Componentes y fuentes de datos

| Componente | Fuente y significado |
|---|---|
| `App` panel Fuente de voltaje | Número grande: `l.volts`; texto nuevo `Aplicado {l.voltage:+} V`, en x+w, y=148, alineado a la derecha. |
| `bench3d/instruments.py` | `Instruments.read(lab)` toma una instantánea inmutable; `digits` muestra cuatro cifras de la magnitud ajustada, incluidas las cifras iniciales cero. `voltage_5` es testigo del interruptor, `voltage_6` indica el signo si la tensión efectiva no es nula. |
| `bench3d/controller.py` | Actualiza las instantáneas de instrumentos y animación desde el laboratorio antes del renderizado en la ruta habitual de banco 3D. La leyenda muestra tensión aplicada, interruptor y separación. |
| `bench3d/animation.py` | `Animation.read` y `field_mesh` usan dirección de la tensión efectiva, dimensión del gap en mm y preferencias de efectos; no generan líneas si la tensión es cero o se ocultan. |
| `effects.py` | `electrodes` y `ocular_field` usan `lab.voltage`, signo y ganancia visual. El giro de los polos y las líneas del ocular es una transición estilizada: la fuerza ya ha cambiado instantáneamente. |
| `app.py` (ocular/REC) | Indicador lateral de campo a partir de `l.voltage/l.gap/1000`; REC muestra tensión efectiva y tick. |

La ganancia 3D es `round(clamp(sqrt(abs(voltage)/gap/500000)),2)` y la ganancia 2D usa el mismo máximo `VMAX/GAP_MIN`, sin ese redondeo. La densidad/ganancia de líneas y pulsos son únicamente recursos visuales, no medidas del campo ni portadores de carga. Desactivar efectos no altera el estado eléctrico, las gotas ni el RNG físico. Los colores fijos de cables 3D identifican conductores; no son una medida de su potencial instantáneo. No se modifica el material de los cables ni la animación aprobada.

## 3. Registro de condiciones eléctricas desde 53J

`Lab.electrical_state()` construye una copia independiente de las condiciones públicas, sin revelar radio ni carga verdadera de las gotas:

```python
return dict(volts=self.volts, sign=self.sign, field=self.field,
            voltage_V=self.voltage, placas_m=self.gap,
            campo_V_m=self.voltage/self.gap)
```

`Lab.change()` conserva la secuencia 53H (finaliza lectura, separa segmentos, asigna estado, registra evento). Para `volts`, `sign` y `field`, el registro incluye `value` histórico y las seis claves anteriores, correspondientes al estado POSTERIOR al cambio. El tick sigue siendo el mismo que el de la conmutación. Una operación sin cambio de estado no crea un nuevo evento. `App.act('capture')` registra ese mismo estado completo en `inicio_captura`, junto con centro óptico, atmósfera, fuente y escala. `archive.export()` añade `estado_electrico_final` a `sesion.json`.

Ejemplo: magnitud ajustada 300 V, polaridad −1, separación 0.008 m e interruptor OFF:

```json
{"volts":300,"sign":-1,"field":false,"voltage_V":0,"placas_m":0.008,"campo_V_m":0.0}
```

Al activar el interruptor, el voltaje pasa a −300 V y el campo a −37500 V/m. Los registros nuevos no requieren inferir esos valores reconstruyendo los cambios previos. Los eventos antiguos permanecen intactos; no se les atribuyen datos no registrados. El estado final de la sesión no describe necesariamente las condiciones de una lectura antigua.

## 4. Exportaciones conservadas

- `rastreo_multiple.csv`: `V` efectivo, `campo` (0/1), `V_ajustado`, `polaridad`, `placas_m`, tiempo y segmento.
- `lecturas.csv`: `V` firmado del tramo y separación, atmósfera y modelo de Cunningham. No se añade la carga verdadera.
- `captura.csv`: `V` efectivo en la muestra y calibración del ocular; `posiciones_capturadas.csv` conserva el `V` de cada cuadro.
- `eventos.csv` y `eventos_captura.csv`: JSON de los eventos. Las nuevas claves públicas se incluyen tanto en exportación ordinaria como con referencia.
- `sesion.json`: estado eléctrico final explícitamente identificado. Los formatos de filas CSV y el esquema de almacenamiento no cambian.

## 5. Validación

`bench3d/test_electrical_consistency.py`: seis pruebas, incluyendo las 16 combinaciones de 0/1/300/2000 V, dos polaridades y ON/OFF; coherencia de instantánea, eventos y campo, testigos y malla, independencia del RNG y de las preferencias visuales, exportación de captura y estado final, preservación de eventos antiguos y conexión del texto y registro en código de interfaz mediante AST. Se verifica el motor y los componentes de lógica gráfica sin un contexto OpenGL real. No se comprueba aquí la fuente 2D `bench_voltage.py`, ausente de la reconstrucción; no se modifica ese módulo. Queda pendiente comprobar legibilidad, testigos y giro del ocular en Windows.

## 6. Limitaciones

Voltímetro ideal sin ruido ni error de calibración. Las líneas son esquemáticas y se restringen al modelo de placas idealizadas descrito en 07.1. Transitorios eléctricos reales y tiempo de conmutación no modelados. Los registros históricos previos al 53J tienen menos contexto por evento; no se reescriben. La sincronización de la captura óptica y la trazabilidad detallada de cada medición se revisarán en el bloque 09.

## Actualización de ajustes 54K–54M

Efectos de ionización reúne Rayos X, UV y Corona. Los controles de intensidad, frecuencia visual, duración, testigos y destellos no cambian el campo ni las tasas físicas. Los efectos de campo del banco y ocular se mantienen separados. La portada animada requiere banco 3D; en 2D se conserva la preferencia 3D sin aplicarla.
