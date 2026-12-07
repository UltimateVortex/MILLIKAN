"""Edition selection: only the generated tree contains edition.json.
Private source defaults to legacy behavior; malformed explicit config fails closed.
"""
import json
from pathlib import Path
from errors import UserError
from physics import pulse_ticks, cinematic_action_tick

_AUDIO_CANDIDATES = frozenset(['assets/ion.wav', *(f'assets/campo_{i}.wav' for i in range(4))])

# Explicit routes only; ordinary scientific controls and confirmations remain.
_PRIVATE_KEYS = frozenset(('demo','presentation','update_restart','chronos_studio','cinematics_settings',
    'oblivion_settings','oblivion_light_settings','oblivion_renderer','magical_renderer',
    'cine_defaults','cinema','menu_music','ambient','fx','bench3d_skip_film'))
_PRIVATE_PREFIXES = ('chronos_', 'chronos:', 'ch_', 'playback_', 'hud_', 'oblivion_light_')

def allowed(app, key):
    if not scientific(app):return True
    parts = key if isinstance(key, tuple) else (key,)
    if not parts or not isinstance(parts[0], str):return True
    name = parts[0]
    if name in _PRIVATE_KEYS or name.startswith(_PRIVATE_PREFIXES):return False
    if name == 'settings_tab' and len(parts)>1 and parts[1]=='presentation':return False
    if name in ('cine_role','cine_key','cine_scope'):return False
    if name in ('effect','effect_strength') and len(parts)>1 and parts[1] in (
            'pulse','oblivion_overlay','ultima_sound','magical_sound','oblivion_sound'):return False
    if name=='slider' and len(parts)>1:return allowed(app, parts[1])
    if name.startswith('volume_') and name not in ('volume_master','volume_apparatus','volume_feedback','volume_settings'):return False
    return True

def audio_allowlist(app):
    return tuple(app.edition_config['audio']['approved_allowlist']) if scientific(app) else None

def enforce_visual_policy(app):
    if scientific(app):
        app.cinema=False
        app.art.effects.flags['pulse']=False
        app.audio.music_enabled=False
        app.audio.ambience=False

_KEYS = {"clock_up": 2, "clock_down": .5, "clock_reset": 1,
         "ultima": "neutral", "magical": "restore", "oblivion": "purge"}
_DISABLED = ("cinematics", "chronos_studio", "cine_studio", "presentations", "webview2", "internal_updater")

def load_edition(path):
    path = Path(path)
    if not path.exists():
        if path.with_name("PUBLIC_EDITION_REQUIRED").exists():raise ValueError("Falta la configuración obligatoria de la edición pública.")
        return None
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if cfg.get("schema_version") != 1 or cfg.get("edition") != "scientific" or cfg.get("version") != "1.0":
        raise ValueError("Configuración de edición no reconocida.")
    features = cfg["features"]
    if any(features.get(k) is not False for k in _DISABLED) or any(features.get(k) is not True for k in ("guided_experience", "scientific_tools")):
        raise ValueError("Funciones no admitidas en la edición científica 1.0.")
    for key, value in _KEYS.items():
        row = cfg["techniques"][key]
        label = row.get("label")
        if not isinstance(label, str) or not label.strip() or row.get("factor" if key.startswith("clock_") else "role") != value:
            raise ValueError("Técnica inválida: " + key)
    audio = cfg.get("audio", {})
    approved = audio.get("approved_allowlist")
    if (audio.get("policy") != "deny_by_default" or not isinstance(approved, list)
            or any(not isinstance(x, str) or x not in _AUDIO_CANDIDATES for x in approved)
            or len(set(approved)) != len(approved)):
        raise ValueError("Lista de audio público inválida.")
    return cfg


def scientific(app):
    return getattr(app, "edition_config", None) is not None


def label(app, key, private):
    return app.edition_config["techniques"][key]["label"] if scientific(app) else private


def technique(app, style):
    row = app.art.cinematic_preferences[style]
    if not scientific(app):
        return row
    # Legacy bindings can survive, but never override the advertised operation.
    return dict(row, role=app.edition_config["techniques"][style]["role"], scope="all")


def apply_without_film(lab, style, role, scope):
    """Execute exactly the existing frozen-time pulse, without waiting for frames.

    Keep original counters, events and canonical pulse age. Lab.step normally
    delegates to pulse_step without advancing physical time while pulse exists.
    No integration or extra RNG draws are introduced here.
    """
    total = pulse_ticks(style)[2]
    if not 0 < cinematic_action_tick(style, role) < total:
        raise UserError("Tiempo de aplicación inválido.")
    lab.fire_cinematic(style, role, scope)
    for _ in range(total):
        lab.pulse_step()
    if lab.pulse is not None:
        raise RuntimeError("El pulso no terminó en su duración contractual.")
