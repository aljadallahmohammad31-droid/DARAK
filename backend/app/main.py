"""واجهة الخادم (Backend API) — منصة الذكاء الاصطناعي لقياس الأداء الحكومي ودعم القرار.

كل النقاط للقراءة فقط عدا سجل التوجيهات. الأرقام تأتي من محرّك الاحتساب المعتمد فقط.
التوثيق التفاعلي: /api/docs (يُعطَّل في الإنتاج افتراضياً).
"""
from __future__ import annotations
from functools import lru_cache
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel, Field

from .ai.orchestrator import Orchestrator
from .ai.providers import make_provider
from .auth import User, current_user, require_entity_access, require_exec
from .config import Settings, get_settings
from .data import CODEE, ECODE, make_repository
from .semantic import Engine, Filters, hm, stats_public
from .simulate import Lever, simulate
from .store import Store

s0 = get_settings()
app = FastAPI(title='OGA Decision Intelligence API', version='1.0.0',
              docs_url='/api/docs' if s0.env != 'production' else None, redoc_url=None, openapi_url='/api/openapi.json')


@app.middleware('http')
async def security_headers(request: Request, call_next):
    r = await call_next(request)
    r.headers.update({'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY', 'Referrer-Policy': 'no-referrer',
                      'Cache-Control': 'no-store', 'Strict-Transport-Security': 'max-age=31536000; includeSubDomains'})
    return r


@lru_cache
def repo():
    return make_repository(get_settings())


def engine() -> Engine:
    return Engine(repo().load())


@lru_cache
def store() -> Store:
    return Store(get_settings().db_path)


# ---------- نماذج الطلبات ----------
class FilterIn(BaseModel):
    ent: str = ''
    dep: Optional[int] = None
    mode: str = ''
    port: Optional[int] = None
    trade: Optional[int] = None
    type: Optional[int] = None
    dec: Optional[int] = None

    def to(self) -> Filters:
        return Filters(**self.model_dump())


class LeverIn(BaseModel):
    type: str
    r: float = Field(ge=0, le=0.9)
    key: Optional[str] = None


class SimIn(BaseModel):
    levers: List[LeverIn] = Field(min_length=1, max_length=8)
    filters: FilterIn = FilterIn()


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    context: dict = {}


class ActionIn(BaseModel):
    text: str = Field(min_length=5, max_length=500)
    kpi: str = ''
    owner: str = ''
    entity: str = ''
    priority: str = 'متوسطة'
    expected: str = ''
    source: str = 'ai'


class ActionPatch(BaseModel):
    status: Optional[str] = None
    owner: Optional[str] = None
    priority: Optional[str] = None
    due: Optional[str] = Field(default=None, pattern=r'^\d{4}-\d{2}-\d{2}$')
    notes: Optional[str] = Field(default=None, max_length=1000)
    actual: Optional[str] = Field(default=None, max_length=500)


def _scope_filters(f: Filters, u: User, s: Settings) -> Filters:
    allowed = u.allowed(s)
    if allowed is not None:
        if f.ent and f.ent not in allowed:
            raise HTTPException(403, 'not authorized for this entity')
    return f


# ---------- النقاط ----------
@app.get('/api/health')
def health():
    ds = repo().load()
    return {'status': 'ok', 'dataset': ds.meta.get('version'), 'period': ds.meta.get('period'), 'decisions': ds.n,
            'ai_provider': get_settings().ai_provider}


@app.get('/api/me')
def me(u: User = Depends(current_user), s: Settings = Depends(get_settings)):
    return u.public(s)


@app.get('/api/meta')
def meta(u: User = Depends(current_user)):
    m = repo().load().meta
    return {k: m.get(k) for k in ('version', 'period', 'periodFrom', 'periodTo', 'published', 'source')}


@app.get('/api/semantic')
def semantic(u: User = Depends(current_user), s: Settings = Depends(get_settings)):
    import json
    from pathlib import Path
    return json.loads(Path(s.semantic_file).read_text(encoding='utf-8'))


@app.get('/api/kpis')
def kpis(u: User = Depends(require_exec)):
    st = engine().overall()
    return {'kpis': stats_public(st), 'calculated_median': hm(st.get('calcMed', st['med'])), 'period': repo().load().meta.get('period')}


@app.get('/api/entities')
def entities(u: User = Depends(current_user), s: Settings = Depends(get_settings)):
    return [{'code': ECODE[r['entity']], 'entity': r['entity'], 'kpis': stats_public(r['stats']),
             'contribution': hm(r['contribution'])} for r in engine().entities(allowed=u.allowed(s))]


