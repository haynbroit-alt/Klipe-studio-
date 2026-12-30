"""Générateur autonome quotidien Klipe.

Ajouté sans changer le concept ni l'interface : chaque jour (Europe/Paris),
un nouveau passage français CC BY 4.0, jamais déjà au catalogue, est ajouté
et son rendu est programmé. Sources limitées aux deux instances PeerTube
déjà utilisées par Klipe. Licence, langue, sous-titres français et
téléchargement sont revérifiés par engine.prepare avant tout ajout.
"""
import datetime, json, logging, re, threading, time
from pathlib import Path
from zoneinfo import ZoneInfo

from engine import get, prepare

HOSTS = ('peertube.designersethiques.org', 'skeptikon.fr')
PARIS = ZoneInfo('Europe/Paris')


def today():
    return datetime.datetime.now(PARIS).date()


def _norm(text):
    return re.sub(r'[^a-z0-9]+', ' ', (text or '').lower()).strip()


def _source_uuid(entry):
    return entry['id'].rsplit('-', 1)[0] if re.search(r'-\d+$', entry['id']) and len(entry['id']) > 36 else entry['id']


def already_today(catalog, day):
    return any(a.get('generated_for') == day.isoformat() for a in catalog)


def generate_one(catalog, day=None, fetch=get, prepare_entry=prepare):
    """Return one new catalog entry for `day`, or None. Pure dedup, no I/O
    beyond the injected fetch/prepare (testable)."""
    day = day or today()
    if already_today(catalog, day):
        return None
    known_ids = {a['id'] for a in catalog}
    known_titles = {_norm(a.get('title')) for a in catalog}
    used = {}
    for a in catalog:
        used.setdefault(_source_uuid(a), []).append((a['start'], a['start'] + a['length']))
    # Rotation déterministe : les deux instances et les pages alternent
    # chaque jour, pour ne pas toujours retomber sur les mêmes vidéos.
    ordinal = day.toordinal()
    hosts = HOSTS[ordinal % 2:] + HOSTS[:ordinal % 2]
    for reuse in (False, True):
     for host in hosts:
        for page in range(4):
            start = ((ordinal + page) % 4) * 50
            url = (f'https://{host}/api/v1/videos?licenceOneOf=1&languageOneOf=fr'
                   f'&nsfw=false&isLocal=true&count=50&start={start}&sort=-publishedAt')
            try:
                entries = json.loads(fetch(url))['data']
            except Exception:
                logging.exception('Klipe quotidien : liste %s illisible', host)
                break
            for entry in entries:
                uid = entry.get('uuid', '')
                if not re.fullmatch(r'[a-f0-9-]{36}', uid):
                    continue
                if not 180 < entry.get('duration', 0) < 3600:
                    continue
                exclude = tuple(used.get(uid, ()))
                if bool(exclude) != reuse:
                    continue
                suffix = len(exclude) + 1
                if uid in known_ids and suffix == 1:
                    suffix = 2
                candidate_id = uid if suffix <= 1 else f'{uid}-{suffix}'
                if candidate_id in known_ids:
                    continue
                try:
                    base = f'https://{host}/api/v1/videos/{uid}'
                    video = json.loads(fetch(base))
                    caption = next(c for c in json.loads(fetch(base + '/captions'))['data']
                                   if c['language']['id'] == 'fr')
                    clip = prepare_entry(video, fetch(caption['fileUrl']),
                                         exclude=exclude, suffix=suffix)
                except Exception:
                    continue
                if clip['id'] in known_ids or _norm(clip['title']) in known_titles:
                    continue
                if any(clip['start'] < e and clip['start'] + clip['length'] > s
                       for s, e in exclude):
                    continue
                clip['title'] = clip['title'].strip(' :,-')
                clip['generated_for'] = day.isoformat()
                clip['licence'] = 'CC BY 4.0'
                return clip
    return None


def append_to_catalog(path='catalog.json', day=None):
    catalog = json.loads(Path(path).read_text())
    clip = generate_one(catalog, day)
    if clip:
        catalog.append(clip)
        Path(path).write_text(json.dumps(catalog, ensure_ascii=False, indent=1) + '\n')
    return clip


def start_daily(library, schedule, mutex):
    """Thread autonome : vérifie au démarrage puis chaque heure. Un seul
    nouveau clip par jour ; le rendu suit la file existante, inchangée."""
    def loop():
        while True:
            try:
                day = today()
                with mutex:
                    catalog = list(library.values())
                if not already_today(catalog, day):
                    clip = generate_one(catalog, day)
                    if clip:
                        with mutex:
                            library.setdefault(clip['id'], clip)
                        schedule(clip['id'])
                        logging.info('Klipe quotidien : %s ajouté pour %s',
                                     clip['id'], day)
            except Exception:
                logging.exception('Klipe quotidien')
            time.sleep(3600)
    threading.Thread(target=loop, daemon=True, name='klipe-daily').start()


if __name__ == '__main__':
    import sys
    clip = append_to_catalog(sys.argv[1] if len(sys.argv) > 1 else 'catalog.json')
    print(json.dumps({'added': clip['id'] if clip else None,
                      'title': clip['title'] if clip else None,
                      'generated_for': clip['generated_for'] if clip else None},
                     ensure_ascii=False))
