"""Read-only consultation cards for the Modern Physics laboratory rubric (61B)."""
PAGES = (
    ('Pregunta y objetivos', (
        ('¿Qué pregunta se investiga?', '¿Es posible recuperar una separación elemental compatible con e a partir de las posiciones simuladas de gotas sometidas a distintos voltajes, sin usar su carga de referencia durante la inferencia?'),
        ('Objetivo general', 'Construir un experimento virtual de Millikan: simular gotas, observar trayectorias, inferir radios y cargas, y estimar la separación entre niveles de carga.'),
        ('Objetivos particulares', 'Variar voltaje y polaridad; estudiar sedimentación, difusión e ionización; registrar posiciones, ajustar velocidades y cuantificar incertidumbres. Contrastar con la predicción del propio modelo, no con datos físicos independientes.'),
    )),
    ('Variables y unidades', (
        ('Entradas controlables', 'Voltaje firmado V (V), estado del campo, separación d (m), temperatura T (K), presión p (Pa), aceite y fuente ionizante; activar o desactivar movimiento browniano. Enfoque e iluminación modifican la observación.'),
        ('Estado y salidas', 'Posiciones x, y (m); tiempo t (s); velocidad vertical v (m/s); radio r (m); carga q (C); difusión D (m²/s). La carga interna es n·e; la carga inferida se obtiene de las posiciones registradas.'),
        ('Parámetros del ejemplo', 'd = 8 mm (ajustable 4–8 mm); V = 0, ±300 V en la demostración; T = 293.15 K; p = 101325 Pa; aceite mineral 886 kg/m³. Son valores del modelo, no calibraciones del montaje real.'),
    )),
    ('Modelo físico', (
        ('Fuerzas y signos', '+y hacia arriba; V = V inferior − V superior; E_y = V/d. Peso efectivo W = (4π/3)r³(ρ aceite − ρ aire)g. Arrastre −βv, con β = 6πηr/Cc. Allen–Raabe por defecto; el modelo lineal 1+b/(pr) se conserva en sesiones históricas.'),
        ('Predicción', 'v terminal = (qV/d − W)/β. Con campo apagado o q = 0, v = −W/β. Invertir V invierte la fuerza eléctrica, no el peso. Se supone campo uniforme, gota esférica y régimen de Stokes.'),
        ('Constantes y ambiente', 'e = 1.602176634×10⁻¹⁹ C; k_B = 1.380649×10⁻²³ J/K; g = 9.80665 m/s². Densidad del aire por gas ideal; viscosidad mediante Sutherland, η de referencia 1.81×10⁻⁵ Pa·s.'),
    )),
    ('Método de inferencia', (
        ('¿Qué método se emplea?', 'General ponderado por época: v=aV+b, b=−W/β, a=q/(βd). Radio preliminar → D → incertidumbres brownianas y de píxel → ajuste con pesos 1/uᵥ². Se propaga la covarianza; no se usa r ni q verdaderos.'),
        ('ON/OFF e inversión', 'ON/OFF e inversión son casos de la misma recta. Con ±V, b=(v₊+v₋)/2 y a=(v₊−v₋)/(2V). El histórico necesita caída a 0 V; los estimadores generales, no.'),
        ('Radio y separación elemental', 'r²Cc(r)=−9ηb/[2(ρ aceite−ρ aire)g]; después q=βda. Se busca la mayor Δ compatible con |qᵢ|≈nᵢΔ, sin utilizar e como divisor.'),
    )),
    ('Algoritmo y ruido', (
        ('Integración numérica', 'Tick global Δt = 1/120 s; subintervalo h entre eventos. x ← x + √(2Dh)ξx; y ← y + v terminal·h + √(2Dh)ξy. D = k_BT/β; ξx, ξy gaussianas independientes de media 0 y varianza 1.'),
        ('Medición simulada frente a teoría', 'La trayectoria determinista es la predicción media; las posiciones observadas incluyen difusión térmica, resolución de la observación y pérdidas de visibilidad. No se añade un porcentaje gaussiano instrumental independiente: el ruido declarado es browniano.'),
        ('Muestreo y registro', 'Paso físico fijo 1/120 s; observación 60 Hz y rastreo 10 Hz simulados. Clock Up/Down congela el laboratorio y cambia el ritmo al terminar. REC no altera el rastreo.'),
    )),
    ('Implementación y bitácora', (
        ('Estructura del programa', 'Python + pygame-ce 2.5.8. physics.py: modelo y estado; tracking.py: observaciones y pendientes; spacing.py: separación; fourier_spacing.py: espectros; archive.py: persistencia/CSV; app.py y visual.py: interfaz; education/: presentación.'),
        ('Entradas, operaciones y salidas', 'Controles → motor físico → observación → posiciones registradas → velocidades → radio y carga → ajuste de separación. Los efectos audiovisuales no son una medición; Ultima es una operación idealizada.'),
        ('Datos exportables', 'rastreo_multiple.csv: tiempo experimental, ID, x, y, voltaje, campo y segmento. lecturas.csv: condiciones ambientales y velocidades; resultados.csv y cargas_rastreo.csv: estimaciones. Sesión .millikan: estado y contexto; código completo incluido.'),
    )),
    ('Resultados y discusión', (
        ('Ensayo de referencia', 'Ensayo 5607: 100 gotas, 14 204 posiciones, 96 resueltas, 91 cargas aptas y 11 niveles. Δ=(1.6029 ± 0.0038)×10⁻¹⁹ C. Réplica 6018: (1.6026 ± 0.0041)×10⁻¹⁹ C (expediente 60R).'),
        ('Interpretación', 'Fourier 5607/6018: directo 1.597119/1.597912; absoluto 1.586019/1.590792 (10⁻¹⁹ C). Simétrico comparte picos con directo. Bootstrap por gota y controles no prueban fundamentalidad.'),
        ('¿Es una medición independiente de e?', 'No. El generador utiliza e para construir cargas cuantizadas. La inferencia no recibe ese valor como escala de ajuste: recupera una separación compatible desde las observaciones. Es una validación interna del procedimiento, no una medición experimental real.'),
    )),
    ('Limitaciones y conclusiones', (
        ('¿Qué puede afectar la precisión?', 'Tramos breves, fluctuaciones brownianas, resolución de posición, pérdidas de identificación, parámetros de aire y aceite, correlación empírica de deslizamiento, y ambigüedad de los niveles enteros.'),
        ('¿Qué no representa?', 'No se simulan campos de borde, evaporación, corrientes de aire, interacción entre gotas ni óptica completa. Rayos X/UV son fenomenológicos; Corona actúa al nacimiento o en cámara.'),
        ('Conclusión y mejora futura', 'El ponderado recupera una separación compatible, provisional sin presupuesto nativo admisible. Fourier explora periodicidad (f=1/Δ); no sustituye ese ajuste. Fichas 10.3–10.5 y guía Fourier.'),
    )),
    ('Fuentes y transparencia', (
        ('Bibliografía registrada en la guía', 'Millikan (1913), Phys. Rev. 2, 109–143; Allen y Raabe (1982), corrección de Cunningham; Kim et al. (2005), camino libre medio. Referencias completas en ficha 06.4.'),
        ('Otras referencias y recursos', 'Tipler, P. y Mosca, G., Física para la ciencia y la tecnología, vol. 2, Reverté (edición por confirmar). Licencias: Guia/Licencias. assets/README.md identifica Magical (QuickSounds), Ultima (audio aportado, inspirado en FFVII) y efectos generados; revisar licencias y completar créditos antes de publicar.'),
        ('Declaración de IA y entrega', 'Se utilizó IA como apoyo para desarrollo, revisión del código, documentación e imágenes, incluido el diagrama de fuerzas. Verificación: pruebas de software, revisión de ecuaciones y reproducción de resultados; el estudiante debe precisar su participación. No se declara un GitHub ni una animación extra entregada sin evidencia.'),
    )),
)


