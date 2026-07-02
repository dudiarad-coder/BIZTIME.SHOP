import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import axios from 'axios';
import { Plus, Trash2, FileText, Download, CreditCard, CheckCircle, Loader2, Mail, Link2 } from 'lucide-react';
import Layout from '../components/Layout';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const InvoicesPage = () => {
  const { t, i18n } = useTranslation();
  const [invoices, setInvoices] = useState([]);
  const [clients, setClients] = useState([]);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [paymentMode, setPaymentMode] = useState('demo');
  const [payInvoice, setPayInvoice] = useState(null);
  const [payState, setPayState] = useState('idle'); // idle, processing, success, error
  const [downloadingId, setDownloadingId] = useState(null);
  const [sendingId, setSendingId] = useState(null);
  const [banner, setBanner] = useState(null);
  const [formData, setFormData] = useState({
    client_id: '',
    project_id: '',
    amount: 0,
    currency: 'ILS',
    due_date: '',
    notes: ''
  });

  useEffect(() => {
    fetchAll();
    axios.get(`${API}/payments/config`, { withCredentials: true })
      .then(res => setPaymentMode(res.data.mode))
      .catch(() => {});
  }, []);

  const fetchAll = async () => {
    try {
      const [invoicesRes, clientsRes, projectsRes] = await Promise.all([
        axios.get(`${API}/invoices`, { withCredentials: true }),
        axios.get(`${API}/clients`, { withCredentials: true }),
        axios.get(`${API}/projects`, { withCredentials: true })
      ]);
      setInvoices(invoicesRes.data);
      setClients(clientsRes.data);
      setProjects(projectsRes.data);
    } catch (error) {
      console.error('Failed to fetch data:', error);
    } finally {
      setLoading(false);
    }
  };

  const computeDueDate = (terms) => {
    if (!terms) return '';
    const now = new Date();
    const eom = new Date(now.getFullYear(), now.getMonth() + 1, 0);
    const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
    const map = { immediate: now, eom, eom_30: addDays(eom, 30), eom_60: addDays(eom, 60), eom_90: addDays(eom, 90) };
    const d = map[terms];
    return d ? d.toISOString().split('T')[0] : '';
  };

  const handleClientSelect = (clientId) => {
    const client = clients.find(c => c.client_id === clientId);
    const suggested = computeDueDate(client?.payment_terms);
    setFormData(f => ({ ...f, client_id: clientId, due_date: suggested || f.due_date }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const payload = { ...formData };
      if (!payload.due_date) delete payload.due_date;
      if (!payload.client_id) delete payload.client_id;
      if (!payload.project_id) delete payload.project_id;

      await axios.post(`${API}/invoices`, payload, {
        withCredentials: true
      });
      setShowModal(false);
      setFormData({ client_id: '', project_id: '', amount: 0, currency: 'ILS', due_date: '', notes: '' });
      fetchAll();
    } catch (error) {
      console.error('Failed to create invoice:', error);
      if (error.response?.status === 402) window.location.href = '/billing';
    }
  };

  const handleStatusChange = async (invoiceId, newStatus) => {
    try {
      await axios.put(`${API}/invoices/${invoiceId}`, { status: newStatus }, {
        withCredentials: true
      });
      fetchAll();
    } catch (error) {
      console.error('Failed to update status:', error);
    }
  };

  const handleDelete = async (invoiceId) => {
    if (!window.confirm(t('delete') + '?')) return;
    try {
      await axios.delete(`${API}/invoices/${invoiceId}`, {
        withCredentials: true
      });
      fetchAll();
    } catch (error) {
      console.error('Failed to delete invoice:', error);
    }
  };

  const handleDownloadPdf = async (invoice) => {
    setDownloadingId(invoice.invoice_id);
    try {
      const res = await axios.get(
        `${API}/invoices/${invoice.invoice_id}/pdf?lang=${i18n.language}`,
        { withCredentials: true, responseType: 'blob' }
      );
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
      const link = document.createElement('a');
      link.href = url;
      link.download = `${invoice.invoice_number}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (error) {
      console.error('Failed to download PDF:', error);
    } finally {
      setDownloadingId(null);
    }
  };

  const showBanner = (type, text) => {
    setBanner({ type, text });
    setTimeout(() => setBanner(null), 5000);
  };

  const handleSendEmail = async (invoice) => {
    setSendingId(invoice.invoice_id);
    try {
      const res = await axios.post(
        `${API}/invoices/${invoice.invoice_id}/send`,
        { lang: i18n.language },
        { withCredentials: true }
      );
      showBanner('success', `${t('email.sent')} (${res.data.to})`);
      fetchAll();
    } catch (error) {
      console.error('Failed to send email:', error);
      const detail = error.response?.data?.detail;
      showBanner('error', detail === 'Business email not connected' ? t('email.notConnected') : t('email.failed'));
    } finally {
      setSendingId(null);
    }
  };

  const handleCopyLink = async (invoice) => {
    try {
      const res = await axios.post(
        `${API}/invoices/${invoice.invoice_id}/share-link`,
        {},
        { withCredentials: true }
      );
      const url = `${window.location.origin}/pay/${res.data.share_token}`;
      await navigator.clipboard.writeText(url);
      showBanner('success', t('link.copied'));
    } catch (error) {
      console.error('Failed to copy link:', error);
      showBanner('error', t('error'));
    }
  };

  const handlePayClick = (invoice) => {
    setPayInvoice(invoice);
    setPayState('idle');
  };

  const handleConfirmPayment = async () => {
    if (!payInvoice) return;
    setPayState('processing');
    try {
      const createRes = await axios.post(
        `${API}/payments/paypal/create-order`,
        { invoice_id: payInvoice.invoice_id, origin_url: window.location.origin },
        { withCredentials: true }
      );

      if (createRes.data.demo) {
        await axios.post(
          `${API}/payments/paypal/capture-order`,
          { order_id: createRes.data.order_id },
          { withCredentials: true }
        );
        setPayState('success');
        fetchAll();
      } else {
        window.location.href = createRes.data.approve_url;
      }
    } catch (error) {
      console.error('Payment failed:', error);
      setPayState('error');
    }
  };

  const closePayModal = () => {
    setPayInvoice(null);
    setPayState('idle');
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'draft': return 'bg-gray-100 text-gray-800';
      case 'sent': return 'bg-blue-100 text-blue-800';
      case 'paid': return 'bg-green-100 text-green-800';
      case 'overdue': return 'bg-red-100 text-red-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  const getClientName = (clientId) => {
    const client = clients.find(c => c.client_id === clientId);
    return client?.name || '-';
  };

  const getClientEmail = (clientId) => clients.find(c => c.client_id === clientId)?.email;

  return (
    <Layout>
      <div className="space-y-6" data-testid="invoices-page">
        {/* Header */}
        <div className="flex justify-between items-center">
          <h1 className="text-3xl font-bold text-gray-900">{t('invoices.title')}</h1>
          <button
            onClick={() => setShowModal(true)}
            className="flex items-center gap-2 px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors"
            data-testid="new-invoice-button"
          >
            <Plus className="w-5 h-5" />
            {t('invoices.new')}
          </button>
        </div>

        {banner && (
          <div
            className={`px-4 py-3 rounded-lg text-sm font-medium ${banner.type === 'success' ? 'bg-green-50 border border-green-200 text-green-800' : 'bg-red-50 border border-red-200 text-red-800'}`}
            data-testid="invoice-banner"
          >
            {banner.text}
          </div>
        )}

        {/* Invoices Table */}
        {loading ? (
          <div className="text-center py-12 text-gray-600">{t('loading')}</div>
        ) : invoices.length === 0 ? (
          <div className="text-center py-12 bg-white rounded-xl shadow-sm">
            <FileText className="w-16 h-16 text-gray-300 mx-auto mb-4" />
            <p className="text-gray-500">{t('noData')}</p>
            <button
              onClick={() => setShowModal(true)}
              className="mt-4 px-6 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors"
              data-testid="empty-state-new-invoice-button"
            >
              {t('invoices.new')}
            </button>
          </div>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50 border-b border-gray-200">
                  <tr>
                    <th className="px-6 py-3 text-start text-xs font-medium text-gray-500 uppercase tracking-wider">
                      {t('invoices.number')}
                    </th>
                    <th className="px-6 py-3 text-start text-xs font-medium text-gray-500 uppercase tracking-wider">
                      {t('projects.client')}
                    </th>
                    <th className="px-6 py-3 text-start text-xs font-medium text-gray-500 uppercase tracking-wider">
                      {t('invoices.amount')}
                    </th>
                    <th className="px-6 py-3 text-start text-xs font-medium text-gray-500 uppercase tracking-wider">
                      {t('invoices.status')}
                    </th>
                    <th className="px-6 py-3 text-start text-xs font-medium text-gray-500 uppercase tracking-wider">
                      {t('invoices.dueDate')}
                    </th>
                    <th className="px-6 py-3 text-start text-xs font-medium text-gray-500 uppercase tracking-wider">
                      {t('actions')}
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {invoices.map((invoice) => (
                    <tr
                      key={invoice.invoice_id}
                      className="hover:bg-gray-50"
                      data-testid={`invoice-row-${invoice.invoice_id}`}
                    >
                      <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                        {invoice.invoice_number}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                        {getClientName(invoice.client_id)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm font-semibold text-gray-900">
                        ₪{invoice.amount?.toLocaleString()}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <select
                          value={invoice.status}
                          onChange={(e) => handleStatusChange(invoice.invoice_id, e.target.value)}
                          className={`px-2 py-1 rounded-full text-xs font-medium border-0 ${getStatusColor(invoice.status)}`}
                          data-testid={`invoice-status-${invoice.invoice_id}`}
                        >
                          <option value="draft">{t('invoices.draft')}</option>
                          <option value="sent">{t('invoices.sent')}</option>
                          <option value="paid">{t('invoices.paid')}</option>
                          <option value="overdue">{t('invoices.overdue')}</option>
                        </select>
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                        {invoice.due_date ? new Date(invoice.due_date).toLocaleDateString() : '-'}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm">
                        <div className="flex items-center gap-3">
                          {invoice.status !== 'paid' && (
                            <>
                              <button
                                onClick={() => handlePayClick(invoice)}
                                className="flex items-center gap-1 text-blue-600 hover:text-blue-800"
                                title={t('payments.pay')}
                                data-testid={`pay-invoice-${invoice.invoice_id}`}
                              >
                                <CreditCard className="w-4 h-4" />
                              </button>
                              <button
                                onClick={() => handleCopyLink(invoice)}
                                className="text-indigo-600 hover:text-indigo-800"
                                title={t('link.copy')}
                                data-testid={`copy-link-${invoice.invoice_id}`}
                              >
                                <Link2 className="w-4 h-4" />
                              </button>
                            </>
                          )}
                          {getClientEmail(invoice.client_id) && (
                            <button
                              onClick={() => handleSendEmail(invoice)}
                              className="text-teal-600 hover:text-teal-800"
                              title={t('email.send')}
                              disabled={sendingId === invoice.invoice_id}
                              data-testid={`send-invoice-${invoice.invoice_id}`}
                            >
                              {sendingId === invoice.invoice_id
                                ? <Loader2 className="w-4 h-4 animate-spin" />
                                : <Mail className="w-4 h-4" />}
                            </button>
                          )}
                          <button
                            onClick={() => handleDownloadPdf(invoice)}
                            className="text-purple-600 hover:text-purple-800"
                            title={t('invoices.downloadPdf')}
                            disabled={downloadingId === invoice.invoice_id}
                            data-testid={`download-invoice-${invoice.invoice_id}`}
                          >
                            {downloadingId === invoice.invoice_id
                              ? <Loader2 className="w-4 h-4 animate-spin" />
                              : <Download className="w-4 h-4" />}
                          </button>
                          <button
                            onClick={() => handleDelete(invoice.invoice_id)}
                            className="text-red-600 hover:text-red-800"
                            title={t('delete')}
                            data-testid={`delete-invoice-${invoice.invoice_id}`}
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Payment Modal */}
        {payInvoice && (
          <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4" data-testid="payment-modal">
            <div className="bg-white rounded-xl p-6 max-w-md w-full">
              {payState === 'success' ? (
                <div className="text-center py-6">
                  <CheckCircle className="w-16 h-16 text-green-500 mx-auto mb-4" />
                  <h2 className="text-2xl font-bold mb-2" data-testid="payment-success-message">{t('payments.success')}</h2>
                  <p className="text-gray-600 mb-6">{t('payments.invoiceMarkedPaid')}</p>
                  <button
                    onClick={closePayModal}
                    className="px-6 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors"
                    data-testid="payment-close-button"
                  >
                    {t('payments.backToInvoices')}
                  </button>
                </div>
              ) : (
                <>
                  <h2 className="text-2xl font-bold mb-4">{t('payments.payment')}</h2>
                  <div className="bg-gray-50 rounded-lg p-4 mb-4 space-y-2">
                    <div className="flex justify-between text-sm">
                      <span className="text-gray-600">{t('invoices.number')}</span>
                      <span className="font-medium">{payInvoice.invoice_number}</span>
                    </div>
                    <div className="flex justify-between text-sm">
                      <span className="text-gray-600">{t('projects.client')}</span>
                      <span className="font-medium">{getClientName(payInvoice.client_id)}</span>
                    </div>
                    <div className="flex justify-between items-center pt-2 border-t border-gray-200">
                      <span className="font-semibold">{t('payments.totalAmount')}</span>
                      <span className="text-xl font-bold text-purple-600" data-testid="payment-amount">
                        ₪{payInvoice.amount?.toLocaleString()}
                      </span>
                    </div>
                  </div>

                  {paymentMode === 'demo' && (
                    <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 mb-4 text-sm text-amber-800" data-testid="demo-mode-notice">
                      {t('payments.demoNotice')}
                    </div>
                  )}

                  {payState === 'error' && (
                    <div className="bg-red-50 border border-red-200 rounded-lg p-3 mb-4 text-sm text-red-800" data-testid="payment-error-message">
                      {t('payments.failed')}
                    </div>
                  )}

                  <div className="flex gap-2">
                    <button
                      onClick={closePayModal}
                      disabled={payState === 'processing'}
                      className="flex-1 px-4 py-2 bg-gray-100 hover:bg-gray-200 text-gray-700 rounded-lg transition-colors"
                      data-testid="payment-cancel-button"
                    >
                      {t('cancel')}
                    </button>
                    <button
                      onClick={handleConfirmPayment}
                      disabled={payState === 'processing'}
                      className="flex-1 flex items-center justify-center gap-2 px-4 py-2 bg-[#0070ba] hover:bg-[#005ea6] text-white rounded-lg transition-colors font-semibold disabled:opacity-60"
                      data-testid="payment-confirm-button"
                    >
                      {payState === 'processing' ? (
                        <Loader2 className="w-5 h-5 animate-spin" />
                      ) : (
                        <>
                          <CreditCard className="w-5 h-5" />
                          {t('payments.payWithPaypal')}
                        </>
                      )}
                    </button>
                  </div>
                </>
              )}
            </div>
          </div>
        )}

        {/* Create Invoice Modal */}
        {showModal && (
          <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-xl p-6 max-w-md w-full max-h-[90vh] overflow-y-auto">
              <h2 className="text-2xl font-bold mb-4">{t('invoices.new')}</h2>
              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    {t('projects.client')}
                  </label>
                  <select
                    value={formData.client_id}
                    onChange={(e) => handleClientSelect(e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                    data-testid="invoice-client-select"
                  >
                    <option value="">-- {t('projects.client')} --</option>
                    {clients.map(client => (
                      <option key={client.client_id} value={client.client_id}>
                        {client.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    {t('projects')}
                  </label>
                  <select
                    value={formData.project_id}
                    onChange={(e) => setFormData({ ...formData, project_id: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                    data-testid="invoice-project-select"
                  >
                    <option value="">-- {t('projects')} --</option>
                    {projects.map(project => (
                      <option key={project.project_id} value={project.project_id}>
                        {project.title}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    {t('invoices.amount')} *
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={formData.amount}
                    onChange={(e) => setFormData({ ...formData, amount: parseFloat(e.target.value) })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                    required
                    data-testid="invoice-amount-input"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    {t('invoices.dueDate')}
                  </label>
                  <input
                    type="date"
                    value={formData.due_date}
                    onChange={(e) => setFormData({ ...formData, due_date: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                    data-testid="invoice-duedate-input"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    {t('projects.description')}
                  </label>
                  <textarea
                    value={formData.notes}
                    onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                    rows={3}
                    data-testid="invoice-notes-input"
                  />
                </div>

                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setShowModal(false)}
                    className="flex-1 px-4 py-2 bg-gray-100 hover:bg-gray-200 text-gray-700 rounded-lg transition-colors"
                  >
                    {t('cancel')}
                  </button>
                  <button
                    type="submit"
                    className="flex-1 px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors"
                    data-testid="invoice-submit-button"
                  >
                    {t('create')}
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </div>
    </Layout>
  );
};

export default InvoicesPage;