@app.get('/api/entities/{code}')
def entity(code: str, u: User = Depends(current_user), s: Settings = Depends(get_settings)):
    name = CODEE.get(code)
    if not name:
        raise HTTPException(404, 'unknown entity')
    require_entity_access(name, u, s)
    e = engine()
    x = next(r for r in e.entities() if r['entity'] == name)
    deps = [d for d in e.departments() if d['entity'] == name]
    return {'code': code, 'entity': name, 'kpis': stats_public(x['stats']), 'contribution': hm(x['contribution']),
            'reference': stats_public(e.overall()),
            'departments': [{'name': d['name'], 'kpis': stats_public(d['stats']), 'burden': round(d['burden'], 2),
                             'out_of_jurisdiction': round(d['na_rate'], 4)} for d in deps]}


@app.get('/api/ports')
def ports(u: User = Depends(require_exec)):
    return [{'name': p['name'], 'mode': p['mode'], 'kpis': stats_public(p['stats']), 'share': round(p['share'], 4),
             'time_share': round(p['time_share'], 4)} for p in engine().ports()]


@app.post('/api/simulate')
def sim(body: SimIn, u: User = Depends(current_user), s: Settings = Depends(get_settings)):
    allowed = u.allowed(s)
    lv = [Lever(**l.model_dump()) for l in body.levers]
    for l in lv:
        if allowed is not None and l.type in ('ent',) and l.key not in allowed:
            raise HTTPException(403, 'not authorized for this entity')
        if allowed is not None and l.type in ('port', 'dep', 'all'):
            raise HTTPException(403, 'scenario requires executive role')
    r = simulate(engine(), lv, _scope_filters(body.filters.to(), u, s), allowed)
    return {**r, 'mean_current_hm': hm(r['mean_current']), 'mean_projected_hm': hm(r['mean_projected'])}


@app.post('/api/ai/ask')
def ask(body: AskIn, u: User = Depends(current_user), s: Settings = Depends(get_settings)):
    o = Orchestrator(engine(), make_provider(s), store(), s)
    return o.ask(u, body.question, (body.context or {}).get('scope'))


@app.get('/api/dataset/{name}')
def dataset(name: str, u: User = Depends(current_user), s: Settings = Depends(get_settings)):
    """ملف البيانات للواجهة مقيّداً بصلاحية المستخدم (يُوجَّه إليه /data/*.js عبر الوكيل العكسي)."""
    if not name.endswith('.js'):
        raise HTTPException(404)
    return Response(engine().dataset_js(u.allowed(s)), media_type='application/javascript; charset=utf-8')


@app.get('/api/actions')
def actions_list(u: User = Depends(current_user), s: Settings = Depends(get_settings)):
    return store().list(u.allowed(s))


@app.post('/api/actions')
def actions_create(body: ActionIn, u: User = Depends(current_user), s: Settings = Depends(get_settings)):
    allowed = u.allowed(s)
    if allowed is not None and body.entity not in allowed:
        raise HTTPException(403, 'not authorized for this entity')
    return store().create(u.sub, body.text, body.kpi, body.owner, body.entity, body.priority, body.expected,
                          'ai' if body.source == 'ai' else 'user')


@app.patch('/api/actions/{aid}')
def actions_update(aid: str, body: ActionPatch, u: User = Depends(current_user), s: Settings = Depends(get_settings)):
    st = store()
    cur = st.get(aid)
    if not cur:
        raise HTTPException(404)
    allowed = u.allowed(s)
    if allowed is not None and cur['entity'] not in allowed:
        raise HTTPException(403)
    try:
        return st.update(u.sub, aid, {k: v for k, v in body.model_dump().items() if v is not None}, u.can_approve(s))
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get('/api/actions/{aid}/audit')
def actions_audit(aid: str, u: User = Depends(require_exec)):
    return store().audit(aid)


@app.get('/api/audit')
def audit_all(u: User = Depends(require_exec)):
    return store().audit(None, 200)


@app.post('/api/admin/retention')
def retention(u: User = Depends(require_exec), s: Settings = Depends(get_settings)):
    return store().purge(s.audit_retention_days, s.ai_log_retention_days)


# تقديم الموقع الثابت والـAPI من نفس العنوان لتفادي مشاكل CORS.
# تُركّب الواجهة بعد تعريف جميع مسارات /api حتى لا تحجبها.
from pathlib import Path
from fastapi.staticfiles import StaticFiles

_SITE_DIR = Path(__file__).resolve().parents[2].parent / "site"
if _SITE_DIR.exists():
    app.mount("/", StaticFiles(directory=str(_SITE_DIR), html=True), name="site")
