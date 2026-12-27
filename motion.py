"""Art direction, safe-area typography and FFmpeg composition for Klipe."""
import json
import re
import subprocess as sp
import tempfile
from pathlib import Path
from functools import lru_cache
from PIL import ImageFont

ROOT = Path(__file__).resolve().parent
FONTS = ROOT/'fonts'
ARTICLES = json.loads((ROOT/'editorial.json').read_text())
COLORS = ('BFFF55', 'FFAC79', 'C2A0FF', 'FFDB65')
# Hook, emphasis, moving frame height, poster time, horizontal focus in source.
SHOTS = [
    ('TIKTOK', 'TE CONNAÎT ?', 1020, 22.5, .652),
    ('GÉNÉREUX', 'OU ÉGOÏSTE ?', 1000, 1, .45),
    ('MOINS DE PIXELS,', 'PLUS DE JEU ?', 558, 11, .71),
    ('TITANIC', 'POURQUOI LE RÉÉDITER ?', 906, 5, .50),
    ('POURQUOI', 'CE POINT ROUGE ?', 596, 1, .68),
    ('COOPÉRER', 'OU TRAHIR ?', 854, 2, .49),
    ('LE VRAI PRIX', 'DU RÉALISME', 558, 24, .72),
    ('LE LUXE', 'À LA FRANÇAISE', 752, 49, .51),
    ('LA COURSE', 'AUX LIKES', 596, 9, .68),
    ('LE TRAIN', 'PLUS CHER ?', 926, 3, .46),
    ('APRÈS FIGMA,', 'QUEL OUTIL ?', 422, 18, .5),
    ('LE WEB', 'EN 1995', 552, 1, .76),
    ('ACCRO', 'À TON ÉCRAN ?', 556, 36, .24),
    ('FAUT-IL TOUT', 'NUMÉRISER ?', 556, 1, .24),
    ('WALLABAG', 'FAIT MAISON', 432, 10, .50),
    ('LE PREMIER FIL', 'D’ACTU', 568, 1, .68),
    ('STOP AUX', 'FAUSSES INFOS ?', 1000, 15, .53),
    ('LES IMPÔTS', 'EN LEGO ?', 556, 1, .76),
    ('UNE IA', 'SANS BOUTONS ?', 542, 49, .67),
    ('UN ÉCRAN SUR', 'UNE SOURIS ?', 568, 6, .50),
]


def art(a):
    day = ARTICLES.get(a['id'], {}).get('day', 0)
    shot = SHOTS[day-1] if day else (a['topic'].upper(), 'EN BREF', 518, 2, .5)
    return day, COLORS[(day-1) % 4], shot


