# 10.7 — Reconstrucción general velocidad–voltaje

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

Complemento de las fichas 10.1 y 10.2. El estimador general está integrado en el cuaderno. Desde 60R, `general_weighted` (General ponderado) es predeterminado en experimentos ordinarios nuevos; se conservan `general`, `general_shared` y `legacy`. Las sesiones guardadas conservan su modo.

## Balance y estimador

Eje y positivo hacia arriba. Régimen terminal: βv=qV/d−W, con W=(4π/3)r³(ρo−ρa)g y β=6πηr/Cc(r). Si r, q, d, aceite y atmósfera son constantes, v=aV+b, a=q/(βd), b=−W/β. Se ajusta una sola recta con intercepto libre sobre (Vi,vi) medidos. Se requiere al menos dos voltajes efectivos distintos; V es firmado e incluye 0 si el campo está apagado. Las velocidades son firmadas.

Para obtener r se resuelve r² Cc(r)=−9ηb/[2(ρo−ρa)g]. Se reutiliza `infer_radius` con el modelo Cunningham registrado (lineal histórico o Allen–Raabe). Después q=β(r)d a. No se usa E (carga elemental del generador), n_ref ni el radio verdadero. No se recorta al intervalo de generación de radios.

Con un par (0,v0),(V1,v1), b=v0. Con voltajes ±V0, b=(v++v−)/2, a=(v+−v−)/(2V0). Con suspensión ideal (Vs,0) y otro punto (V1,v1), b=−Vs v1/(V1−Vs). Una suspensión aislada no basta. Una lectura a 0 V aporta información del radio independientemente de q, pero por sí sola no reconstruye q. Los protocolos se pueden mezclar dentro de las hipótesis del ajuste. Un valor de velocidad cercano a cero no se debe sustituir artificialmente por cero.

## API y diagnóstico

`physics.general_charge_fit(oil, gap, readings, sigma_v=None)`: `readings` es una secuencia de triples `(V, Air, v)` en SI. `sigma_v`, cuando se proporciona, es una secuencia paralela de incertidumbres estándar positivas y finitas de velocidad (m/s). No se estiman de RMS de posición. Se minimiza Σwi(vi−aVi−b)², wi=1 por defecto o proporcional a 1/σvi². Los pesos se escalan por la menor incertidumbre para evitar desbordamiento. Se trabaja con voltajes centrados y escalados. No se interpreta RMS residual como incertidumbre de q; dos puntos no proporcionan grados de libertad residuales.

Devuelve `r_m`, `q_C`, `beta_kg_s`, `slope_m_s_V`, `intercept_m_s`, `rms_m_s`, `weighted_rms_m_s`, `reading_count`, `voltage_count`, `zero_count`, `voltage_min_V`, `voltage_max_V`, `residual_dof`, `weighting`, `origin` y `estimator`. `origin=measured` significa que existe al menos una lectura a 0 V, no que el intercepto ajustado coincida con dicha lectura. `interpolated` indica voltajes de ambos signos sin 0 V. `extrapolated` indica voltajes de un solo signo. `velocity_voltage_fit` devuelve los diagnósticos sin reconstruir radio/carga.

La API lanza UserError para interceptos no negativos, datos no válidos, insuficiente diversidad de tensión o mezcla de atmósferas/modelos. No comprueba identidad ni época de carga porque los triples no contienen esos metadatos; es responsabilidad del llamador. La separación y el aceite se proporcionan una sola vez. Una estimación positiva no garantiza resolución estadística; interceptos pequeños, voltajes estrechos y extrapolaciones pueden ser muy sensibles al ruido.

La ponderación supone errores independientes cuando se suministran sigmas. La covarianza pendiente–intercepto, las fuentes compartidas y los diagnósticos de resolución están implementados en general_uncertainty.py (10.8). No se recalculan automáticamente las sesiones guardadas. Radio común incorpora un ajuste conjunto con intercepto compartido entre épocas compatibles; no se supone que sus cargas sean independientes.

## Pruebas

`bench3d/test_general_reconstruction_55a.py` usa combinaciones sintéticas del modelo directo para verificar la inversión (972 combinaciones ideales en la prueba factorial), suspensión, OLS/WLS, diagnósticos, errores, invariancia al orden/escala de pesos y ausencia de E como dato de entrada. No constituye calibración externa. `tools/demo_reconstruccion_55a.py` permite una comprobación manual sin abrir la interfaz.
