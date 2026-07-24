# BizTime - PRD (Product Requirements Document)

## Original Problem Statement
המשתמש ביקש לבנות אפליקציה רווחית. סוכם על B2B SaaS לניהול משאבים וזמן לעסקים בשם **BizTime** (ניהול משאבים וזמן לעסקים).

## User Personas
חברות, עסקים קטנים-בינוניים, קבלנים, יזמים ויועצים המנהלים פרויקטים, לקוחות וחשבוניות.

## Core Requirements (User's explicit requests)
- תמיכה רב-לשונית: עברית, אנגלית, רוסית, סינית, הינדי, תאית
- אימות מותאם (אימייל/סיסמה) + התחברויות חברתיות (Google, Facebook, Instagram, TikTok, X)
- מודולים: פרויקטים, לקוחות, חשבוניות
- אינטגרציית PayPal לקבלת תשלומים (לחשבון dudiarad@gmail.com)
- אבטחה גבוהה והגנת מידע
- שפת המשתמש: עברית (RTL כברירת מחדל)

## Tech Stack
- Frontend: React 19, Tailwind, i18next, Axios, lucide-react
- Backend: FastAPI, MongoDB (Motor async), bcrypt, WeasyPrint
- Auth: session tokens (cookie httpOnly + Bearer header), Google OAuth (Emergent-managed)

## Implemented (with dates)

### Phase 1 - MVP (June 2026, session 1)
- אימות מלא: הרשמה, התחברות, התנתקות, Google OAuth (Emergent)
- דשבורד עם סטטיסטיקות עסקיות
- CRUD מלא: פרויקטים, לקוחות, חשבוניות
- i18n עברית + אנגלית, RTL layout
- Admin seeded: admin@biztime.com / Admin123! (see /app/memory/test_credentials.md)
- תוקנו: חפיפת sidebar ב-RTL, כרטיסי סטטיסטיקה כפולים

### Phase 2 - Payments & PDF (02/07/2026, session 2)
- **אינטגרציית PayPal** (REST API v2, httpx):
  - `GET /api/payments/config` - מצב תשלום (demo/sandbox/live)
  - `POST /api/payments/paypal/create-order` - יצירת הזמנה
  - `POST /api/payments/paypal/capture-order` - לכידת תשלום (idempotent), מסמן חשבונית כשולמה
  - `GET /api/payments/transactions` - היסטוריית עסקאות
  - **מצב DEMO פעיל**: PAYPAL_CLIENT_ID/SECRET ריקים ב-backend/.env → תשלום מדומה. כשהמשתמש יספק מפתחות (sandbox או live) → זרימת PayPal אמיתית עם redirect ל-approve_url וחזרה ל-/payments/return
  - עמוד `/payments/return` (PaymentReturnPage.js) ללכידה אחרי אישור PayPal אמיתי
- **PDF לחשבוניות** (WeasyPrint + פונט FreeSans):
  - `GET /api/invoices/{id}/pdf?lang=he|en` - PDF עם עברית RTL מלאה
  - כפתור הורדה בטבלת החשבוניות
