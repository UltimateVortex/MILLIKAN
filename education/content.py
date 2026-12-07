"""Validate educational resources without importing pygame."""
import json
from pathlib import Path

PAGES = ('science_guide',)
TEXT_BLOCKS = {'heading', 'paragraph', 'code', 'note'}
LIST_BLOCKS = {'bullets'}
MEDIA_BLOCKS = {'figure', 'equation'}


def load_content(path, pages=PAGES):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    return validate_content(data, path, pages=pages)


def validate_content(data, path, pages=PAGES):
    if not isinstance(data, dict) or data.get('version') != 1:
        raise ValueError('Versión de contenido educativo no compatible.')
    for page in pages:
        entries = data.get(page)
        if not isinstance(entries, list) or not entries:
            raise ValueError(f'Falta contenido: {page}')
        seen = set()
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError('Entrada educativa inválida.')
            for field in ('id', 'title', 'subtitle'):
                if not isinstance(entry.get(field), str) or not entry[field].strip():
                    raise ValueError(f'Falta {field} en {page}')
            eyebrow = entry.get('eyebrow')
            if eyebrow is not None and (not isinstance(eyebrow, str) or not eyebrow.strip()):
                raise ValueError(f'Eyebrow inválido en {page}')
            if entry['id'] in seen:
                raise ValueError(f'Identificador repetido: {entry["id"]}')
            seen.add(entry['id'])
            body = entry.get('body')
            if not isinstance(body, list) or not body or not all(isinstance(p, str) and p.strip() for p in body):
                raise ValueError(f'Texto inválido: {entry["id"]}')
            if 'blocks' in entry:
                blocks = entry['blocks']
                if not isinstance(blocks, list) or not blocks:
                    raise ValueError('Bloques educativos vacíos.')
                for block in blocks:
                    if not isinstance(block, dict):
                        raise ValueError('Bloque educativo inválido.')
                    kind = block.get('kind')
                    if kind in TEXT_BLOCKS:
                        if not isinstance(block.get('text'), str) or not block['text'].strip():
                            raise ValueError('Texto de bloque inválido.')
                    elif kind in LIST_BLOCKS:
                        items = block.get('items')
                        if (not isinstance(items, list) or not items or
                                not all(isinstance(item, str) and item.strip() for item in items)):
                            raise ValueError('Lista educativa inválida.')
                    elif kind in MEDIA_BLOCKS:
                        asset = block.get('asset')
                        if not isinstance(asset, str) or not asset or not isinstance(block.get('caption'), str):
                            raise ValueError('Recurso educativo inválido.')
                        root = Path(path).resolve().parent
                        target = (root / asset).resolve()
                        if not target.is_relative_to(root) or target.suffix.lower() not in ('.png', '.jpg', '.jpeg') or not target.is_file():
                            raise ValueError(f'Recurso educativo ausente o inválido: {asset}')
                        if kind == 'equation':
                            if (type(block.get('number')) is not int or block['number'] < 1 or
                                    not isinstance(block.get('latex'), str)):
                                raise ValueError('Ecuación inválida.')
                    else:
                        raise ValueError(f'Tipo de bloque desconocido: {kind}')
    return data


class Navigation:
    def __init__(self, data):
        self.data = data
        self.index = {page: 0 for page in PAGES if page in data}

    def select(self, page, index):
        self.index[page] = max(0, min(len(self.data[page]) - 1, index))

    def move(self, page, step):
        self.select(page, self.index[page] + step)

    def current(self, page):
        return self.data[page][self.index[page]]
