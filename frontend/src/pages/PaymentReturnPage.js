import React, { useEffect, useState, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate, useSearchParams } from 'react-router-dom';
import axios from 'axios';
import { CheckCircle, XCircle, Loader2 } from 'lucide-react';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export default function PaymentReturnPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [status, setStatus] = useState('processing');
  const captured = useRef(false);

  useEffect(() => {
    const orderId = searchParams.get('token');
    if (!orderId) {
      setStatus('error');
      return;
    }
    if (captured.current) return;
    captured.current = true;

    axios.post(
      `${API}/payments/paypal/capture-order`,
      { order_id: orderId },
      { withCredentials: true }
    )
      .then(res => setStatus(res.data.status === 'COMPLETED' ? 'success' : 'error'))
      .catch(() => setStatus('error'));
  }, [searchParams]);

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4" data-testid="payment-return-page">
      <div className="bg-white rounded-xl shadow-lg p-8 max-w-md w-full text-center">
        {status === 'processing' && (
          <>
            <Loader2 className="w-16 h-16 text-purple-600 animate-spin mx-auto mb-4" />
            <h1 className="text-2xl font-bold text-gray-900" data-testid="payment-processing">{t('payments.processing')}</h1>
          </>
        )}
        {status === 'success' && (
          <>
            <CheckCircle className="w-16 h-16 text-green-500 mx-auto mb-4" />
            <h1 className="text-2xl font-bold text-gray-900 mb-2" data-testid="payment-return-success">{t('payments.success')}</h1>
            <p className="text-gray-600 mb-6">{t('payments.invoiceMarkedPaid')}</p>
          </>
        )}
        {status === 'error' && (
          <>
            <XCircle className="w-16 h-16 text-red-500 mx-auto mb-4" />
            <h1 className="text-2xl font-bold text-gray-900 mb-2" data-testid="payment-return-error">{t('payments.failed')}</h1>
          </>
        )}
        {status !== 'processing' && (
          <button
            onClick={() => navigate('/invoices')}
            className="px-6 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors"
            data-testid="back-to-invoices-button"
          >
            {t('payments.backToInvoices')}
          </button>
        )}
      </div>
    </div>
  );
}
