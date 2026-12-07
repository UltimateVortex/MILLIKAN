# 06.4 — Corrección de Cunningham

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
`allen_raabe_1982` es el modelo predeterminado de nuevas sesiones; `linear_v1` se mantiene para datos históricos. No se mezcla el modelo entre deriva, difusión y reconstrucción. En 60N se contrastaron 14 580 configuraciones del núcleo determinista y 162 inversiones del radio; las diferencias fueron compatibles con redondeo. Las comparaciones de esta ficha son históricas cuando se indica la versión. No implican calibración de un aceite o un aparato real.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**Versión:** 53B. **Código:** `physics.py` (`Air`, `cunningham`, `drag`, `infer_radius`, `charge_from_velocities`), `archive.py`, `app.py`. Esta ficha describe la implementación y distingue el modelo histórico del vigente. No modifica la ley de fuerzas documentada en 06.3.

## 1. Objetivo e hipótesis

La ley de Stokes para una esfera en aire quieto con Reynolds bajo presupone el continuo y la condición de no deslizamiento. El camino libre medio molecular no es despreciable respecto a los radios de 0.52–0.96 µm (06.1). Se emplea una correlación empírica de arrastre corregido para gotas esféricas de aceite, sin resolver el flujo molecular, la circulación interna del aceite ni la interacción con paredes. Se mantiene la viscosidad de Sutherland y la densidad del gas ideal de 53A; no se calibra el modelo contra el atomizador particular. Todas las magnitudes internas están en SI.

## 2. Modelo histórico (`linear_v1`)

\[
C_{c,\mathrm{lin}}=1+\frac{b}{pr},\qquad b=8.2\times 10^{-3}\ \mathrm{Pa\,m}.\tag{1}
\]

Esta aproximación común en equipos educativos usa una longitud de deslizamiento s=b/p en metros; `Air.slip` se conserva únicamente para este modelo. La corrección no depende explícitamente de T. No debe identificarse s con el camino libre medio λ. La viscosidad sí depende de T en ambos modelos.

## 3. Modelo vigente (`allen_raabe_1982`)

\[
\mathrm{Kn}_r=\lambda/r=2\lambda/d_p,\qquad d_p=2r.\tag{2}
\]

\[
C_c=1+\mathrm{Kn}_r\left[A_1+A_2\exp(-A_3/\mathrm{Kn}_r)\right].\tag{3}
\]

Se adoptaron los coeficientes para gotas de aceite de Allen y Raabe (1982), obtenidos al reevaluar los datos de Millikan, no los de partículas de poliestireno. A1=1.155, A2=0.471 y A3=0.596, adimensionales. No se usa el diámetro como denominador de Kn sin el factor dos.

Para conservar la convención de camino libre medio de esa correlación se usa la relación de Willeke (ecuación 11 de Kim et al., 2005):

\[
\lambda(T,p)=\lambda_0\frac{T}{T_0}\frac{p_0}{p}\frac{1+S/T_0}{1+S/T}.\tag{4}
\]

| Constante | Valor | Unidad |
|---|---:|---|
| λ0 | 67.3e-9 | m |
| T0 | 296.15 | K |
| p0 | 101300 | Pa |
| S | 110.4 | K |
| T del simulador | 273.15–313.15 | K |
| p del simulador | 60000–110000 | Pa |

La referencia de λ usa 101.3 kPa según la fuente citada, no exactamente los 101325 Pa de `STANDARD`. `Air.mean_free_path` es una propiedad cacheada. A 293.15 K y 101325 Pa, λ=66.41724148 nm. En los extremos de radios y ambiente admitidos, Kn_r está entre 0.05821 y 0.23451. No se requiere cambiar el paso de integración para usar esta correlación.

## 4. Arrastre, deriva y difusión

\[
\beta=\frac{6\pi\eta r}{C_c},\quad v_t=\frac{qV/d-W_{\rm ef}}{\beta},\quad D=\frac{k_BT}{\beta}.\tag{5}
\]

`cunningham` retorna Cc; `drag` retorna β (kg/s). Se usa el mismo coeficiente en la deriva, el cálculo de radio y carga y la amplitud browniana sqrt(2D Δt). No se multiplica por Cc dos veces. La auditoría de ruido se realizará en 06.5.

Código vigente:

```python
def cunningham(r, air=STANDARD):
    if air.slip_model == SLIP_MODELS[0]:
        return 1 + air.slip/r
    kn = air.mean_free_path/r
    return 1 + kn*(SLIP_A1 + SLIP_A2*math.exp(-SLIP_A3/kn))

def drag(r, air=STANDARD):
    return 6 * math.pi * air.eta * r / cunningham(r, air)
```

## 5. Inversión de la velocidad de caída

Sin campo, v0<0 y

\[
K=\frac{-9\eta v_0}{2(\rho_o-\rho_a)g},\qquad r^2 C_c(r)=K.\tag{6}
\]

K tiene unidades m². La función `infer_radius` sigue rechazando pendientes no negativas. En el caso lineal, se conserva la raíz cuadrática racionalizada r=2K/[sqrt(s²+4K)+s]. En el caso completo, r²Cc(r)=r²+λr[A1+A2exp(-A3 r/λ)] es estrictamente creciente para r>0: su derivada es 2r+λ[A1+A2 exp(-x)(1-x)] con x=A3 r/λ; el mínimo de exp(-x)(1-x) es −exp(-2), y A1−A2 exp(-2)>0. Además, la función tiende a cero al tender r a cero y es ≥r². Se acota la raíz en [0,min(sqrt(K), K/(λ A1))] (límite superior vigente, dado que r²Cc ≥ λ A1 r) y se biseca hasta 64 iteraciones o hasta que el punto medio coincida por redondeo con un extremo. No se evalúa Cc en r=0. No se limita el radio inferido al intervalo de nacimiento, ni se usa el radio real de la gota. La inversión es válida en el dominio físico ordinario del simulador; no es una garantía para datos arbitrarios extremos o no finitos.

