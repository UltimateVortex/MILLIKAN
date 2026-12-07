# 08.2 — Ionización mediante UV

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
En 60P se ensayaron 1500 gotas por radio (0.52, 0.74 y 0.96 µm) durante 1 s: 76, 172 y 351 saltos frente a 88.882, 180 y 302.936 esperados. Los incrementos positivos fueron 92.11 %, 91.86 % y 91.45 %. La tasa y el sesgo son parámetros fenomenológicos, no una predicción espectral de la radiación.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**Vigencia:** 54R (modelo Poisson de 53N, parámetros de 54K y efectos de 54L). Se conservan las referencias físicas y el ensayo histórico de 53L.

## 1. Fundamento y alcance

La fotoemisión directa requiere energía fotónica Eγ = hc/λ suficiente para superar el umbral efectivo del material, dependiente de composición, superficie y estado de carga. La pérdida de un electrón aumenta n en una unidad; la captura de un portador negativo puede disminuirlo. La fotoemisión indirecta desde otras superficies también puede cargar aerosoles. No se supone que toda lámpara UV ionice cualquier aceite. No se modelan espectro, flujo, rendimiento fotoeléctrico, transporte de portadores ni saturación por carga.

Como referencia energética, Eγ[eV] ≈ 1239.841984/λ[nm]. Para 365, 254, 185 y 100 nm se obtienen respectivamente 3.40, 4.88, 6.70 y 12.40 eV. Los umbrales de ionización monofotónica de O₂ y N₂ neutros en fase gaseosa son 12.0697 y 15.581 eV (NIST); corresponden a 102.72 y 79.57 nm. Una lámpara de 254 nm no ioniza directamente estas moléculas mediante un fotón. Esto no excluye otros procesos fotoquímicos o fotoemisión en superficies. No se asigna ninguna longitud de onda a la fuente simulada.

Fuentes externas: [NIST O₂](https://webbook.nist.gov/cgi/cbook.cgi?Formula=O2&NoIon=on&cIE=on&cTG=on), [NIST N₂](https://webbook.nist.gov/cgi/cbook.cgi?ID=C7727379&Mask=2024), [Measuring aerosol active surface area by direct ultraviolet photoionization and charge capture in continuous flow](https://doi.org/10.1080/02786826.2019.1661958), [Charging of Ultra-Fine Aerosol Particles by an Ozone-Free Indirect UV Photo-Charger](https://doi.org/10.1080/02786826.2013.840357). Estas referencias sustentan los mecanismos generales, no la calibración de los parámetros del programa.

## 2. Parámetros implementados

`ION_RATE['uv']=0.12` s⁻¹, `ION_PLUS['uv']=0.9`, R_REF=0.74 µm y DT=1/120 s. Son valores predeterminados, no constantes medidas. La tasa, el signo positivo y el escalamiento son independientes de Rayos X y configurables desde 54K. `Lab.ion_parameters('uv')` resuelve los valores efectivos. λ(r)=λ₀ en modo fijo o λ₀(r/R_REF)² en modo área. El sesgo 90/10 representa un supuesto de predominio de pérdida de electrones, no una propiedad universal de UV.

| r (µm) | Tasa por área (s⁻¹) | Espera media (s) | P(J ≥ 1 en 5 s) |
|---:|---:|---:|---:|
| 0.52 | 0.059255 | 16.876 | 0.25642 |
| 0.74 | 0.120000 | 8.333 | 0.45119 |
| 0.96 | 0.201958 | 4.952 | 0.63570 |

## 3. Estadística vigente

Con tasa λ y probabilidad de signo positivo a, los saltos J(t) siguen Poisson(λt) durante exposición constante sin depósito. P(J≥1)=1−exp(−λt). J₊ y J₋ son independientes con medias aλt y (1−a)λt; Δn=J₊−J₋ tiene media (2a−1)λt y varianza λt. La espera es exponencial de media 1/λ. A radio de referencia y valores predeterminados: deriva media +0.096e/s, probabilidad de al menos un salto en 5 s = 45.12 %, espera media 8.33 s. No se modela saturación. Véase 08.4.

## 4. Integración y registros

`Lab.advance_ionizing` integra por subintervalos entre esperas exponenciales; puede ocurrir más de un salto por tick. `set_charge` registra `ion_t_s`, `ion_model='poisson_v1'`, fuente y época; conserva n0 y separa lecturas y segmentos. Si se deposita una gota, no hay saltos posteriores. Fuente apagada o reloj experimental congelado: sin exposición. R conmuta la fuente, 2 selecciona UV. Las exportaciones sin referencia omiten n y dn. La iluminación violeta y el destello de evento pueden configurarse independientemente de los parámetros físicos; no alteran λ ni a.

## 5. Pruebas ejecutadas (histórica, 53L; Bernoulli)

`bench3d/test_uv_ionization.py`: seis pruebas (tasas, fuente apagada, distribución, conmutación de fuentes, restauración reproducible, segmentación de lecturas y épocas). Ensayo sintético con semilla 5312: 6000 gotas inicialmente neutras, radio 0.74 µm, 240 ticks (2 s), campo y ruido browniano apagados, todas permanecen vivas. Resultados: 1477 eventos frente a 1440 esperados; 1329 positivos y 148 negativos (89.98% positivos); 4688 gotas sin salto (78.13%, teoría 78.65%); media +0.196833e (teoría +0.192e); varianza 0.244423 e² (teoría 0.2398464 e²). No constituye calibración de una fuente real.

## 6. Decisión y limitaciones vigentes

Se conservan 0.12 s⁻¹, 90/10 y área como valores predeterminados configurables. No se introducen umbrales de radiación ni calibración sin caracterización de lámpara y aceite. La validación del reloj vigente está en 08.4; la consistencia de lecturas, en 08.5.
