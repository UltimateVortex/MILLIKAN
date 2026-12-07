# 06.2 — Distribución inicial de cargas eléctricas

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Lectura vigente
El nacimiento ordinario mantiene la distribución uniforme simétrica sobre −10,…,+10; la gaussiana discreta y la clásica son alternativas. Corona puede actuar también sobre gotas ya suspendidas (08.3); el pulso en cámara cambia la época pero no `n0`. Los modelos de nacimiento no imponen límite a la carga acumulada. Las 126 000 muestras de 60N contrastaron los tres modelos; la cuantización es una hipótesis del generador, no una inferencia inicial de las mediciones.

## Desarrollo y fundamentos documentados anteriormente
Los resultados de pruebas, etiquetas de versión y cambios fechados que siguen son antecedentes; las descripciones operativas de la sección vigente y las referencias 60T prevalecen.

**Proyecto:** MILLIKAN · Modelo físico  
**Implementación de referencia:** 52F2  
**Estado:** auditoría computacional completada; distribución de carga del atomizador sin calibración experimental.

## 1. Objetivo y alcance

Asignar a cada gota una carga inicial cuantizada antes de su admisión a la cámara, sin imponer un signo preferente ni excluir las gotas neutras en el modelo ordinario. La carga se genera estadísticamente; no se resuelve el mecanismo microscópico de electrificación del aceite en la boquilla. El modelo de radios y presupuesto de aceite de 06.1 permanece intacto.

## 2. Magnitudes, hipótesis y constantes

La constante `E` de `physics.py` representa la magnitud positiva de la carga elemental, no el campo eléctrico:

\[
e=1.602176634\times10^{-19}\ \mathrm C,\qquad q=ne,\quad n\in\mathbb Z.\tag{1}
\]

`Drop.n` almacena el número entero con signo (adimensional). Un valor positivo indica déficit de electrones; negativo, exceso; cero, neutralidad eléctrica. `Drop.n0` conserva el estado al nacer, incluida la contribución de Corona si se aplicó. El radio `Drop.r` se almacena en metros. El número de carga candidato ordinario no depende explícitamente del radio, el campo, el aceite ni la duración del pulso del bulbo. Esta independencia es una hipótesis fenomenológica, no un resultado experimental.

| Parámetro | Identificador | Predeterminado | Rango / opciones |
|---|---|---|---|
| Modelo de carga | `birth_charge_model` | `uniform` | `uniform`, `gaussian`, `legacy` |
| Máximo absoluto ordinario | `birth_charge_limit` (N) | 10 | Entero, 1–20 |
| Dispersión gaussiana | `birth_charge_sigma` (s) | 2.5 | 0.5–10.0, incrementos de 0.1 |
| Carga elemental | `E` | 1.602176634 × 10⁻¹⁹ C | Constante exacta del SI |

El intervalo ordinario predeterminado es −10e a +10e, equivalente a ±1.602176634 × 10⁻¹⁸ C. No constituye un límite de la carga posterior por ionización.

## 3. Distribución uniforme discreta simétrica (predeterminada)

\[
P(n=k)=\begin{cases}\dfrac1{2N+1},&k\in\{-N,\ldots,N\},\\0,&\text{en otro caso}.\end{cases}\tag{2}
\]

Por simetría, la media es cero. Usando la suma de cuadrados de los primeros N enteros:

\[
\mathbb E[n]=0,\qquad \operatorname{Var}(n)=\frac{2}{2N+1}\frac{N(N+1)(2N+1)}6=\frac{N(N+1)}3.\tag{3}
\]

Por tanto, para N=10:

\[
\mathbb E[q]=0,\qquad \sigma_q=e\sqrt{110/3}\simeq6.0553e.\tag{4}
\]

Cada estado tiene probabilidad 1/21 ≃ 4.7619 %. Las cargas positivas y negativas tienen cada una probabilidad 10/21 ≃ 47.619 %. Una muestra finita no tiene por qué tener exactamente esas proporciones ni carga neta cero. La simetría se elige como referencia sin preferencia de signo, no como una ley universal de atomización.

## 4. Gaussiana discreta truncada (opcional)

\[
P(n=k)=\frac{\exp[-k^2/(2s^2)]}{Z(N,s)},\quad Z(N,s)=\sum_{j=-N}^{N}\exp[-j^2/(2s^2)],\qquad -N\le k\le N.\tag{5}
\]

La probabilidad es cero fuera del conjunto. El parámetro s es adimensional, expresado en unidades de número de cargas; no coincide necesariamente con la desviación estándar real después de truncar y normalizar. La media es cero por simetría y la varianza es la suma de k² P(k). Favorece magnitudes pequeñas, incluida la neutralidad. No se obtiene redondeando una normal continua, sino mediante selección directa de estados enteros ponderados. Con N=10 y s=2.5 la probabilidad teórica del estado neutro es aproximadamente 15.96 %. Los parámetros no provienen de un ajuste al atomizador real.

## 5. Modelo clásico y migración

El modelo `legacy` reproduce la selección histórica uniforme sobre la lista ordenada `(1,2,3,4,5,6,-2,-3)` con probabilidad 1/8 cada estado, media 2 y desviación estándar 3. Se conserva por compatibilidad, no como referencia científica predeterminada. Las sesiones anteriores sin los campos nuevos se restauran en ese modo, conservando las cargas, el historial y el estado del generador aleatorio guardados. El experimento guiado y las demostraciones temporales conservan el modelo clásico de carga; esto no garantiza por sí solo reproducir secuencias de versiones anteriores a 52F1, cuyo algoritmo de radios era distinto.

## 6. Implementación en el motor

