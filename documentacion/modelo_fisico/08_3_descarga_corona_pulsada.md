# 08.3 — Descarga corona pulsada

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

**Versión auditada:** 53L; revisión 53M; configuración vigente desde 54K. **Estado:** modelo fenomenológico, no calibrado experimentalmente.

## Objetivo e hipótesis

Representar la electrificación intensa mediante una descarga preparada manualmente, sobre el aerosol al nacimiento o sobre gotas suspendidas en cámara. La observación de cambios del orden de 30 cargas elementales inspira el parámetro inicial; no identifica inequívocamente una corona estable frente a una chispa piezoeléctrica. No se modelan la descarga, la generación y el transporte de iones, el balance de carga del gas, la geometría del ionizador ni su rendimiento. En cargadores reales, la carga depende del tamaño y la exposición a iones; la escala por área es una hipótesis opcional, no una ley universal.

## Parámetros y unidades

| Variable en `physics.py` | Valor inicial | Intervalo | Significado |
|---|---:|---|---|
| `corona_mean` | 30 | 1–100 | Media nominal de la gaussiana, en e antes de escalar y recortar |
| `corona_spread` | 10 | 0–30 | Desviación nominal, en e antes de escalar y recortar |
| `corona_probability` | 100 | 0–100 | Probabilidad porcentual por gota |
| `corona_sign` | mixed | positive, negative, mixed | Signo de la transferencia, no necesariamente de la carga final |
| `corona_size` | none | none, area | Escala adimensional |
| `R_REF` | 0.74 μm | constante | Radio de referencia |

## Ley estadística exacta implementada

Se genera B ~ Bernoulli(p), p = corona_probability/100. Si B=0, Δn=0. Si B=1, X ~ N(μ,s²). Se toma a=1 para `none`, o a=(r/R_REF)² para `area`. Se calcula M=min(200,max(1,round(aX))) (1). El redondeo de Python resuelve empates hacia el entero par. La magnitud se **recorta**, no se remuestrea ni se usa el valor absoluto de X. Si s=0 la magnitud es determinista. El signo S es +1, −1 o equiprobable entre ambos según el modo. Δn=B S M (2). La carga final ordinaria más corona es q₀=(n_ordinario+Δn)e (3), en C.

Para B independiente de M y S, E[Δn]=p E[S] E[M]; E[(Δn)²]=p E[M²]; Var[Δn]=p E[M²]−(p E[S] E[M])². El signo mixto tiene media cero, pero no anula la dispersión. La magnitud media efectiva puede diferir de μ incluso a radio de referencia; hay masas de probabilidad acumuladas en los límites 1 y 200. El máximo de 200 limita solo el incremento, no la carga final ni los eventos posteriores. Con la distribución ordinaria ±10e predeterminada, el máximo absoluto al nacimiento por esta fuente es 210e.

Código (`Lab.corona_delta`, sin modificaciones en 53M):

```python
if self.rng.random()>=self.corona_probability/100:return 0
scale=(r/R_REF)**2 if self.corona_size=='area' else 1.
magnitude=max(1,min(200,round(self.rng.gauss(self.corona_mean,self.corona_spread)*scale)))
sign=self.rng.choice((-1,1)) if self.corona_sign=='mixed' else -1 if self.corona_sign=='negative' else 1
return sign*magnitude
```

## Activación, admisión y registros

`Lab.arm_corona` requiere seleccionar Corona y no estar bloqueado por cinemática. R alterna preparación/cancelación. Cambiar de fuente cancela una preparación; la fuente continua queda apagada al seleccionar Corona. `Lab.release` evalúa si la descarga está preparada, calcula las cargas antes de crear cada `Drop`, conserva `n0=n` y `epoch=0`, y consume la descarga si se genera al menos una gota, incluso si la probabilidad de afectación es cero. Una pulverización vacía no la consume. Con admisión diferida, las gotas esperan en `inlet` con la carga ya asignada; `_admit_drop` fija el tick de nacimiento. En la ruta de pulverización no se modifican las gotas anteriores. Desde 56E existe además la descarga en cámara: `fire_chamber_corona` exige Corona seleccionada, gotas vivas y ninguna medición asistida, rastreo, pulverización retenida o pulso activo; aplica `corona_delta` a las gotas vivas y `set_charge` para cada cambio efectivo, sin avance del tick; se abre una época nueva y se conserva n0. Desde 60P, epoch_after distingue un pulso de una lectura iniciada después en el mismo tick (08.5). El modo de restauración de carga utiliza n0 (incluida Corona).

`corona_preparada`, `corona_cancelada`, `corona_carga` (id, n, dn, fuente, descarga) y `corona_descarga` (total, afectadas, parámetros) se registran en ticks experimentales. En exportación sin referencia `archive.export` elimina n y dn de los eventos; conserva el hecho de la transferencia y sus parámetros globales. La exportación no constituye un mecanismo de seguridad contra quien tenga acceso a la semilla o al código. `sesion.json` conserva los nombres históricos `media_e` y `dispersion_e`, que deben interpretarse como parámetros nominales. La restauración persiste estado armado, contador y parámetros; para comparar dos laboratorios simultáneamente en pruebas se requiere copiar el snapshot, ya que contiene referencias mutables. No se altera el formato de sesiones.

## Validación numérica histórica (53M, signo positivo explícito)

50 000 extracciones de `Lab.corona_delta` por condición, semilla 53, probabilidad 100 %, signo positivo. Resultados en unidades de e:

| Escala | r (μm) | media | desviación poblacional | mínimo–máximo |
|---|---:|---:|---:|---|
| none | 0.74 | 29.99206 | 9.99476 | 1–77 |
| area | 0.52 | 14.80964 | 4.93744 | 1–38 |
| area | 0.74 | 29.99206 | 9.99476 | 1–77 |
| area | 0.96 | 50.47638 | 16.81762 | 1–130 |

En condiciones extremas (r=0.96 μm, escala area, μ=1, s=30), la media observada es 21.45786 y 49.918 % de muestras están en 1. Con μ=100, s=30, media 160.0818 y 26.78 % están en 200. Son consecuencias del recorte, no mediciones de un ionizador real.

Pruebas nuevas (`bench3d/test_corona_audit.py`): distribución predeterminada, escalamiento y recorte, probabilidad y signo mixto, consumo con probabilidad cero, restauración independiente y registros de nacimiento, exportación sin referencia, etiquetas nominales. Se conservan las pruebas preexistentes de disparo único, cancelación y controles. El 53M solo cambia etiquetas informativas en `app.py`, añade pruebas y documentación; no cambia `physics.py` ni `archive.py`. Pendiente comprobación gráfica en Windows. 

## Referencias externas

- Effect of aerosol concentration on post-corona unipolar diffusion charging (2021), https://doi.org/10.1080/02786826.2021.1984384
- Impact of pre-charged particles on steady state and pulsed modes of unipolar diffusion chargers (2021), https://doi.org/10.1080/02786826.2021.1873910
- Unipolar field charging of particles by electrical discharge: effect of particle shape, https://www.sciencedirect.com/science/article/pii/S0021850204000448

## Actualización 54K–54L

El valor inicial y el restablecimiento usan `mixed`. El resto de la ley de transferencia sigue vigente; los ensayos de signo positivo son históricos y no describen el nuevo valor inicial. Las sesiones anteriores conservan el signo guardado. El halo periférico, su intensidad y duración (0.65 s por defecto, 0.10–2.00 s) son independientes de la descarga física.
