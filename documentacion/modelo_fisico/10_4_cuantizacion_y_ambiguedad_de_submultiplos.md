# 10.4 — Cuantización, múltiplos y ambigüedad de submúltiplos

**Referencia vigente:** documentación 61B sobre la implementación 61A. Los ensayos anteriores conservan su versión.

## Identificabilidad

Sean Q_i=|q_i| las cargas medidas en C y s_i sus incertidumbres estimadas. El ajuste busca Q_i≈n_i Δ con enteros positivos y minimiza χ²=Σ[(Q_i−n_i Δ)/s_i]². Para cualquier entero k≥1, la transformación (Δ,n_i)→(Δ/k,k n_i) conserva todos los residuos, incluso con ruido, si se mantienen esas asignaciones. Por tanto minimizar χ² sin otra condición no identifica una unidad fundamental. El programa busca el primer mínimo compatible al recorrer de mayor a menor separación, con piso 4 mediana(s_i), filtro Q_i>2 s_i y corte aproximado χ² del 53X. Es una regla de inferencia, no una demostración de fundamentalidad.

Con datos exactos n_i verdaderos, la mayor separación común es gcd(n_i) e. Si todas las cargas son pares, puede obtenerse 2e. Un MCD unitario de los enteros **asignados** no demuestra que los enteros físicos verdaderos tengan MCD unitario. No es necesario observar niveles adyacentes: {3e,5e,7e} tiene MCD e. Un único nivel observado no permite medir la separación experimental, incluso si se tienen varias réplicas o ambos signos.

## Diagnósticos implementados desde 53Y

`spacing_fit()` añade `integer_gcd` (MCD de enteros asignados), `adjacent_levels` (existencia de enteros asignados distintos que difieran en uno) y `half_spacing_above_floor` (Δ/2 ≥ piso heurístico). Si la última condición se cumple, Δ/2 con los enteros duplicados conserva χ² y supera el piso. Si no se cumple, no implica que Δ/2 sea físicamente imposible: queda fuera del dominio de resolución adoptado. No se necesita conocer E para estos diagnósticos.

`spacing_proposal(observed)` devuelve (fit, nota) o (None, nota) para la propuesta automática. Si el primer ajuste compatible solo tiene un nivel, no publica una separación numérica ni busca una unidad menor para fabricar niveles. Si hay varios niveles, lo presenta como «Unidad compatible», con número de cargas y niveles, y añade «Δ/2 compatible» cuando corresponde. `app.py` utiliza esta función en las acciones fit y track_fit; limpia candidate si no hay propuesta. El control manual, los registros anteriores, el criterio numérico de búsqueda y `largest_spacing()` conservan su comportamiento; una sesión antigua puede conservar una propuesta previa hasta recalcularla. No se han probado visualmente las notas en Windows.

## Ensayos sintéticos reproducibles

Unidades arbitrarias, no referidas a E. Cada fila usa una incertidumbre común s.

| Q | s | Resultado automático | Interpretación |
|---|---:|---:|---|
| 2,3,5 | 0.05 | 1 | Submúltiplo 0.5 compatible y por encima del piso 0.2 |
| 2,4,6 | 0.05 | 2 | Solo pares; no se identifica la unidad física 1 |
| 3,3,3 (pueden alternarse signos) | 0.05 | Sin estimación | Ajuste interno 3; un único nivel |
| 3,5,7 | 0.01 | 1 | No se requieren niveles adyacentes |
| 1,2,3 | 0.13 | 1 | Piso 0.52; la mitad queda fuera |
| 1,2,...,10 y 5.5 | 0.05 | 0.5 | Un dato sesgado con incertidumbre subestimada induce una unidad menor; no diagnostica la causa histórica real |
| 1,2,3 | 0.26 | 1.5 | Piso 1.04; la unidad 1 queda fuera, se acepta otra compatible |
| 1,2,3 | 0.4 | Sin estimación | Piso 1.6 y ninguna solución admisible |

No debe forzarse un resultado próximo a E ni recortarse el rango a priori. La advertencia sobre alias no es una estimación de incertidumbre ni un test de hipótesis. El ensayo sesgado muestra que incluso MCD asignado 1 y varios niveles pueden coexistir con una separación incorrecta. Las pruebas incluyen reescalamiento a unidades arbitrarias y conservación de residuos al duplicar o multiplicar los enteros. Repeticiones de trayectorias y cargas correlacionadas se abordarán en 53Z, al igual que la sensibilidad al subconjunto de datos.

## Sesión histórica de cien gotas

Reprocesada sin modificar el archivo, con `archive.load`, `lab.track_results`, `observations` y `spacing_proposal`. 100 cargas, 7 niveles, Δ=1.587535001492711e−19 C, piso=1.2928354046761409e−19 C, MCD asignado=1, niveles adyacentes presentes. Δ/2=7.937675007463555e−20 C está por debajo del piso. El valor y los residuos coinciden con 53X. El error frente a e SI es aproximadamente 0.914%. No demuestra ausencia de otros modelos de cuantización o sesgos ni mide e de modo físicamente independiente. Se conserva la aproximación de incertidumbres anterior; la validación robusta y las correlaciones quedan para 53Z.

## Armónicos espectrales (61B)
Si Q_j=n_jΔ, entonces e^(−2πifQ_j)=1 para f=k/Δ con k entero positivo. Por ello la separación candidata Δ/k puede producir el mismo máximo de |F|, D y |H|. Para una escala desplazada por una constante común, |F| conserva su valor aunque cambie su fase. Ni el número de picos ni los M=N(N−1)/2 pares constituyen evidencia independiente de cuantización. Ver 10.3 para las identidades exactas; 10.5 para los controles. El piso 4 mediana(u) restringe la banda automática y no refuta físicamente los submúltiplos que queden fuera. La banda libre permite explorarlos con advertencia; no modifica la separación compatible.
