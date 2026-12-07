# 10.2 — Reconstrucción experimental de la carga

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Reconstrucción general
La recta v=aV+b tiene a=q/(βd). Con r obtenido mediante 10.1, q=β(r)d a, en coulombs y con signo. Para V1 distinto de V2, a=(v2−v1)/(V2−V1), b=(V2v1−V1v2)/(V2−V1). ON/OFF: q=βd(v1−v0)/V1. Inversión simétrica: q=βd(v+−v−)/(2V0), r a partir de b=(v++v−)/2. Ambas son casos particulares de v(V), sin exigir una caída libre adicional en los modos generales. Una única velocidad no identifica conjuntamente r y q.

## Ajuste histórico
`force_voltage_fit` construye F_i=β(r,Air_i)v_i+W(r,ρ,Air_i), promedia por voltaje y ajusta F=A V+B con intercepto libre; q=d A. Requiere un radio inferido de caída sin campo. El intercepto ideal es cero; el RMS de fuerzas no es la incertidumbre de q. Dos voltajes pueden producir residuo nulo con ruido.

## Método principal
General ponderado ajusta v(V) con pesos 1/u_v² y propaga la covarianza pendiente–intercepto (10.8). El ajuste ordinario usa varianza residual; radio común comparte b entre épocas compatibles. `session_reconstruction` rechaza incompatibilidad y superposición temporal. No redondea q a múltiplos de e. `point_q_C` puede existir aunque `q_C` no se admita en cuantización; la referencia verdadera, si se muestra, sirve para comparación posterior. El diagnóstico de ausencia de radio del modo histórico se corrigió en 60Q.

## Validación
60R alteró E, r y n verdaderos después de adquirir observaciones: los resultados de los cuatro estimadores permanecieron iguales en las dos cohortes. General ponderado presentó el menor RMS de q en la intersección común de gotas, 0.1114e y 0.0963e. Véase 10.5. No constituye validación de una medición física externa.
