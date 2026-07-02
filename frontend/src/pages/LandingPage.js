import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { LanguageSelector } from '../components/LanguageSelector';
import { Briefcase, Users, FileText, BarChart3, Check, Sparkles, Rocket, Infinity as InfinityIcon } from 'lucide-react';

const LandingPage = () => {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const [yearly, setYearly] = useState(false);
  const isRTL = i18n.language === 'he';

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
            <LanguageSelector variant="dark" />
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

      {/* Pricing Section */}
      <section className="container mx-auto px-4 py-20" data-testid="landing-pricing-section">
        <h3 className="text-3xl font-bold text-white text-center mb-3">
          {t('landing.pricingTitle')}
        </h3>
        <p className="text-purple-200 text-center mb-10">{t('landing.pricingSubtitle')}</p>

        <div className="flex items-center justify-center gap-3 mb-12">
          <span className={`text-sm font-medium ${!yearly ? 'text-white' : 'text-purple-300'}`}>{t('billing.monthly')}</span>
          <button
            onClick={() => setYearly(!yearly)}
            className={`relative w-12 h-6 rounded-full transition-colors ${yearly ? 'bg-purple-500' : 'bg-white/20'}`}
            data-testid="landing-interval-toggle"
          >
            <span className={`absolute top-0.5 w-5 h-5 bg-white rounded-full transition-all ${yearly ? 'start-6' : 'start-0.5'}`} />
          </button>
          <span className={`text-sm font-medium ${yearly ? 'text-white' : 'text-purple-300'}`}>
            {t('billing.yearly')} <span className="text-green-400">({t('billing.yearlyDiscount')})</span>
          </span>
        </div>

        <div className="grid md:grid-cols-3 gap-8 max-w-5xl mx-auto">
          {[
            {
              tier: 'pro', icon: Sparkles, price: yearly ? 490 : 49, highlight: false,
              features: [t('billing.proFeat1'), t('billing.proFeat2'), t('billing.proFeat3')]
            },
            {
              tier: 'business', icon: Rocket, price: yearly ? 990 : 99, highlight: true,
              features: [t('billing.busFeat1'), t('billing.busFeat2'), t('billing.busFeat3')]
            },
            {
              tier: 'lifetime', icon: InfinityIcon, price: 3500, highlight: false,
              features: [t('billing.lifeFeat1'), t('billing.lifeFeat2'), t('billing.lifeFeat3')]
            }
          ].map((plan) => (
            <div
              key={plan.tier}
              className={`rounded-2xl p-6 flex flex-col backdrop-blur-lg transition-colors ${plan.highlight ? 'bg-white text-gray-900 shadow-2xl scale-105' : 'bg-white/10 text-white hover:bg-white/15'}`}
              data-testid={`landing-plan-${plan.tier}`}
            >
              {plan.highlight && (
                <span className="self-start px-3 py-1 rounded-full bg-purple-100 text-purple-700 text-xs font-bold mb-3">
                  {t('billing.popular')}
                </span>
              )}
              <div className="flex items-center gap-2 mb-2">
                <plan.icon className={`w-5 h-5 ${plan.highlight ? 'text-purple-600' : 'text-purple-300'}`} />
                <h4 className="text-xl font-bold">{t(`billing.${plan.tier}`)}</h4>
              </div>
              <div className="mb-5">
                <span className="text-4xl font-bold">₪{plan.price.toLocaleString()}</span>
                <span className={`text-sm ${plan.highlight ? 'text-gray-500' : 'text-purple-200'}`}>
                  {plan.tier === 'lifetime' ? ` ${t('billing.oneTime')}` : yearly ? ` / ${t('billing.yearly')}` : ` / ${t('billing.monthly')}`}
                </span>
              </div>
              <ul className="space-y-2 mb-6 flex-1">
                {plan.features.map((feat, i) => (
                  <li key={i} className={`flex items-start gap-2 text-sm ${plan.highlight ? 'text-gray-600' : 'text-purple-100'}`}>
                    <Check className="w-4 h-4 text-green-400 mt-0.5 shrink-0" />
                    {feat}
                  </li>
                ))}
              </ul>
              <button
                onClick={() => navigate('/register')}
                className={`w-full px-4 py-2.5 rounded-lg font-semibold transition-colors ${plan.highlight ? 'bg-purple-600 hover:bg-purple-700 text-white' : 'bg-white/20 hover:bg-white/30 text-white'}`}
                data-testid={`landing-plan-cta-${plan.tier}`}
              >
                {t('landing.startTrial')}
              </button>
            </div>
          ))}
        </div>
        <p className="text-center text-purple-300 text-sm mt-8">{t('landing.trialNote')}</p>
      </section>

      {/* Footer */}
      <footer className="container mx-auto px-4 py-8 text-center text-purple-300">
        <p>© 2025 {t('appTitle')} - {t('appSubtitle')}</p>
      </footer>
    </div>
  );
};

export default LandingPage;