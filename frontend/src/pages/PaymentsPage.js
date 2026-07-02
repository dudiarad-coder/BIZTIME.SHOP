import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import axios from 'axios';
import { Wallet, CheckCircle2, Clock, CreditCard } from 'lucide-react';
import Layout from '../components/Layout';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const CURRENCY_SYMBOLS = { ILS: '₪', USD: '$', EUR: '€' };

const PaymentsPage = () => {
  const { t, i18n } = useTranslation();
  const [transactions, setTransactions] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [clients, setClients] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchAll = async () => {
      try {
        const [txRes, invRes, clRes] = await Promise.all([
          axios.get(`${API}/payments/transactions`, { withCredentials: true }),
          axios.get(`${API}/invoices`, { withCredentials: true }),
          axios.get(`${API}/clients`, { withCredentials: true })
        ]);
        setTransactions(txRes.data);
        setInvoices(invRes.data);
        setClients(clRes.data);
      } catch (error) {
        console.error('Failed to fetch payments:', error);
      } finally {
        setLoading(false);
      }
    };
    fetchAll();
  }, []);

  const getInvoice = (invoiceId) => invoices.find(i => i.invoice_id === invoiceId);

  const getClientName = (invoiceId) => {
    const invoice = getInvoice(invoiceId);
    if (!invoice?.client_id) return '-';
    return clients.find(c => c.client_id === invoice.client_id)?.name || '-';
  };

  const formatAmount = (tx) => `${CURRENCY_SYMBOLS[tx.currency] || tx.currency}${tx.amount?.toLocaleString()}`;

  const completed = transactions.filter(tx => tx.status === 'completed');
  const pending = transactions.filter(tx => tx.status !== 'completed');
  const totalReceived = completed.reduce((sum, tx) => sum + (tx.amount || 0), 0);

  const stats = [
    { icon: Wallet, label: t('payments.totalReceived'), value: `₪${totalReceived.toLocaleString()}`, color: 'text-green-600 bg-green-50', testId: 'payments-total-received' },
    { icon: CheckCircle2, label: t('payments.completedCount'), value: completed.length, color: 'text-purple-600 bg-purple-50', testId: 'payments-completed-count' },
    { icon: Clock, label: t('payments.pendingCount'), value: pending.length, color: 'text-amber-600 bg-amber-50', testId: 'payments-pending-count' }
  ];

  return (
    <Layout>
      <div className="space-y-6" data-testid="payments-page">
        <h1 className="text-3xl font-bold text-gray-900">{t('payments.title')}</h1>

        {/* Stats */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {stats.map((stat) => (
            <div key={stat.testId} className="bg-white rounded-xl shadow-sm border border-gray-200 p-5 flex items-center gap-4" data-testid={stat.testId}>
              <div className={`w-12 h-12 rounded-lg flex items-center justify-center ${stat.color}`}>
                <stat.icon className="w-6 h-6" />
              </div>
              <div>
                <p className="text-sm text-gray-500">{stat.label}</p>
                <p className="text-2xl font-bold text-gray-900">{stat.value}</p>
              </div>
            </div>
          ))}
        </div>

        {/* Transactions Table */}
        {loading ? (
          <div className="text-center py-12 text-gray-600">{t('loading')}</div>
        ) : transactions.length === 0 ? (
          <div className="text-center py-12 bg-white rounded-xl shadow-sm">
            <CreditCard className="w-16 h-16 text-gray-300 mx-auto mb-4" />
            <p className="text-gray-500">{t('payments.noTransactions')}</p>
          </div>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50 border-b border-gray-200">
                  <tr>
                    {[t('payments.date'), t('payments.invoice'), t('projects.client'), t('invoices.amount'), t('payments.mode'), t('payments.status')].map((h) => (
                      <th key={h} className="px-6 py-3 text-start text-xs font-medium text-gray-500 uppercase tracking-wider">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {transactions.map((tx) => (
                    <tr key={tx.payment_id} className="hover:bg-gray-50" data-testid={`payment-row-${tx.payment_id}`}>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                        {new Date(tx.created_at).toLocaleDateString(i18n.language === 'he' ? 'he-IL' : 'en-US')}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                        {getInvoice(tx.invoice_id)?.invoice_number || '-'}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                        {getClientName(tx.invoice_id)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm font-semibold text-gray-900">
                        {formatAmount(tx)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <span className={`px-2 py-1 rounded-full text-xs font-medium ${tx.mode === 'demo' ? 'bg-amber-100 text-amber-800' : 'bg-blue-100 text-blue-800'}`}>
                          {tx.mode === 'demo' ? t('payments.demo') : 'PayPal'}
                        </span>
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <span className={`px-2 py-1 rounded-full text-xs font-medium ${tx.status === 'completed' ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-800'}`}>
                          {tx.status === 'completed' ? t('payments.completed') : t('payments.pending')}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </Layout>
  );
};

export default PaymentsPage;
