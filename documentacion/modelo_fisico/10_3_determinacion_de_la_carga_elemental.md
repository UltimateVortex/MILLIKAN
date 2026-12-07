# 10.3 — Determinación de la carga elemental

**Referencia vigente:** documentación 61B sobre la implementación 61A. Los ensayos anteriores conservan su versión.

## Antecedente histórico 53X

Se recuperó `spacing.py` del ZIP incorporado en `MILLIKAN_Avance2_revisado.ipynb`; su SHA-256 coincide con el manifiesto 53W (`7eea878006385edbd3170e6b4d8b61acbcd7a3fd6be08fda9c6f74aeffaa42d3`). La sesión `Guia/Rastreo_100_gotas.millikan` del mismo cuaderno tiene SHA-256 `10f02f95a000e12caf84c68dbf0bf01e58d3d034a4cd60a1c2e34fd8bc393dba`. Se cargó usando el lector y los estimadores 53W/53X, sin modificar ni distribuir la sesión en el parche.

## Modelo de ajuste

Para cargas medidas q_i en C e incertidumbres estimadas s_i > 0, Q_i=|q_i|. Se conservan observaciones finitas con Q_i > 2 s_i. Se requieren al menos dos. Se busca Q_i ≈ n_i Δ, con enteros positivos. Para enteros fijos:

$$\chi^2(\Delta)=\sum_i\frac{(Q_i-n_i\Delta)^2}{s_i^2},\qquad \widehat\Delta=\frac{\sum_i n_iQ_i/s_i^2}{\sum_i n_i^2/s_i^2}.$$

La búsqueda normaliza por max(Q_i), no por e. Parte de n_i=1 y recorre las fronteras Q_i/(n_i+1/2) en orden descendente con una cola de prioridad. En cada región de enteros constantes comprueba que el mínimo no restringido esté en la región y supere el piso 4 median(s_i). Acepta el primer mínimo compatible con el corte aproximado de chi-cuadrada de Wilson–Hilferty para N−1 grados de libertad al 99%. El límite de trabajo es 100 000 visitas. El resultado es la mayor separación ajustada compatible encontrada por este procedimiento, no el supremo de todas las separaciones que satisfacen una desigualdad. La selección de enteros, el filtrado y las correlaciones impiden interpretar el corte como nivel de confianza exacto.

## Cambios 53X

`spacing_fit(observed)` expone `spacing_C`, `levels`, `count`, `multiples` (orden de observaciones retenidas), `chi2`, `dof`, `cutoff`, `conditional_sigma_C`, `resolution_floor_C` y `visits`. `largest_spacing()` mantiene la interfaz previa de tres elementos o None. Los pesos relativos `(min(s)/s_i)^2` preservan el mínimo y evitan desbordamientos de pesos inversos para errores pequeños; la norma de residuos se calcula con `math.hypot`. No cambia el piso ni el criterio de aceptación; no se cambian la interfaz, el estimador de q ni las fuentes de datos.

La incertidumbre condicional es

$$u_{\Delta|n}=\left(\sum_i n_i^2/s_i^2\right)^{-1/2}.$$

Solo es interpretable con enteros fijos, errores independientes y escalas de incertidumbre justificadas. `observations()` utiliza u_q condicional de los resultados generales resueltos; para el modo histórico conserva la heurística por bloques. General ponderado incorpora el presupuesto browniano y espacial de 09.6; no resuelve toda correlación entre tramos y épocas. La unidad de carga verdadera no participa en la búsqueda. El valor E sí se utiliza en la simulación física y puede usarse para comparar después del ajuste.

## Antecedente: sesión histórica de cien gotas

100 resultados completos, 100 observaciones resueltas, siete niveles asignados. Δ=1.587535001492711e-19 C; u_cond=1.0389780319358922e-21 C; chi2=52.93259819786555; dof=99; corte=134.65507317758406; piso=1.2928354046761409e-19 C; visitas=226. Distribución de enteros asignados (no verdaderos): 1:14, 2:22, 3:28, 4:13, 5:8, 6:14, 7:1. Diferencia relativa firmada con e SI: −0.9138588%. Incertidumbre condicional relativa a Δ: 0.65446%. El resultado previo 53W era 1.5875350014927117e-19 C. No es una medida física independiente del SI; valida la consistencia de la reconstrucción con datos de la simulación.

## Pruebas y límites