```python
lam = air.mean_free_path
lo, hi = 0., min(math.sqrt(k), k/(lam*SLIP_A1))
for _ in range(64):
    mid = lo+(hi-lo)/2
    if mid == lo or mid == hi:
        break
    value = mid*mid + lam*mid*(SLIP_A1+SLIP_A2*math.exp(-SLIP_A3*mid/lam))
    if value > k:
        hi = mid
    else:
        lo = mid
return lo+(hi-lo)/2
```

La reconstrucción de q conserva el ajuste de fuerzas vs voltaje descrito en 06.3. Tanto la caída como las lecturas con campo usan las condiciones ambientales de su propio registro, incluido el identificador del modelo de deslizamiento. No se usa e ni n para reconstruir q.

## 6. Comparación numérica

Evaluación con aceite mineral, campo apagado, T=293.15 K y p=101325 Pa. Cambio relativo = (Cc nuevo/Cc lineal −1)×100; equivale al cambio relativo de la rapidez de caída para las demás magnitudes constantes.

| r (µm) | Cc lineal | Cc completo | v nuevo (µm/s) | cambio (%) |
|---:|---:|---:|---:|---:|
| 0.52 | 1.155630 | 1.148089 | −33.07157 | −0.65258 |
| 0.74 | 1.109362 | 1.103720 | −64.38652 | −0.50856 |
| 0.96 | 1.084300 | 1.079914 | −106.02402 | −0.40446 |

Para r=0.74 µm y p=77000 Pa, T=293.15 K: λ=87.39905 nm; Cc lineal=1.143910 y Cc completo=1.136771; cambio −0.62408%. El valor de presión es un escenario representativo de altura, no una medición meteorológica.

Una malla de 101 radios equiespaciados, 21 temperaturas (pasos 2 K) y 51 presiones (pasos 1000 Pa), 108171 combinaciones, dio un máximo absoluto observado de 2.43419% (r=0.52 µm, T=273.15 K, p=60000 Pa). Esto no es una cota matemática global. Si se generan velocidades con el modelo completo pero se invierte con el lineal, el sesgo ideal de q para 5e, V=±300 V y caída sin campo es −0.80126% en r=0.74 µm y aire estándar; −4.04436% en el extremo frío y de baja presión anterior. Estos son efectos de inconsistencia entre modelos, no errores medidos de la correlación frente a un experimento real.

## 7. Persistencia, interfaz y exportación

`Air` agrega `slip_model` a `data()`. El modelo por defecto de una nueva sesión es `allen_raabe_1982`. `Air.from_data` asigna `linear_v1` a diccionarios anteriores sin el campo; los registros sin atmósfera se interpretan con `HISTORICAL`. Los cambios ambientales dentro de una sesión conservan el modelo de esa sesión. Una sesión nueva desde el menú conserva temperatura y presión configuradas (salvo la atmósfera histórica fija, como antes), pero adopta el modelo completo. Las demostraciones cargadas de archivo conservan su modelo histórico; nuevas demostraciones guiadas utilizan el nuevo. No se incorpora un selector del modelo, para evitar mezclas accidentales. Se mantienen las acciones de presión y temperatura existentes.

El modelo se conserva en las lecturas, cambios ambientales de las capturas y contextos del rastreo. Las lecturas exportadas tienen una columna adicional `modelo_cunningham`, y `sesion.json` incluye el identificador del modelo actual. Las sesiones antiguas se pueden seguir usando; sus lecturas no se reinterpretan con el modelo nuevo. Se actualizó la prueba de balance de fuerzas de 53A para utilizar el Cc correspondiente.

## 8. Pruebas y limitaciones

`bench3d/test_cunningham.py`: referencia de camino libre medio y Cc, monotonicidad respecto a r, T y p, límite de continuo, inversión ideal en una malla de radios y ambientes para los dos modelos, reconstrucción de q con atmósferas/modelos distintos, migración de diccionarios y persistencia al guardar/restaurar la sesión y cambiar las condiciones. También se verificó una exportación temporal con el nuevo identificador en sesion.json y la cabecera de lecturas.csv. La prueba de inversión es autoconsistencia del modelo, no validación externa de la precisión del simulador. No se han ensayado gráficamente Windows ni las presentaciones completas. No se ha medido la composición, humedad o coeficiente de acomodación del gas real ni calibrado el comportamiento de cada aceite.

## 9. Referencias

- Allen, M. D. y Raabe, O. G. (1982). *Re-evaluation of Millikan's oil drop data for the motion of small particles in air*. Journal of Aerosol Science. https://doi.org/10.1016/0021-8502(82)90019-2 — coeficientes de gotas de aceite.
- Kim, J. H., Mulholland, G. W., Kukuck, S. R. y Pui, D. Y. H. (2005). *Slip Correction Measurements of Certified PSL Nanoparticles Using a Nanometer Differential Mobility Analyzer (Nano-DMA) for Knudsen Number From 0.5 to 83*. J. Res. NIST 110(1). https://pmc.ncbi.nlm.nih.gov/articles/PMC4849562/ — sección 3.2, ecuación (11), convención de λ y referencia a Willeke (1976). No se adoptan los coeficientes de PSL.
- PASCO AP-8210A, *Millikan Oil Drop Apparatus Owner's Manual*. https://manualzz.com/doc/61750882/pasco-ap-8210a-millikan-oil-drop-apparatus-owner-s-manual — referencia del modelo lineal de enseñanza.
