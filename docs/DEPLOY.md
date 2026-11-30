# النشر على البنية الداخلية

## 1) الواجهة
1. انسخ `site/` إلى `/srv/oga/site`.
2. انسخ `platform/deploy/config.production.js` فوق `site/config.js`.
3. **`portalUrl`:** اتركه فارغاً ليُولَّد رمز QR من عنوان الخادم الفعلي، أو اكتب الرابط الداخلي المعتمد.
4. **الخط:** ضع ملفي لوسيل المرخّصين بجانب `index.html`.
5. **الشعارات:** ضع الشعارات المعتمدة في `site/logos/`، ثم اكتب مساراتها في `config.js`.

## 2) الخادم
```bash
cd platform/backend
cp .env.example .env        # املأ القيم من خزنة الأسرار
docker compose -f ../deploy/docker-compose.yml up -d --build
curl -k https://oga.<internal-domain>/api/health
```

## 3) الوكيل العكسي والدخول الموحّد
1. **الإعداد:** استخدم `platform/deploy/nginx.conf`. هو يوفّر HTTPS، والتحقق عبر oauth2-proxy، وتوجيه `/data/*.js` إلى `/api/dataset`.
2. **تسجيل التطبيق لدى مزوّد الهوية:**
   - `redirect_uri = https://oga.<internal-domain>/oauth2/callback`
   - الأدوار: `OGA_EXECUTIVE` و`OGA_APPROVER` و`OGA_ENTITY_USER`.
   - claim باسم `oga_entities`.

## 4) نشر شهر جديد
1. أنشئ `data/oga-YYYY-MM.js` بالبنية الموثّقة في `DATA_MODEL.md`، مع `META.official` للشهر الجديد.
2. حدّث سطر التحميل في `index.html`، و`DATA_FILE` في `.env`، و`data/manifest.json`.
3. **النتيجة:** الواجهات المفتوحة تُظهر تنبيه «صدرت مجموعة بيانات جديدة» تلقائياً.
4. **مع SAP HANA:** اجعل `DATA_SOURCE=hana`. يقرأ الخادم الفترة من طرق العرض المعتمدة، ويبقى بقية المسار كما هو.

## 5) التحقق بعد النشر
1. شغّل الاختبارات: `cd platform/backend && python -m pytest`.
2. امسح رمز QR من هاتف iOS وآخر Android على الرابط الفعلي.
   - هذا لم يُنفَّذ في المعاينة لعدم وجود رابط إنتاج.
3. سجّل الدخول بحساب جهة، وتأكد من:
   - أن ملف البيانات المحمّل لا يحتوي إلا على صفوف تلك الجهة.
   - أن `/api/kpis` يعيد 403.
4. عطّل مزوّد الذكاء الاصطناعي، وتأكد من:
   - أن الواجهات ما زالت تعمل.
   - أن دراك يعرض الإجابات الحتمية ويوضح ذلك.
