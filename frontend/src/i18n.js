import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

const resources = {
  he: {
    translation: {
      // Navigation
      "dashboard": "לוח בקרה",
      "projects": "פרויקטים",
      "clients": "לקוחות",
      "invoices": "חשבוניות",
      "settings": "הגדרות",
      "logout": "התנתק",
      
      // Auth
      "login": "התחבר",
      "register": "הרשם",
      "email": "אימייל",
      "password": "סיסמה",
      "name": "שם",
      "loginWithGoogle": "התחבר עם Google",
      "dontHaveAccount": "אין לך חשבון?",
      "alreadyHaveAccount": "כבר יש לך חשבון?",
      "signUp": "הירשם",
      "signIn": "היכנס",
      
      // Landing Page
      "appTitle": "BizTime",
      "appSubtitle": "ניהול משאבים וזמן לעסקים",
      "hero.title": "נהל את העסק שלך בחכמה",
      "hero.subtitle": "פלטפורמה מקצועית לניהול פרויקטים, לקוחות וחשבוניות",
      "hero.cta": "התחל עכשיו",
      "features.title": "כל מה שאתה צריך במקום אחד",
      "features.projects": "ניהול פרויקטים",
      "features.projects.desc": "עקוב אחר התקדמות, תקציב וזמנים",
      "features.clients": "ניהול לקוחות",
      "features.clients.desc": "שמור את כל פרטי הלקוחות במקום אחד",
      "features.invoices": "חשבוניות חכמות",
      "features.invoices.desc": "צור ושלח חשבוניות מקצועיות בקלות",
      "features.analytics": "אנליטיקה ודוחות",
      "features.analytics.desc": "הבן את הביצועים העסקיים שלך",
      
      // Dashboard
      "dashboard.welcome": "שלום",
      "dashboard.totalProjects": "סה\"כ פרויקטים",
      "dashboard.activeProjects": "פרויקטים פעילים",
      "dashboard.totalClients": "סה\"כ לקוחות",
      "dashboard.totalRevenue": "הכנסות כוללות",
      "dashboard.pendingRevenue": "הכנסות ממתינות",
      "dashboard.recentProjects": "פרויקטים אחרונים",
      "dashboard.recentInvoices": "חשבוניות אחרונות",
      "dashboard.totalInvoices": "סה\"כ חשבוניות",
      
      // Projects
      "projects.title": "הפרויקטים שלי",
      "projects.new": "פרויקט חדש",
      "projects.name": "שם הפרויקט",
      "projects.client": "לקוח",
      "projects.status": "סטטוס",
      "projects.budget": "תקציב",
      "projects.spent": "הוצא",
      "projects.deadline": "מועד אחרון",
      "projects.description": "תיאור",
      "projects.active": "פעיל",
      "projects.completed": "הושלם",
      "projects.onHold": "בהמתנה",
      
      // Clients
      "clients.title": "הלקוחות שלי",
      "clients.new": "לקוח חדש",
      "clients.name": "שם הלקוח",
      "clients.email": "אימייל",
      "clients.phone": "טלפון",
      "clients.company": "חברה",
      "clients.address": "כתובת",
      
      // Invoices
      "invoices.title": "החשבוניות שלי",
      "invoices.new": "חשבונית חדשה",
      "invoices.number": "מספר חשבונית",
      "invoices.amount": "סכום",
      "invoices.status": "סטטוס",
      "invoices.issueDate": "תאריך הנפקה",
      "invoices.dueDate": "תאריך תשלום",
      "invoices.draft": "טיוטה",
      "invoices.sent": "נשלחה",
      "invoices.paid": "שולמה",
      "invoices.overdue": "באיחור",
      "invoices.downloadPdf": "הורד PDF",
      
      // Payments
      "payments": "תשלומים",
      "payments.title": "היסטוריית תשלומים",
      "payments.date": "תאריך",
      "payments.invoice": "חשבונית",
      "payments.mode": "אמצעי תשלום",
      "payments.status": "סטטוס",
      "payments.completed": "הושלם",
      "payments.pending": "ממתין",
      "payments.demo": "הדגמה",
      "payments.totalReceived": "סה\"כ התקבל",
      "payments.completedCount": "תשלומים שהושלמו",
      "payments.pendingCount": "תשלומים ממתינים",
      "payments.noTransactions": "אין תשלומים להצגה עדיין",
      "payments.pay": "שלם",
      "payments.payment": "תשלום חשבונית",
      "payments.payWithPaypal": "שלם עם PayPal",
      "payments.totalAmount": "סכום לתשלום",
      "payments.demoNotice": "מצב הדגמה: התשלום יסומן כשולם ללא חיוב אמיתי. חבר מפתחות PayPal בהגדרות המערכת כדי לקבל תשלומים אמיתיים.",
      "payments.processing": "מעבד תשלום...",
      "payments.success": "התשלום בוצע בהצלחה!",
      "payments.failed": "התשלום נכשל. אנא נסה שוב.",
      "payments.invoiceMarkedPaid": "החשבונית סומנה כשולמה",
      "payments.backToInvoices": "חזרה לחשבוניות",
      
      // Common
      "actions": "פעולות",
      "save": "שמור",
      "cancel": "בטל",
      "delete": "מחק",
      "edit": "ערוך",
      "view": "צפה",
      "create": "צור",
      "update": "עדכן",
      "search": "חפש",
      "loading": "טוען...",
      "noData": "אין נתונים להצגה",
      "error": "שגיאה",
      "success": "הצלחה"
    }
  },
  en: {
    translation: {
      // Navigation
      "dashboard": "Dashboard",
      "projects": "Projects",
      "clients": "Clients",
      "invoices": "Invoices",
      "settings": "Settings",
      "logout": "Logout",
      
      // Auth
      "login": "Login",
      "register": "Register",
      "email": "Email",
      "password": "Password",
      "name": "Name",
      "loginWithGoogle": "Login with Google",
      "dontHaveAccount": "Don't have an account?",
      "alreadyHaveAccount": "Already have an account?",
      "signUp": "Sign Up",
      "signIn": "Sign In",
      
      // Landing Page
      "appTitle": "BizTime",
      "appSubtitle": "Resource & Time Management for Business",
      "hero.title": "Manage Your Business Smartly",
      "hero.subtitle": "Professional platform for managing projects, clients and invoices",
      "hero.cta": "Get Started",
      "features.title": "Everything You Need in One Place",
      "features.projects": "Project Management",
      "features.projects.desc": "Track progress, budget and timelines",
      "features.clients": "Client Management",
      "features.clients.desc": "Keep all client details in one place",
      "features.invoices": "Smart Invoicing",
      "features.invoices.desc": "Create and send professional invoices easily",
      "features.analytics": "Analytics & Reports",
      "features.analytics.desc": "Understand your business performance",
      
      // Dashboard
      "dashboard.welcome": "Welcome",
      "dashboard.totalProjects": "Total Projects",
      "dashboard.activeProjects": "Active Projects",
      "dashboard.totalClients": "Total Clients",
      "dashboard.totalRevenue": "Total Revenue",
      "dashboard.pendingRevenue": "Pending Revenue",
      "dashboard.recentProjects": "Recent Projects",
      "dashboard.recentInvoices": "Recent Invoices",
      "dashboard.totalInvoices": "Total Invoices",
      
      // Projects
      "projects.title": "My Projects",
      "projects.new": "New Project",
      "projects.name": "Project Name",
      "projects.client": "Client",
      "projects.status": "Status",
      "projects.budget": "Budget",
      "projects.spent": "Spent",
      "projects.deadline": "Deadline",
      "projects.description": "Description",
      "projects.active": "Active",
      "projects.completed": "Completed",
      "projects.onHold": "On Hold",
      
      // Clients
      "clients.title": "My Clients",
      "clients.new": "New Client",
      "clients.name": "Client Name",
      "clients.email": "Email",
      "clients.phone": "Phone",
      "clients.company": "Company",
      "clients.address": "Address",
      
      // Invoices
      "invoices.title": "My Invoices",
      "invoices.new": "New Invoice",
      "invoices.number": "Invoice Number",
      "invoices.amount": "Amount",
      "invoices.status": "Status",
      "invoices.issueDate": "Issue Date",
      "invoices.dueDate": "Due Date",
      "invoices.draft": "Draft",
      "invoices.sent": "Sent",
      "invoices.paid": "Paid",
      "invoices.overdue": "Overdue",
      "invoices.downloadPdf": "Download PDF",
      
      // Payments
      "payments": "Payments",
      "payments.title": "Payment History",
      "payments.date": "Date",
      "payments.invoice": "Invoice",
      "payments.mode": "Method",
      "payments.status": "Status",
      "payments.completed": "Completed",
      "payments.pending": "Pending",
      "payments.demo": "Demo",
      "payments.totalReceived": "Total Received",
      "payments.completedCount": "Completed Payments",
      "payments.pendingCount": "Pending Payments",
      "payments.noTransactions": "No payments to display yet",
      "payments.pay": "Pay",
      "payments.payment": "Invoice Payment",
      "payments.payWithPaypal": "Pay with PayPal",
      "payments.totalAmount": "Total Amount",
      "payments.demoNotice": "Demo mode: the payment will be marked as paid without a real charge. Connect PayPal API keys to accept real payments.",
      "payments.processing": "Processing payment...",
      "payments.success": "Payment completed successfully!",
      "payments.failed": "Payment failed. Please try again.",
      "payments.invoiceMarkedPaid": "The invoice has been marked as paid",
      "payments.backToInvoices": "Back to Invoices",
      
      // Common
      "actions": "Actions",
      "save": "Save",
      "cancel": "Cancel",
      "delete": "Delete",
      "edit": "Edit",
      "view": "View",
      "create": "Create",
      "update": "Update",
      "search": "Search",
      "loading": "Loading...",
      "noData": "No data to display",
      "error": "Error",
      "success": "Success"
    }
  }
};

i18n
  .use(initReactI18next)
  .init({
    resources,
    lng: 'he', // default language
    fallbackLng: 'en',
    interpolation: {
      escapeValue: false
    }
  });

export default i18n;