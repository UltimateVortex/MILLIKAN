"""Paso 40B: diagnóstico de salida SDL y DPI, sin modificar la física.
Las consultas Win32 son opcionales y no requieren bibliotecas externas.
"""
import os
import sys
from education.hidpi import viewport

LOGICAL_SIZE = (1280, 720)


def enable_windows_dpi():
    """Solicitar DPI por monitor antes de importar/inicializar SDL.

    Si el proceso ya tiene una política fijada, no intentar sobrescribirla.
    La política efectiva se consulta después desde la ventana real.
    """
    if sys.platform != 'win32':
        return 'No aplica'
    os.environ.setdefault('SDL_WINDOWS_DPI_AWARENESS', 'permonitorv2')
    import ctypes as c
    try:
        user = c.WinDLL('user32', use_last_error=True)
        try:
            set_context = user.SetProcessDpiAwarenessContext
            set_context.argtypes = [c.c_void_p]
            set_context.restype = c.c_int
            c.set_last_error(0)
            if set_context(c.c_void_p(-4)):
                return 'PMv2 solicitado'
            if c.get_last_error() == 5:
                return 'Política ya fijada'
        except AttributeError:
            pass
        try:
            set_awareness = c.WinDLL('shcore').SetProcessDpiAwareness
            set_awareness.argtypes = [c.c_int]
            set_awareness.restype = c.c_long
            hr = set_awareness(2) & 0xffffffff
            if hr == 0:
                return 'PMv1 solicitado'
            if hr == 0x80070005:
                return 'Política ya fijada'
        except (OSError, AttributeError):
            pass
        old = user.SetProcessDPIAware
        old.argtypes = []
        old.restype = c.c_int
        if old():
            return 'DPI del sistema solicitado'
    except (OSError, AttributeError):
        pass
    return 'No confirmado'


def window_details(pg):
    """Datos de la ventana y monitor actuales; no deduce DPI del tamaño."""
    out = dict(window=None, desktops=(), monitor=None, client=None,
               dpi=None, awareness=None)
    try:
        out['window'] = tuple(pg.display.get_window_size())
    except (AttributeError, pg.error):
        pass
    try:
        out['desktops'] = tuple(tuple(s) for s in pg.display.get_desktop_sizes())
        if len(out['desktops']) == 1:
            out['monitor'] = out['desktops'][0]
    except (AttributeError, pg.error):
        pass
    if sys.platform != 'win32':
        return out
    try:
        import ctypes as c
        from ctypes import wintypes as w
        handle = pg.display.get_wm_info().get('window')
        if not handle:
            return out
        hwnd = w.HWND(handle)
        user = c.WinDLL('user32', use_last_error=True)
        def api(name, args, result):
            fn = getattr(user, name)
            fn.argtypes = args
            fn.restype = result
            return fn
        try:
            get_dpi = api('GetDpiForWindow', [w.HWND], w.UINT)
            out['dpi'] = int(get_dpi(hwnd)) or None
        except AttributeError:
            pass
        try:
            ctx = api('GetWindowDpiAwarenessContext', [w.HWND], c.c_void_p)(hwnd)
            awareness = api('GetAwarenessFromDpiAwarenessContext', [c.c_void_p], c.c_int)(ctx)
            out['awareness'] = {0:'No consciente', 1:'Sistema', 2:'Por monitor'}.get(awareness)
            if awareness == 2:
                equal = api('AreDpiAwarenessContextsEqual', [c.c_void_p, c.c_void_p], w.BOOL)
                if equal(ctx, c.c_void_p(-4)):
                    out['awareness'] = 'Por monitor v2'
        except AttributeError:
            pass
        r = w.RECT()
        if api('GetClientRect', [w.HWND, c.POINTER(w.RECT)], w.BOOL)(hwnd, c.byref(r)):
            out['client'] = (r.right-r.left, r.bottom-r.top)
        class MonitorInfo(c.Structure):
            _fields_ = [('cbSize', w.DWORD), ('rcMonitor', w.RECT),
                        ('rcWork', w.RECT), ('dwFlags', w.DWORD)]
        monitor = api('MonitorFromWindow', [w.HWND, w.DWORD], w.HANDLE)(hwnd, 2)
        info = MonitorInfo(); info.cbSize = c.sizeof(info)
        if monitor and api('GetMonitorInfoW', [w.HANDLE, c.POINTER(MonitorInfo)], w.BOOL)(monitor, c.byref(info)):
            r = info.rcMonitor
            out['monitor'] = (r.right-r.left, r.bottom-r.top)
    except (AttributeError, OSError, ValueError, TypeError, pg.error):
        pass
    return out


def render_route(surface_size, native_requested, page_native=True):
    """Mismo contrato que el dibujo de Paso 40; tamaño de raster real."""
    w, h, x, y, k = viewport(*surface_size)
    direct = bool(native_requested and page_native and w > LOGICAL_SIZE[0] and h > LOGICAL_SIZE[1])
    size = (w, h) if direct else LOGICAL_SIZE
    return (w, h, x, y, k), direct, size


def size_label(size):
    return ' × '.join(str(v) for v in size) if size else 'No disponible'


def mode_label(requested, direct, size, area):
    if direct or (requested and size == area):
        return 'Nativo · ' + size_label(size)
    if requested:
        return '720p efectivo · ' + size_label(size)
    return '720p · ' + size_label(size)


def diagnostic_rows(details, surface_size, area, render_size, direct,
                    requested, fullscreen, scale, fps=None, frame_ms=None):
    dpi = details.get('dpi')
    monitor = details.get('monitor')
    if not monitor and details.get('desktops'):
        monitor_label = ' / '.join(size_label(s) for s in details['desktops'])
    else:
        monitor_label = size_label(monitor)
    effective = 'Directo' if direct else ('1:1 (sin reescala)' if area == render_size else 'Reescalado final')
    return [
        ('Monitor / escritorio', monitor_label),
        ('Ventana SDL', size_label(details.get('window'))),
        ('Área cliente Win32', size_label(details.get('client'))),
        ('Superficie de salida SDL', size_label(surface_size)),
        ('Área de contenido 16:9', size_label(area)),
        ('Resolución interna real', size_label(render_size)),
        ('Modo solicitado (F10)', 'Nativo' if requested else 'Rendimiento 720p'),
        ('Ruta efectiva', effective),
        ('Pantalla completa', 'Sí' if fullscreen else 'No'),
        ('Escala respecto a 720p', f'{scale*100:.1f} %'),
        ('DPI de ventana', f'{dpi} ({dpi/96*100:.0f} %)' if dpi else 'No disponible'),
        ('Compatibilidad DPI', details.get('awareness') or 'No disponible'),
        ('FPS (medidos)', f'{fps:.1f}' if fps is not None and fps > 0 else 'Midiendo…'),
        ('Intervalo entre cuadros', f'{frame_ms:.2f} ms' if frame_ms is not None and frame_ms > 0 else 'Midiendo…'),
    ]
