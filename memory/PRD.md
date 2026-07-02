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

### Invoice Email via Resend (02/07/2026, session 2)
- המשתמש סיפק מפתח Resend API (נשמר ב-backend/.env: RESEND_API_KEY, SENDER_EMAIL=onboarding@resend.dev)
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

## DB Collections
- users: {user_id, email, password(bcrypt), name, picture, role, language, created_at}
- user_sessions: {user_id, session_token, expires_at}
- projects: {project_id, user_id, title, client_id, status, budget, spent, deadline}
- clients: {client_id, user_id, name, email, phone, company, address}
- invoices: {invoice_id, user_id, project_id, client_id, invoice_number, amount, currency, status(draft/sent/paid/overdue), issue_date, due_date, items, notes}
- payment_transactions: {payment_id, user_id, invoice_id, provider, mode, paypal_order_id, amount, currency, status}

## Prioritized Backlog

### P0
- (הושלם 02/07) PayPal LIVE מחובר ופעיל - תשלומים אמיתיים לחשבון המשתמש

### P1
- אימות דומיין ב-Resend לשליחת מיילים ללקוחות אמיתיים (כרגע רק לכתובת בעל החשבון)

### P2
- התחברויות חברתיות נוספות: Facebook, Instagram, TikTok, X
- תזכורות אוטומטיות במייל לחשבוניות באיחור

### P3
- דוחות ואנליטיקה מתקדמים
- מנויים (Free/Pro/Business)
- ניהול צוות (הרשאות לפי תפקיד)

### Refactoring (tech debt)
- server.py כ-1170 שורות - לפצל ל-routes/ (auth, projects, clients, invoices, payments) + models/
- CORS_ORIGINS="*" + allow_credentials=True - להגדיר origin מפורש לפני deployment
- create_paypal_order: origin_url מגיע מהלקוח - להעביר ל-env בפרודקשן

## Known Notes
- PayPal במצב DEMO (מכוון, באישור המשתמש) עד קבלת מפתחות
- אזהרת hydration של <span> בתוך <option> - instrumentation של הסביבה, לא באג באפליקציה
