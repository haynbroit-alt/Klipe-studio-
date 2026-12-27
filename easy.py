"""Direct, phone-first clip sharing and an optional home-screen shortcut."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from flask import send_file, abort, render_template_string, Response, jsonify
from PIL import Image, ImageDraw
from motion import art
from audience import ORIGIN, editorial

template = Path('easy.html').read_text()


@lru_cache(maxsize=3)
def app_icon(size):
    im = Image.new("RGB",(1024,1024),"#c5fc78")
    draw=ImageDraw.Draw(im)
    draw.rectangle((246,242,391,782),fill="#101014")
    draw.polygon([(427,465),(618,242),(799,242),(567,500),
                  (802,782),(612,782),(427,547)],fill="#101014")
    output=BytesIO()
    im.resize((size,size),Image.Resampling.LANCZOS).save(output,format="PNG")
    return output.getvalue()


def install_easy(app, library):
    clips = []
    for uid, article in sorted(editorial.items(), key=lambda row: row[1]['day']):
        a = library[uid]
        clips.append({**article, "accent": "#"+art(a)[1], **{k:a[k] for k in ('id','title','topic','length','author','source','post')}})


    @app.get('/fonts/manrope.woff2')
    def manrope():
        return send_file('fonts/manrope.woff2', mimetype='font/woff2', max_age=604800)

    @app.get('/')
    def easy_home():
        return Response(render_template_string(template, clips=clips, origin=ORIGIN),
                        headers={'Cache-Control':'no-cache'})

    @app.get('/app-icon/<int:size>.png')
    def icon(size):
        if size not in (180,192,512):
            abort(404)
        return Response(app_icon(size),mimetype='image/png',headers={'Cache-Control':'public, max-age=86400'})

    @app.get('/manifest.webmanifest')
    def manifest():
        result=jsonify(name="Klipe Studio",short_name="Klipe",lang="fr",
                       start_url="/",scope="/",display="standalone",
                       background_color="#0d0d12",theme_color="#0d0d12",
                       icons=[dict(src=f"/app-icon/{size}.png",sizes=f"{size}x{size}",type="image/png")
                              for size in (192,512)])
        result.mimetype='application/manifest+json'
        return result
