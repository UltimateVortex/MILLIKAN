# 09.6 — Incertidumbres experimentales y repetibilidad

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Incertidumbre por tramo
El estimador de velocidad usa extremos o OLS de y(t). La difusión browniana produce Cov(y_i,y_j)=2D min(t_i,t_j), con origen en el comienzo del tramo. Para incertidumbre espacial σ_x (aproximada por píxel/√12) e incrementos independientes, en una lectura por extremos de duración T:

\[
u_v^2=\frac{2D}{T}+\frac{2\sigma_x^2}{T^2}
\]

Para un ajuste, c_i=(t_i−t̄)/Σ(t_j−t̄)² y v̂=Σ c_i y_i. La varianza browniana es 2D Σ_j Δt_j(Σ_{i>j} c_i)²; la espacial es σ_x²Σ_i c_i². Se utilizan los tiempos reales, no el RMS de posición como incertidumbre de velocidad. El error de redondeo independiente es una aproximación y puede estar correlacionado.

## Procedencia y estimador vigente
`uncertainty.velocity_budget`, `weighted_audit.fit_native` y `session_reconstruction` calculan el presupuesto. Primero se infiere r por ajuste ordinario de v(V); D=k_BT/β(r preliminar). Después se calculan los pesos 1/u_v² y se ajusta v(V) nuevamente. No usa el radio verdadero ni e. El presupuesto requiere Browniano activo, escala lógica y muestras nativas suficientes registradas por tramo; si falta procedencia, se conserva el valor puntual provisional sin inventar u_q. No se asume que datos externos tienen este ruido. No se reutilizan muestras compartidas entre tramos ponderados.

## Propagación y límites
La covarianza de pendiente/intercepto se propaga con el jacobiano físico (10.8). El programa no asigna automáticamente incertidumbres de calibración de voltaje, placa, temperatura, presión o densidad: son incertidumbres condicionales, no totales. En 60Q, 3200 ensayos compararon estimadores. Con duraciones desiguales el RMS relativo de q bajó de 4.594 % a 2.193 %; la cobertura condicional ±1.96u_q del ponderado fue 93.95–96.25 % en los cuatro escenarios. Con dos voltajes, OLS no tiene grados de libertad residuales y el método ponderado sí dispone de presupuesto. Los ensayos no incluyen censura por visibilidad ni calibración externa. Véase 10.5 para las cohortes nativas.
