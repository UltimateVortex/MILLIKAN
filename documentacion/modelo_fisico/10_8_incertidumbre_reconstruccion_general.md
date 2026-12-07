# 10.8 — Incertidumbre de la reconstrucción general

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Modelo estadístico

Una sola gota, época de carga, atmósfera, aceite y separación constantes; lecturas terminales firmadas en SI. Ajuste v=aV+b de 55A. Para incertidumbres de velocidad independientes conocidas, WLS con w_i=1/u_i². Sin sigmas, OLS con s²=Σ residual²/(N−2), bajo errores iid y modelo lineal correcto; no se obtiene una precisión de un ajuste perfecto ni de N=2. No se escala WLS por el residuo. Los voltajes se suponen exactos salvo escala común opcional.

Sea Vc la media ponderada, S=Σw_i, Sxx=Σw_i(V_i−Vc)². Cov(a,b) = [[1/Sxx, −Vc/Sxx], [−Vc/Sxx, 1/S+Vc²/Sxx]] para sigmas conocidas; en OLS se usan pesos 1 y se multiplica por s². La implementación usa coordenadas locales y sensibilidades h_a,i=w_i(V_i−Vc)/Sxx, h_b,i=w_i/S−Vc h_a,i. Cada fuente independiente de desplazamiento de velocidades c añade el producto externo de (h_a·c,h_b·c). Esto permite, por ejemplo, un offset compartido. No cambia los pesos ni es GLS; no duplicar fuentes ya contabilizadas en las sigmas o los residuos. Cuando falta la incertidumbre aleatoria, las contribuciones adicionales solo son parciales.

## Propagación física

F(r,T,p)=r² Cc(r,T,p), K=−9η b/[2g(ρ_o−ρ_a)], F=K. β=6πηr/Cc, q=βda. F_r=2rCc+r²∂rCc. Para b<0, ∂r/∂b=F/(b F_r). ∂q/∂a=βd; ∂q/∂b=q(1/r−∂rCc/Cc)∂r/∂b. Se obtiene Cov(r,q)=J Cov(a,b) Jᵀ, incluyendo el término cruzado en Var(q). q=0 no causa división por q.

Para un parámetro θ de ambiente o aceite, ∂θr=[F(∂θη/η−∂θΔρ/Δρ)−r²∂θCc]/F_r. ∂θq=q[(1/r−∂rCc/Cc)∂θr+∂θη/η−∂θCc/Cc]. Se usan las expresiones de Air y Cunningham de physics.py, diferenciadas analíticamente. Para d, ∂q/∂d=q/d; para escala relativa ε con V_real=(1+ε)V, ∂q/∂ε=−q. Se suman contribuciones independientes Jθ uθ; no se presume incertidumbre de parámetros omitidos ni se admite aquí covarianza entre parámetros de calibración. Modelo histórico: T,p fijos. No se propaga un error independiente por voltaje, ni deriva de carga, ni sesgos de selección, ni incertidumbre de constantes del modelo de arrastre.

## Condicionamiento y uso

Amplificación A=sqrt(1+Vc² S/Sxx), relativa a la incertidumbre de velocidad media ponderada para errores independientes de base. Se advierte extrapolación, A>10, χ² reducida>4 (sigmas conocidas y grados de libertad positivos) y −b/u(b)<3. Son criterios configurados de diagnóstico, no pruebas de confianza formales. El ajuste con b≥0 no produce radio. b<0 con incertidumbre insuficiente puede producir valores puntuales, pero se marcan como no resueltos o de incertidumbre desconocida. `resolved` significa que pasa estos filtros, no certificación de calidad experimental; para errores grandes la linealización puede ser insuficiente. Una q compatible con cero a 1 sigma no implica que el radio sea indeterminado.

## API

`general_charge_uncertainty(oil, gap, readings, sigma_v=None, velocity_components=(), parameter_sigma=None, min_fall_snr=3., max_amplification=10.)`.

Las lecturas son tuplas (V, Air, v_m_s). Las sigmas, si se indican, son desviaciones estándar positivas, no RMS de posición. `parameter_sigma` acepta `gap_m`, `temperature_K`, `pressure_Pa`, `oil_density_kg_m3`, `voltage_scale_relative` (adimensional). Devuelve estimación puntual, u_r_m, u_q_C, matrices cov_ab y cov_rq (orden a,b y r,q), correlaciones, jacobiano, estado, parámetros fijos y flags. La matriz parcial no debe usarse como incertidumbre total. No usa radio real ni e. El estimador general utiliza esta API en el cuaderno; el modo ponderado le suministra las sigmas calculadas por `weighted_audit.fit_native`.

## Validación sintética

`python -m tools.demo_reconstruccion_55b`: dos diseños, 6000 réplicas cada uno, perturbaciones independientes de velocidad, offset común, separación y escala de voltaje. La dispersión Monte Carlo verifica la aproximación lineal local en esos casos; no valida todos los regímenes ni reemplaza un análisis de incertidumbre no lineal cuando el intercepto es débil. Las pruebas unitarias contrastan las derivadas de los dos modelos por diferencias finitas, la covarianza WLS por fórmula cerrada y los casos no resueltos.

## Integración vigente 60Q–60R
General ponderado: ajuste ordinario preliminar, D estimado, presupuesto temporal correlacionado y píxel por tramo (09.6), WLS con sigmas conocidas por el modelo. Se exige procedencia nativa suficiente y Browniano activo; si falta, resultado provisional. Se conservan los modos residual, radio común (no ponderado) e histórico. Las incertidumbres de calibración opcionales de la API no están configuradas automáticamente por la interfaz. 60Q comparó 3200 realizaciones y 20 gotas nativas; 60R validó las cohortes de 100 gotas. Véase 10.5.
