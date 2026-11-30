"""المصادقة والتفويض.

AUTH_MODE:
- oidc   : التحقق من رمز JWT صادر عن مزوّد الدخول الموحّد الحكومي (التوقيع عبر JWKS، المُصدِر، الجمهور، الصلاحية).
- header : هوية يمررها وكيل عكسي موثوق (مثل oauth2-proxy) عبر ترويسات X-Auth-*؛ تُقبل فقط من عناوين TRUSTED_PROXIES.
- dev    : للتطوير المحلي فقط؛ يُرفض تلقائياً عندما APP_ENV=production.

الأدوار:
- EXEC_ROLE     : القيادات التنفيذية — الملخص العام وكل الجهات.
- APPROVER_ROLE : اعتماد التوجيهات التنفيذية.
- ENTITY_ROLE   : ممثل جهة — بيانات جهاته فقط (claim: oga_entities = رموز الجهات).
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional

from fastapi import Depends, HTTPException, Request

from .config import Settings, get_settings
from .data import CODEE, ENTS


@dataclass
class User:
    sub: str
    name: str
    roles: List[str] = field(default_factory=list)
    entities: List[str] = field(default_factory=list)  # أسماء الجهات (عربية)

    def is_exec(self, s: Settings) -> bool:
        return s.exec_role in self.roles

    def can_approve(self, s: Settings) -> bool:
        return s.approver_role in self.roles or self.is_exec(s)

    def allowed(self, s: Settings) -> Optional[List[str]]:
        """None = كل الجهات (تنفيذي)؛ قائمة = الجهات المسموح بها فقط."""
        return None if self.is_exec(s) else list(self.entities)

    def public(self, s: Settings) -> dict:
        from .data import ECODE
        return {'name': self.name, 'role': 'executive' if self.is_exec(s) else ('entity' if self.entities else 'none'),
                'entities': [ECODE[e] for e in self.entities], 'can_approve': self.can_approve(s)}


_jwk_client = None


def _from_oidc(token: str, s: Settings) -> User:
    import jwt
    global _jwk_client
    if _jwk_client is None:
        _jwk_client = jwt.PyJWKClient(s.oidc_jwks_url, cache_keys=True)
    key = _jwk_client.get_signing_key_from_jwt(token).key
    claims = jwt.decode(token, key, algorithms=['RS256', 'ES256'], audience=s.oidc_audience, issuer=s.oidc_issuer,
                        options={'require': ['exp', 'iss', 'aud', 'sub']})
    return _user_from_claims(claims, s)


def _user_from_claims(claims: dict, s: Settings) -> User:
    roles = claims.get(s.oidc_role_claim) or []
    roles = roles.split(',') if isinstance(roles, str) else list(roles)
    ents = claims.get(s.oidc_entity_claim) or []
    ents = ents.split(',') if isinstance(ents, str) else list(ents)
    ents = [CODEE[c.strip()] for c in ents if c.strip() in CODEE]
    return User(sub=str(claims['sub']), name=str(claims.get('name') or claims.get('preferred_username') or claims['sub']),
                roles=[r.strip() for r in roles if r.strip()], entities=ents)


def current_user(request: Request, s: Settings = Depends(get_settings)) -> User:
    mode = s.auth_mode
    if mode == 'dev':
        if s.env == 'production':
            raise HTTPException(500, 'dev auth is not allowed in production')
        role = request.headers.get('X-Dev-Role', 'exec')
        if role == 'exec':
            return User('dev-exec', 'مستخدم تنفيذي (تطوير)', [s.exec_role, s.approver_role], [])
        if role in CODEE:
            return User(f'dev-{role}', f'مستخدم {CODEE[role]} (تطوير)', [s.entity_role], [CODEE[role]])
        raise HTTPException(401, 'unauthenticated')
    if mode == 'header':
        client = request.client.host if request.client else ''
        if client not in s.trusted_proxies:
            raise HTTPException(401, 'untrusted proxy')
        sub = request.headers.get('X-Auth-User')
        if not sub:
            raise HTTPException(401, 'unauthenticated')
        claims = {'sub': sub, 'name': request.headers.get('X-Auth-Name', sub),
                  s.oidc_role_claim: request.headers.get('X-Auth-Roles', ''),
                  s.oidc_entity_claim: request.headers.get('X-Auth-Entities', '')}
        return _user_from_claims(claims, s)
    if mode == 'oidc':
        h = request.headers.get('Authorization', '')
        if not h.startswith('Bearer '):
            raise HTTPException(401, 'unauthenticated')
        try:
            return _from_oidc(h[7:], s)
        except Exception:
            raise HTTPException(401, 'invalid token')
    raise HTTPException(500, 'unknown AUTH_MODE')


def require_exec(u: User = Depends(current_user), s: Settings = Depends(get_settings)) -> User:
    if not u.is_exec(s):
        raise HTTPException(403, 'executive role required')
    return u


def require_entity_access(entity: str, u: User, s: Settings) -> None:
    if entity not in ENTS:
        raise HTTPException(404, 'unknown entity')
    allowed = u.allowed(s)
    if allowed is not None and entity not in allowed:
        raise HTTPException(403, 'not authorized for this entity')
