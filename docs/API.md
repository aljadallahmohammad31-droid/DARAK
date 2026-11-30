# واجهات الخادم
المواصفة الكاملة في `openapi.json`. توثيق تفاعلي على `/api/docs` في غير الإنتاج.

| الطريقة | المسار | الدور | الوصف |
|---|---|---|---|
| GET | /api/health | — | حالة الخدمة وإصدار البيانات |
| GET | /api/me | مستخدم | الهوية والدور والجهات المسموح بها |
| GET | /api/meta | مستخدم | الفترة وتاريخ النشر والمصدر |
| GET | /api/semantic | مستخدم | الطبقة الدلالية |
| GET | /api/kpis | تنفيذي | المؤشرات العامة الرسمية |
| GET | /api/entities | مستخدم | الجهات المسموح بها فقط |
| GET | /api/entities/{code} | جهة/تنفيذي | بطاقة جهة وإداراتها والمرجع العام |
| GET | /api/ports | تنفيذي | أداء المنافذ |
| POST | /api/simulate | مستخدم | محاكاة افتراضية (محصورة في جهة المستخدم لغير التنفيذيين) |
| POST | /api/ai/ask | مستخدم | دراك: إجابة منظّمة، مع `grounded` و`fallback` و`trace_id` |
| GET | /api/dataset/{file}.js | مستخدم | ملف البيانات مقيّداً بالصلاحية |
| GET/POST | /api/actions | مستخدم | سجل التوجيهات (القراءة حسب الجهة) |
| PATCH | /api/actions/{id} | معتمِد | الاعتماد والتعيين والحالة. الملاحظات والأثر الفعلي متاحة لمستخدم الجهة |
| GET | /api/actions/{id}/audit ، /api/audit | تنفيذي | سجل التدقيق |
| POST | /api/admin/retention | تنفيذي | تطبيق سياسة الاحتفاظ |

## صيغة إجابة دراك
```json
{"title":"…","answer":"…","evidence":[{"label":"نصيب الزمن","value":"33.7%"}],"source":"…","period":"أكتوبر 2026",
 "assumptions":[],"limitations":[],"actions":[],"nav":{"l":"بطاقة المنفذ","a":"port:3"},"grounded":true,"fallback":false,"trace_id":"…"}
```
