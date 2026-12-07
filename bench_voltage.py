"""Paso 43: fuente DC del banco. Dibujo de solo lectura, en coordenadas 1200×675."""


def voltage_display(lab):
    """La convención de physics.py es V = V_inferior − V_superior.

    El indicador ON describe el interruptor de campo, incluso a consigna 0 V.
    El número grande es la tensión aplicada, no la consigna desconectada.
    """
    v = lab.voltage
    return (f'{v:+05d}' if v else ' 0000', bool(lab.field), f'{lab.volts:04d}')


def curve(*points, n=24):
    a,b,c,d = points
    return [(round((1-t)**3*a[0]+3*(1-t)**2*t*b[0]+3*(1-t)*t*t*c[0]+t**3*d[0]),
             round((1-t)**3*a[1]+3*(1-t)**2*t*b[1]+3*(1-t)*t*t*c[1]+t**3*d[1]))
            for i in range(n+1) for t in (i/n,)]


def cable_routes(gx, top, bottom):
    """Conexiones esquemáticas en el borde derecho, lejos del volumen observado.

    La ruta inferior sigue el electrodo móvil; los colores de aislamiento no
    indican polaridad, que es reversible.
    """
    a=(round(gx+124),round(top-4)); b=(round(gx+124),round(bottom+7))
    # Pasar por fuera de la zona central y por el borde frontal de la base.
    upper=curve(a,(a[0]+37,a[1]-8),(a[0]+35,a[1]+73),(a[0]+39,a[1]+109))
    upper+=curve(upper[-1],(a[0]+43,478),(822,542),(870,557))[1:]
    upper+=curve(upper[-1],(901,568),(922,568),(949,585))[1:]
    lower=curve(b,(b[0]+18,b[1]+12),(b[0]+6,502),(817,546))
    lower+=curve(lower[-1],(848,571),(901,579),(949,611))[1:]
    return upper,lower


def paint_supply(surface, draw, text, lab, gx, top, bottom):
    """Renderiza el instrumento; draw y text son adaptadores de la ruta nativa."""
    voltage, enabled, preset = voltage_display(lab)
    # Conductores con sombra y un reflejo discreto; terminales fijos SUP/INF.
    for points,color,highlight in zip(cable_routes(gx,top,bottom),
                                      ((66,43,40),(35,52,57)),((148,95,77),(89,118,120))):
        draw.lines(surface,(15,22,23),False,[(x+1,y+3) for x,y in points],7)
        draw.lines(surface,color,False,points,5)
        draw.aalines(surface,highlight,False,[(x-1,y-1) for x,y in points])
        x,y=points[0]
        draw.circle(surface,(76,58,36),(x,y),6)
        draw.circle(surface,(192,152,87),(x,y),4)
        draw.circle(surface,color,(x,y),2)
    # Equipo apoyado en el primer plano, delante del borde de la base.
    draw.ellipse(surface,(17,27,30),(932,637,259,31))
    draw.rect(surface,(22,31,33),(968,651,29,10),border_radius=3)
    draw.rect(surface,(22,31,33),(1145,651,29,10),border_radius=3)
    draw.polygon(surface,(70,91,92),[(936,557),(1158,557),(1183,578),(952,578)])
    draw.polygon(surface,(30,48,52),[(936,557),(952,578),(952,652),(936,629)])
    draw.aalines(surface,(124,142,133),False,[(936,557),(1158,557),(1183,578)])
    # Ventilación en la tapa, sin controles ficticios interactivos.
    for y in (562,567,572):
        draw.line(surface,(38,56,59),(1094,y),(1153,y),2)
    draw.rect(surface,(29,44,48),(952,578,231,77),border_radius=5)
    draw.rect(surface,(158,124,72),(952,578,231,77),1,border_radius=5)
    draw.line(surface,(95,115,110),(957,581),(1178,581),1)
    # Visor de alto contraste. Se leen cuatro dígitos y el signo.
    draw.rect(surface,(12,19,21),(964,588,139,42),border_radius=4)
    draw.rect(surface,(70,97,91),(964,588,139,42),1,border_radius=4)
    digits=(168,248,211) if enabled else (128,165,151)
    text(surface,voltage,973,591,27,digits,'mono','left')
    text(surface,'V',1095,607,14,digits,'mono','right')
    text(surface,'V INF - SUP',966,632,12,(190,198,180),'mono','left')
    # Estado de salida y consigna; no hay un segundo regulador de voltaje.
    draw.circle(surface,(13,24,25),(1117,599),6)
    draw.circle(surface,(115,229,177) if enabled else (103,112,106),(1117,599),4)
    text(surface,'ON' if enabled else 'OFF',1128,591,14,(181,220,198) if enabled else (155,170,163),'bold','left')
    text(surface,'AJUSTE',1111,612,10,(170,188,178),'mono','left')
    text(surface,preset+' V',1111,624,14,(226,216,187),'mono','left')
    # Conectores en el lateral izquierdo, etiquetados por electrodo.
    for y,c in ((585,(148,95,77)),(611,(89,118,120))):
        draw.circle(surface,(13,22,24),(949,y),6)
        draw.circle(surface,(184,147,83),(949,y),5)
        draw.circle(surface,c,(949,y),3)
