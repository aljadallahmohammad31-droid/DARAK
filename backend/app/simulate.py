"""محرّك المحاكاة — مطابق لخوارزمية الواجهة (IXsim).

قواعد منع الازدواج:
1) الروافع العامة (all/ent/dep/port) لا تُجمع: يُطبَّق أكبر تخفيض ينطبق على القرار.
2) ثم يُخفَّض زمن المعاينة المتبقي (حتى حدود زمن القرار) بأكبر رافعة معاينة منطبقة.
3) ثم يُخفَّض الجزء الزائد عن 24 ساعة.
4) قرارات «عدم الاختصاص» المتجنَّبة تُستبعد بوزنها من البسط والمقام.
النتائج افتراضية وليست نتائج فعلية أو توقعات مضمونة.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional

from .semantic import Engine, Filters, DEC_NA

TYPES = {'all', 'ent', 'dep', 'port', 'insp', 'na', 'exc'}


@dataclass
class Lever:
    type: str
    r: float
    key: Optional[str] = None

    def __post_init__(self):
        if self.type not in TYPES:
            raise ValueError('unknown lever type')
        if not 0 <= self.r <= 0.9:
            raise ValueError('reduction must be between 0 and 0.9')


def _median_int(v):
    v = sorted(int(x) for x in v)
    n = len(v)
    return 0 if not n else (v[(n - 1) // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2)


def _wmedian(pairs):
    pairs = sorted(pairs)
    half = sum(w for _, w in pairs) / 2
    c = 0.0
    for v, w in pairs:
        c += w
        if c >= half:
            return v
    return 0


def simulate(engine: Engine, levers: List[Lever], f: Optional[Filters] = None, allowed=None) -> dict:
    c, dep_ent = engine.ds.col, engine.dep_ent
    R = engine.rows(f, allowed)
    gen = [l for l in levers if l.type in ('all', 'ent', 'dep', 'port') and l.r > 0]
    ins = [l for l in levers if l.type == 'insp' and l.r > 0]
    na = next((l for l in levers if l.type == 'na' and l.r > 0), None)
    ex = next((l for l in levers if l.type == 'exc' and l.r > 0), None)
    s0 = s1 = w1 = g0 = g1 = 0.0
    arr, by_ent = [], {}
    for i in R:
        m, e = c['m'][i], dep_ent[c['e'][i]]
        rg = 0.0
        for l in gen:
            ok = l.type == 'all' or (l.type == 'ent' and e == l.key) or (l.type == 'dep' and str(c['e'][i]) == str(l.key)) \
                 or (l.type == 'port' and str(c['p'][i]) == str(l.key))
            if ok and l.r > rg:
                rg = l.r
        m2 = m * (1 - rg)
        ri = max([l.r for l in ins if (not l.key or l.key == 'all' or l.key == e)] or [0])
        m2 -= min(c['i'][i], m) * (1 - rg) * ri
        if ex and m2 > 1440:
            m2 -= (m2 - 1440) * ex.r
        w = (1 - na.r) if (na and c['k'][i] == DEC_NA) else 1.0
        s0 += m; s1 += w * m2; w1 += w
        g0 += m > 1440; g1 += w * (m2 > 1440)
        arr.append((m2, w))
        by_ent[e] = by_ent.get(e, 0) + (m - w * m2)
    n = len(R)
    mean0, mean1 = s0 / (n or 1), s1 / (w1 or 1)
    return dict(hypothetical=True, decisions=n, mean_current=mean0, mean_projected=mean1,
                improvement=1 - mean1 / mean0 if mean0 else 0, hours_saved=(s0 - s1) / 60,
                median_current=_median_int([c['m'][i] for i in R]),
                median_projected=_median_int([a for a, _ in arr]) if not na else _wmedian(arr),
                over24_current=g0 / (n or 1), over24_projected=g1 / (w1 or 1), avoided_decisions=n - w1,
                savings_by_entity_hours={k: v / 60 for k, v in sorted(by_ent.items(), key=lambda x: -x[1])},
                assumptions=['محاكاة افتراضية على بيانات الفترة نفسها وليست نتيجة فعلية أو توقعاً مضموناً.',
                             'يُطبَّق التخفيض بالتساوي على كل قرارات النطاق مع بقاء العوامل الأخرى ثابتة.',
                             'عند تداخل الروافع يُطبَّق أكبر تخفيض ولا تُجمع النسب.'])
