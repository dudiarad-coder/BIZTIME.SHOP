import React from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Briefcase, Users, FileText, BarChart3, Globe } from 'lucide-react';

const LandingPage = () => {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const isRTL = i18n.language === 'he';

  const toggleLanguage = () => {
    i18n.changeLanguage(i18n.language === 'he' ? 'en' : 'he');
  };

  return (
    <div className={`min-h-screen bg-gradient-to-br from-slate-900 via-purple-900 to-slate-900 ${isRTL ? 'rtl' : 'ltr'}`}>
      {/* Header */}
      <header className="container mx-auto px-4 py-6">
        <div className="flex justify-between items-center">
          <div className="text-white">
            <h1 className="text-3xl font-bold">{t('appTitle')}</h1>
            <p className="text-sm text-purple-200">{t('appSubtitle')}</p>
          </div>
          <div className="flex gap-4">
            <button
              onClick={toggleLanguage}
              className="flex items-center gap-2 px-4 py-2 bg-white/10 hover:bg-white/20 text-white rounded-lg transition-colors"
              data-testid="language-toggle"
            >
              <Globe className="w-4 h-4" />
              {i18n.language === 'he' ? 'English' : 'עברית'}
            </button>
            <button
              onClick={() => navigate('/login')}
              className="px-6 py-2 bg-white text-purple-900 font-semibold rounded-lg hover:bg-purple-50 transition-colors"
              data-testid="landing-login-button"
            >
              {t('login')}
            </button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="container mx-auto px-4 py-20 text-center">
        <h2 className="text-5xl md:text-6xl font-bold text-white mb-6">
          {t('hero.title')}
        </h2>
        <p className="text-xl text-purple-200 mb-10 max-w-2xl mx-auto">
          {t('hero.subtitle')}
        </p>
        <button
          onClick={() => navigate('/register')}
          className="px-8 py-4 bg-purple-500 hover:bg-purple-600 text-white text-lg font-semibold rounded-lg transition-colors shadow-lg hover:shadow-xl"
          data-testid="landing-cta-button"
        >
          {t('hero.cta')}
        </button>
      </section>

      {/* Features Section */}
      <section className="container mx-auto px-4 py-20">
        <h3 className="text-3xl font-bold text-white text-center mb-16">
          {t('features.title')}
        </h3>
        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-8">
          {[
            { icon: Briefcase, title: t('features.projects'), desc: t('features.projects.desc') },
            { icon: Users, title: t('features.clients'), desc: t('features.clients.desc') },
            { icon: FileText, title: t('features.invoices'), desc: t('features.invoices.desc') },
            { icon: BarChart3, title: t('features.analytics'), desc: t('features.analytics.desc') }
          ].map((feature, idx) => (
            <div
              key={idx}
              className="bg-white/10 backdrop-blur-lg rounded-xl p-6 hover:bg-white/20 transition-colors"
            >
              <feature.icon className="w-12 h-12 text-purple-300 mb-4" />
              <h4 className="text-xl font-semibold text-white mb-2">{feature.title}</h4>
              <p className="text-purple-200">{feature.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="container mx-auto px-4 py-8 text-center text-purple-300">
        <p>© 2025 {t('appTitle')} - {t('appSubtitle')}</p>
      </footer>
    </div>
  );
};

export default LandingPage;