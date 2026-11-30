"""سجل التوجيهات: اعتماد بشري وسجل تدقيق غير قابل للتعديل."""
import sqlite3
import pytest
from app.store import Store


def test_lifecycle_and_audit():
    s = Store(':memory:')
    a = s.create('ai-layer', 'مراجعة قواعد الإسناد في المختبرات المركزية', 'عدم الاختصاص 71.0%', entity='المواصفات والتقييس')
    assert a['status'] == 'مقترح'
    with pytest.raises(PermissionError):
        s.update('entity-user', a['id'], {'status': 'معتمد'}, can_approve=False)
    with pytest.raises(ValueError):
        s.update('exec', a['id'], {'status': 'مكتمل'}, can_approve=True)   # لا قفز فوق الاعتماد والتنفيذ
    s.update('exec', a['id'], {'status': 'معتمد', 'due': '2026-12-31', 'owner': 'المواصفات والتقييس'}, can_approve=True)
    s.update('entity-user', a['id'], {'notes': 'بدأ الحصر'}, can_approve=False)
    log = s.audit(a['id'])
    assert [x['field'] for x in log][::-1][:2] == ['status', 'status'] and any(x['note'] == 'اعتماد بشري' for x in log)
    with pytest.raises(sqlite3.DatabaseError):
        s.db.execute("UPDATE audit SET user='x'")


def test_overdue_effective_status():
    s = Store(':memory:')
    a = s.create('exec', 'متابعة أسبوعية للقرارات المتأخرة', source='user')
    s.update('exec', a['id'], {'status': 'معتمد', 'due': '2020-01-01'}, can_approve=True)
    assert s.get(a['id'])['effective_status'] == 'متأخر'
