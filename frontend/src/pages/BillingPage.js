import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import axios from 'axios';
import { Check, Crown, Loader2, Sparkles, Rocket, Infinity as InfinityIcon } from 'lucide-react';
import Layout from '../components/Layout';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const BillingPage = () => {
  const { t } = useTranslation();
  const [status, setStatus] = useState(null);
  const [yearly, setYearly] = useState(false);
  const [subscribing, setSubscribing] = useState(null);
  const [banner, setBanner] = useState(null);

  const fetchStatus = async () => {
    try {
      const res = await axios.get(`${API}/billing/status`, { withCredentials: true });
      setStatus(res.data);
    } catch (error) {
      console.error('Failed to fetch billing status:', error);
    }
  };

  useEffect(() => {
    fetchStatus();
  }, []);

  const handleSubscribe = async (planKey) => {
    setSubscribing(planKey);
    setBanner(null);
    try {
      const res = await axios.post(
        `${API}/billing/subscribe`,
        { plan_key: planKey, origin_url: window.location.origin },
        { withCredentials: true }
      );
      window.location.href = res.data.approve_url;
    } catch (error) {
      console.error('Subscribe failed:', error);
      setBanner(t('payments.failed'));
      setSubscribing(null);
    }
  };

  const handleCancel = async () => {
    if (!window.confirm(t('billing.confirmCancel'))) return;
    try {
      await axios.post(`${API}/billing/cancel`, {}, { withCredentials: true });
      fetchStatus();
    } catch (error) {
      setBanner(t('error'));
    }
  };

  const planCards = [
    {
      tier: 'pro',
      icon: Sparkles,
      key: yearly ? 'pro_yearly' : 'pro_monthly',
      price: yearly ? 490 : 49,
      features: [t('billing.proFeat1'), t('billing.proFeat2'), t('billing.proFeat3')],
      highlight: false
    },
    {
      tier: 'business',
      icon: Rocket,
      key: yearly ? 'business_yearly' : 'business_monthly',
      price: yearly ? 990 : 99,
      features: [t('billing.busFeat1'), t('billing.busFeat2'), t('billing.busFeat3')],
      highlight: true
    },
    {
      tier: 'lifetime',
      icon: InfinityIcon,
      key: 'lifetime',
      price: 3500,
      features: [t('billing.lifeFeat1'), t('billing.lifeFeat2'), t('billing.lifeFeat3')],
      highlight: false
    }
  ];

  const tierName = (tier) => t(`billing.${tier}`);
  const isOwner = status?.is_owner;
  const currentPlan = status?.plan;

  return (
    <Layout>
      <div className="space-y-6" data-testid="billing-page">
        <h1 className="text-3xl font-bold text-gray-900">{t('billing.title')}</h1>

        {banner && (
          <div className="px-4 py-3 rounded-lg text-sm font-medium bg-red-50 border border-red-200 text-red-800" data-testid="billing-banner">
            {banner}
          </div>
        )}

        {/* Current status */}
        {status && (
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5 flex flex-wrap items-center justify-between gap-4" data-testid="billing-status-card">
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
                <Crown className="w-6 h-6" />
              </div>
              <div>
                <p className="text-sm text-gray-500">{t('billing.currentPlan')}</p>
                <p className="text-xl font-bold text-gray-900" data-testid="billing-current-plan">
                  {currentPlan === 'trial' ? t('billing.trial') : tierName(currentPlan)}
                </p>
              </div>
            </div>
            <div className="text-sm">
              {currentPlan === 'trial' && status.is_active && (
                <span className="px-3 py-1.5 rounded-full bg-amber-100 text-amber-800 font-medium" data-testid="trial-days-left">
                  {t('billing.trialDaysLeft', { days: status.trial_days_left })}
                </span>
              )}
              {currentPlan === 'trial' && !status.is_active && (
                <span className="px-3 py-1.5 rounded-full bg-red-100 text-red-800 font-medium" data-testid="trial-expired">
                  {t('billing.trialExpired')}
                </span>
              )}
              {(currentPlan === 'pro' || currentPlan === 'business') && isOwner && (
                <button
                  onClick={handleCancel}
                  className="text-red-600 hover:text-red-800 underline"
                  data-testid="cancel-subscription-button"
                >
                  {t('billing.cancel')}
                </button>
              )}
              {currentPlan === 'lifetime' && (
                <span className="px-3 py-1.5 rounded-full bg-green-100 text-green-800 font-medium">
                  {t('billing.active')} ∞
                </span>
              )}
            </div>
          </div>
        )}

        {!isOwner && status && (
          <div className="px-4 py-3 rounded-lg text-sm bg-blue-50 border border-blue-200 text-blue-800">
            {t('billing.ownerOnly')}
          </div>
        )}

        {/* Monthly / Yearly toggle */}
        <div className="flex items-center justify-center gap-3">
          <span className={`text-sm font-medium ${!yearly ? 'text-purple-700' : 'text-gray-500'}`}>{t('billing.monthly')}</span>
          <button
            onClick={() => setYearly(!yearly)}
            className={`relative w-12 h-6 rounded-full transition-colors ${yearly ? 'bg-purple-600' : 'bg-gray-300'}`}
            data-testid="billing-interval-toggle"
          >
            <span className={`absolute top-0.5 w-5 h-5 bg-white rounded-full transition-all ${yearly ? 'start-6' : 'start-0.5'}`} />
          </button>
          <span className={`text-sm font-medium ${yearly ? 'text-purple-700' : 'text-gray-500'}`}>
            {t('billing.yearly')} <span className="text-green-600">({t('billing.yearlyDiscount')})</span>
          </span>
        </div>

        {/* Plans */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {planCards.map((plan) => (
            <div
              key={plan.tier}
              className={`bg-white rounded-2xl border p-6 flex flex-col ${plan.highlight ? 'border-purple-500 shadow-lg ring-2 ring-purple-200' : 'border-gray-200 shadow-sm'}`}
              data-testid={`plan-card-${plan.tier}`}
            >
              {plan.highlight && (
                <span className="self-start px-3 py-1 rounded-full bg-purple-100 text-purple-700 text-xs font-bold mb-3">
                  {t('billing.popular')}
                </span>
              )}
              <div className="flex items-center gap-2 mb-2">
                <plan.icon className="w-5 h-5 text-purple-600" />
                <h3 className="text-xl font-bold text-gray-900">{tierName(plan.tier)}</h3>
              </div>
              <div className="mb-4">
                <span className="text-4xl font-bold text-gray-900">₪{plan.price.toLocaleString()}</span>
                <span className="text-gray-500 text-sm">
                  {plan.tier === 'lifetime' ? ` ${t('billing.oneTime')}` : yearly ? ` / ${t('billing.yearly')}` : ` / ${t('billing.monthly')}`}
                </span>
              </div>
              <ul className="space-y-2 mb-6 flex-1">
                {plan.features.map((feat, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm text-gray-600">
                    <Check className="w-4 h-4 text-green-500 mt-0.5 shrink-0" />
                    {feat}
                  </li>
                ))}
              </ul>
              <button
                onClick={() => handleSubscribe(plan.key)}
                disabled={!isOwner || subscribing !== null || currentPlan === plan.tier || currentPlan === 'lifetime'}
                className={`w-full flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg font-semibold transition-colors disabled:opacity-50 ${plan.highlight ? 'bg-purple-600 hover:bg-purple-700 text-white' : 'bg-gray-900 hover:bg-gray-800 text-white'}`}
                data-testid={`subscribe-${plan.key}`}
              >
                {subscribing === plan.key ? (
                  <Loader2 className="w-5 h-5 animate-spin" />
                ) : currentPlan === plan.tier ? (
                  t('billing.currentPlanBtn')
                ) : (
                  t('billing.subscribe')
                )}
              </button>
            </div>
          ))}
        </div>

        <p className="text-xs text-gray-400 text-center">{t('billing.secureNote')}</p>
      </div>
    </Layout>
  );
};

export default BillingPage;
