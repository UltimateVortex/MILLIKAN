# 10.5 — Incertidumbre de e y validación estadística

**Referencia vigente:** documentación 61B sobre la implementación 61A. Los ensayos anteriores conservan su versión.

## Incertidumbre de la separación
Para enteros asignados fijos y cargas independientes, u_Δ=(Σ n_i²/u_qi²)^(-1/2). Si se modelan fuentes compartidas, la propagación lineal incorpora covarianza; el programa ofrece escenarios de perturbación compartida y agrupación por ID verificable, no una covarianza empírica de todas las cargas. El valor es condicional a los enteros y pesos elegidos y no incorpora el coste de la búsqueda discreta, sesgos de selección ni sistemáticas no especificadas.

## Protocolo de referencia 60R
`tools/generar_sesion_56g.py`, adquisición nativa por lotes, 100 gotas observadas por semilla, mineral, aire estándar, Browniano activo, sin ionización, 3 s de espera inicial por lote, 5.5 s por voltaje 0, +300, −300 V. Integración 120 Hz y rastreo 10 Hz. Se seleccionan gotas visibles por orden de ID, no por cercanía a e. Se regeneró 5607 con el protocolo histórico y se contrastó con el resumen 56G; no es recuperación del binario original. 6018 se fijó antes del cálculo.

| Semilla | Posiciones | Segmentos | Resueltas | Aptas | Niveles |
|---|---:|---:|---:|---:|---:|
| 5607 | 14204 | 341 | 96 | 91 | 11 |
| 6018 | 14533 | 296 | 99 | 94 | 10 |

| Semilla | Método | Δ (10⁻¹⁹ C) | u cond. (10⁻¹⁹ C) |
|---|---|---:|---:|
| 5607 | Ponderado | 1.602876 | 0.003801 |
| 6018 | Ponderado | 1.602590 | 0.004126 |
| 5607 | Histórico | 1.599161 | 0.006153 |
| 6018 | Histórico | 1.603756 | 0.006500 |

General y radio común no resolvieron la separación en ambas cohortes; solo una época por gota, por lo que coinciden. General resolvió 81 y 83 cargas; el histórico 100 en cada ensayo, con incertidumbres heurísticas. En la intersección común (77 y 82 gotas), el ponderado tuvo menor RMS de radio y carga; cobertura ±1.96u_q de 92/96 y 96/99 frente a 59/81 y 57/83 para General. Las asignaciones enteras correctas ponderadas fueron 88/91 y 90/94. El valor verdadero se empleó solo al evaluar errores.

## Diagnósticos 60R
| Diagnóstico | 5607 | 6018 |
|---|---|---|
| Bootstrap (300 réplicas) próximas | 300/300 | 300/300 |
| P2.5–P97.5 (10⁻¹⁹ C) | 1.595424–1.609760 | 1.594429–1.609147 |
| Omisión individual próxima | 91/91 | 94/94 |
| Submuestras de 10 cargas próximas | 50/50 | 50/50 |
| Ruido extra: cerca de Δ | 78/300 | 39/300 |
| Ruido extra: cerca de Δ/2 | 222/300 | 218/300 |
| Ruido extra: otras escalas / sin solución | 0 / 0 | 31 / 12 |

Próxima significa ±10 % de la escala indicada. Bootstrap remuestrea grupos; convergencia usa subconjuntos sin reemplazo; sensibilidad añade ruido gaussiano de desviación u_q a las cargas ya observadas y conserva los pesos originales. Los percentiles solo describen las réplicas exitosas, no son un IC exacto. El ruido adicional no representa la tasa de fallo de experimentos nuevos: evidencia sensibilidad a submúltiplos. No eliminar datos por conveniencia. Diez gotas no garantizan resolución general.

## Interpretación
El resultado principal es (1.6029 ± 0.0038) × 10⁻¹⁹ C, con error relativo +0.0436 % respecto al SI. Es una validación interna de la recuperación de la separación introducida en el generador, no una medición independiente de e. Las 100 gotas históricas con Cunningham lineal, 8822 posiciones, siete niveles y Δ=(1.5875 ± 0.0104) × 10⁻¹⁹ C son otro ensayo, conservado como antecedente. Las dos sesiones 60R y los datos reproducibles están en el expediente externo 60R; no se incluyen automáticamente en una instalación por este parche documental.

## Validación espectral (61B)

En Cuantización → Fourier → Validación, el procedimiento espectral es distinto del análisis de Estadística de la separación compatible. Usa 100 réplicas y semilla 53 en la interfaz, con banda de frecuencia fija en todas las réplicas. El bootstrap remuestrea identidades físicas con reemplazo, conservando todos los ciclos de cada grupo. Si no hay identificación fiable o menos de dos grupos, no se declara bootstrap por gotas. No se remuestrean pares como si fuesen independientes. El código rechaza explícitamente muestras o bandas excesivas para el presupuesto de cálculo.

Se clasifican estimaciones respecto del pico descriptivo de la muestra completa: próximas (±10 %), mitad (±0.05 de la referencia alrededor de 0.5), doble (±0.2 alrededor de 2), otras y sin solución. La desviación de las próximas y sus percentiles son condicionales a esa clase, no incertidumbre metrológica de e. Se conservan los fallos. Los controles continuos usan magnitudes uniformes en el intervalo observado; los discretos usan múltiplos del pico observado dentro del mismo intervalo. Ambos añaden ruido gaussiano independiente con las u de entrada y vuelven a aplicar filtro y búsqueda. No reproducen todas las correlaciones físicas ni son una prueba calibrada de hipótesis. El control discreto no usa el e SI para crear niveles.

En 60VB (directo/simétrico), 5607 y 6018 tuvieron 100/100 réplicas bootstrap próximas; desviaciones condicionales 0.007406 y 0.009016 en 10⁻¹⁹ C. Controles continuos: 98/100 y 93/100 resueltos; ninguno alcanzó la amplitud observada. Esos resultados no se transfieren automáticamente a la variante absoluta. Cambiar la muestra, banda o variante invalida una validación anterior incompatible. Consultar 10.3 y Guia/FOURIER_61B.md para la evaluación adicional. No sumar pruebas solapadas, ni declarar significancia a partir de los controles ilustrativos.
