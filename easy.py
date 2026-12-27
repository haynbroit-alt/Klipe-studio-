"""One ready clip per visit, with a public handoff to the same clip on mobile."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from flask import abort, render_template_string, Response
import qrcode
from qrcode.image.pil import PilImage
from audience import ORIGIN, editorial

template = Path('easy.html').read_text()


@lru_cache(maxsize=24)
def qr_code(slug):
    image = qrcode.make(ORIGIN+'/?clip='+slug, image_factory=PilImage, box_size=8, border=4)
    output = BytesIO()
    image.save(output)
    return output.getvalue()


def install_easy(app, library):
    clips = []
    for uid, article in sorted(editorial.items(), key=lambda row: row[1]['day']):
        a = library[uid]
        clips.append({**article, **{k:a[k] for k in ('id','title','topic','length','author','source','post')}})
    slugs = {a['slug'] for a in clips}

    @app.get('/')
    def easy_home():
        return Response(render_template_string(template, clips=clips, origin=ORIGIN),
                        headers={'Cache-Control':'no-cache'})

    @app.get('/qr/<slug>.png')
    def qr(slug):
        if slug not in slugs:
            abort(404)
        return Response(qr_code(slug), mimetype='image/png', headers={'Cache-Control':'public, max-age=86400'})
