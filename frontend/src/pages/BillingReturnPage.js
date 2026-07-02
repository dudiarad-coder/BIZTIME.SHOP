import React, { useEffect, useState, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate, useSearchParams } from 'react-router-dom';
import axios from 'axios';
import { CheckCircle, XCircle, Loader2 } from 'lucide-react';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export default function BillingReturnPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [status, setStatus] = useState('processing');
  const confirmed = useRef(false);

  useEffect(() => {
    if (confirmed.current) return;
    confirmed.current = true;

    const type = searchParams.get('type');
    const subscriptionId = searchParams.get('subscription_id');
    const orderId = searchParams.get('token');

    const payload = type === 'lifetime' ? { order_id: orderId } : { subscription_id: subscriptionId };
    if (!payload.order_id && !payload.subscription_id) {
      setStatus('error');
      return;
    }

    axios.post(`${API}/billing/confirm`, payload, { withCredentials: true })
      .then(res => setStatus(res.data.status === 'active' ? 'success' : 'error'))
      .catch(() => setStatus('error'));
  }, [searchParams]);

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4" data-testid="billing-return-page">
      <div className="bg-white rounded-xl shadow-lg p-8 max-w-md w-full text-center">
        {status === 'processing' && (
          <>
            <Loader2 className="w-16 h-16 text-purple-600 animate-spin mx-auto mb-4" />
            <h1 className="text-2xl font-bold text-gray-900">{t('payments.processing')}</h1>
          </>
        )}
        {status === 'success' && (
          <>
            <CheckCircle className="w-16 h-16 text-green-500 mx-auto mb-4" />
            <h1 className="text-2xl font-bold text-gray-900 mb-2" data-testid="billing-return-success">{t('billing.activated')}</h1>
            <p className="text-gray-600 mb-6">{t('billing.activatedNote')}</p>
          </>
        )}
        {status === 'error' && (
          <>
            <XCircle className="w-16 h-16 text-red-500 mx-auto mb-4" />
            <h1 className="text-2xl font-bold text-gray-900 mb-2" data-testid="billing-return-error">{t('payments.failed')}</h1>
          </>
        )}
        {status !== 'processing' && (
          <button
            onClick={() => navigate(status === 'success' ? '/dashboard' : '/billing')}
            className="px-6 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors"
            data-testid="billing-return-continue"
          >
            {t('billing.continue')}
          </button>
        )}
      </div>
    </div>
  );
}