def draw(app):
    from visual import BG, PANEL, LINE, TEXT, MUTED, AMBER, SEA, txt, rect, rule
    from .controller import wrap
    s=app.s; i=app.reference_index
    title, cards=PAGES[i]
    txt(s,'MILLIKAN',45,20,27,TEXT,'serif')
    txt(s,'CONSULTA ACADÉMICA · RÚBRICA',225,29,14,MUTED,'mono')
    app.button('reference_close','Volver',1055,18,180,37,'plain','Esc / F2')
    rule(s,(45,70),(1235,70))
    rect(s,(45,91,295,530),PANEL,8)
    txt(s,'TEMAS DE CONSULTA',63,105,14,AMBER,'mono')
    for j,(name,_) in enumerate(PAGES):
        app.button(('reference_select',j),f'{j+1:02}  {name}',60,135+52*j,265,44,'on' if j==i else 'normal')
    rect(s,(355,91,880,530),PANEL,10)
    txt(s,title,377,111,30,TEXT,'bold')
    rule(s,(377,153),(1213,153),LINE)
    y=168
    for question,answer in cards:
        lines=wrap(answer,18,805)
        height=42+22*len(lines)
        rect(s,(377,y,836,height),BG,7)
        txt(s,question,390,y+8,19,SEA,'bold')
        for k,line in enumerate(lines):txt(s,line,390,y+34+22*k,18,TEXT)
        y+=height+10
    app.button(('reference_select',max(0,i-1)),'Anterior',355,646,145,37,'normal','←')
    txt(s,f'{i+1:02} / {len(PAGES):02} · Fuera del recorrido de 12 min',795,656,14,MUTED,'mono','center')
    app.button(('reference_select',min(len(PAGES)-1,i+1)),'Siguiente',1090,646,145,37,'normal','→')
