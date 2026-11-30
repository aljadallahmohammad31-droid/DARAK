"""محرّك الاحتساب المعتمد (Semantic & KPI Engine).

يطابق منهجية الواجهات حرفياً حتى تتطابق القيم في كل الواجهات:
- المتوسط = مجموع الدقائق ÷ عدد القرارات.
- الوسيط = وسيط الدقائق بعد البتر إلى عدد صحيح (للعدد الزوجي متوسط القيمتين الوسطيين).
- المعاينة = مجموع دقائق المعاينة ÷ عدد سجلات المعاينة.
- عند عدم وجود فلاتر: الوسيط العام ومتوسطات/وسيط/معاينة الجهات والإدارات من الملخص الرسمي.
نموذج الذكاء الاصطناعي لا يحسب أي رقم؛ يستلم نتائج هذا المحرّك فقط.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Dict, Iterable, List, Optional

from .data import Dataset, ENT_OF, ENTS, MODE_OF

DEC_ACCEPT, DEC_NA = 0, 1


@dataclass
class Filters:
    ent: str = ''
    dep: Optional[int] = None
    mode: str = ''
    port: Optional[int] = None
    trade: Optional[int] = None
    type: Optional[int] = None
    dec: Optional[int] = None
    day_from: int = 0
    day_to: int = 0

    def active(self) -> bool:
        return any([self.ent, self.dep is not None, self.mode, self.port is not None, self.trade is not None,
                    self.type is not None, self.dec is not None, self.day_from, self.day_to])


def hm(minutes: float) -> str:
    m = int(round(minutes))
    return f'{m // 60:02d}:{m % 60:02d}'


def pct(x: float, d: int = 1) -> str:
    return f'{x * 100:.{d}f}%'


class Engine:
    def __init__(self, ds: Dataset):
        self.ds = ds
        self.dep_ent = [ENT_OF[d] for d in ds.meta['deps']]
        self.port_mode = [MODE_OF.get(p, '') for p in ds.meta['ports']]

    # ---------- اختيار الصفوف ----------
    def rows(self, f: Optional[Filters] = None, allowed_entities: Optional[Iterable[str]] = None) -> List[int]:
        c, f = self.ds.col, f or Filters()
        allow = set(allowed_entities) if allowed_entities is not None else None
        out = []
        for i in range(self.ds.n):
            e = self.dep_ent[c['e'][i]]
            if allow is not None and e not in allow:
                continue
            if f.ent and e != f.ent: continue
            if f.dep is not None and c['e'][i] != f.dep: continue
            if f.mode and self.port_mode[c['p'][i]] != f.mode: continue
            if f.port is not None and c['p'][i] != f.port: continue
            if f.trade is not None and c['c'][i] != f.trade: continue
            if f.type is not None and c['t'][i] != f.type: continue
            if f.dec is not None and c['k'][i] != f.dec: continue
            if f.day_from and not (f.day_from <= c['y'][i] <= (f.day_to or f.day_from)): continue
            out.append(i)
        return out

    # ---------- الإحصاءات الأساسية (مطابقة لدالة stats في الواجهة) ----------
    def stats(self, R: List[int]) -> dict:
        c, n = self.ds.col, len(R)
        if not n:
            return dict(n=0, nd=0, mean=0, med=0, insp=0, acc=0, gt=0, tot=0, dec=[0] * 5, decT=[0] * 5)
        s = is_ = ir = gt = 0.0
        ds, dec, decT, ms = set(), [0] * 5, [0.0] * 5, []
        for i in R:
            v = c['m'][i]; s += v; is_ += c['i'][i]; ir += c['r'][i]
            if v > 1440: gt += 1
            ds.add(c['d'][i]); dec[c['k'][i]] += 1; decT[c['k'][i]] += v; ms.append(int(v))
        ms.sort()
        med = ms[(n - 1) // 2] if n % 2 else (ms[n // 2 - 1] + ms[n // 2]) / 2
        return dict(n=n, nd=len(ds), mean=s / n, med=med, insp=is_ / ir if ir else 0, acc=dec[DEC_ACCEPT] / n,
                    gt=gt / n, tot=s, dec=dec, decT=decT)

    def _official(self, kind: str, name: str):
        return ((self.ds.meta.get('official') or {}).get(kind) or {}).get(name)

    def apply_official(self, st: dict, kind: str, name: str, filtered: bool) -> dict:
        o = None if filtered else self._official(kind, name)
        if o:
            st = dict(st, calc=dict(mean=st['mean'], med=st['med'], insp=st['insp']), mean=o[0], med=o[1], insp=o[2], official=True)
        return st

    def overall(self, f: Optional[Filters] = None) -> dict:
        f = f or Filters()
        st = self.stats(self.rows(f))
        med = (self.ds.meta.get('official') or {}).get('median')
        if not f.active() and med is not None:
            st = dict(st, calcMed=st['med'], calcMean=st['mean'], med=med, official=True)
        return st

    def entities(self, f: Optional[Filters] = None, allowed: Optional[Iterable[str]] = None) -> List[dict]:
        f = f or Filters()
        R = self.rows(f)
        N, T = len(R) or 1, sum(self.ds.col['m'][i] for i in R) or 1
        allow = set(allowed) if allowed is not None else None
        g: Dict[str, List[int]] = {}
        for i in R:
            g.setdefault(self.dep_ent[self.ds.col['e'][i]], []).append(i)
        out = []
        for e in ENTS:
            if e not in g or (allow is not None and e not in allow):
                continue
            st = self.apply_official(self.stats(g[e]), 'ent', e, f.active())
            out.append(dict(entity=e, stats=st, weight=st['n'] / N, time_share=st['tot'] / T, contribution=st['tot'] / N))
        return out

    def departments(self, f: Optional[Filters] = None, allowed: Optional[Iterable[str]] = None) -> List[dict]:
        f = f or Filters()
        R = self.rows(f)
        N, T = len(R) or 1, sum(self.ds.col['m'][i] for i in R) or 1
        g: Dict[int, List[int]] = {}
        for i in R:
            g.setdefault(self.ds.col['e'][i], []).append(i)
        out = []
        for d, r in g.items():
            name = self.ds.meta['deps'][d]
            if allowed is not None and ENT_OF[name] not in set(allowed):
                continue
            st = self.apply_official(self.stats(r), 'dep', name, f.active())
            w, ts = st['n'] / N, st['tot'] / T
            out.append(dict(dep=d, name=name, entity=ENT_OF[name], stats=st, weight=w, time_share=ts,
                            burden=ts / w if w else 0, na_rate=st['dec'][DEC_NA] / st['n']))
        return out

    def ports(self, f: Optional[Filters] = None, allowed: Optional[Iterable[str]] = None) -> List[dict]:
        f = f or Filters()
        R = self.rows(f, allowed)
        decl = len({self.ds.col['d'][i] for i in R}) or 1
        T = sum(self.ds.col['m'][i] for i in R) or 1
        g: Dict[int, List[int]] = {}
        for i in R:
            g.setdefault(self.ds.col['p'][i], []).append(i)
        out = []
        for p, r in g.items():
            st = self.stats(r)
            out.append(dict(port=p, name=self.ds.meta['ports'][p], mode=self.port_mode[p], stats=st,
                            share=st['nd'] / decl, time_share=st['tot'] / T))
        return sorted(out, key=lambda x: -x['stats']['nd'])

    # ---------- نسخة البيانات المقيّدة بالصلاحية للواجهة ----------
    def dataset_js(self, allowed: Optional[Iterable[str]]) -> str:
        """يعيد ملف البيانات بالصيغة نفسها، مقتصراً على صفوف الجهات المسموح بها، مع مرجع عام مجمّع."""
        import json
        ds, R = self.ds, self.rows(None, allowed)
        col = {k: [ds.col[k][i] for i in R] for k in 'deptckyr'}
        col['m'] = [round(ds.col['m'][i] * 60) for i in R]
        col['i'] = [round(ds.col['i'][i] * 60) for i in R]
        meta = {k: ds.meta[k] for k in ('deps', 'ports', 'types', 'decs', 'trade') if k in ds.meta}
        meta['n'], meta['nd'] = len(R), len({ds.col['d'][i] for i in R})
        off = ds.meta.get('official') or {}
        allow = set(allowed) if allowed is not None else None
        official = {'median': off.get('median'),
                    'ent': {k: v for k, v in (off.get('ent') or {}).items() if allow is None or k in allow},
                    'dep': {k: v for k, v in (off.get('dep') or {}).items() if allow is None or ENT_OF.get(k) in allow}}
        lines = ['const META=' + json.dumps(meta, ensure_ascii=False) + ';',
                 'const COL=' + json.dumps(col, separators=(',', ':')) + ';',
                 'COL.m=COL.m.map(x=>x/60);COL.i=COL.i.map(x=>x/60);']
        for k in ('version', 'period', 'periodFrom', 'periodTo', 'published', 'source'):
            if k in ds.meta:
                lines.append(f"META.{k}={json.dumps(ds.meta[k], ensure_ascii=False)};")
        lines.append('META.official=' + json.dumps(official, ensure_ascii=False) + ';')
        if allow is not None:  # مرجع عام مجمّع فقط (دون صفوف جهات أخرى)
            ov = self.overall()
            keep = {k: ov[k] for k in ('n', 'nd', 'mean', 'med', 'insp', 'acc', 'gt', 'tot') if k in ov}
            keep['calcMean'] = ov.get('calcMean', ov['mean']); keep['calcMed'] = ov.get('calcMed', ov['med'])
            lines.append('META.overall=' + json.dumps(keep) + ';')
        return '\n'.join(lines) + '\n'


def stats_public(st: dict) -> dict:
    """تمثيل منسّق للقيم (لا يُعاد احتسابها في أي طبقة أخرى)."""
    return {'declarations': st['nd'], 'decisions': st['n'], 'mean': hm(st['mean']), 'median': hm(st['med']),
            'inspection': hm(st['insp']), 'acceptance': pct(st['acc']), 'over_24h': pct(st['gt']),
            'official_values': bool(st.get('official'))}
