# 06.3 — Fuerzas, flotación y arrastre de Stokes

**Referencia vigente:** código 60S; revisión documental 60T (03/12/2026).

## Hipótesis, unidades y signos
Gotas esféricas de radio constante, aire seco en reposo, placas paralelas, campo uniforme y régimen de arrastre lineal corregido. Eje y positivo hacia arriba. El volumen es 4πr³/3 y la masa real m=ρ_o V_g. El peso efectivo W=(ρ_o−ρ_a)V_g g es positivo; no confundirlo con el peso gravitatorio.

| Magnitud | Valor ordinario |
|---|---|
| e | 1.602176634 × 10⁻¹⁹ C (exacta) |
| g | 9.80665 m/s² |
| ρ aceite | mineral 886, silicona 960, ricino 955 kg/m³ |
| p, T | 101325 Pa, 293.15 K |
| d | 8 mm (4–8 mm) |
| η de referencia | 1.81 × 10⁻⁵ Pa·s |

ρ_a=pM/(RT), con M=0.02897 kg/mol; η(T)=η₀(T/T₀)^(3/2)(T₀+S)/(T+S), S=110.4 K. Las densidades del aceite son constantes nominales. El deslizamiento vigente es Allen–Raabe (06.4); β=6πηr/Cc. No se usa el Cunningham lineal salvo en sesiones históricas.

## Balance de fuerzas
Gravedad −ρ_o V_g g; flotación +ρ_a V_g g; fuerza eléctrica qV/d; arrastre −βv. Por tanto m dv/dt=qV/d−W−βv. Para condiciones fijas, v(t)=v_t+[v(0)−v_t]exp(−t/τ), τ=m/β.

\[
v_t=\frac{qV/d-W}{\beta}
\]

El código utiliza directamente v_t y elimina el transitorio inercial. La inversión simultánea de q y V conserva la deriva; la inversión solo de V modifica la fuerza eléctrica. En campo apagado v₀=−W/β. Para q distinto de cero V_eq=Wd/q. El ruido térmico permanece en equilibrio (07.3).

## Implementación
`physics.py`: `Air`, `weight`, `drag`, `velocity`, `Lab.advance_drop`. El identificador E es la carga elemental, no el campo.

```python
def velocity(r, oil, n, voltage, air=STANDARD, gap=GAP):
    return (n * E * voltage / gap - weight(r, OILS[oil], air)) / drag(r, air)
```

## Evaluación 60N (Allen–Raabe)
| r (µm) | v₀ (µm/s) | τ (µs) |
|---:|---:|---:|
| 0.52 | −33.072 | 3.377 |
| 0.74 | −64.387 | 6.575 |
| 0.80 | −74.719 | 7.630 |
| 0.96 | −106.024 | 10.826 |

Aceite mineral, aire estándar. Re=2rρ_a|v|/η. La malla auditada (aceites, radios, extremos atmosféricos, ±2000 V y separaciones 4–8 mm) produjo Re máximo 0.000460 para 10e, 0.000917 para 20e y 0.010058 para 220e; Kn=λ/r entre 0.0582 y 0.2345, τ máximo 12.895 µs. τ es mucho menor que 1/120 s. Los resultados justifican el régimen en esa malla; 220e no es límite del motor. No se validan cargas acumuladas arbitrarias, fuerzas de borde, evaporación, convección, interacción entre gotas ni calibración externa. Las tablas de Cunningham lineal de 53A se conservan como antecedente en el expediente de auditoría, no como predicción vigente.
