import React, { useEffect, useState, useRef, useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import { useParams, useSearchParams } from 'react-router-dom';
import axios from 'axios';
import { CheckCircle, XCircle, Loader2, CreditCard, ShieldCheck } from 'lucide-react';
import { LanguageSelector } from '../components/LanguageSelector';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;
const CURRENCY_SYMBOLS = { ILS: '₪', USD: '$', EUR: '€' };

export default function PublicPayPage() {
  const { t, i18n } = useTranslation();
  const { token: shareToken } = useParams();
  const [searchParams] = useSearchParams();
  const [invoice, setInvoice] = useState(null);
  const [state, setState] = useState('loading'); // loading, ready, processing, capturing, success, error, notfound
  const captured = useRef(false);
  const isRTL = i18n.language === 'he';

  const fetchInvoice = useCallback(async () => {
    try {
      const res = await axios.get(`${API}/public/pay/${shareToken}`);
      setInvoice(res.data);
      return res.data;
    } catch {
      setState('notfound');
      return null;
    }
  }, [shareToken]);

  useEffect(() => {
    const init = async () => {
      const inv = await fetchInvoice();
      if (!inv) return;

      const orderId = searchParams.get('token');
      if (orderId && !captured.current) {
        captured.current = true;
        setState('capturing');
        try {
          const res = await axios.post(`${API}/public/pay/${shareToken}/capture-order`, { order_id: orderId });
          if (res.data.status === 'COMPLETED') {
            setState('success');
          } else {
            setState('error');
          }
        } catch {
          setState('error');
        }
      } else if (inv.status === 'paid') {
        setState('success');
      } else {
        setState('ready');
      }
    };
    init();
  }, [shareToken, searchParams, fetchInvoice]);

  const handlePay = async () => {
    setState('processing');
    try {
      const res = await axios.post(`${API}/public/pay/${shareToken}/create-order`, {
        origin_url: window.location.origin
      });
      if (res.data.demo) {
        await axios.post(`${API}/public/pay/${shareToken}/capture-order`, { order_id: res.data.order_id });
        setState('success');
      } else {
        window.location.href = res.data.approve_url;
      }
    } catch {
      setState('error');
    }
  };

  const symbol = invoice ? (CURRENCY_SYMBOLS[invoice.currency] || invoice.currency) : '';

  return (
    <div dir={isRTL ? 'rtl' : 'ltr'} className="min-h-screen bg-gradient-to-br from-purple-900 via-purple-800 to-indigo-900 flex items-center justify-center p-4" data-testid="public-pay-page">
      <div className="w-full max-w-md">
        <div className="flex justify-between items-center mb-4">
          <span className="text-2xl font-bold text-white">BizTime</span>
          <LanguageSelector variant="dark" />
        </div>

        <div className="bg-white rounded-2xl shadow-2xl overflow-hidden">
          {state === 'loading' && (
            <div className="p-12 text-center">
              <Loader2 className="w-10 h-10 text-purple-600 animate-spin mx-auto" />
            </div>
          )}

          {state === 'notfound' && (
            <div className="p-12 text-center">
              <XCircle className="w-16 h-16 text-red-500 mx-auto mb-4" />
              <p className="text-gray-700 font-medium" data-testid="public-pay-notfound">{t('noData')}</p>
            </div>
          )}

          {(state === 'capturing') && (
            <div className="p-12 text-center">
              <Loader2 className="w-16 h-16 text-purple-600 animate-spin mx-auto mb-4" />
              <p className="text-gray-700 font-medium">{t('payments.processing')}</p>
            </div>
          )}

          {state === 'success' && invoice && (
            <div className="p-10 text-center" data-testid="public-pay-success">
              <CheckCircle className="w-16 h-16 text-green-500 mx-auto mb-4" />
              <h1 className="text-2xl font-bold text-gray-900 mb-2">{t('payments.success')}</h1>
              <p className="text-gray-600">{invoice.invoice_number} · {symbol}{invoice.amount?.toLocaleString()}</p>
              <p className="text-sm text-gray-500 mt-4">{invoice.business_name}</p>
            </div>
          )}

          {(state === 'ready' || state === 'processing' || state === 'error') && invoice && (
            <>
              <div className="bg-gray-50 px-8 py-6 border-b border-gray-100">
                <p className="text-sm text-gray-500">{t('publicPay.requestFrom')}</p>
                <p className="text-lg font-bold text-gray-900" data-testid="public-pay-business">{invoice.business_name}</p>
              </div>
              <div className="px-8 py-6 space-y-4">
                <div className="flex justify-between text-sm">
                  <span className="text-gray-500">{t('invoices.number')}</span>
                  <span className="font-medium text-gray-900">{invoice.invoice_number}</span>
                </div>
                {invoice.client_name && (
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-500">{t('projects.client')}</span>
                    <span className="font-medium text-gray-900">{invoice.client_name}</span>
                  </div>
                )}
                {invoice.due_date && (
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-500">{t('invoices.dueDate')}</span>
                    <span className="font-medium text-gray-900">{new Date(invoice.due_date).toLocaleDateString(i18n.language)}</span>
                  </div>
                )}
                <div className="flex justify-between items-center pt-4 border-t border-gray-100">
                  <span className="font-semibold text-gray-900">{t('payments.totalAmount')}</span>
                  <span className="text-3xl font-bold text-purple-700" data-testid="public-pay-amount">
                    {symbol}{invoice.amount?.toLocaleString()}
                  </span>
                </div>

                {state === 'error' && (
                  <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-800" data-testid="public-pay-error">
                    {t('payments.failed')}
                  </div>
                )}

                <button
                  onClick={handlePay}
                  disabled={state === 'processing'}
                  className="w-full flex items-center justify-center gap-2 px-4 py-3 bg-[#0070ba] hover:bg-[#005ea6] text-white rounded-xl transition-colors font-semibold text-lg disabled:opacity-60"
                  data-testid="public-pay-button"
                >
                  {state === 'processing' ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <>
                      <CreditCard className="w-5 h-5" />
                      {t('payments.payWithPaypal')}
                    </>
                  )}
                </button>

                <div className="flex items-center justify-center gap-1.5 text-xs text-gray-400">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  {t('publicPay.secure')}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