Diez pruebas específicas: MCD ideal, escalas arbitrarias sin E, invariancia al reescalamiento, incertidumbre condicional, solo pares, nivel único, datos inválidos, piso de resolución, errores diminutos y compatibilidad de API. Una gota aislada no determina Δ; dos cargas idénticas solo muestran un nivel. Si los enteros verdaderos tienen MCD mayor que uno puede recuperarse un múltiplo de e; los submúltiplos y el sesgo por resolución se estudian en 53Y. La integración visual y los diagnósticos están activos en el cuaderno (10.5 y 10.6h). La evidencia 60R incluye dos cohortes nativas y pruebas de independencia; el límite de resolución y la regla de selección siguen siendo operativos, no pruebas exactas.

## Análisis espectral alternativo (60VA)

En Cuantización, las vistas Fourier y Diferencias utilizan exactamente las cargas aptas del ajuste vigente (Q_i=|q_i|>2u_i); no sustituyen la propuesta compatible. No hay histograma ni FFT de una señal temporal: se evalúa la transformada de la distribución empírica de cargas. La frecuencia tiene unidades C⁻¹. Se emplean pesos iguales en el espectro; las incertidumbres se usan en la selección y en el piso operativo 4 mediana(u_i).

F(f) = (1/N) Σ exp(−2π i f Q_i). Si Q_i ≈ n_i Δ, se esperan picos en frecuencias k/Δ. Se muestra |F| y la coherencia de todas las diferencias simétricas sin autopares D(f) = (N|F|²−1)/(N−1). Esta identidad se deriva al expandir F por su conjugada: los N términos diagonales son 1 y cada par fuera de la diagonal aporta dos cosenos iguales. No se generan N(N−1)/2 observaciones independientes. Los dos espectros tienen los mismos picos; D elimina la contribución diagonal, no aporta una segunda evidencia independiente.

Se requiere N≥3. El intervalo se obtiene de los datos: Δ_min=4 mediana(u_i), Δ_max=min(max Q_i, max Q_i−min Q_i+Δ_min). Si el intervalo no existe o excede los límites explícitos de cálculo, no se estima. La malla uniforme en frecuencia usa al menos 32 muestras por escala inversa de la extensión de Q, con mínimo 256 y máximo 8192 intervalos. Se refinan máximos locales y se informa el más intenso; en empates numéricos se prefiere la menor frecuencia. Un máximo de borde dominante o un único nivel asignado no produce una estimación. No hay umbral de significancia ni identificación demostrada de la frecuencia fundamental. Se informa la fase de F en ciclos como diagnóstico de alineación con el origen; un peine desplazado puede tener amplitud elevada. No se interpreta el ancho del pico como incertidumbre. El estimador compatible, su incertidumbre condicional y la estadística existente permanecen independientes de esta visualización.

Ensayos 60R con General ponderado: 5607, N=91, Δ_F=1.59711894×10⁻¹⁹ C y |F|=0.64724; 6018, N=94, Δ_F=1.59791217×10⁻¹⁹ C y |F|=0.65045. Los armónicos principales aparecen cerca de Δ_F/2. Son resultados descriptivos de la misma adquisición simulada, no mediciones independientes de e. Se conservan las incertidumbres y propuestas compatibles originales. Exportar espectros permite guardar cada gráfica y sus puntos CSV, o ambas mediante el paquete completo. El cálculo está en fourier_spacing.py y no importa el núcleo físico ni el valor SI de e.

### Validación espectral (60VB)

La ventana se modifica con los límites f mín y f máx, en incrementos del 10 % de la ventana automática admisible; Rango auto restaura la búsqueda de 60VA. Un pico excluido o en el borde no debe interpretarse como ausente físicamente. Se mantiene el estimador anterior de compatibilidad.

Validar ejecuta 100 réplicas bootstrap por identidad física de gota (semilla 53), conservando todas las cargas de cada grupo seleccionado con reemplazo; las identidades ópticas ambiguas no se tratan como gotas independientes. No se remuestrean los pares. La ventana de frecuencia original se mantiene fija para todos los cálculos de validación. Se informa la fracción de picos próximos (±10 % de la separación espectral completa), mitad, doble, otros y no resueltos; las categorías mitad y doble usan tolerancia relativa del 10 % respecto a su propio centro. La desviación estándar y los percentiles P2.5–P97.5 del pico próximo son condicionales a esa selección, no una incertidumbre metrológica ni una garantía de cobertura. El JSON exporta también todas las estimaciones exitosas o fallidas.

Los controles son ilustrativos: 100 conjuntos continuos uniformes y 100 conjuntos de múltiplos de la separación espectral observada, con niveles uniformemente seleccionados dentro del rango de magnitudes de la muestra, ruido gaussiano independiente de desviación u(q) por fila y mismo filtro de aptitud. La ventana es común. Se compara la amplitud de los picos interiores resueltos; los fallidos se cuentan por separado. El gráfico superpone la primera réplica de cada modelo, no la más favorable. No es un contraste de hipótesis calibrado ni demuestra la cuantización de datos externos. No se usa el valor SI de e ni el entero verdadero para estimar o validar. El módulo fourier_validation.py ejecuta el análisis en un hilo cancelable y no modifica la sesión.

