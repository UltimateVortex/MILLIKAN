"""Static application labels and UI constants. No imports or runtime initialization."""

V_BREAK = 600
SLIDER_BREAK = .70

SETTING_HELP = {
    'audio': 'Control general de música, interfaz e instrumentos.',
    'ambient': 'Zumbido ambiental del banco y ocular; no afecta a las mediciones.',
    'auto_eye': 'Abre el ocular al terminar o saltar la pulverización, también sin cámara.',
    'cinema': 'Activa los planos dirigidos del banco al operar el aparato.',
    'brown': 'Añade fluctuaciones térmicas a la trayectoria de cada gota.',
    'full': 'Alterna entre ventana y pantalla completa.',
    'fx': 'Los efectos propios de las fuentes se configuran en Efectos visuales. Las herramientas idealizadas tienen su propia sección de Cinemáticas y sonido.',
    'sea': 'Nivel del mar: 101.325 kPa y 293.15 K.',
    'mexico': 'Ciudad de México: 77.000 kPa y 293.15 K. Presión de ejemplo.',
    'temp': 'La temperatura modifica densidad y viscosidad del aire y difusión de las gotas.',
    'pressure': 'La presión modifica la densidad del aire y la corrección de Cunningham.',
}

FX_MODES=('ultima','dome','none')
STYLE_NAMES={'ultima':'Ultima','magical':'Magical Splash Flare'}
STYLE_SHORT={'ultima':'Ultima','magical':'Magical','oblivion':'Oblivion'}

STYLE_LAUNCH={'ultima':'Lanzar pulso Ultima','magical':'Lanzar Magical'}
STYLE_TEXT={'ultima':'Destello verde con la detonación a los 3.0 s (6.95 s en total).',
            'magical':'Anillos y columna magenta con la detonación a los 4.5 s (7.42 s en total).'}
FX_LABELS={'ultima':'+ sonido','dome':'Cúpula azul','none':'Ninguna'}   # 'ultima' lleva el nombre del estilo activo (fx_label)
KIND_LABELS={'xray':'Rayos X','uv':'UV','corona':'Corona','ultima':'Ultima'}              # 'ultima' lleva el nombre del estilo activo (kind_label)
KIND_NOTES={'xray':'Rayos X: fuente continua, saltos de ±1. R la enciende o apaga.',
            'uv':'UV: modelo efectivo, predominan saltos +e. R activa o desactiva.',
            'corona':'Corona: R prepara o cancela una descarga para la próxima pulverización.',
            'ultima':'{}: pulso repetible. R lo lanza de nuevo en cuanto termina el anterior.'}
MODE_LABELS={'neutral':'Neutralizar','random':'Carga aleatoria','restore':'Restaurar original'}
MODE_TEXT={'neutral':('Cada electrón sobrante se pierde con una probabilidad que cae con la distancia','al centro del ocular. En el centro la gota queda neutra.'),
           'random':('Cada gota alcanzada recibe de 1 a 6 electrones, con signo aleatorio. Usa el','generador con semilla de la sesión, así que la partida sigue siendo reproducible.'),
           'restore':('Vuelve a la carga con la que nació la gota: cada salto posterior se deshace','con una probabilidad que cae con la distancia al centro del ocular.')}
SIZE_LABELS={'none':'Ninguna','area':'Superficie'}
SCALING_LABELS={'area':'Por superficie','fixed':'Fija'}
