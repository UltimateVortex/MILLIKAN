"""Entry point for the portable Windows edition."""
import sys
import os
import traceback
from pathlib import Path
try:
    from app import App
    App().run()
except Exception:
    folder=Path(os.environ.get('MILLIKAN_DATA', Path.home()/('MillikanLabScientific' if any((Path(__file__).resolve().parent/name).exists() for name in ('edition.json','PUBLIC_EDITION_REQUIRED')) else 'MillikanLab')))
    folder.mkdir(parents=True,exist_ok=True)
    log=folder/'inicio-error.txt'
    log.write_text(traceback.format_exc(),encoding='utf-8')
    if sys.platform=='win32':
        import ctypes
        ctypes.windll.user32.MessageBoxW(0,'No se pudo iniciar el laboratorio.\n'+str(log),'MILLIKAN',16)
    else:raise
