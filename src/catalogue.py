import math
import time
from threading import RLock
from collections import OrderedDict
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from flask import Blueprint, jsonify, request

SORTS = {'pertinence','titre','ajout','recent','ancien','episodes','chapitres','note'}
ARRAYS = {'type':'type[]','language':'langue[]','genre':'genre[]','status':'current[]'}
NUMBERS = {'year_min':('annee_min',1900,2099),'year_max':('annee_max',1900,2099),'episodes_min':('episodes_min',0,None),'episodes_max':('episodes_max',0,None),'chapters_min':('chapitres_min',0,None),'chapters_max':('chapitres_max',0,None),'score_min':('note_min',0,10)}

def parse_cards(html, base):
    results = []
    for card in BeautifulSoup(html,'html.parser').select('.as-carte-oeuvre'):
        path, title = card.get('data-url'), card.get('data-nom')
        if not path or not title: continue
        types = list(dict.fromkeys(x.get_text(strip=True) for x in card.select('.as-carte-badges .as-badge')))
        languages = list(dict.fromkeys(x['alt'] for x in card.select('.as-drapeau img[alt]') if x['alt']))
        thumb = card.select_one('.as-carte-image img')
        results.append({'id':path.strip('/').split('/')[-1], 'title':title,'url':urljoin(base,path),'image':card.get('data-img'),'cover':card.get('data-img'),'link':urljoin(base,path).rstrip('/'),'lien':urljoin(base,path).rstrip('/'),'thumbnail':thumb.get('src') if thumb else None,'types':types,'languages':languages,'media_types':[v for k,v in [('Anime','series'),('Film','movie')] if k in types]})
    return results

def parse_filters(html):
    soup = BeautifulSoup(html,'html.parser')
    result = {}
    for public,native in ARRAYS.items():
        result[{'type':'types','language':'languages','genre':'genres','status':'statuses'}[public]] = list(dict.fromkeys(x['value'] for x in soup.find_all('input',attrs={'name':native}) if x.get('value')))
    result['sorts'] = [{'label':x.get_text(strip=True),'value':x.get('value')} for x in soup.select('select[name="tri"] option')]
    result['limits'] = {}
    for public,(native,_,__) in NUMBERS.items():
        x = soup.find('input',attrs={'name':native})
        if x: result['limits'][public] = {k:float(x[k]) if x.get(k) else None for k in ('min','max')}
    return result

def build_params(args, default_sort='pertinence', forced_type=None):
    page = int(args.get('page','1'))
    if page < 1: raise ValueError('page must be positive')
    sort = args.get('sort',default_sort)
    if sort not in SORTS: raise ValueError('invalid sort')
    params = {'page':page,'tri':sort,'listes_src[]':['watch','fav','vu','histo']}
    if args.get('search'): params['search']=args['search']
    for public,native in ARRAYS.items():
        values = args.getlist(public) or args.getlist(native)
        if public=='type' and forced_type: values=[forced_type]
        if values: params[native]=values
    for public,(native,lo,hi) in NUMBERS.items():
        if args.get(public) is None: continue
        value = float(args[public]) if public=='score_min' else int(args[public])
        if not math.isfinite(value) or value<lo or (hi is not None and value>hi): raise ValueError('invalid '+public)
        params[native]=value
    for lo,hi in [('annee_min','annee_max'),('episodes_min','episodes_max'),('chapitres_min','chapitres_max')]:
        if lo in params and hi in params and params[lo]>params[hi]: raise ValueError('minimum exceeds maximum')
    return params

def create_catalogue_blueprint(base_url, per_page=48):
    bp = Blueprint('catalogue_v2',__name__)
    cache = OrderedDict()
    lock = RLock()
    def base():
        value = base_url() if callable(base_url) else base_url
        if not value:
            raise requests.RequestException('Source unavailable')
        return value.rstrip('/')
    def cached(key, ttl, loader):
        with lock:
            entry = cache.get(key)
            if entry and time.monotonic() - entry[0] < ttl:
                cache.move_to_end(key)
                return entry[1]
        value = loader()
        with lock:
            cache[key] = (time.monotonic(), value)
            cache.move_to_end(key)
            while len(cache) > 256:
                cache.popitem(last=False)
        return value
    def fetch(root, path, params=None):
        r = requests.get(root+path, params=params, timeout=15)
        r.raise_for_status()
        return r
    def catalogue(sort='pertinence',kind=None):
        try: params=build_params(request.args,sort,kind)
        except ValueError as e: return jsonify(error=str(e)),400
        try:
            root=base()
            data=cached((root,repr(params)),300,lambda: fetch(root,'/catalogue/fragment.php',params).json()); total=int(data['total']); page=params['page']; pages=math.ceil(total/per_page)
            return jsonify(page=page,per_page=per_page,total=total,total_pages=pages,has_next=page<pages,results=parse_cards(data['liste'],root))
        except (requests.RequestException,ValueError,KeyError,TypeError): return jsonify(error='Catalogue unavailable'),502
    @bp.get('/catalogue')
    def all_items(): return catalogue()
    @bp.get('/new')
    def new(): return catalogue('ajout')
    @bp.get('/recent')
    def recent(): return catalogue('recent')
    @bp.get('/top')
    def top(): return catalogue('note')
    @bp.get('/movies')
    def movies(): return catalogue('pertinence','Film')
    @bp.get('/series')
    def series(): return catalogue('pertinence','Anime')
    @bp.get('/filters')
    def filters():
        try:
            root=base(); data=cached((root,'filters'),3600,lambda: parse_filters(fetch(root,'/catalogue/').text))
            if not data['types'] or not data['sorts']: return jsonify(error='Filter form unavailable'),502
            return jsonify(data)
        except requests.RequestException: return jsonify(error='Filters unavailable'),502
    return bp
