"""الصلاحيات وتقليل البيانات."""
from fastapi.testclient import TestClient
from app.main import app

c = TestClient(app)
EXEC = {'X-Dev-Role': 'exec'}
MOPH = {'X-Dev-Role': 'moph'}


def test_me_roles():
    assert c.get('/api/me', headers=EXEC).json()['role'] == 'executive'
    j = c.get('/api/me', headers=MOPH).json()
    assert j['role'] == 'entity' and j['entities'] == ['moph'] and not j['can_approve']


def test_entity_user_restricted():
    assert c.get('/api/kpis', headers=MOPH).status_code == 403
    assert c.get('/api/ports', headers=MOPH).status_code == 403
    assert c.get('/api/entities/moi', headers=MOPH).status_code == 403
    assert c.get('/api/entities/moph', headers=MOPH).status_code == 200
    assert [x['code'] for x in c.get('/api/entities', headers=MOPH).json()] == ['moph']


def test_dataset_is_filtered_for_entity_user():
    full = c.get('/api/dataset/oga-2026-10.js', headers=EXEC).text
    own = c.get('/api/dataset/oga-2026-10.js', headers=MOPH).text
    assert 'META.overall' not in full and 'META.overall' in own
    assert len(own) < len(full) * 0.7
    assert '"الداخلية"' not in own.split('META.official=')[1].split(';')[0]   # لا قيم رسمية لجهات أخرى


def test_simulation_permissions():
    assert c.post('/api/simulate', headers=MOPH, json={'levers': [{'type': 'ent', 'key': 'الداخلية', 'r': .2}]}).status_code == 403
    r = c.post('/api/simulate', headers=MOPH, json={'levers': [{'type': 'ent', 'key': 'الصحة العامة', 'r': .2}]})
    assert r.status_code == 200 and r.json()['hypothetical'] is True


def test_security_headers():
    h = c.get('/api/health').headers
    assert h['X-Frame-Options'] == 'DENY' and 'max-age' in h['Strict-Transport-Security']
