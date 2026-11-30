"""التحقق الرياضي من محرّك المحاكاة."""
import pytest
from app.config import get_settings
from app.data import make_repository
from app.semantic import Engine, hm
from app.simulate import Lever, simulate

E = Engine(make_repository(get_settings()).load())
HAMAD = str(E.ds.meta['ports'].index('ميناء حمد'))


def test_zero_lever_is_identity():
    r = simulate(E, [Lever('all', 0)])
    assert r['mean_projected'] == pytest.approx(r['mean_current']) and r['hours_saved'] == pytest.approx(0)


def test_uniform_reduction_is_exact():
    r = simulate(E, [Lever('all', .2)])
    assert r['mean_projected'] == pytest.approx(r['mean_current'] * .8)


def test_known_scenarios_match_frontend():
    assert hm(simulate(E, [Lever('insp', .2, 'all')])['mean_projected']) == '10:40'
    assert hm(simulate(E, [Lever('port', .2, HAMAD)])['mean_projected']) == '11:03'


def test_no_double_counting_overlapping_levers():
    a = simulate(E, [Lever('ent', .2, 'الصحة العامة')])
    both = simulate(E, [Lever('ent', .2, 'الصحة العامة'), Lever('all', .1)])
    # القرار الذي تنطبق عليه رافعتان يأخذ الأكبر فقط (20%)، لا 28% ولا 30%
    only_all = simulate(E, [Lever('all', .1)])
    assert both['hours_saved'] < a['hours_saved'] + only_all['hours_saved']
    health_saved = both['savings_by_entity_hours']['الصحة العامة']
    assert health_saved == pytest.approx(a['savings_by_entity_hours']['الصحة العامة'])


def test_avoided_out_of_jurisdiction_leaves_denominator():
    r = simulate(E, [Lever('na', .5)])
    assert r['avoided_decisions'] == pytest.approx(0.5 * 3994)
    assert r['hypothetical'] is True


def test_invalid_lever_rejected():
    with pytest.raises(ValueError):
        Lever('sql', .2)
    with pytest.raises(ValueError):
        Lever('all', 1.5)
