"""سجل التوجيهات التنفيذية + سجل التدقيق + سجل طلبات الذكاء الاصطناعي (SQLite؛ قابل للاستبدال بقاعدة مؤسسية).

- الذكاء الاصطناعي يقترح فقط (status = 'مقترح').
- الاعتماد والتعيين وتغيير الحالة يتطلب دور الاعتماد، وكل تغيير يُسجَّل في جدول audit غير قابل للتعديل من الواجهة.
- سياسة الاحتفاظ قابلة للضبط (AUDIT_RETENTION_DAYS، AI_LOG_RETENTION_DAYS).
"""
from __future__ import annotations
import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

STATUSES = ['مقترح', 'معتمد', 'قيد التنفيذ', 'مكتمل']
FLOW = {'مقترح': {'معتمد'}, 'معتمد': {'قيد التنفيذ'}, 'قيد التنفيذ': {'مكتمل'}, 'مكتمل': set()}
EDITABLE = {'owner', 'priority', 'due', 'notes', 'actual', 'text', 'status'}
_lock = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


class Store:
    def __init__(self, path: str):
        if path != ':memory:':
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS actions(id TEXT PRIMARY KEY, text TEXT NOT NULL, kpi TEXT, owner TEXT, entity TEXT,
          priority TEXT, due TEXT, status TEXT NOT NULL, expected TEXT, actual TEXT, notes TEXT, source TEXT, created_at TEXT, created_by TEXT);
        CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, user TEXT, action_id TEXT, op TEXT,
          field TEXT, old TEXT, new TEXT, note TEXT);
        CREATE TABLE IF NOT EXISTS ai_log(trace_id TEXT PRIMARY KEY, at TEXT, user TEXT, scope TEXT, question_hash TEXT,
          question TEXT, intent TEXT, tools TEXT, provider TEXT, grounded INTEGER, fallback INTEGER, latency_ms INTEGER);
        CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'audit is append-only'); END;
        ''')

    # ---------- التوجيهات ----------
    def _audit(self, user, aid, op, field='', old='', new='', note=''):
        self.db.execute('INSERT INTO audit(at,user,action_id,op,field,old,new,note) VALUES(?,?,?,?,?,?,?,?)',
                        (_now(), user, aid, op, field, str(old or ''), str(new or ''), note))

    def create(self, user: str, text: str, kpi: str = '', owner: str = '', entity: str = '', priority: str = 'متوسطة',
               expected: str = '', source: str = 'ai') -> dict:
        with _lock:
            n = self.db.execute('SELECT COUNT(*) FROM actions').fetchone()[0] + 1
            aid = f'DIR-{n:03d}'
            self.db.execute('INSERT INTO actions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                            (aid, text, kpi, owner, entity, priority, '', 'مقترح', expected, '', '', source, _now(), user))
            self._audit(user, aid, 'create', 'status', '', 'مقترح', 'مقترح آلي' if source == 'ai' else 'أضافه مستخدم')
            self.db.commit()
        return self.get(aid)

    def get(self, aid: str) -> Optional[dict]:
        r = self.db.execute('SELECT * FROM actions WHERE id=?', (aid,)).fetchone()
        if not r:
            return None
        d = dict(r)
        today = datetime.now(timezone.utc).date().isoformat()
        d['effective_status'] = 'متأخر' if d['due'] and d['due'] < today and d['status'] not in ('مكتمل', 'مقترح') else d['status']
        return d

    def list(self, entities=None) -> list:
        rows = [self.get(r['id']) for r in self.db.execute('SELECT id FROM actions ORDER BY id')]
        if entities is not None:
            rows = [r for r in rows if r['entity'] in entities]
        return rows

    def update(self, user: str, aid: str, changes: dict, can_approve: bool) -> dict:
        cur = self.get(aid)
        if not cur:
            raise KeyError(aid)
        bad = set(changes) - EDITABLE
        if bad:
            raise ValueError(f'fields not editable: {bad}')
        with _lock:
            for f, v in changes.items():
                if f == 'status':
                    if not can_approve:
                        raise PermissionError('approval role required')
                    if v not in FLOW[cur['status']]:
                        raise ValueError(f'invalid transition {cur["status"]} → {v}')
                if f in ('owner', 'priority', 'due', 'text') and not can_approve:
                    raise PermissionError('approval role required')
                old = cur[f if f != 'priority' else 'priority']
                if str(old or '') == str(v or ''):
                    continue
                self.db.execute(f'UPDATE actions SET {f}=? WHERE id=?', (v, aid))
                self._audit(user, aid, 'update', f, old, v, 'اعتماد بشري' if (f == 'status' and v == 'معتمد') else '')
            self.db.commit()
        return self.get(aid)

    def audit(self, aid: Optional[str] = None, limit: int = 200) -> list:
        q, p = ('SELECT * FROM audit WHERE action_id=? ORDER BY seq DESC LIMIT ?', (aid, limit)) if aid else \
               ('SELECT * FROM audit ORDER BY seq DESC LIMIT ?', (limit,))
        return [dict(r) for r in self.db.execute(q, p)]

    # ---------- سجل الذكاء الاصطناعي (تتبّع وتقليل بيانات) ----------
    def log_ai(self, trace_id, user, scope, question, intent, tools, provider, grounded, fallback, latency_ms, store_text=False):
        self.db.execute('INSERT INTO ai_log VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                        (trace_id, _now(), user, scope or '', hashlib.sha256(question.encode()).hexdigest(),
                         question if store_text else None, intent, json.dumps(tools, ensure_ascii=False), provider,
                         int(grounded), int(fallback), latency_ms))
        self.db.commit()

    def purge(self, audit_days: int, ai_days: int) -> dict:
        """تطبيق سياسة الاحتفاظ. سجل التدقيق يُحذف فقط بعد انتهاء مدة الاحتفاظ المعتمدة."""
        a = (datetime.now(timezone.utc) - timedelta(days=audit_days)).isoformat()
        b = (datetime.now(timezone.utc) - timedelta(days=ai_days)).isoformat()
        n1 = self.db.execute('DELETE FROM audit WHERE at < ?', (a,)).rowcount
        n2 = self.db.execute('DELETE FROM ai_log WHERE at < ?', (b,)).rowcount
        self.db.commit()
        return {'audit_deleted': n1, 'ai_log_deleted': n2}