- מודל תשלום ב-UI: כפתור "שלם" לחשבוניות לא-שולמו, מודל עם פירוט + הודעת דמו
- **עמוד היסטוריית תשלומים** (`/payments`, PaymentsPage.js): כרטיסי סיכום (סה"כ התקבל, הושלמו, ממתינים) + טבלת עסקאות עם חשבונית/לקוח/סכום/אמצעי/סטטוס. פריט תפריט "תשלומים" ב-sidebar. נבדק בהצלחה עם screenshot (02/07/2026)

### Phase 4 - Team Management + Payment Links (02/07/2026, session 2)
- **ניהול צוות**: workspace concept - owner_id על משתמשי צוות; workspace_of(user) בכל שאילתות ה-CRUD (21 מקומות)
  - תפקידים: owner (מלא), manager (מלא כולל ניהול צוות), member (ללא מחיקה, ללא ניהול צוות - 403)
  - endpoints: GET/POST /api/team, PUT/DELETE /api/team/{id}; עמוד /team + nav-team
- **קישור תשלום ציבורי**: POST /api/invoices/{id}/share-link (idempotent share_token)
  - ציבורי ללא אימות: GET /api/public/pay/{token}, POST create-order/capture-order
  - עמוד /pay/:token (PublicPayPage) - לקוח משלם בלי להתחבר; כפתור העתקת קישור בטבלת חשבוניות
- **מייל**: from = שם בעל העסק, reply_to = מייל ההתחברות שלו (לבקשת המשתמש)
- המשתמש ביקש לא לחבר את הדומיין agamis.net (נשאר onboarding@resend.dev)
- נבדק: 42 בדיקות pytest עברו (backend_test.py) + screenshots

### Phase 5 - Subscriptions/Monetization (02/07/2026, session 2)
- **מודל תמחור (החלטות המשתמש)**: Pro ₪49/חודש או ₪490/שנה, Business ₪99/חודש או ₪990/שנה, לכל החיים ₪3,500 חד-פעמי; ניסיון חינם 3 ימים מוגבל ל-2 פרויקטים; מנוי מתחדש אוטומטית ב-PayPal
- Backend: PLAN_DEFS, compute_billing, require_active_plan; הרשמה חדשה = plan=trial + trial_ends_at (3 ימים)
  - endpoints: GET /api/billing/plans|status, POST /api/billing/subscribe|confirm|cancel
  - PayPal: יצירת Product+Plans אוטומטית (v1/catalogs, v1/billing/plans, cached ב-db.paypal_config); מנויים ב-v1/billing/subscriptions; לכל החיים = הזמנה חד-פעמית
  - אכיפה: 402 על יצירת פרויקט/לקוח/חשבונית כשלא פעיל; ניסיון מוגבל 2 פרויקטים; ניהול צוות דורש Business/Lifetime (Pro→402)
  - admin@biztime.com הוגדר plan=lifetime (מיגרציה)
- Frontend: עמוד /billing (3 כרטיסים + מתג חודשי/שנתי), /billing/return (confirm), באנר ניסיון ב-Layout, nav-billing, הפניה ל-/billing על 402
- i18n: ~35 מפתחות billing בכל 6 השפות
- נבדק: iteration_3.json - 57 בדיקות backend + כל זרימות ה-UI עברו 100%
- 🐛 תוקן ע"י סוכן הבדיקות: import חסר של LanguageSelector ב-RegisterPage (גרם לעמוד הרשמה ריק)

### PayPal Webhooks (02/07/2026, session 2)
- רישום webhook אוטומטי ב-startup (ensure_paypal_webhook, idempotent לפי URL; PUBLIC_BASE_URL ב-backend/.env; webhook_id נשמר ב-db.paypal_config)
- POST /api/webhooks/paypal: אימות חתימה מול verify-webhook-signature (זיוף → 400), כל אירוע נשמר ב-db.webhook_events
- אירועים: CANCELLED/SUSPENDED/EXPIRED → הדרגת המשתמש (plan=trial שפג + הסרת subscription); PAYMENT.FAILED → סימון ברכישה; ACTIVATED → הפעלת plan (גיבוי ל-confirm שהוחמץ)
- נבדק E2E עם סימולטור האירועים הרשמי של PayPal: אירוע CANCELLED חתום → משתמש pro הודרג אוטומטית ✅
- ⚠️ לאחר Deploy לדומיין קבוע: לעדכן PUBLIC_BASE_URL - ה-webhook יירשם מחדש אוטומטית ב-startup

### Landing Pricing Section (02/07/2026, session 2)
- מדור תמחור בדף הנחיתה: 3 כרטיסים (Pro/Business/Lifetime), מתג חודשי/שנתי, Business מודגש
- CTA "התחל 3 ימים חינם" בכל כרטיס → /register; הערת "ללא כרטיס אשראי"
- i18n: landing.pricing* ב-6 שפות; נבדק בדפדפן (מחירים, toggle, ניווט CTA)

### Business Profile + Alerts Email (02/07/2026, session 2)
- עמוד הגדרות: כרטיס "פרטי העסק" - מס' עוסק/ח.פ (מופיע על ה-PDF של החשבונית, אומת ויזואלית) + אימייל ייעודי לקבלת התראות גבייה (ברירת מחדל: מייל ההתחברות; ההתראה נשלחת מהמייל העסקי המחובר)
- endpoints: GET/PUT /api/settings/business (member=403); recipients בסורק: alerts_email או מייל הבעלים
- i18n settings.business* ב-6 שפות
- 🐛 באג syntax ב-SettingsPage.js (שאריות JSX כפולות אחרי export שגרמו לקריסת קומפילציה, ואז handleBizSave חסר אחרי truncation) - תוקן ואומת: iteration_5 (backend 6/6) + אימות UI מלא (טעינה, שמירה, persist אחרי reload)
- ⚠️ לקח: עריכות מקבילות מרובות על אותו קובץ גרמו פעמיים לשחיתות קבצים (i18n.js, SettingsPage.js) - לערוך קובץ בודד ברצף

### Resend REMOVED (02/07/2026, session 2 - בקשת המשתמש)
- המשתמש ביקש להסיר את Resend כדי שחשבוניות של עסקים אחרים לא יגיעו למייל שלו
- כל שליחת מייל (חשבוניות + התראות גבייה) עוברת **אך ורק** דרך ה-SMTP העסקי שהעסק חיבר בהגדרות
- ללא מייל מחובר: שליחת חשבונית → 400 "Business email not connected" + הודעה ב-UI המפנה להגדרות (email.notConnected ב-6 שפות); סורק האיחורים מדלג בשקט (retry אוטומטי אחרי חיבור)
- הוסרו: RESEND_API_KEY ו-SENDER_EMAIL מ-.env, חבילת resend, כל הקוד הקשור. אומת ב-curl

### Phase 6 - Business Email + Collection Automation (02/07/2026, session 2)
- **גישת המשתמש**: לא שולחים תזכורות ללקוחות הקצה - שולחים התראה לבעל העסק/אחראי גבייה; העסק קובע תנאי גבייה בכרטיס הלקוח
- **כרטיס לקוח**: payment_method (bank/paypal/credit/cash/check/other) + payment_terms (immediate/eom/eom_30/eom_60/eom_90) - יצירה+עריכה+תגיות בתצוגה
- **חישוב מועד תשלום אוטומטי**: יצירת חשבונית ללא due_date → מחושב מתנאי הלקוח (שוטף=סוף חודש, +30/60/90). גם ב-frontend (מילוי אוטומטי בבחירת לקוח)
- **מייל עסקי (SMTP)**: עמוד /settings - העסק מחבר את המייל שלו (Gmail App Password / Outlook / כל SMTP); presets; "שלח מייל בדיקה"; סיסמה מוצפנת Fernet במסד (SMTP_ENC_KEY ב-.env); endpoints: GET/POST/DELETE /api/settings/email, POST /api/settings/email/test
- **send_business_email**: SMTP של העסק אם מחובר, אחרת fallback ל-Resend (reply_to לבעל העסק); שליחת חשבוניות עברה לזה
- **אוטומציית איחורים**: scheduler שעתי + POST /api/alerts/run-overdue-scan; מסמן חשבוניות שעבר מועדן כ"באיחור" + מייל התראה מעוצב לבעל העסק והמנהלים (פעם אחת לחשבונית, retry אוטומטי אם נכשל)
- נבדק: iteration_4.json - 76 בדיקות backend + כל זרימות UI, 100%. תיקונים: timeout SMTP 15s, owner.get('name'), הצפנת סיסמה (אומת E2E)
- ⚠️ התראות דרך Resend מגיעות רק ל-dudiarad@gmail.com עד שהעסק מחבר SMTP משלו

### Invoice Email via Resend (02/07/2026, session 2)- המשתמש סיפק מפתח Resend API (נשמר ב-backend/.env: RESEND_API_KEY, SENDER_EMAIL=onboarding@resend.dev)
- `POST /api/invoices/{id}/send` - שולח מייל HTML מעוצב (RTL/LTR) ללקוח עם ה-PDF מצורף; טיוטה עוברת אוטומטית ל"נשלחה"
- UI: כפתור Mail בטבלת חשבוניות (מוצג רק אם ללקוח יש מייל) + banner הצלחה/שגיאה
- תרגומי email.* בכל 6 השפות; גוף המייל בעברית/אנגלית (שפות אחרות → אנגלית)
- נבדק: מייל אמיתי נשלח ל-dudiarad@gmail.com (email_id התקבל), סטטוס draft→sent
- ⚠️ מגבלת Resend ללא דומיין מאומת: שולח מ-onboarding@resend.dev ורק לכתובת בעל החשבון. לשליחה ללקוחות אמיתיים - לאמת דומיין ב-resend.com/domains ולעדכן SENDER_EMAIL

### PayPal LIVE connected (02/07/2026, session 2)
- המשתמש סיפק מפתחות Live - אומתו מול api-m.paypal.com (200, app_id APP-5NH7181437777684Y)
- backend/.env: PAYPAL_MODE="live" + מפתחות Live. מפתחות Sandbox הוחלפו (Sandbox: Ab_SNW... נשמר בהיסטוריית הצ'אט אם צריך לחזור לבדיקות)
- אומת: config מחזיר mode=live, create-order יוצר הזמנה אמיתית עם approve_url ל-paypal.com
- תשלומים אמיתיים מגיעים לחשבון PayPal של המשתמש (dudiarad@gmail.com)

### PayPal Sandbox connected (02/07/2026, session 2)
- המשתמש סיפק מפתחות Sandbox אמיתיים - אומתו מול API של PayPal (sandbox=200, live=401)
- המפתחות נשמרו ב-backend/.env (PAYPAL_CLIENT_ID/SECRET, PAYPAL_MODE=sandbox)
- config מחזיר mode=sandbox; create-order יוצר הזמנה אמיתית עם approve_url ל-sandbox.paypal.com
- נבדק E2E מה-UI: לחיצה על "שלם" → מודל → הפניה לדף checkout אמיתי של PayPal Sandbox
- להשלמת תשלום מלא נדרש חשבון קונה sandbox (developer.paypal.com > Testing Tools > Sandbox Accounts)
- למעבר ל-live: להחליף מפתחות ל-Live ולשנות PAYPAL_MODE="live"

### Phase 3 - Multi-language (02/07/2026, session 2)- נוספו 4 שפות: רוסית (ru), סינית (zh), הינדי (hi), תאית (th) - תרגום מלא של כל המפתחות ב-i18n.js
- קומפוננטת LanguageSelector (components/LanguageSelector.js) - dropdown של 6 שפות בשמות מקוריים, משולבת ב-Layout (sidebar), Login, Register, Landing
- בחירת שפה נשמרת ב-localStorage (biztime_lang) ונטענת באתחול
- RTL רק לעברית; שאר השפות LTR אוטומטית
- PDF fallback לאנגלית עבור שפות שאינן he/en
- נבדק: כל 6 השפות אומתו בדפדפן (landing + dashboard)
- נבדק: iteration_2.json - 25/25 backend, 100% frontend

### Phase 7 - Pre-deployment Constraints + Pre-Due Reminders (24/07/2026, session 7)
- **Team size limit**: `POST /api/team` enforces max 5 users per workspace (owner + up to 4 members). 6th add returns 403.
- **3-day pre-due friendly reminder**: `run_overdue_scan()` now queries invoices with due_date exactly 3 days ahead (UTC day range) and status in [draft, sent] & `pre_due_sent != True`. Sends friendly HTML reminder (he/en) from workspace SMTP to client email, then marks `pre_due_sent: True, pre_due_sent_at: <iso>` for idempotency. New `PRE_DUE_LABELS` + `build_pre_due_reminder_html`. Scan response now includes `pre_due_sent` counter.
- **PayPal admin-only** was already enforced (line 1672-1675: is_team_member → 403). Verified.
- Tested (iteration_7.json): 10/10 pytest cases pass. Includes team limit, pre-due happy path, no-double-send idempotency, SMTP-fail retry path, admin-only PayPal, CRUD regression.
- ⚠️ Minor (P2): GET /api/invoices returns 500 on legacy docs missing `issue_date` (Pydantic strict). Consider making Invoice.issue_date Optional.

### Emergent Google Auth - verified (06/2026, session 3)
- אינטגרציית Google Sign-in (Emergent-managed) אומתה במלואה מול ה-playbook הרשמי
- תוקן redirect URL: window.location.origin + '/dashboard' (במקום /auth/callback) ב-LoginPage + RegisterPage
- Backend: POST /api/auth/google-session (החלפת session_id ב-session_token, cookie httpOnly). משתמש Google חדש מקבל trial של 3 ימים אוטומטית
- נבדק: iteration_6.json - 12/12 בדיקות Google auth + 8/8 רגרסיה אימייל/סיסמה, 100% frontend (כפתורים, redirect, dashboard עם cookie)
- /app/auth_testing.md עודכן עם playbook בדיקות עדכני

## DB Collections
- users: {user_id, email, password(bcrypt), name, picture, role, language, created_at}
- user_sessions: {user_id, session_token, expires_at}
- projects: {project_id, user_id, title, client_id, status, budget, spent, deadline}
- clients: {client_id, user_id, name, email, phone, company, address}
- invoices: {invoice_id, user_id, project_id, client_id, invoice_number, amount, currency, status(draft/sent/paid/overdue), issue_date, due_date, items, notes}
- payment_transactions: {payment_id, user_id, invoice_id, provider, mode, paypal_order_id, amount, currency, status}

## Prioritized Backlog

### P1 (production hardening)
- ביטול מנוי עם grace period עד סוף תקופת החיוב (כרגע ביטול = חסימה מיידית)
- ניקוי רשומות app_purchases ישנות בסטטוס created (>24h)
- אימות דומיין ב-Resend (המשתמש דחה בינתיים - agamis.net לא מאומת, מוגבל למייל בעל החשבון)
- אימות שתוכנית ILS ב-PayPal live עוברת אישור אמיתי (בדיקת קצה עם תשלום קטן)

### P2
- התחברויות חברתיות נוספות: Facebook, Instagram, TikTok, X
- שיפורי אוטומציית גבייה: מעקב סטטוס התראה פר-נמען, אינדקס due_date לביצועים, UTC math ב-computeDueDate בפרונט

### P3
- דוחות ואנליטיקה מתקדמים

### Refactoring (tech debt)
- server.py כ-1800 שורות - לפצל ל-routes/ (auth, projects, clients, invoices, payments, billing, team) + models/
- CORS_ORIGINS="*" + allow_credentials=True - להגדיר origin מפורש לפני deployment
- origin_url מגיע מהלקוח ב-create-order/subscribe - להעביר ל-env בפרודקשן

## Known Notes
- PayPal במצב LIVE - כסף אמיתי! אין לאשר checkout בבדיקות
- Resend הוסר לחלוטין (בקשת המשתמש) - מיילים רק דרך SMTP עסקי מחובר
- אזהרת hydration של <span> בתוך <option> - instrumentation של הסביבה, לא באג באפליקציה

