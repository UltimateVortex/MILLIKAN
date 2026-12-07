# 08.1 — Ionización mediante Rayos X

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
La validación 60P utilizó 1500 gotas por radio (0.52, 0.74 y 0.96 µm) durante 1 s: 282, 597 y 946 saltos frente a expectativas 281.461, 570 y 959.299. Los incrementos positivos fueron 47.87 %, 50.42 % y 53.59 %. Estos ensayos comprueban el modelo Poisson implementado, no la tasa física de ionización de una fuente real.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**Vigencia:** 54R (modelo Poisson de 53N, parámetros de 54K y efectos de 54L). La auditoría 53K se conserva al final como antecedente histórico.

## 1. Alcance e hipótesis

La fuente representa cambios discretos de carga de gotas suspendidas. La radiación puede causar pérdida de electrones o producir portadores en el aire que luego se adhieren a las gotas. No se simula el transporte de fotones, la energía de radiación, la dosimetría, la producción y recombinación de iones ni su transporte en el campo eléctrico. El modelo es fenomenológico, no calibrado. Referencia conceptual: University of Chicago, Instructional Physics Laboratories, [Millikan oil drop remote](https://physlab-wiki.com/phylabs/lab_courses/remote_courses/phys-120_130_140-remote-wiki-home/millikan-oil-drop-remote).

## 2. Parámetros y ecuaciones vigentes

`ION_RATE['xray'] = 0.38` s⁻¹ y `ION_PLUS['xray'] = 0.5` son valores de referencia. Ajustes → Experimento → Fuentes ionizantes → Rayos X permite modificar la tasa (0–2 Hz), probabilidad de signo positivo (0–100 %) y escalamiento (`fixed` o `area`). `Lab.ion_parameters('xray')` resuelve los parámetros efectivos; `None` conserva el ajuste heredado. Restablecer afecta solamente a Rayos X. Radio de referencia R_REF = 0.74 µm; DT = 1/120 s.

Con tasa de referencia λ₀, λ(r) = λ₀ en modo fijo, o λ(r) = λ₀(r/R_REF)² en modo área. Es una sección efectiva fenomenológica, no calibrada. En condiciones constantes, J(t) sigue Poisson(λt); P(J≥1) = 1−exp(−λt), E[J] = Var(J) = λt. El tiempo de espera es exponencial con media 1/λ. Si a es la probabilidad de salto positivo, Δn = J₊−J₋, con media (2a−1)λt y varianza λt. Con a=0.5 la media es cero. El modelo permite más de un salto por tick. Véase 08.4.

| r (µm) | Tasa por área (s⁻¹) | Espera media (s) | P(J ≥ 1 en 5 s) |
|---:|---:|---:|---:|
| 0.52 | 0.187641 | 5.329 | 0.60867 |
| 0.74 | 0.380000 | 2.632 | 0.85043 |
| 0.96 | 0.639533 | 1.564 | 0.95914 |

## 3. Implementación y registros vigentes

`Lab.advance_ionizing` extrae tiempos de espera exponenciales, integra la gota durante cada subintervalo con su carga actual y aplica `set_charge` si sobrevive al contacto. `ion_t_s` registra el instante dentro del tick e `ion_model='poisson_v1'` identifica el algoritmo. Cada salto cambia n en ±1, incrementa `epoch`, separa la lectura y la traza y conserva n0. Fuente apagada: sin saltos. La exposición no avanza durante cinemáticas que congelan el experimento. R conmuta la fuente seleccionada; 1 selecciona Rayos X. Los ajustes se guardan y restauran; las sesiones previas conservan su escalamiento. La exportación sin referencia omite n y dn. El RNG se comparte con otros procesos, por lo que cambiar el ruido altera la realización aleatoria.

Los efectos del borde, testigo y destellos se ajustan en Efectos de ionización; no cambian la tasa física. La selección de pestaña no activa la fuente.

## 4. Validación histórica (53K, Bernoulli; no corresponde al reloj actual)

`bench3d/test_xray_ionization.py`: seis pruebas nuevas (tasas, fuente OFF, estadística de saltos y épocas, separación de mediciones, continuación al restaurar, respuesta de la velocidad). Ensayo reproducible: semilla 5311, 3000 gotas inicialmente neutras de radio 0.74 µm, en el centro geométrico de la cámara, campo y ruido browniano apagados, 120 ticks, sin depósitos. Resultados: 1169 saltos frente a 1140 esperados, 599 positivos y 570 negativos, 2014 gotas sin salto frente a 2050.35 esperadas (binomial), varianza de carga neta 0.385573 e² frente a 0.38 e². Las seis pruebas específicas pasan. Las condiciones son sintéticas y no calibran la tasa de la fuente real.

## 5. Decisión y limitaciones

El valor mixto es predeterminado, no obligatorio: el signo es configurable. No afirmar que un evento real siempre transfiere exactamente un electrón ni que ambos signos son universalmente equiprobables. Sin mediciones de la fuente, no asignar tasas calibradas. Las fichas 08.2–08.5 completan el modelo vigente. Los ensayos de 53N sustituyen la validación estadística del reloj histórico.
