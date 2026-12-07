"""Cuaderno: navegación lógica, independiente de Pygame y de la sesión."""
# La vista histórica 'charges' conserva su ruta para la demo y el cuaderno de rastreo.
TABS = (
    ('book_readings', 'Lecturas', 'readings', 111),
    ('book_tracks', 'Rastreo', 'tracking', 103),
    ('book_results', 'Resultados', 'results', 126),
    ('book_quantization', 'Cuantización', 'quantization', 142),
    ('book_statistics', 'Estadística', 'statistics', 124),
)
ROUTES = {key: view for key, _, view, _ in TABS}
ROUTES['book_charges'] = 'charges'
ROUTES['book_track_charges'] = 'tracking_charges'


def active_tab(view):
    return 'results' if view == 'charges' else 'tracking' if view == 'tracking_charges' else view


def tab_layout():
    x = 610
    for key, label, view, width in TABS:
        yield key, label, view, (x, 82, width, 38)
        x += width + 7


# Coordenadas lógicas sobre el lienzo de 1280 × 720.
# El estado tiene su propia franja a la izquierda de las subpestañas.
STATUS_RECT = (35, 130, 700, 20)
GUIDED_RECT = (35, 151, 700, 15)
PANEL_TOP = 170


def subtab_layout(view):
    if view == 'results':
        entries = (('result_individual', 'Individuales'), ('result_tracking', 'Rastreo'),
                   ('result_combined', 'Combinado'))
        width = 156
    elif view == 'tracking':
        entries = (('book_tracks', 'Tramos'), ('book_track_charges', 'Resumen por gota'))
        width = 196
    elif view == 'statistics':
        entries = (('stat_summary','Resumen'),('stat_convergence','Convergencia'),
                   ('stat_bootstrap','Bootstrap'),('stat_sensitivity','Sensibilidad'))
        width = 118
    else:
        return
    gap = 8
    x = 1248 - len(entries)*width - (len(entries)-1)*gap
    for key, label in entries:
        yield key, label, (x, 129, width, 36)
        x += width + gap


def status_text(readings, samples, charged):
    return f'{readings} lecturas · {samples} muestras · {charged} resultados con carga'


def selected_result(results, reading):
    if reading is None:
        return None
    return next((r for r in results if (r['id'], r['epoch'], r['method']) ==
                 (reading['id'], reading['epoch'], reading['method'])), None)


def result_counts(readings, results, tracks, pool):
    return dict(readings=len(readings), individual=sum(r['q_C'] is not None for r in results),
                tracked=sum(r['q_C'] is not None for r in tracks), combined=len(pool))


def next_tab_key(view, direction=1):
    views = [entry[2] for entry in TABS]
    current = active_tab(view)
    index = views.index(current) if current in views else 0
    return TABS[(index + direction) % len(TABS)][0]
