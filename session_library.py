"""54B: session eligibility and read-only catalogue, independent of SDL."""
import json
import os
import sqlite3
import zlib
from dataclasses import dataclass
from contextlib import closing
from pathlib import Path
from errors import UserError


def has_experimental_data(lab):
    """A pending reading is deliberately protected, even before it is complete.

    Passive optical samples, settings, spray and event logs alone do not trigger
    automatic creation. Explicit saving remains available for those states.
    """
    return bool(lab.readings or lab.tracks.rows or lab.frames or
                any(t.get('frames') for t in lab.captures) or lab.record)


@dataclass(frozen=True)
class SessionInfo:
    path: Path
    modified: float
    readings: int = 0
    tracking: int = 0
    frames: int = 0
    pending: bool = False
    samples: int = 0
    tick: int = 0
    kind: str = 'unknown'
    error: str = ''

    @property
    def has_data(self):
        return bool(self.readings or self.tracking or self.frames or self.pending)

    @property
    def summary(self):
        if self.error:return 'No se pudo leer la cabecera · se conserva el archivo'
        parts=[f'{self.readings} lecturas',f'{self.tracking} muestras de rastreo',f'{self.frames} cuadros REC']
        if self.pending:parts.append('lectura en curso')
        return ('Sin mediciones · ' if not self.has_data else '')+' · '.join(parts)


def inspect_session(path):
    """Read headers only (not trajectories). Catalogue is not a full integrity audit."""
    path=Path(path)
    modified=0.
    try:
        modified=path.stat().st_mtime
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=0.3)) as db:
            try:
                db.execute('BEGIN')
                row=db.execute('SELECT payload FROM session WHERE id=1').fetchone()
                if not row:raise ValueError('missing session')
                core=json.loads(zlib.decompress(row[0]));v=core['version'];lab=core['lab'];ui=core['ui']
                if v not in (1,2,3) or not isinstance(lab,dict) or not isinstance(ui,dict):raise ValueError('invalid header')
                def count(key):
                    if v==3 and key in core.get('lengths',{}):
                        n=core['lengths'][key]
                    elif v==2 and key in ('samples','reference_track','events'):
                        n=db.execute('SELECT COALESCE(SUM(count),0) FROM history WHERE name=?',(key,)).fetchone()[0]
                    else:
                        n=len(lab.get(key,[]))
                    if type(n) is not int or n<0:raise ValueError('invalid count')
                    return n
                frames=count('frames')
                if v==3:
                    # Some historical takes have frames but no global frame stream.
                    take_frames=db.execute("SELECT COALESCE(SUM(count),0) FROM history WHERE name LIKE 'take/%/frames'").fetchone()[0]
                    frames=max(frames,take_frames)
                else:frames=max(frames,sum(len(t.get('frames',[])) for t in lab.get('captures',[])))
                kind=ui.get('session_kind','guided' if lab.get('guided') else 'unknown')
                if kind not in ('regular','guided','demo','unknown'):kind='unknown'
                return SessionInfo(path,modified,count('readings'),count('track_rows'),frames,bool(lab.get('record') or core.get('pending_length')),count('samples'),int(lab.get('tick',0)),kind)
            finally:db.close()
    except (OSError,sqlite3.Error,zlib.error,UnicodeError,ValueError,TypeError,KeyError,AttributeError,OverflowError):
        return SessionInfo(path,modified,error='cabecera ilegible')


def catalogue(folder):
    return sorted((inspect_session(p) for p in Path(folder).glob('*.millikan') if p.is_file()),key=lambda s:(s.modified,s.path.name),reverse=True)


def filtered(rows,mode):
    if mode=='data':return [r for r in rows if not r.error and r.has_data]
    if mode=='empty':return [r for r in rows if not r.error and not r.has_data]
    if mode=='demo':return [r for r in rows if r.kind in ('demo','guided')]
    return list(rows)


def _local_file(path,folder):
    path=Path(path);folder=Path(folder).resolve()
    if path.is_symlink() or path.resolve().parent!=folder or path.suffix.lower()!='.millikan' or not path.is_file():
        raise UserError('Selecciona una sesión local válida.')
    if any(Path(str(path)+suffix).exists() for suffix in ('-wal','-shm','-journal')):
        raise UserError('La sesión parece estar en uso. Cierra otras copias de MILLIKAN.')
    return path.resolve()


def _move_without_overwrite(src,dst):
    # Windows rename already refuses to replace. POSIX hard-link then unlink
    # gives the same no-overwrite guarantee, within the same filesystem.
    if dst.exists():raise UserError('Ya existe una sesión con ese nombre.')
    if os.name=='nt':src.rename(dst)
    else:
        os.link(src,dst)
        src.unlink()  # if removal fails, both copies remain rather than losing data
    return dst


def rename_session(path,folder,name):
    src=_local_file(path,folder)
    name=str(name).strip()
    if name.lower().endswith('.millikan'):name=name[:-9].strip()
    if not name or len(name)>100 or name.endswith('.') or any(c in name for c in '<>:"/\\|?*') or any(ord(c)<32 for c in name):
        raise UserError('Nombre no válido (máximo 100 caracteres, sin símbolos de ruta).')
    if name.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:
        raise UserError('Nombre reservado por Windows.')
    dst=src.with_name(name+'.millikan')
    if src==dst:return src
    return _move_without_overwrite(src,dst)


def archive_empty(path,folder,archived_folder):
    src=_local_file(path,folder)
    info=inspect_session(src)
    if info.error or info.has_data:raise UserError('Solo se pueden archivar sesiones sin mediciones verificables.')
    # Verify the full session before moving; a corrupt header/history mismatch
    # must never be treated as an empty session.
    import archive
    lab,_=archive.load(src)
    if has_experimental_data(lab):raise UserError('La sesión contiene datos experimentales.')
    target=Path(archived_folder);target.mkdir(parents=True,exist_ok=True)
    dst=target/src.name
    if dst.exists():dst=target/(src.stem+'-'+archive.stamp()+src.suffix)
    return _move_without_overwrite(src,dst)
