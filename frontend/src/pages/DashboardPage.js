import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import axios from 'axios';
import { Briefcase, Users, FileText, TrendingUp, TrendingDown } from 'lucide-react';
import Layout from '../components/Layout';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const DashboardPage = () => {
  const { t } = useTranslation();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchStats();
  }, []);

  const fetchStats = async () => {
    try {
      const response = await axios.get(`${API}/dashboard/stats`, {
        withCredentials: true
      });
      setStats(response.data);
    } catch (error) {
      console.error('Failed to fetch stats:', error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <Layout>
        <div className="flex items-center justify-center h-64">
          <div className="text-xl text-gray-600">{t('loading')}</div>
        </div>
      </Layout>
    );
  }

  const statCards = [
    {
      title: t('dashboard.totalProjects'),
      value: stats?.total_projects || 0,
      icon: Briefcase,
      color: 'bg-blue-500',
      testId: 'total-projects-stat'
    },
    {
      title: t('dashboard.activeProjects'),
      value: stats?.active_projects || 0,
      icon: TrendingUp,
      color: 'bg-green-500',
      testId: 'active-projects-stat'
    },
    {
      title: t('dashboard.totalClients'),
      value: stats?.total_clients || 0,
      icon: Users,
      color: 'bg-purple-500',
      testId: 'total-clients-stat'
    },
    {
      title: t('dashboard.totalRevenue'),
      value: `₪${stats?.total_revenue?.toLocaleString() || 0}`,
      icon: TrendingUp,
      color: 'bg-emerald-500',
      testId: 'total-revenue-stat'
    }
  ];

  return (
    <Layout>
      <div className="space-y-6" data-testid="dashboard-page">
        {/* Header */}
        <div>
          <h1 className="text-3xl font-bold text-gray-900">{t('dashboard')}</h1>
          <p className="text-gray-600 mt-2">{t('dashboard.welcome')}</p>
        </div>

        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {statCards.map((stat, idx) => (
            <div
              key={idx}
              className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 hover:shadow-md transition-shadow"
              data-testid={stat.testId}
            >
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-gray-600">{stat.title}</p>
                  <p className="text-2xl font-bold text-gray-900 mt-2">{stat.value}</p>
                </div>
                <div className={`${stat.color} p-3 rounded-lg`}>
                  <stat.icon className="w-6 h-6 text-white" />
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Revenue Summary */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
            <div className="flex items-center gap-3 mb-4">
              <div className="bg-emerald-100 p-2 rounded-lg">
                <TrendingUp className="w-5 h-5 text-emerald-600" />
              </div>
              <h3 className="text-lg font-semibold text-gray-900">{t('dashboard.totalRevenue')}</h3>
            </div>
            <p className="text-3xl font-bold text-emerald-600">
              ₪{stats?.total_revenue?.toLocaleString() || 0}
            </p>
            <p className="text-sm text-gray-500 mt-1">
              {stats?.paid_invoices || 0} {t('invoices.paid')}
            </p>
          </div>

          <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
            <div className="flex items-center gap-3 mb-4">
              <div className="bg-orange-100 p-2 rounded-lg">
                <TrendingDown className="w-5 h-5 text-orange-600" />
              </div>
              <h3 className="text-lg font-semibold text-gray-900">{t('dashboard.pendingRevenue')}</h3>
            </div>
            <p className="text-3xl font-bold text-orange-600">
              ₪{stats?.pending_revenue?.toLocaleString() || 0}
            </p>
            <p className="text-sm text-gray-500 mt-1">
              {(stats?.total_invoices || 0) - (stats?.paid_invoices || 0)} {t('invoices.sent')}
            </p>
          </div>
        </div>
      </div>
    </Layout>
  );
};

export default DashboardPage;
