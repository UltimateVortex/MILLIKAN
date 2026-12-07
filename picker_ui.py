"""Shared laboratory filter appearance. Rendering is independent of SDL.

Keep the original picker geometry and events; only the paint path changes.
"""
from control_style import fit
from ui_palette import MUTED, DISABLED
from reading_analysis import PICKER_LIMIT, PICKER_ROW

PICKER_BG = (17, 29, 33)
PICKER_BORDER = (72, 96, 99)
PICKER_TRIGGER = (32, 46, 51)
PICKER_SELECTED = (41, 73, 67)
PICKER_HOVER = (35, 55, 57)
PICKER_HOVER_SELECTED = (47, 83, 76)
PICKER_TEXT = (238, 234, 217)
PICKER_MUTED = MUTED
PICKER_SEA = (117, 208, 190)
PICKER_SHADOW = (8, 15, 18)


def trigger_style(picker, field):
    if picker.picker == field:
        return 'picker_trigger_open'
    return 'picker_trigger_active' if field in picker.filters else 'picker_trigger'


def option_style(selected, focused):
    return ('picker_selected' if selected else 'picker_option') + ('_focus' if focused else '')


def paint_control(s, rect, txt, rule, measure, bounds, label, style, hot=False, locked=False):
    """Paint one trigger or flat row, reserving room for its trailing symbol."""
    x,y,w,h = bounds
    trigger = style.startswith('picker_trigger')
    selected = style.startswith('picker_selected')
    focused = style.endswith('_focus')
    opened = style == 'picker_trigger_open'
    active = style == 'picker_trigger_active'
    if trigger:
        fill = PICKER_SELECTED if opened else PICKER_HOVER if hot and not locked else PICKER_TRIGGER
        border = PICKER_SEA if opened or active else PICKER_BORDER
        rect(s,bounds,fill,6)
        rect(s,bounds,border,6,1)
    elif not locked:
        if selected:
            rect(s,bounds,PICKER_HOVER_SELECTED if hot else PICKER_SELECTED,3)
        elif hot or focused:
            rect(s,bounds,PICKER_HOVER,3)
    color = DISABLED if locked else PICKER_SEA if selected or active else PICKER_TEXT
    padding=10 if trigger else 8
    # Reserve the check/chevron column on every row, including unselected rows.
    label,size,_,th=fit(label,max(0,w-padding-24),h-4,14,'sans',measure,minimum=10)
    if label:txt(s,label,x+padding,y+(h-th)//2,size,color,'sans')
    cx=x+w-13;cy=y+h//2
    if trigger:
        d=-1 if opened else 1
        rule(s,(cx-4,cy-2*d),(cx,cy+2*d),PICKER_MUTED)
        rule(s,(cx,cy+2*d),(cx+4,cy-2*d),PICKER_MUTED)
    elif selected and not locked:
        rule(s,(cx-5,cy),(cx-1,cy+4),PICKER_SEA)
        rule(s,(cx-1,cy+4),(cx+5,cy-4),PICKER_SEA)
    elif focused and not locked:
        # A keyboard cursor is distinct from the selected option.
        rect(s,(x+1,y+5,2,h-10),PICKER_SEA,1)


def draw_menu(app,picker,rect,bounds=None,prefix=None):
    """Draw a floating menu with one outline; use the existing button registry."""
    field=picker.picker
    if field is None:return
    s,l=app.s,app.lab
    options=picker.choices(l,field);window=picker.picker_window(l)
    x,y,w,h=(bounds or picker.picker_bounds)(field,len(options))
    scroll=len(options)>PICKER_LIMIT
    rect(s,(x+3,y+4,w,h),PICKER_SHADOW,5)
    rect(s,(x,y,w,h),PICKER_BG,5)
    rect(s,(x,y,w,h),PICKER_BORDER,5,1)
    prefix=prefix or picker.prefix
    for j,(value,label) in enumerate(window):
        yy=y+4+j*PICKER_ROW;ww=w-8-(9 if scroll else 0)
        style=option_style(value==picker.filters.get(field),picker.picker_page+j==picker.picker_index)
        app.button((prefix+'_choice',field,value),label,x+4,yy,ww,PICKER_ROW,style)
    if scroll:
        bh=max(9,round((h-8)*PICKER_LIMIT/len(options)))
        by=y+4+round((h-8-bh)*picker.picker_page/(len(options)-PICKER_LIMIT))
        rect(s,(x+w-8,y+4,3,h-8),PICKER_BORDER,2)
        rect(s,(x+w-8,by,3,bh),PICKER_MUTED,2)