### Fourier de diferencias absolutas complejas (60VC)

Para Q_i=|q_i| ordenadas, H(f)=M^{-1} Σ_{i<j} exp(+2π i f (Q_j−Q_i)), M=N(N−1)/2. Re H=D, pero Im H no se cancela al plegar las diferencias sobre el semieje positivo. Se busca |H|, no Im H por sí sola. El cálculo usa z_j=exp(+2π i f (Q_j−Q_min)): la suma de todos los pares es Σ_j z_j conjugado(Σ_{i<j} z_i). Complejidad O(N) por frecuencia y normalización por pares distintos, incluyendo diferencias cero de filas distintas. No se trata a los pares como datos independientes. La fase de H no es la fase de F; la nueva vista informa ambas componentes de H. La traslación común de las magnitudes Q no cambia |F| ni H en una ventana y selección fijas; tampoco corrige errores multiplicativos ni offsets específicos de gota.

Para un peine perfecto, H(k/Δ)=1 y su parte imaginaria es cero. Una distribución continua uniforme de ancho L da, para x=2πfL, Re H=2(1−cos x)/x² e Im H=2(x−sin x)/x². No basta la parte imaginaria ni el mayor máximo para probar cuantización. Puede haber máximos espurios, armónicos y dependencia de la ventana y el filtro. Comparación descriptiva: con la tabla publicada de 81 ciclos de 14 gotas, banda retrospectiva Δ∈[0.3,4]×10⁻¹⁹ C, se obtiene 1.626048×10⁻¹⁹ C con H, mientras que |F| obtiene 2.028573×10⁻¹⁹ C. Al aplicar |q|>2u quedan 77 ciclos y H selecciona 2.022636×10⁻¹⁹ C. En 15 réplicas bootstrap por gota solo 3 conservan el pico de 1.626 dentro de ±10%; 8 de 14 omisiones por gota lo conservan. Ocho de 15 controles continuos ilustrativos alcanzaron al menos la amplitud observada. No constituye un contraste calibrado ni una estimación robusta del valor elemental. Se usaron datos redondeados, no posiciones crudas.

La pestaña Dif. absolutas incorpora módulo y Re/Im. En las tres vistas se conserva como predeterminada la selección |q|>2u y el intervalo automático del 60VA. Banda libre admite dos frecuencias positivas en 10¹⁹ C⁻¹; se mantienen límites de cómputo y rechazo de máximo de borde. El usuario puede elegir todas las cargas no nulas reconstruidas con u finita positiva (incluidas las de baja significancia), sin modificar Cuantización. Un pico bajo 4 mediana(u) se marca exploratorio. Bootstrap y controles usan la variante, selección y ventana efectiva de la vista; se guardan los resultados y la procedencia. No se remuestrean pares; 100 réplicas por procedimiento en la interfaz. El ajuste de compatibilidad y las sesiones permanecen intactos. No se proporciona prueba independiente ni valor preferido por proximidad al SI.

### Explorador espectral y construcción (60W–60Z)

Cuaderno → Cuantización → Fourier separa el método (Directo, Dif. simétricas, Dif. absolutas) de la visualización (Espectro, Comparación, Plano complejo, Construcción, Barrido, Picos A/B, Validación). El cursor no cambia el pico seleccionado por el algoritmo ni la propuesta compatible. La fase y las componentes se evalúan a la frecuencia exacta del cursor. En simétrico el espectro representa D con signo, no su valor absoluto.

Construcción acumula S_k/M con normalización fija por el número total M de contribuciones. Se ordenan las magnitudes de carga; para diferencias los pares se recorren por segundo índice, y los conjugados son consecutivos en el método simétrico. El orden afecta la trayectoria, no la suma completa. El barrido recorre frecuencias crecientes (Δ decreciente); el espectro completo se calcula primero y se revela progresivamente. A/B compara dos frecuencias con los mismos términos y escala común. No se asigna preferencia por proximidad al SI. Los fasores visibles en barrido son una selección representativa, y las trayectorias largas se dibujan por bloques cuyos extremos son sumas exactas de todos los términos.

Exportar vista / informe conserva el cursor, el método, la banda, la selección, el eje, las fuentes aceptadas y las sumas parciales en JSON/CSV. La figura de plano complejo usa ejes isotrópicos, las de A/B usan una escala común. En la exportación se guardan hasta 2000 segmentos por trayectoria, especificando cada índice acumulado; no se exportan millones de pares ni se supone su independencia. Las fuentes y el orden permiten reproducir la suma. Las figuras son estáticas, SVG/PDF vectoriales o PNG mediante Pygame. Las incertidumbres y la validez científica no cambian por la animación.