def stamp(seconds):
    n = round(seconds*100)
    return '0:%02d:%02d.%02d' % (n//6000, n//100%60, n%100)


@lru_cache
def font(name):
    return ImageFont.truetype(str(FONTS/(name+'.ttf')), 100)


def width(text, display=False):
    face = font('Anton-Regular' if display else 'Manrope-ExtraBold')
    return face.getlength(text) / sum(face.getmetrics())


def split_cue(t):
    """Balance one or two short lines. Prefer a break at a punctuation mark."""
    words = t.split()
    lines = []
    while words:
        line = [words.pop(0)]
        while words and width(' '.join(line + words[:1])) <= 10.1:
            if len(line) >= 2 and line[-1][-1] in '?!.,' and words[0] not in '?!,:':
                break
            line.append(words.pop(0))
        if words and words[0] in '?!,:':
            line.append(words.pop(0))
        lines.append(' '.join(line))
    while lines:
        top = lines.pop(0)
        if lines and (not top.endswith(('.', '!', '?')) or len(lines) == 1):
            yield [top, lines.pop(0)]
        else:
            yield [top]


HEADER = """[Script Info]
PlayResX: 720
PlayResY: 1280
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Base,Manrope,48,&H00FFFFFF,&H00FFFFFF,&H80090307,&H80000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def typography(a, poster=False):
    day, color, (hook, emphasis, _, _, _) = art(a)
    accent = r'\c&H' + color[4:] + color[2:4] + color[:2] + '&'
    events = [HEADER]
    length = a['length']

    def event(text, x, y, size, style='', start=0, end=length):
        tags = rf'\pos({x},{y})\fs{int(size)}' + style
        events.append(f'Dialogue: 0,{stamp(start)},{stamp(end)},Base,,0,0,0,,{{{tags}}}{text}\n')

    def clean(t):
        return re.sub(r'[{}\\\r\n]', ' ', t).replace("'", "’").strip()

    for x in (47, 63, 79):
        event('m 0 0 l 10 0 3 24 -7 24', x, 76, 20, accent+r'\an7\p1')
    tag = clean(a['topic']).upper()
    event(tag, 108, 88, min(29, 420/max(.1,width(tag))), r'\an4\fsp2')
    if day:
        event('%02d' % day, 668, 88, 30, accent+r'\an6\fsp2')
    display = r'\fnAnton\b0\an4\shad2'
    y = 846 if poster else 162
    size1 = min(158 if poster else 94, 611/width(hook, True))
    size2 = min(192 if poster else 105, 616/width(emphasis, True))
    if poster:
        y = int(1045 - .65*size2 - .33*size1)
    event(hook, 46, y, size1, display + ('' if poster else r'\fad(0,240)'), end=4.5)
    y2 = int(y+.32*(size1+size2)+9)
    event(emphasis, 46, y2, size2, display+accent+('' if poster else r'\fad(0,220)\fscx92\fscy92\t(0,220,\fscx100\fscy100)'), end=4.6)
    if day == 11:
        event('DESIGN', 357, 416, 236, r'\fnAnton\b0\c&HFFFFFF&')
        event('& LIBRE', 357, 554, 225, r'\fnAnton\b0'+accent)
        if poster:
            import math
            for i in range(57):
                height = int(10 + 82*math.sin(i*.18)**2 * (.36+.64*abs(math.cos(i*.77))))
                event(f'm 0 0 l 5 0 5 {height} 0 {height}', 80+i*10, 704, 1, accent+r'\p1')
    credit = clean(a['author'])+'   /   CC BY'
    event(credit, 49, 1146 if poster else 1072, min(27,574/width(credit)), r'\an4\c&HE0DFDC&')
    if poster:
        return ''.join(events)

    event('ABONNE-TOI', 46, 187, 112, display+accent+r'\fad(150,0)', length-4.4)
    series = ARTICLES.get(a['id'], {}).get('series', 'Une autre vidéo demain')
    event(series, 48, 257, 39, r'\an4\fad(200,0)', length-4.4)
    event('m 0 0 l 562 0 562 5 0 5', 49, 1031, 10, r'\an7\alpha&HBF&\p1')
    events.append(f'Dialogue: 1,{stamp(0)},{stamp(length)},Base,,0,0,0,,'
                  + r'{\an7\move(-513,1031,49,1031)\clip(49,1031,611,1036)'
                  + accent + r'\p1}m 0 0 l 562 0 562 5 0 5'+'\n')
    for s, e, text in a['cues']:
        parts = list(split_cue(clean(text)))
        weights = [sum(map(len,p)) for p in parts]
        now = s
        for rows, weight in zip(parts, weights):
            until = now+(e-s)*weight/sum(weights)
            size = min(56, 570/max(width(t) for t in rows))
            words = ' '.join(rows).split()
            focus = max(range(len(words)), key=lambda i: len(words[i].strip(',.?!')))
            i = 0
            for j, row in enumerate(rows):
                bits = row.split()
                if i <= focus < i+len(bits):
                    k = focus-i
                    bits[k] = '{'+accent+'}'+bits[k]+r'{\c&HFFFFFF&}'
                i += len(bits)
                effect = r'\bord1.5\shad2\blur0.6'
                if until-now > .38:
                    effect += r'\fscx96\fscy96\t(0,100,\fscx100\fscy100)'
                event(' '.join(bits), 338, int(928+(j-(len(rows)-1)/2)*size), size, effect, now, until)
            now = until
    return ''.join(events)


def light_field(path, color, top, bottom, poster):
    """Low-resolution RGBA gradient for the FFmpeg compositor."""
    rgb = bytes.fromhex(color)
    data = bytearray()
    for y in range(0, 1280, 4):
        for x in range(0, 720, 4):
            high = (1-y/345)*.84 if poster else (top+114-y)/114
            if poster:
                low = (y-510)/min(484,bottom-510)
            else:
                low = (y-min(729,bottom-150))/min(238,bottom-729 if bottom>840 else 130)
            fade = max(0, min(1, max(high, low)))
            glow = .27*max(0, 1-((x+120)/710)**2-((y-70)/535)**2)**2
            glow += .24*max(0, 1-((x-725)/760)**2-((y-1260)/494)**2)**2
            data.extend(int(c+g*glow) for c,g in zip((10,10,16),rgb))
            data.append(round(255*max(fade*fade*(3-2*fade), .075*((x-360)/360)**2)))
    path.write_bytes(data)


def compose(a, source, target, poster=False, seconds=None):
    """Use clean audio and video tracks. All time codes are relative to the excerpt."""
    day, color, (_, _, h, offset, focus) = art(a)
    top = 218 if h>=850 else max(235, 600-h//2)
    x = '(iw-ow)/2'
    if day==1:
        # The presenter crosses the stage. Pan between shot-specific marks.
        marks = [(0,.50),(4.9,.50),(5.1,.59),(13.35,.61),(14.6,.41),(17.2,.43),
                 (20.2,.49),(22.5,.65),(24.8,.65),(26.7,.47),(28.4,.51),(29.7,.61),
                 (32.4,.43),(33.2,.58),(41.7,.58),(42.3,.69),(43.5,.67),(45.1,.55),
                 (46.6,.54),(47.9,.39),(50.9,.46),(52.5,.36),(54.6,.43),(56.4,.67),
                 (58.45,.52),(60.5,.66),(62.2,.52),(64.4,.52),(65.5,.62),(69.4,.57)]
        delta = ''.join(f'+({b-a:.3f})*clip((t-{left})/{right-left:.3f},0,1)'
                        for (left,a),(right,b) in zip(marks,marks[1:]))
        x = f'iw*(0.5{delta})-ow/2'
    elif day in (2,10):
        x = 'iw*0.46-ow/2'
    if poster:
        top, h = 0, 1280
        x = f'iw*{focus}-ow/2'
        if day in (15,20):
            top, h = 280, 580
            x = '(iw-ow)/2'
    crop = 'crop=iw:360:0:120,' if day == 4 else ''
    if day == 4 and poster:
        h = 918
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        light_field(folder/'light.rgba',color,top,top+h,poster and top==0)
        (folder/'type.ass').write_text(typography(a,poster))
        (folder/'fonts').symlink_to(FONTS, target_is_directory=True)
        filters = (f'[0:v]fps=25,{crop}scale=-2:{h}:flags=bicubic,crop=720:{h}:\'{x}\':0,'
                   f'pad=720:1280:0:{top}:color=0x0a0a10,setsar=1,eq=saturation=1.16:contrast=1.045[scene];'
                   '[1:v]scale=720:1280[light];[scene][light]overlay,ass=type.ass:fontsdir=fonts[v]')
        if day == 11:
            filters = ('[0:v]fps=25,scale=48:84,gblur=sigma=12,scale=720:1280,setsar=1,'
                       'eq=brightness=-0.16:saturation=1.6[scene];[1:v]scale=720:1280[light];'
                       '[scene][light]overlay[back];')
            if not poster:
                filters += ('[2:a]aformat=channel_layouts=mono,aresample=45000,'
                            'showwaves=s=600x188:mode=cline:n=3:colors=0xC2A0FF:scale=sqrt:draw=full,format=rgba[wave];'
                            '[back][wave]overlay=60:625[composite];[composite]')
            else:
                filters += '[back]'
            filters += 'ass=type.ass:fontsdir=fonts[v]'
        cmd = ['ffmpeg','-nostdin','-loglevel','error','-y','-filter_complex_threads','1',
               '-protocol_whitelist','file','-threads','1','-ss',str(a['start']+(offset if poster else 0)),'-i',str(Path(source['video']).resolve()),
               '-f','rawvideo','-pix_fmt','rgba','-s','180x320','-i','light.rgba','-filter_complex',filters]
        if poster:
            cmd += ['-map','[v]','-frames:v','1','-q:v','2']
        else:
            cmd += ['-protocol_whitelist','file','-ss',str(a['start']),'-i',str(Path(source['audio']).resolve()),'-map','[v]','-map','2:a:0',
                    '-t',str(seconds or a['length']),'-c:v','libx264','-preset','superfast','-threads','1',
                    '-pix_fmt','yuv420p','-crf','22','-maxrate','750k','-bufsize','1450k',
                    '-c:a','aac','-b:a','112k','-af','highpass=f=65,alimiter=limit=0.93',
                    '-metadata','comment='+a['name']+' / '+a['author']+' / CC BY - extrait vertical sous-titré / '+a['source'],
                    '-movflags','+faststart']
        sp.run(cmd+[str(Path(target).resolve())],cwd=work,check=True,timeout=600)
