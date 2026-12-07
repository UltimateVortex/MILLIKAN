"""Navigation shell. No laboratory actions or session writes are performed here."""
import pygame as pg
from pathlib import Path
from functools import lru_cache
from .cache import SurfaceCache
from errors import UserError
from visual import W, BG, PANEL, LINE, TEXT, MUTED, AMBER, SEA, font, txt, rect, rule
from .content import PAGES, Navigation, load_content

CARD = (15, 28, 31)
CARD_ALT = (18, 31, 35)
CARD_BORDER = (53, 76, 79)
CODE_BG = (10, 18, 20)
NOTE_BG = (38, 33, 23)
NOTE_LINE = (160, 129, 74)


@lru_cache(maxsize=512)
def wrap(text, size, width, face='sans'):
    """Pixel-based wrapping, including unusually long words."""
    measure = font(size, face).size
    lines, line = [], ''
    for word in text.split():
        candidate = (line + ' ' + word).strip()
        if measure(candidate)[0] <= width:
            line = candidate
            continue
        if line:
            lines.append(line)
        line = ''
        for ch in word:
            if line and measure(line + ch)[0] > width:
                lines.append(line)
                line = ''
            line += ch
    if line:
        lines.append(line)
    return lines


class Education:
    def __init__(self, path, tutorial_path=None):
        self.path = path
        self.nav = None
        self.offset = 0
        self.limit = 0
        self.images = SurfaceCache(12 * 1024**2)
        self.originals = SurfaceCache(96 * 1024**2)
        self.native_guide = True
        from .tutorial_preferences import load as load_tutorial
        self.tutorial_path=Path(tutorial_path) if tutorial_path is not None else None
        self.tutorial_preferences=load_tutorial(self.tutorial_path)

    def configure_tutorial(self, **changes):
        from .tutorial_preferences import normalize, save
        value=normalize(dict(self.tutorial_preferences, **changes))
        if value!=self.tutorial_preferences:
            save(self.tutorial_path,value)
            self.tutorial_preferences=value

    def native_enabled(self, page):
        return self.native_guide if page == "science_guide" else False

    def open(self, app, page):
        if page != 'science_guide':return
        try:
            if self.nav is None:
                self.nav = Navigation(load_content(self.path))
        except (OSError, ValueError) as err:
            raise UserError('No se pudo abrir el contenido educativo: ' + str(err)) from err
        self.offset = self.limit = 0
        app.page = page
        app.modal = None
        app.drag = None
        app.buttons.clear()
        app.control_keys.clear()

    def act(self, app, key):
        if app.page != 'science_guide':return
        page = app.page
        if key == 'edu_back':
            app.page = 'menu'
            app.buttons.clear()
            app.control_keys.clear()
            return
        if key in ('edu_prev', 'edu_next'):
            self.nav.move(page, -1 if key == 'edu_prev' else 1)
        elif isinstance(key, tuple) and len(key) == 2 and key[0] == 'edu_select' and isinstance(key[1], int):
            self.nav.select(page, key[1])
        else:
            return
        self.offset = self.limit = 0
        app.buttons.clear()
        app.control_keys.clear()

    def keydown(self, app, key):
        if app.page != 'science_guide':return
        if app.page == 'science_guide' and key == pg.K_F11:
            app.toggle_fullscreen()
            return
        if key == pg.K_F7:
            self.native_guide = not self.native_guide
            return
        action = {pg.K_ESCAPE: 'edu_back', pg.K_LEFT: 'edu_prev', pg.K_RIGHT: 'edu_next',
                  pg.K_SPACE: 'edu_next', pg.K_RETURN: 'edu_next'}.get(key)
        if action:
            app.activate_control(action)
        elif key in (pg.K_HOME, pg.K_END):
            app.activate_control(('edu_select', 0 if key == pg.K_HOME else len(self.nav.data[app.page]) - 1))
        elif key in (pg.K_UP, pg.K_DOWN, pg.K_PAGEUP, pg.K_PAGEDOWN):
            self.scroll(app, {pg.K_UP: -1, pg.K_DOWN: 1, pg.K_PAGEUP: -6, pg.K_PAGEDOWN: 6}[key])

    def scroll(self, app, steps):
        self.offset = max(0, min(self.limit, self.offset + steps * 34))

    def draw(self, app):
        if app.page != 'science_guide':return
        s, page = app.s, app.page
        entries = self.nav.data[page]
        index = self.nav.index[page]
        entry = entries[index]
        guide = page == 'science_guide'
        txt(s, 'MILLIKAN', 45, 20, 27, TEXT, 'serif')
        txt(s, 'FUNDAMENTOS DEL EXPERIMENTO', 225, 29, 13, MUTED, 'mono')
        app.button('edu_back', 'Volver al inicio', 1030, 18, 205, 37, 'plain', 'Esc')
        rule(s, (45, 70), (1235, 70))
        x = 360 if guide else 73
        if guide:
            rect(s, (45, 91, 290, 530), PANEL, 8)
            txt(s, 'CAPÍTULOS', 62, 107, 13, MUTED, 'mono')
            for i, item in enumerate(entries):
                style = 'on' if i == index else 'normal'
                app.button(('edu_select', i), item.get("eyebrow", item["title"]), 60, 141 + i * 56, 260, 46, style)
        rect(s, (x, 91, 1235 - x, 530), PANEL, 12)
        left = x + 28
        content_width = 1235 - x - 56
        eyebrow = entry.get('eyebrow') or (entry['subtitle'].upper())
        txt(s, eyebrow, left, 118, 14, AMBER, 'mono')
        title_lines = wrap(entry['title'], 31 if guide else 38, content_width)
        y = 148
        title_size = 31 if guide else 38
        for line in title_lines:
            txt(s, line, left, y, title_size, TEXT, 'bold')
            y += title_size + 7
        rule(s, (left, y + 10), (1199, y + 10), CARD_BORDER)
        area = pg.Rect(left, y + 28, 1200 - left, max(1, 595 - y - 28))
        if guide and entry.get('blocks'):
            height = self.draw_blocks(s, area, entry['blocks'])
        else:
            size = 24 if guide else 27
            line_h = size + 13
            blocks = [wrap(p, size, area.width - 15) for p in entry['body']]
            height = sum(len(b) * line_h + 18 for b in blocks)
            self.limit = max(0, height - area.height)
            self.offset = min(self.offset, self.limit)
            old = s.get_clip()
            s.set_clip(area)
            try:
                yy = area.y - self.offset
                for block in blocks:
                    for line in block:
                        txt(s, line, area.x, yy, size, TEXT)
                        yy += line_h
                    yy += 18
            finally:
                s.set_clip(old)
        if self.limit:
            rect(s, (1206, area.y, 4, area.height), LINE, 2)
            thumb = max(24, round(area.height * area.height / height))
            pos = area.y + round((area.height - thumb) * self.offset / self.limit)
            rect(s, (1206, pos, 4, thumb), SEA, 2)
        rule(s, (45, 639), (1235, 639))
        if index > 0:
            app.button('edu_prev', 'Anterior', 49, 655, 160, 40, 'plain', '←')
        if index < len(entries) - 1:
            app.button('edu_next', 'Siguiente', 1075, 655, 160, 40, 'primary', '→')
        txt(s, f'{index + 1:02d} / {len(entries):02d}   ·   Paso 37D', W // 2, 657, 15, MUTED, 'mono', 'center')
        txt(s, '← / → Navegar   ·   ↑ / ↓ Desplazar   ·   F7: ' + ('Nativo' if app.native_render and self.native_guide else '720p'), W // 2, 681, 13, MUTED, 'sans', 'center')

    def image(self, asset, width, max_height):
        key = (asset, width, max_height)
        img = self.images.get(key)
        if img is None:
            src = self.original(asset)
            w,h = src.get_size()
            scale = min(width/w,max_height/h,1.0)
            img = pg.transform.smoothscale(src,(max(1,round(w*scale)),max(1,round(h*scale))))
            self.images[key] = img
        return img

    def original(self, asset):
        src = self.originals.get(asset)
        if src is None:
            try:
                src = pg.image.load(str(Path(self.path).parent / asset)).convert_alpha()
            except (OSError, pg.error) as err:
                raise UserError('No se pudo leer la imagen educativa: ' + asset) from err
            self.originals[asset] = src
        return src

    def centered_image(self, surface, asset, width, height, center):
        img = self.image(asset, width, height)
        pos = img.get_rect(center=center).topleft
        if hasattr(surface, "blit_source"):
            surface.blit_source(self.original(asset), pos, img.get_size())
        else:
            surface.blit(img, pos)

    def draw_blocks(self, surface, area, blocks):
        items = []
        y = 0
        width = area.width - 14
        content_w = min(width, 820)
        col_x = (width - content_w) // 2
        for block in blocks:
            kind = block['kind']
            if kind == 'heading':
                lines = wrap(block['text'], 17, content_w, 'bold')
                y += 6
                for line in lines:
                    items.append(('text', y, col_x, line, 17, TEXT, 'bold'))
                    y += 25
                y += 8
            elif kind == 'paragraph':
                lines = wrap(block['text'], 18, content_w)
                for line in lines:
                    items.append(('text', y, col_x, line, 18, (210, 215, 216), 'sans'))
                    y += 26
                y += 18
            elif kind == 'note':
                note_w = content_w
                lines = wrap(block['text'], 17, note_w - 42)
                box_h = 32 + len(lines) * 23 + 16
                items.append(('note_bg', y, col_x, note_w, box_h))
                items.append(('text', y + 10, col_x + 16, 'Nota', 13, AMBER, 'mono'))
                yy = y + 32
                for line in lines:
                    items.append(('text', yy, col_x + 16, line, 17, TEXT, 'sans'))
                    yy += 23
                y += box_h + 18
            elif kind == 'bullets':
                for bullet in block['items']:
                    lines = wrap(bullet, 18, content_w - 34)
                    yy = y
                    items.append(('bullet', yy + 10, col_x + 7))
                    for line in lines:
                        items.append(('text', yy, col_x + 24, line, 18, (210, 215, 216), 'sans'))
                        yy += 26
                    y = yy + 8
                y += 8
            elif kind == 'code':
                code_lines = []
                for raw in block['text'].splitlines():
                    if raw == '':
                        code_lines.append('')
                        continue
                    chunk = raw
                    while font(15, 'mono').size(chunk)[0] > content_w - 70:
                        cut = len(chunk)
                        while cut > 1 and font(15, 'mono').size(chunk[:cut])[0] > content_w - 70:
                            cut -= 1
                        code_lines.append(chunk[:cut])
                        chunk = chunk[cut:]
                    code_lines.append(chunk)
                box_h = 31 + len(code_lines) * 22 + 14
                items.append(('code_bg', y, col_x, content_w, box_h))
                items.append(('text', y + 10, col_x + 16, 'Fragmento del código del simulador', 13, MUTED, 'mono'))
                yy = y + 31
                line_no = 1
                for line in code_lines:
                    items.append(('text', yy, col_x + 14, f'{line_no:>2}', 14, MUTED, 'mono'))
                    items.append(('text', yy, col_x + 46, line, 15, TEXT, 'mono'))
                    yy += 22
                    line_no += 1
                y += box_h + 18
            elif kind == 'equation':
                card_w = content_w
                image = self.image(block['asset'], card_w - 90, 86)
                w, h = image.get_size()
                cap_lines = wrap(block['caption'], 16, card_w - 36)
                card_h = 18 + h + 14 + len(cap_lines) * 22 + 16
                items.append(('card_bg', y, col_x, card_w, card_h))
                items.append(('image', y + 18, col_x + (card_w - w) // 2, image, block['asset']))
                items.append(('text', y + 18 + max(0, (h - 18) // 2), col_x + card_w - 16, f'({block["number"]})', 15, MUTED, 'mono', 'right'))
                yy = y + 18 + h + 12
                for line in cap_lines:
                    items.append(('text', yy, col_x + 16, line, 16, MUTED, 'sans'))
                    yy += 22
                y += card_h + 16
            elif kind == 'figure':
                card_w = content_w
                image = self.image(block['asset'], card_w - 30, 250)
                w, h = image.get_size()
                cap_lines = wrap(block['caption'], 16, card_w - 34)
                card_h = 18 + h + 12 + len(cap_lines) * 22 + 14
                items.append(('card_bg_alt', y, col_x, card_w, card_h))
                items.append(('image', y + 18, col_x + (card_w - w) // 2, image, block['asset']))
                yy = y + 18 + h + 10
                for line in cap_lines:
                    items.append(('text', yy, col_x + 16, line, 16, MUTED, 'sans'))
                    yy += 22
                y += card_h + 18
        self.limit = max(0, y - area.height)
        self.offset = min(self.offset, self.limit)
        old = surface.get_clip()
        surface.set_clip(area)
        try:
            for item in items:
                kind = item[0]
                # Skip fully invisible blocks before rasterizing any glyph or image.
                dy = item[1] - self.offset
                extent = item[3].get_height() if kind == 'image' else item[4] if kind.endswith('_bg') else 40
                if dy >= area.height or dy + extent <= 0:
                    continue
                if kind == 'text':
                    _, dy, dx, text, size, color, face, *align = item
                    txt(surface, text, area.x + dx, area.y + dy - self.offset, size, color, face, align[0] if align else 'left')
                elif kind == 'image':
                    _, dy, dx, image, asset = item
                    pos = (area.x + dx, area.y + dy - self.offset)
                    if hasattr(surface, "blit_source"):
                        surface.blit_source(self.original(asset), pos, image.get_size())
                    else:
                        surface.blit(image, pos)
                elif kind == 'bullet':
                    _, dy, dx = item
                    if hasattr(surface, "native_circle"):
                        surface.native_circle(SEA, (area.x + dx, area.y + dy - self.offset), 4)
                    else:
                        pg.draw.circle(surface, SEA, (area.x + dx, area.y + dy - self.offset), 4)
                elif kind == 'card_bg':
                    _, dy, dx, bw, bh = item
                    r = (area.x + dx, area.y + dy - self.offset, bw, bh)
                    rect(surface, r, CARD, 12)
                    rect(surface, r, CARD_BORDER, 12, 1)
                elif kind == 'card_bg_alt':
                    _, dy, dx, bw, bh = item
                    r = (area.x + dx, area.y + dy - self.offset, bw, bh)
                    rect(surface, r, CARD_ALT, 12)
                    rect(surface, r, CARD_BORDER, 12, 1)
                elif kind == 'code_bg':
                    _, dy, dx, bw, bh = item
                    rect(surface, (area.x + dx, area.y + dy - self.offset, bw, bh), CODE_BG, 12)
                    rect(surface, (area.x + dx, area.y + dy - self.offset, bw, bh), CARD_BORDER, 12, 1)
                elif kind == 'note_bg':
                    _, dy, dx, bw, bh = item
                    rect(surface, (area.x + dx, area.y + dy - self.offset, bw, bh), NOTE_BG, 12)
                    rect(surface, (area.x + dx, area.y + dy - self.offset, bw, bh), NOTE_LINE, 12, 1)
        finally:
            surface.set_clip(old)
        return y
