import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import axios from 'axios';
import { Plus, Trash2, Crown, UsersRound, Loader2 } from 'lucide-react';
import Layout from '../components/Layout';
import { useAuth } from '../context/AuthContext';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const TeamPage = () => {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [members, setMembers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [saving, setSaving] = useState(false);
  const [banner, setBanner] = useState(null);
  const [formData, setFormData] = useState({ name: '', email: '', password: '', role: 'member' });

  const canManage = user && (!user.owner_id || user.role === 'manager');

  const showBanner = (type, text) => {
    setBanner({ type, text });
    setTimeout(() => setBanner(null), 5000);
  };

  const fetchTeam = async () => {
    try {
      const res = await axios.get(`${API}/team`, { withCredentials: true });
      setMembers(res.data);
    } catch (error) {
      console.error('Failed to fetch team:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTeam();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await axios.post(`${API}/team`, formData, { withCredentials: true });
      setShowModal(false);
      setFormData({ name: '', email: '', password: '', role: 'member' });
      showBanner('success', t('team.added'));
      fetchTeam();
    } catch (error) {
      const detail = error.response?.data?.detail;
      showBanner('error', detail === 'Email already registered' ? t('team.emailExists') : t('error'));
    } finally {
      setSaving(false);
    }
  };

  const handleRoleChange = async (memberId, role) => {
    try {
      await axios.put(`${API}/team/${memberId}`, { role }, { withCredentials: true });
      fetchTeam();
    } catch (error) {
      showBanner('error', t('error'));
    }
  };

  const handleRemove = async (memberId) => {
    if (!window.confirm(t('team.confirmRemove'))) return;
    try {
      await axios.delete(`${API}/team/${memberId}`, { withCredentials: true });
      showBanner('success', t('team.removed'));
      fetchTeam();
    } catch (error) {
      showBanner('error', t('error'));
    }
  };

  const roleLabel = (role) => {
    if (role === 'owner') return t('team.owner');
    if (role === 'manager') return t('team.manager');
    return t('team.member');
  };

  return (
    <Layout>
      <div className="space-y-6" data-testid="team-page">
        <div className="flex justify-between items-center">
          <h1 className="text-3xl font-bold text-gray-900">{t('team.title')}</h1>
          {canManage && (
            <button
              onClick={() => setShowModal(true)}
              className="flex items-center gap-2 px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors"
              data-testid="add-member-button"
            >
              <Plus className="w-5 h-5" />
              {t('team.add')}
            </button>
          )}
        </div>

        {banner && (
          <div
            className={`px-4 py-3 rounded-lg text-sm font-medium ${banner.type === 'success' ? 'bg-green-50 border border-green-200 text-green-800' : 'bg-red-50 border border-red-200 text-red-800'}`}
            data-testid="team-banner"
          >
            {banner.text}
          </div>
        )}

        {loading ? (
          <div className="text-center py-12 text-gray-600">{t('loading')}</div>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50 border-b border-gray-200">
                  <tr>
                    <th className="px-6 py-3 text-start text-xs font-medium text-gray-500 uppercase tracking-wider">{t('name')}</th>
                    <th className="px-6 py-3 text-start text-xs font-medium text-gray-500 uppercase tracking-wider">{t('email')}</th>
                    <th className="px-6 py-3 text-start text-xs font-medium text-gray-500 uppercase tracking-wider">{t('team.role')}</th>
                    {canManage && <th className="px-6 py-3 text-start text-xs font-medium text-gray-500 uppercase tracking-wider">{t('actions')}</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {members.map((member) => (
                    <tr key={member.user_id} className="hover:bg-gray-50" data-testid={`team-row-${member.user_id}`}>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <div className="flex items-center gap-3">
                          <div className="w-9 h-9 rounded-full bg-purple-100 text-purple-700 flex items-center justify-center font-bold">
                            {member.name?.charAt(0)?.toUpperCase()}
                          </div>
                          <span className="text-sm font-medium text-gray-900">{member.name}</span>
                          {member.is_owner && <Crown className="w-4 h-4 text-amber-500" />}
                        </div>
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">{member.email}</td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        {member.is_owner || !canManage ? (
                          <span className={`px-2 py-1 rounded-full text-xs font-medium ${member.is_owner ? 'bg-amber-100 text-amber-800' : member.role === 'manager' ? 'bg-purple-100 text-purple-800' : 'bg-gray-100 text-gray-800'}`}>
                            {roleLabel(member.role)}
                          </span>
                        ) : (
                          <select
                            value={member.role}
                            onChange={(e) => handleRoleChange(member.user_id, e.target.value)}
                            className={`px-2 py-1 rounded-full text-xs font-medium border-0 ${member.role === 'manager' ? 'bg-purple-100 text-purple-800' : 'bg-gray-100 text-gray-800'}`}
                            data-testid={`member-role-${member.user_id}`}
                          >
                            <option value="member">{t('team.member')}</option>
                            <option value="manager">{t('team.manager')}</option>
                          </select>
                        )}
                      </td>
                      {canManage && (
                        <td className="px-6 py-4 whitespace-nowrap">
                          {!member.is_owner && member.user_id !== user?.user_id && (
                            <button
                              onClick={() => handleRemove(member.user_id)}
                              className="text-red-600 hover:text-red-800"
                              title={t('team.remove')}
                              data-testid={`remove-member-${member.user_id}`}
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {!canManage && (
          <div className="flex items-center gap-2 text-sm text-gray-500">
            <UsersRound className="w-4 h-4" />
            {t('team.memberViewNote')}
          </div>
        )}

        {showModal && (
          <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-xl p-6 max-w-md w-full">
              <h2 className="text-2xl font-bold mb-4">{t('team.add')}</h2>
              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">{t('name')} *</label>
                  <input
                    type="text"
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                    required
                    data-testid="member-name-input"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">{t('email')} *</label>
                  <input
                    type="email"
                    value={formData.email}
                    onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                    required
                    data-testid="member-email-input"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">{t('password')} *</label>
                  <input
                    type="password"
                    value={formData.password}
                    onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                    required
                    minLength={6}
                    data-testid="member-password-input"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">{t('team.role')}</label>
                  <select
                    value={formData.role}
                    onChange={(e) => setFormData({ ...formData, role: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                    data-testid="member-role-select"
                  >
                    <option value="member">{t('team.member')}</option>
                    <option value="manager">{t('team.manager')}</option>
                  </select>
                  <p className="text-xs text-gray-500 mt-1">{t('team.roleHint')}</p>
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
                    disabled={saving}
                    className="flex-1 flex items-center justify-center px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors disabled:opacity-60"
                    data-testid="member-submit-button"
                  >
                    {saving ? <Loader2 className="w-5 h-5 animate-spin" /> : t('create')}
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

export default TeamPage;
