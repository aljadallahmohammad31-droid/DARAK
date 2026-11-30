"""مستودع البيانات: نموذج بيانات واحد تقرؤه كل الواجهات.

- FileRepository: يقرأ ملف نموذج البيانات المعتمد (data/oga-YYYY-MM.js) الذي يُنشر للواجهات.
- HanaRepository: يقرأ من طرق العرض المعتمدة في SAP HANA (GDC_ANALYTICS) عبر قوالب استعلام ثابتة
  ومستخدم للقراءة فقط. لا يُسمح بأي SQL حر من الواجهة أو من نموذج الذكاء الاصطناعي.
"""
from __future__ import annotations
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

ENT_OF = {'صحة المنافذ': 'الصحة العامة', 'الصيدلة': 'الصحة العامة', 'تعزيز الصحة': 'الصحة العامة',
          'الشؤون الزراعية': 'البلدية', 'الثروة الحيوانية': 'البلدية', 'الثروة السمكية': 'البلدية',
          'الجودة والمطابقة': 'المواصفات والتقييس', 'المختبرات المركزية': 'المواصفات والتقييس',
          'الوقاية من الإشعاع': 'البيئة والتغير المناخي', 'الحياة الفطرية': 'البيئة والتغير المناخي',
          'الدفاع المدني': 'الداخلية', 'النظم الأمنية': 'الداخلية', 'الطيف الترددي': 'تنظيم الاتصالات',
          'الثقافة': 'الثقافة', 'الجمارك': 'الجمارك'}
ENTS = ['الصحة العامة', 'البلدية', 'المواصفات والتقييس', 'تنظيم الاتصالات', 'البيئة والتغير المناخي', 'الثقافة', 'الداخلية', 'الجمارك']
ECODE = {'الصحة العامة': 'moph', 'البلدية': 'mm', 'المواصفات والتقييس': 'qgoss', 'البيئة والتغير المناخي': 'mecc',
         'الداخلية': 'moi', 'تنظيم الاتصالات': 'cra', 'الثقافة': 'moc', 'الجمارك': 'customs'}
CODEE = {v: k for k, v in ECODE.items()}
MODE_OF = {'منفذ أبوسمرة': 'بري', 'الشحن الجوي': 'جوي', 'مطار حمد الدولي': 'جوي', 'مطار الدوحة الدولي': 'جوي',
           'ميناء حمد': 'بحري', 'ميناء الرويس': 'بحري', 'ميناء مسيعيد': 'بحري', 'ميناء رأس لفان': 'بحري',
           'ميناء الدوحة القديم': 'بحري', 'المنطقة الحرة رأس بوفنطاس': 'مستودعات ومناطق حرة',
           'مستودع مدينة ملاحة اللوجستية': 'مستودعات ومناطق حرة', 'المنطقة الحرة أم الحول': 'مستودعات ومناطق حرة',
           'البريد العام': 'البريد العام'}


@dataclass
class Dataset:
    meta: dict
    col: Dict[str, list]   # d e p c t k y m i r  (m و i بالدقائق)

    @property
    def n(self) -> int:
        return len(self.col['d'])

    def entity_of_row(self, i: int) -> str:
        return ENT_OF[self.meta['deps'][self.col['e'][i]]]


class FileRepository:
    """يقرأ ملف البيانات المنشور بالصيغة نفسها التي تستخدمها الواجهات."""
    def __init__(self, path: str):
        self.path = Path(path)
        self._cache: Optional[Dataset] = None
        self._mtime = 0.0

    def load(self) -> Dataset:
        mt = self.path.stat().st_mtime
        if self._cache and mt == self._mtime:
            return self._cache
        txt = self.path.read_text(encoding='utf-8')
        meta = json.loads(re.search(r'^const META=(\{.*?\});\s*$', txt, re.M).group(1))
        raw = re.search(r'^const COL=(\{.*\});\s*$', txt, re.M).group(1)
        col = json.loads(re.sub(r'([{,])([a-z]):', r'\1"\2":', raw))
        if 'COL.m=COL.m.map(x=>x/60)' in txt:  # التخزين بالثواني والتحويل إلى دقائق كما في الواجهة
            col['m'] = [x / 60 for x in col['m']]
            col['i'] = [x / 60 for x in col['i']]
        for k, v in re.findall(r"META\.(\w+)='([^']*)'", txt):
            meta[k] = v
        m = re.search(r'^META\.official=(\{.*\});\s*$', txt, re.M)
        if m:
            meta['official'] = json.loads(m.group(1))
        self._validate(meta, col)
        self._cache, self._mtime = Dataset(meta, col), mt
        return self._cache

    @staticmethod
    def _validate(meta: dict, col: dict) -> None:
        """قواعد جودة البيانات الأساسية (DQ01–DQ04)."""
        n = len(col['d'])
        for k in 'deptckymir':
            if len(col[k]) != n:
                raise ValueError(f'DQ: column {k} length mismatch')
        if any(x < 0 for x in col['m']):
            raise ValueError('DQ01: negative processing time')
        if any(k < 0 or k >= len(meta['decs']) for k in col['k']):
            raise ValueError('DQ02: unknown decision code')
        if any(e < 0 or e >= len(meta['deps']) for e in col['e']):
            raise ValueError('DQ03: unknown department')
        if any(r < 0 for r in col['r']):
            raise ValueError('DQ04: negative inspection records')


