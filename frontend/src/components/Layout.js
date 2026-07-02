import React, { useState, useEffect } from 'react';
import { useNavigate, useLocation, Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';
import { LanguageSelector } from './LanguageSelector';
import {
  LayoutDashboard,
  Briefcase,
  Users,
  FileText,
  CreditCard,
  UsersRound,
  Crown,
  Settings,
  LogOut,
  Menu,
  X
} from 'lucide-react';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

const Layout = ({ children }) => {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const { user, logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [billing, setBilling] = useState(null);
  const isRTL = i18n.language === 'he';

  useEffect(() => {
    axios.get(`${BACKEND_URL}/api/billing/status`, { withCredentials: true })
      .then(res => setBilling(res.data))
      .catch(() => {});
  }, []);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const menuItems = [
    { icon: LayoutDashboard, label: t('dashboard'), path: '/dashboard', testId: 'nav-dashboard' },
    { icon: Briefcase, label: t('projects'), path: '/projects', testId: 'nav-projects' },
    { icon: Users, label: t('clients'), path: '/clients', testId: 'nav-clients' },
    { icon: FileText, label: t('invoices'), path: '/invoices', testId: 'nav-invoices' },
    { icon: CreditCard, label: t('payments'), path: '/payments', testId: 'nav-payments' },
    { icon: UsersRound, label: t('team'), path: '/team', testId: 'nav-team' },
    { icon: Crown, label: t('billing'), path: '/billing', testId: 'nav-billing' },
    { icon: Settings, label: t('settings'), path: '/settings', testId: 'nav-settings' }
  ];

  return (
    <div className={`min-h-screen bg-gray-50 ${isRTL ? 'rtl' : 'ltr'}`}>
      {/* Mobile Sidebar Overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed top-0 ${isRTL ? 'right-0 border-l' : 'left-0 border-r'} h-full w-64 bg-white border-gray-200 z-50 transform transition-transform lg:transform-none ${
          sidebarOpen ? 'translate-x-0' : isRTL ? 'translate-x-full lg:translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="flex flex-col h-full">
          {/* Logo */}
          <div className="p-6 border-b border-gray-200">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-2xl font-bold text-purple-600">{t('appTitle')}</h1>
                <p className="text-xs text-gray-500 mt-1">{t('appSubtitle')}</p>
              </div>
              <button
                onClick={() => setSidebarOpen(false)}
                className="lg:hidden text-gray-500 hover:text-gray-700"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
          </div>

          {/* Navigation */}
          <nav className="flex-1 p-4 space-y-1">
            {menuItems.map((item) => {
              const isActive = location.pathname === item.path;
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`flex items-center gap-3 px-4 py-3 rounded-lg transition-colors ${
                    isActive
                      ? 'bg-purple-50 text-purple-600'
                      : 'text-gray-600 hover:bg-gray-50'
                  }`}
                  data-testid={item.testId}
                >
                  <item.icon className="w-5 h-5" />
                  <span className="font-medium">{item.label}</span>
                </Link>
              );
            })}
          </nav>

          {/* User Section */}
          <div className="p-4 border-t border-gray-200">
            <div className="flex items-center gap-3 mb-3 px-4 py-2">
              {user?.picture ? (
                <img
                  src={user.picture}
                  alt={user.name}
                  className="w-10 h-10 rounded-full"
                />
              ) : (
                <div className="w-10 h-10 rounded-full bg-purple-100 flex items-center justify-center">
                  <span className="text-purple-600 font-semibold text-lg">
                    {user?.name?.charAt(0)?.toUpperCase()}
                  </span>
                </div>
              )}
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-gray-900 truncate">{user?.name}</p>
                <p className="text-xs text-gray-500 truncate">{user?.email}</p>
              </div>
            </div>
            
            <div className="mb-2">
              <LanguageSelector variant="light" />
            </div>

            <button
              onClick={handleLogout}
              className="flex items-center gap-2 w-full px-4 py-2 text-red-600 hover:bg-red-50 rounded-lg transition-colors"
              data-testid="sidebar-logout-button"
            >
              <LogOut className="w-5 h-5" />
              <span className="font-medium">{t('logout')}</span>
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className={isRTL ? 'lg:mr-64' : 'lg:ml-64'}>
        {/* Mobile Header */}
        <header className="lg:hidden bg-white border-b border-gray-200 px-4 py-3 sticky top-0 z-30">
          <div className="flex items-center justify-between">
            <button
              onClick={() => setSidebarOpen(true)}
              className="text-gray-600 hover:text-gray-900"
            >
              <Menu className="w-6 h-6" />
            </button>
            <h1 className="text-xl font-bold text-purple-600">{t('appTitle')}</h1>
            <div className="w-6"></div>
          </div>
        </header>

        {/* Page Content */}
        <main className="p-6 lg:p-8">
          {billing?.plan === 'trial' && location.pathname !== '/billing' && (
            <div
              className={`mb-6 px-4 py-3 rounded-lg text-sm font-medium flex flex-wrap items-center justify-between gap-2 ${billing.is_active ? 'bg-amber-50 border border-amber-200 text-amber-800' : 'bg-red-50 border border-red-200 text-red-800'}`}
              data-testid="trial-banner"
            >
              <span>
                {billing.is_active
                  ? t('billing.trialDaysLeft', { days: billing.trial_days_left })
                  : t('billing.trialExpired')}
              </span>
              <Link to="/billing" className="underline font-bold" data-testid="trial-banner-upgrade">
                {t('billing.upgrade')}
              </Link>
            </div>
          )}
          {children}
        </main>
      </div>
    </div>
  );
};

export default Layout;
