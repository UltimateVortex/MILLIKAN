"""61D: reset only known preferences, never session archives or user creations."""
import json
import os
import tempfile
from pathlib import Path
from audio_levels import DEFAULTS as AUDIO
from education.tutorial_preferences import DEFAULTS as TUTORIAL

MARKER = 'preferencias_fabrica_61D.json'

def values():
    return {'bench3d.json': {'enabled': True, 'cover_animated': True},
            'audio.json': AUDIO.copy(),
            'tutorial_visual.json': TUTORIAL.copy()}

def _write(path, data):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            temp = Path(f.name)
            f.write(data)
        os.replace(temp, path)
    finally:
        if temp is not None and temp.exists():temp.unlink()

def _json(value):
    return (json.dumps(value, ensure_ascii=False, indent=2)+'\n').encode('utf-8')

def restore(home, scientific=False):
    """Write global defaults; keep byte-for-byte backups, even of invalid JSON.

    No recursive deletion, no changes to unknown preference files or archives.
    The migration marker is written last. A failed write attempts rollback.
    """
    home=Path(home);home.mkdir(parents=True,exist_ok=True)
    target=values()
    marker='preferencias_cientificas_1.json' if scientific else MARKER
    target[marker]={'version':'1.0' if scientific else '61D'}
    previous={name:(home/name).read_bytes() if (home/name).exists() else None for name in target}
    backup=None
    if any(previous[name] is not None for name in target if name!=marker):
        parent=home/'Respaldos_ajustes';parent.mkdir(exist_ok=True)
        backup=Path(tempfile.mkdtemp(prefix='61D_',dir=parent))
        for name in target:
            if name!=marker and previous[name] is not None:(backup/name).write_bytes(previous[name])
    written=[]
    try:
        for name,value in target.items():
            _write(home/name,_json(value));written.append(name)
    except OSError:
        for name in reversed(written):
            try:
                if previous[name] is None:(home/name).unlink()
                else:_write(home/name,previous[name])
            except OSError:pass  # original copies remain in backup
        raise
    return backup

def migrate(home, scientific=False):
    """Apply once on first 61D startup; later launches respect user choices."""
    marker='preferencias_cientificas_1.json' if scientific else MARKER
    if (Path(home)/marker).is_file():return False
    restore(home, scientific=scientific);return True

def reset_analysis(app):
    """Discard derived view state, not observations or excluded reading IDs."""
    for name in ('stat_job','fourier_job'):
        job=getattr(app,name,None)
        if job is not None:job.cancel()
        setattr(app,name,None)
    defaults=dict(book_tab='readings',quant_mode='distribution',quant_bins=None,quant_cache=None,
                  stat_mode='summary',stat_replicates=300,stat_seed=53,stat_seed_draft=None,
                  stat_omission_page=0,stat_reading_cache=None,fourier_view='spectrum',fourier_detail=False,
                  fourier_delta_axis=True,fourier_bounds=None,fourier_window=(0,10),fourier_all=False,
                  fourier_components=False,fourier_visible_components=('mod',),fourier_cursor=None,
                  fourier_cursor_owner=None,fourier_build=None,fourier_build_owner=None,
                  fourier_anim=None,fourier_anim_owner=None,fourier_cache=None,fourier_comparison_cache=None,
                  fourier_draft=None,fourier_input=None,result_mode='force',result_source='individual',
                  result_index=0,track_page=0)
    for name,value in defaults.items():setattr(app,name,value)