class HanaRepository:
    """قراءة فقط من GDC_ANALYTICS عبر قوالب ثابتة. يتطلب مكتبة hdbcli ومستخدماً بصلاحية SELECT فقط."""
    QUERIES = {
        # قوالب معتمدة فقط؛ المعاملات تُمرَّر بربط آمن ولا تُركَّب نصياً
        'decisions': 'SELECT DECLARATION_ID, DEPARTMENT_CODE, PORT_CODE, TRADE_CHANNEL, DECL_TYPE_CODE, DECISION_CODE, '
                     'ASSIGN_DAY, ENTITY_SECONDS, INSPECTION_SECONDS, INSPECTION_RECORDS '
                     'FROM "{schema}"."CV_OGA_DECISIONS" WHERE PERIOD_CODE = ?',
        'official': 'SELECT LEVEL_TYPE, NAME_AR, MEAN_MIN, MEDIAN_MIN, INSPECTION_MIN FROM "{schema}"."CV_OGA_OFFICIAL_SUMMARY" WHERE PERIOD_CODE = ?',
        'dims': 'SELECT DIM_TYPE, CODE, NAME_AR, SORT_ORDER FROM "{schema}"."CV_OGA_DIMENSIONS" ORDER BY DIM_TYPE, SORT_ORDER',
    }

    def __init__(self, settings, period_code: str = '2026-10'):
        self.s, self.period = settings, period_code

    def _conn(self):
        from hdbcli import dbapi  # يُثبَّت في بيئة الإنتاج فقط
        return dbapi.connect(address=self.s.hana_host, port=self.s.hana_port, user=self.s.hana_user,
                             password=self.s.hana_password, encrypt=self.s.hana_encrypt, sslValidateCertificate=True)

    def load(self) -> Dataset:  # pragma: no cover - يتطلب بيئة HANA
        q = {k: v.format(schema=self.s.hana_schema) for k, v in self.QUERIES.items()}
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(q['dims'])
            dims: Dict[str, List[tuple]] = {}
            for t, code, name, _ in cur.fetchall():
                dims.setdefault(t, []).append((code, name))
            idx = {t: {code: i for i, (code, _) in enumerate(v)} for t, v in dims.items()}
            cur.execute(q['decisions'], (self.period,))
            col = {k: [] for k in 'deptkymir'}
            decl_idx: Dict[str, int] = {}
            for d, dep, port, tr, ty, dec, day, es, ins, ir in cur.fetchall():
                col['d'].append(decl_idx.setdefault(d, len(decl_idx)))
                col['e'].append(idx['DEPARTMENT'][dep]); col['p'].append(idx['PORT'][port])
                col['c'].append(idx['TRADE'][tr]); col['t'].append(idx['DECL_TYPE'][ty]); col['k'].append(idx['DECISION'][dec])
                col['y'].append(int(day or 0)); col['m'].append(es / 60); col['i'].append(ins / 60); col['r'].append(int(ir))
            cur.execute(q['official'], (self.period,))
            off = {'ent': {}, 'dep': {}, 'median': None}
            for lvl, name, mean, med, insp in cur.fetchall():
                if lvl == 'ALL':
                    off['median'] = med
                else:
                    off['ent' if lvl == 'ENTITY' else 'dep'][name] = [mean, med, insp]
        meta = {'deps': [n for _, n in dims['DEPARTMENT']], 'ports': [n for _, n in dims['PORT']],
                'types': [n for _, n in dims['DECL_TYPE']], 'decs': [n for _, n in dims['DECISION']],
                'trade': [n for _, n in dims['TRADE']], 'official': off, 'version': f'hana-{self.period}'}
        FileRepository._validate(meta, col)
        return Dataset(meta, col)


def make_repository(settings):
    if settings.data_source == 'hana':
        return HanaRepository(settings)
    return FileRepository(settings.data_file)
