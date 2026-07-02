import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import axios from 'axios';
import { Mail, CheckCircle2, Loader2, Unplug, Send, Building2 } from 'lucide-react';
import Layout from '../components/Layout';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const PRESETS = {
  gmail: { smtp_host: 'smtp.gmail.com', smtp_port: 587 },
  outlook: { smtp_host: 'smtp-mail.outlook.com', smtp_port: 587 }
};

const SettingsPage = () => {
  const { t } = useTranslation();
  const [config, setConfig] = useState(null);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [banner, setBanner] = useState(null);
  const [bizSaving, setBizSaving] = useState(false);
  const [bizData, setBizData] = useState({ business_number: '', alerts_email: '', default_alerts_email: '' });
  const [formData, setFormData] = useState({
    smtp_host: '', smtp_port: 587, smtp_user: '', smtp_password: '', sender_name: ''
  });

  const showBanner = (type, text) => {
    setBanner({ type, text });
    setTimeout(() => setBanner(null), 8000);
  };

  const fetchConfig = async () => {
    try {
      const res = await axios.get(`${API}/settings/email`, { withCredentials: true });
      setConfig(res.data);
      if (res.data.configured) {
        setFormData(f => ({
          ...f,
          smtp_host: res.data.smtp_host,
          smtp_port: res.data.smtp_port,
          smtp_user: res.data.smtp_user,
          sender_name: res.data.sender_name || ''
        }));
      }
    } catch (error) {
      console.error('Failed to fetch email settings:', error);
    }
  };

  const fetchBusiness = async () => {
    try {
      const res = await axios.get(`${API}/settings/business`, { withCredentials: true });
      setBizData({
        business_number: res.data.business_number || '',
        alerts_email: res.data.alerts_email || '',
        default_alerts_email: res.data.default_alerts_email || ''
      });
    } catch (error) {
      console.error('Failed to fetch business settings:', error);
    }
  };

  useEffect(() => {
    fetchConfig();
    fetchBusiness();
  }, []);

  const handleBizSave = async (e) => {
    e.preventDefault();
    setBizSaving(true);
    try {
      await axios.put(`${API}/settings/business`, {
        business_number: bizData.business_number || null,
        alerts_email: bizData.alerts_email || null
      }, { withCredentials: true });
      showBanner('success', t('settings.businessSaved'));
      fetchBusiness();
    } catch (error) {
      showBanner('error', t('error'));
    } finally {
      setBizSaving(false);
    }
  };

  const applyPreset = (preset) => {
    setFormData(f => ({ ...f, ...PRESETS[preset] }));
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await axios.post(`${API}/settings/email`, {
        ...formData,
        smtp_port: parseInt(formData.smtp_port)
      }, { withCredentials: true });
      showBanner('success', t('settings.saved'));
      fetchConfig();
    } catch (error) {
      showBanner('error', t('error'));
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    try {
      const res = await axios.post(`${API}/settings/email/test`, {}, { withCredentials: true });
      showBanner('success', `${t('settings.testSent')} (${res.data.to})`);
    } catch (error) {
      const detail = error.response?.data?.detail || '';
      showBanner('error', `${t('settings.testFailed')} ${detail}`);
    } finally {
      setTesting(false);
    }
  };

  const handleDisconnect = async () => {
    if (!window.confirm(t('settings.confirmDisconnect'))) return;
    try {
      await axios.delete(`${API}/settings/email`, { withCredentials: true });
      setFormData({ smtp_host: '', smtp_port: 587, smtp_user: '', smtp_password: '', sender_name: '' });
      fetchConfig();
    } catch (error) {
      showBanner('error', t('error'));
    }
  };

  return (
    <Layout>
      <div className="space-y-6 max-w-2xl" data-testid="settings-page">
        <h1 className="text-3xl font-bold text-gray-900">{t('settings.title')}</h1>

        {banner && (
          <div
            className={`px-4 py-3 rounded-lg text-sm font-medium ${banner.type === 'success' ? 'bg-green-50 border border-green-200 text-green-800' : 'bg-red-50 border border-red-200 text-red-800'}`}
            data-testid="settings-banner"
          >
            {banner.text}
          </div>
        )}

        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6" data-testid="business-profile-card">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-12 h-12 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
              <Building2 className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-gray-900">{t('settings.businessTitle')}</h2>
              <p className="text-sm text-gray-500">{t('settings.businessDesc')}</p>
            </div>
          </div>
          <form onSubmit={handleBizSave} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">{t('settings.businessNumber')}</label>
              <input
                type="text" value={bizData.business_number}
                onChange={(e) => setBizData({ ...bizData, business_number: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                data-testid="business-number-input"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">{t('settings.alertsEmail')}</label>
              <input
                type="email" value={bizData.alerts_email}
                onChange={(e) => setBizData({ ...bizData, alerts_email: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                placeholder={bizData.default_alerts_email}
                data-testid="alerts-email-input"
              />
              <p className="text-xs text-gray-500 mt-1">{t('settings.alertsEmailHint')}</p>
            </div>
            <button
              type="submit" disabled={bizSaving}
              className="flex items-center gap-2 px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors disabled:opacity-60"
              data-testid="save-business-settings-button"
            >
              {bizSaving ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
              {t('save')}
            </button>
          </form>
        </div>

        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
          <div className="flex items-start justify-between mb-4">
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 rounded-lg bg-teal-50 text-teal-600 flex items-center justify-center">
                <Mail className="w-6 h-6" />
              </div>
              <div>
                <h2 className="text-xl font-bold text-gray-900">{t('settings.emailTitle')}</h2>
                <p className="text-sm text-gray-500">{t('settings.emailDesc')}</p>
              </div>
            </div>
            {config?.configured && (
              <span className="flex items-center gap-1 px-3 py-1 rounded-full bg-green-100 text-green-800 text-xs font-medium" data-testid="email-connected-badge">
                <CheckCircle2 className="w-3.5 h-3.5" />
                {t('settings.connected')}
              </span>
            )}
          </div>

          <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 mb-5 text-sm text-blue-800">
            {t('settings.gmailHint')}
          </div>

          <div className="flex gap-2 mb-5">
            <button type="button" onClick={() => applyPreset('gmail')} className="px-3 py-1.5 text-sm bg-gray-100 hover:bg-gray-200 rounded-lg" data-testid="preset-gmail">Gmail</button>
            <button type="button" onClick={() => applyPreset('outlook')} className="px-3 py-1.5 text-sm bg-gray-100 hover:bg-gray-200 rounded-lg" data-testid="preset-outlook">Outlook</button>
          </div>

          <form onSubmit={handleSave} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">{t('settings.smtpHost')} *</label>
                <input
                  type="text" value={formData.smtp_host} required
                  onChange={(e) => setFormData({ ...formData, smtp_host: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                  placeholder="smtp.gmail.com"
                  data-testid="smtp-host-input"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">{t('settings.smtpPort')} *</label>
                <input
                  type="number" value={formData.smtp_port} required
                  onChange={(e) => setFormData({ ...formData, smtp_port: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                  data-testid="smtp-port-input"
                />
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">{t('settings.smtpUser')} *</label>
              <input
                type="email" value={formData.smtp_user} required
                onChange={(e) => setFormData({ ...formData, smtp_user: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                placeholder="business@gmail.com"
                data-testid="smtp-user-input"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">{t('settings.smtpPassword')} *</label>
              <input
                type="password" value={formData.smtp_password} required
                onChange={(e) => setFormData({ ...formData, smtp_password: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                data-testid="smtp-password-input"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">{t('settings.senderName')}</label>
              <input
                type="text" value={formData.sender_name}
                onChange={(e) => setFormData({ ...formData, sender_name: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                data-testid="sender-name-input"
              />
            </div>

            <div className="flex flex-wrap gap-2 pt-2">
              <button
                type="submit" disabled={saving}
                className="flex items-center gap-2 px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors disabled:opacity-60"
                data-testid="save-email-settings-button"
              >
                {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                {t('save')}
              </button>
              {config?.configured && (
                <>
                  <button
                    type="button" onClick={handleTest} disabled={testing}
                    className="flex items-center gap-2 px-4 py-2 bg-teal-600 hover:bg-teal-700 text-white rounded-lg transition-colors disabled:opacity-60"
                    data-testid="test-email-button"
                  >
                    {testing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                    {t('settings.test')}
                  </button>
                  <button
                    type="button" onClick={handleDisconnect}
                    className="flex items-center gap-2 px-4 py-2 bg-red-50 hover:bg-red-100 text-red-600 rounded-lg transition-colors"
                    data-testid="disconnect-email-button"
                  >
                    <Unplug className="w-4 h-4" />
                    {t('settings.disconnect')}
                  </button>
                </>
              )}
            </div>
          </form>
        </div>
      </div>
    </Layout>
  );
};

export default SettingsPage;