Archivo `physics.py`: `BIRTH_CHARGE_MODELS`, `BIRTH_CHARGE_DEFAULTS`, `BIRTH_CHARGE_RANGES`, `LEGACY_BIRTH_CHARGES`, `clean()`, `Lab.sample_birth_charge()`, `Lab.birth_charge_options()`, `Lab.release()`, `Lab.restore()`.

El método de muestreo es:

```python
def sample_birth_charge(self):
    if self.birth_charge_model == 'legacy':
        return self.rng.choice(LEGACY_BIRTH_CHARGES)
    nmax = self.birth_charge_limit
    if self.birth_charge_model == 'uniform':
        return self.rng.randint(-nmax, nmax)
    states = range(-nmax, nmax+1)
    weights = [math.exp(-.5*(n/self.birth_charge_sigma)**2)
               for n in states]
    return self.rng.choices(states, weights=weights, k=1)[0]
```

Se utiliza `self.rng` (`random.Random`), inicializado a partir de la semilla de la sesión. La selección ocurre una vez por radio admitido, después de comprobar el presupuesto de volumen. Se mantiene un generador compartido con otros procesos aleatorios del laboratorio; cambiar el modelo puede cambiar las secuencias posteriores de radios, posiciones o ruido para la misma semilla. La reproducibilidad exige conservar versión, configuración, acciones y estado del generador. `clean()` limita los parámetros a los intervalos indicados, redondea N al entero y s a una décima y recupera valores predeterminados frente a valores inválidos o no finitos.

## 7. Interacción con las fuentes y las cinemáticas

La carga ordinaria n se obtiene antes de Corona. Si se prepara una descarga, `Lab.release()` invoca `corona_delta(r)` para las gotas nuevas y suma el entero resultante:

\[
n_0=n+\Delta n_{\rm corona},\qquad q_0=n_0 e.\tag{6}
\]

Si no se prepara Corona, Δn=0. La carga final puede superar el límite ordinario N. La carga de nacimiento `n0` incluye la transferencia antes de la admisión, de modo que restaurar mediante Magical recupera ese valor y no la carga ordinaria previa. Las gotas en tránsito conservan `n` y `n0` al entrar en la cámara. Los ajustes no modifican gotas existentes ni vuelven a muestrear gotas ya generadas. Rayos X, UV y los efectos de ionización posteriores no se modifican; serán auditados en su propio bloque.

## 8. Interfaz, persistencia y registros

En `app.py`, Ajustes → Experimento → Carga inicial abre `birth_charge_panel()`. Hay tres selectores de modelo; se muestra el control de N para uniforme y gaussiana, y el control de s solo para gaussiana. Restablecer devuelve uniforme, N=10, s=2.5. No se altera la pantalla del ocular. En el menú principal, la selección se transmite al iniciar un experimento libre. Dentro de una sesión, los cambios se aplican a pulverizaciones futuras y se guardan con la sesión. Una nueva sesión después de volver al menú parte de los valores predeterminados, salvo que el usuario los ajuste de nuevo. No se añadió una preferencia global permanente.

`Lab.change()` registra los cambios de parámetros como eventos con `value`; `pulverizacion` contiene además los tres campos del modelo vigente en cada descarga, junto a los registros de presupuesto de aceite. `Lab.snapshot()` conserva parámetros y estado de RNG. `archive.py` exporta `carga_inicial` en `sesion.json` (configuración vigente al exportar) y los eventos en `eventos.csv` (historial de cambios y pulverizaciones). La exportación sin referencia no incluye las cargas individuales verdaderas `n` ni los saltos `dn`; los parámetros del modelo no son mediciones de carga. Las mediciones reconstruidas no se recalculan. La estimación colectiva de e se auditará en el bloque 10.

## 9. Validación computacional

Prueba directa del generador: 42,000 extracciones por modelo con semilla 123, N=10, s=2.5. No son datos de laboratorio ni mediciones observadas en el ocular.

| Modelo | Media n | Desviación estándar n | Neutras observadas |
|---|---:|---:|---:|
| Uniforme | −0.04448 | 6.05233 | 4.919 % |
| Gaussiana | 0.00355 | 2.52233 | 15.905 % |
| Clásico | 2.01040 | 3.00070 | 0 % |

`bench3d/test_birth_charge.py` incluye ocho pruebas: distribución uniforme y cobertura de estados, gaussiana ponderada, migración, límites y valores inválidos, cambios solo para nuevas gotas y reproducibilidad al restaurar, neutralidad y Corona, persistencia SQLite y exportación CSV/JSON, y geometría/acciones de la interfaz. Se actualizaron las expectativas de `test_corona.py` para el rango ±10 y `test_settings.py` para el nuevo acceso. Suite local: 159 pruebas totales, 158 correctas, una omitida, sin fallos. Se utilizó una copia de trabajo parcial de la aplicación; las pruebas de controles usan dobles sin SDL. La ejecución gráfica y la presentación completa en Windows quedan pendientes de verificación.

## 10. Limitaciones y decisiones

No existe una calibración empírica de la distribución de carga del aerosol. No se simula la transferencia de electrones en la boquilla, conservación global de carga del aceite y el gas, dependencia con material, radio, humedad ni campo externo; Corona posee su propio modelo fenomenológico aparte. La simetría, rango ±10 y distribución uniforme son elecciones explícitas para el experimento de referencia, no inferencias acerca de todos los atomizadores. La gaussiana es una alternativa exploratoria. La carga n almacenada es una variable verdadera del simulador; no se debe confundir con q inferida de mediciones. Cambiar la distribución puede cambiar las poblaciones y la facilidad de medir gotas; no altera las fuerzas ni introduce una nueva ecuación de movimiento.
