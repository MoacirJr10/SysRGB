# SPDX-License-Identifier: GPL-3.0-only
import colorsys
import math
import re

EFFECTS = ('Estático', 'Desligado', 'Respiração', 'Arco-íris', 'Onda', 'Transição')

def parse_color(s):
    if not isinstance(s, str) or not re.fullmatch(r'#?[0-9a-fA-F]{6}', s.strip()):
        raise ValueError('Use uma cor hexadecimal de 6 dígitos, como #BCA7FF.')
    return tuple(bytes.fromhex(s.strip().removeprefix('#')))

def frame(effect, base, count, phase, brightness, offset=0):
    if effect not in EFFECTS or not 0 <= brightness <= 1: raise ValueError('Efeito ou brilho inválido')
    colors=[]
    for i in range(count):
        if effect=='Desligado': c=(0,0,0)
        elif effect=='Estático': c=base
        elif effect=='Respiração': c=tuple(v*(.15+.85*(1+math.sin(phase*math.tau))/2) for v in base)
        elif effect=='Transição':
            a=(1+math.sin(phase*math.tau))/2
            c=tuple(v*a+w*(1-a) for v,w in zip(base,(base[2],base[0],base[1])))
        elif effect=='Arco-íris': c=tuple(v*255 for v in colorsys.hsv_to_rgb((phase+offset)%1,1,1))
        else: c=tuple(v*255 for v in colorsys.hsv_to_rgb((phase+offset+i/max(1,count))%1,1,1))
        colors.append(tuple(max(0,min(255,round(v*brightness))) for v in c))
    return colors
