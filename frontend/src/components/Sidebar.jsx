import React from 'react';
import {
  CloudSun,
  House,
  Map,
  Leaf,
  Plane,
  Bell,
  Tractor,
  MessageCircle,
  Settings,
  Moon,
  Waves,
} from 'lucide-react';
import { getUi } from '../i18n/translations';

const LINKS = [
  ['Home', 'navHome', House],
  ['Weather Map', 'navMap', Map],
  ['AQI', 'navAqi', Leaf],
  ['Travel Weather', 'navTravel', Plane],
  ['Alerts', 'navAlerts', Bell],
  ['Farming Weather', 'navFarming', Tractor],
  ['Coastal Alerts', 'navCoastal', Waves],
  ['AI Chatbot', 'navChat', MessageCircle],
];

export default function Sidebar({ page, setPage, dark, setDark, preferredLanguage = 'en' }) {
  const ui = getUi(preferredLanguage);

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">
          <CloudSun size={30} />
        </div>
        <div>
          <b>WeatherGPT</b>
          <small>{ui.brandSub}</small>
        </div>
      </div>
      <nav>
        {LINKS.map(([key, labelKey, Icon]) => (
          <button
            key={key}
            className={page === key ? 'nav-item active' : 'nav-item'}
            onClick={() => setPage(key)}
          >
            <Icon size={19} />
            <span>{ui[labelKey] || key}</span>
          </button>
        ))}
      </nav>
      <div className="sidebar-bottom">
        <div className="safe-card">
          <b>{ui.safeCard}</b>
        </div>
        <div className="side-actions">
          <button onClick={() => setPage('Settings')}>
            <Settings size={18} /> {ui.settings}
          </button>
          <button aria-label="Toggle dark mode" onClick={() => setDark(!dark)}>
            <Moon size={18} />
          </button>
        </div>
      </div>
    </aside>
  );
}
