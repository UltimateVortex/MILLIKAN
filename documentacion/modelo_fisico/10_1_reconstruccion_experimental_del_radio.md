# 10.1 — Reconstrucción experimental del radio

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Reconstrucción vigente
Con y positivo hacia arriba, βv=qV/d−W. En la regresión v=aV+b, b=−W/β y a=q/(βd). Por tanto K=−9ηb/[2(ρ_o−ρ_a)g], en m², y r²Cc(r)=K. Con dos voltajes diferentes se puede identificar el intercepto aunque ninguno sea cero. Para una inversión simétrica b=(v_++v_−)/2. Para ON/OFF, b=v₀. Una única suspensión no basta.

Para Allen–Raabe, r²Cc=r²+λr[A1+A2 exp(−A3 r/λ)]. Su derivada es 2r+λ[A1+A2 exp(−x)(1−x)], x=A3r/λ; el término negativo está acotado por A2 exp(−2), menor que A1. La función es estrictamente creciente y tiene una única raíz positiva para K>0. `infer_radius` resuelve por bisección, hasta 64 iteraciones. Para el modelo histórico lineal se usa K/[hypot(s/2,√K)+s/2], s=0.0082/p. No se recorta al intervalo de nacimiento. Se rechazan b no descendentes, no finitos o contraste de densidad no positivo.

## Cuatro modalidades
General ponderado (predeterminado en sesiones ordinarias nuevas) estima b con pesos de incertidumbre por tramo. General por época usa OLS; Radio común ajusta un único intercepto para épocas compatibles. Histórico obtiene r de las caídas independientes a 0 V, promedia por atmósfera y luego combina radios por número de lecturas. No confundir esa política con la regresión general. El radio no usa e, carga verdadera ni radio verdadero.

## Diagnósticos
Un intercepto extrapolado fuera del intervalo de voltajes puede ser incierto. Un ajuste con dos puntos identifica r, pero OLS no asigna varianza residual. El motor distingue estimaciones puntuales y resueltas, y exige tramos compatibles y épocas correctas. 60N verificó 162 inversiones deterministas; 60Q y 60R evaluaron incertidumbre y error con ruido. Los casos históricos de capturas de pantalla se conservan en el expediente, no sustituyen las trayectorias originales.
