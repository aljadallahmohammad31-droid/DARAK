"""التحقق من قيم المؤشرات الرسمية المعتمدة (تطابق اللوحات والبوابة)."""
from app.config import get_settings
from app.data import make_repository
from app.semantic import Engine, Filters, hm, pct

E = Engine(make_repository(get_settings()).load())


def test_overall_official_kpis():
    st = E.overall()
    assert st['nd'] == 24486 and st['n'] == 32518            # البيانات الفريدة ≠ القرارات
    assert hm(st['mean']) == '11:51'
    assert hm(st['med']) == '02:33' and st['official']        # الوسيط الرسمي من ملخص Power BI
    assert hm(st['calcMed']) == '02:37'                       # المحسوب من التفاصيل (مذكور كفرق موثّق)
    assert hm(st['insp']) == '06:57'
    assert pct(st['acc']) == '84.7%' and pct(st['gt']) == '9.5%'


def test_entity_official_overrides_only_when_unfiltered():
    ent = {r['entity']: r for r in E.entities()}
    assert hm(ent['الداخلية']['stats']['mean']) == '30:53'
    assert hm(ent['الصحة العامة']['stats']['mean']) == '10:13'
    assert hm(ent['الصحة العامة']['stats']['calc']['mean']) == '12:24'   # الفرق الموثّق بين المصدرين
    f = {r['entity']: r for r in E.entities(Filters(trade=0))}
    assert not f['الصحة العامة']['stats'].get('official')


def test_contributions_sum_to_detail_mean():
    tot = sum(r['contribution'] for r in E.entities())
    assert hm(tot) == '11:51'


def test_ports_time_vs_volume():
    p = {x['name']: x for x in E.ports()}
    assert pct(p['ميناء حمد']['share']) == '11.3%' and pct(p['ميناء حمد']['time_share']) == '33.7%'
    assert pct(p['منفذ أبوسمرة']['share']) == '44.1%' and hm(p['منفذ أبوسمرة']['stats']['med']) == '01:58'


def test_trade_split():
    c = E.stats(E.rows(Filters(trade=0)))
    x = E.stats(E.rows(Filters(trade=1)))
    assert c['nd'] == 20440 and x['nd'] == 4046
    assert hm(x['mean']) == '20:45' and hm(x['med']) == '12:01'
