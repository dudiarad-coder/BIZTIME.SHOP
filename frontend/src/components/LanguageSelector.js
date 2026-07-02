import React from 'react';
import { useTranslation } from 'react-i18next';
import { Globe } from 'lucide-react';

export const LANGUAGES = [
  { code: 'he', label: 'עברית' },
  { code: 'en', label: 'English' },
  { code: 'ru', label: 'Русский' },
  { code: 'zh', label: '中文' },
  { code: 'hi', label: 'हिन्दी' },
  { code: 'th', label: 'ไทย' }
];

export const LanguageSelector = ({ variant = 'light' }) => {
  const { i18n } = useTranslation();

  const handleChange = (e) => {
    i18n.changeLanguage(e.target.value);
    localStorage.setItem('biztime_lang', e.target.value);
  };

  const styles = variant === 'dark'
    ? 'bg-white/10 hover:bg-white/20 text-white'
    : 'text-gray-600 hover:bg-gray-50';

  return (
    <div className={`flex items-center gap-2 px-3 py-2 rounded-lg transition-colors ${styles}`}>
      <Globe className="w-4 h-4 shrink-0" />
      <select
        value={i18n.language}
        onChange={handleChange}
        className="bg-transparent outline-none cursor-pointer text-sm font-medium"
        data-testid="language-selector"
      >
        {LANGUAGES.map((lang) => (
          <option key={lang.code} value={lang.code} className="text-gray-900">
            {lang.label}
          </option>
        ))}
      </select>
    </div>
  );
};