### Interfaz 61A

En Cuantización → Fourier, el método se selecciona en el panel Explorador espectral y la vista se selecciona en la barra izquierda. Cambiar de método conserva la vista. Frecuencia y Separación identifican el eje activo; los ajustes de banda siguen referidos a frecuencia. En Espectro de diferencias absolutas, |H|, Re e Im se muestran de forma independiente, con al menos una curva visible; esta selección es de representación y no altera el estimador, la banda, las cargas ni la propuesta compatible. La exportación de la vista conserva las curvas seleccionadas y registra `visible_components` en el estado del explorador.

## Síntesis científica vigente (61B)

La entrada espectral es una medida empírica discreta de magnitudes Q_j=|q_j|, no una señal en el tiempo. En unidades de pantalla, Q se expresa en 10⁻¹⁹ C y f en 10¹⁹ C⁻¹; fQ es adimensional, Δ=1/f. Los fasores tienen módulo uno antes de normalizar. Se fija el signo de la exponencial según la variante implementada:

$$
F(f)=\frac{1}{N}\sum_{j=1}^N e^{-2\pi i fQ_j},\qquad M=\frac{N(N-1)}2.
$$
$$
D(f)=\frac{1}{2M}\sum_{i<j}\left[e^{2\pi i f(Q_i-Q_j)}+e^{-2\pi i f(Q_i-Q_j)}\right].
$$
$$
H(f)=\frac1M\sum_{i<j} e^{2\pi i f|Q_i-Q_j|}.
$$

Expandiendo N²F F* aparecen N términos diagonales iguales a 1 y 2M fuera de la diagonal. Restando N y dividiendo entre 2M resulta D=(N|F|²−1)/(N−1). Los conjugados cancelan Im D; como cos es par, Re H=D. D es real y puede ser negativo (mínimo −1/(N−1)); se buscan sus máximos, no los de |D|. El módulo |H|=√[(Re H)²+(Im H)²] puede elegir otro candidato. No son tres estimaciones independientes. Las diferencias absolutas son distancias entre magnitudes, no necesariamente |q_i−q_j| de cargas firmadas.

### Construcción geométrica

Para una frecuencia fija, sea z_j el fasor del término activo y L el total de términos (N, 2M o M según método). El explorador dibuja Z_k=(Σ_{j=1}^k z_j)/L, k=0,…,L. No divide por k: la longitud de cada contribución es constante y Z_L coincide con F, D o H. Las parejas simétricas se incorporan consecutivamente. Cambiar el orden puede alterar el recorrido pero no el resultado final (salvo redondeo numérico). La fase atan2(Im,Re) es indefinida cuando el módulo es cero. En el barrido θ_j=±2π f d_j: los vectores rotan a tasas proporcionales a las magnitudes, no a la velocidad de las gotas. Se revela una malla ya calculada y se evalúa el cursor de manera independiente. En Picos A/B se usa una escala común y los mismos términos. El dibujo por bloques no elimina términos de la suma.

### Identificabilidad

Un peine Q_j=n_jΔ+b conserva |F| al variar b (solo cambia la fase); H y D no cambian ante una traslación común de las magnitudes. En un peine ideal se repite la alineación para f=k/Δ, de modo que el máximo no identifica automáticamente el espaciado fundamental. La parte imaginaria de H puede reforzarse también para una distribución continua o por estructura de los errores. El corte de resolución, la banda, la búsqueda de máximos interiores y el rechazo de nivel único son reglas operativas. No equivalen a un contraste con nivel de significancia establecido. Véanse 10.4 y 10.5. Se conserva como resultado principal la mayor separación compatible, con incertidumbre condicional; Fourier es un diagnóstico complementario.

### Resultados reproducibles

| Sesión de 100 gotas | Compatible | Directo / simétrico | Absoluto |
|---|---:|---:|---:|
| 5607 (91 aptas) | 1.60287579 | 1.59711894 | 1.58601893 |
| 6018 (94 aptas) | 1.60259020 | 1.59791217 | 1.59079247 |

Separaciones en 10⁻¹⁹ C, filtro y banda automática. Valores archivados 61A, idénticos desde 60VC. La simulación usa e al generar cargas; la estimación no lo usa como escala de búsqueda. Los estudios adicionales de sensibilidad y datos externos se resumen en la guía de Fourier (Guia/FOURIER_61B.md); no son nuevos algoritmos instalados.
