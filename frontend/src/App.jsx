import React, { useEffect, useMemo, useState } from 'react';
import {
  Search,
  MapPin,
  CalendarDays,
  Wind,
  Droplets,
  Sunrise,
  Sunset,
  ArrowRight,
  Leaf,
  Plane,
  Bell,
  Navigation,
  RefreshCw,
  X,
  CloudSun,
  Tractor,
  Waves,
  LocateFixed,
  Sun,
  Compass,
  Globe,
  Plus,
} from 'lucide-react';
import { api } from './services/api';
import { forecast as demoForecast, demoAlerts, demoZones, coastal as demoCoastal } from './data/demo';
import Sidebar from './components/Sidebar';
import WeatherMap from './components/WeatherMap';
import Chat from './components/Chat';
import {
  getUi,
  translateCondition,
  translateAqiCategory,
  translateUvCategory,
  formatWeekday,
} from './i18n/translations';

const fmt = (n) => Number(n ?? 0);

const LANGUAGE_OPTIONS = [
  { code: 'en', label: 'English' },
  { code: 'kn', label: 'ಕನ್ನಡ' },
  { code: 'hi', label: 'हिन्दी' },
  { code: 'ta', label: 'தமிழ்' },
  { code: 'te', label: 'తెలుగు' },
  { code: 'ml', label: 'മലയാളം' },
  { code: 'mr', label: 'मराठी' },
  { code: 'bn', label: 'বাংলা' },
  { code: 'gu', label: 'ગુજરાતી' },
  { code: 'pa', label: 'ਪੰਜਾਬੀ' },
];

const translationUnavailable = {
  en: 'Translation is temporarily unavailable. Please try again later.',
  hi: 'अनुवाद अभी उपलब्ध नहीं है। कृपया बाद में फिर कोशिश करें।',
  kn: 'ಅನುವಾದ ಈಗ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',
  mr: 'भाषांतर सध्या उपलब्ध नाही. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा.',
  ta: 'மொழிபெயர்ப்பு இப்போது கிடைக்கவில்லை. சிறிது நேரம் கழித்து முயற்சிக்கவும்.',
  te: 'అనువాదం ప్రస్తుతం అందుబాటులో లేదు. కొంత సమయం తర్వాత మళ్లీ ప్రయత్నించండి.',
  bn: 'অনুবাদ পাওয়া যাচ্ছে না। একটু পরে আবার চেষ্টা করুন।',
  gu: 'અનુવાદ હાલમાં ઉપલબ્ધ નથી. થોડી વાર પછી ફરી પ્રયાસ કરો.',
  ml: 'വിവർത്തനം ഇപ്പോൾ ലഭ്യമല്ല. കുറച്ച് കഴിഞ്ഞ് വീണ്ടും ശ്രമിക്കുക.',
  pa: 'ਅਨੁਵਾਦ ਇਸ ਵੇਲੇ ਉਪਲਬਧ ਨਹੀਂ ਹੈ। ਕੁਝ ਸਮੇਂ ਬਾਅਦ ਦੁਬਾਰਾ ਕੋਸ਼ਿਸ਼ ਕਰੋ।',
};
const getTranslationNotice = (lang) => translationUnavailable[lang] || translationUnavailable.en;

const farmLabels = {
  hi: { temperature: 'तापमान', rain: 'बारिश की संभावना', rainfall: 'वर्षा', wind: 'हवा की गति' },
  kn: { temperature: 'ತಾಪಮಾನ', rain: 'ಮಳೆಯ ಸಾಧ್ಯತೆ', rainfall: 'ಮಳೆ ಪ್ರಮಾಣ', wind: 'ಗಾಳಿಯ ವೇಗ' },
  mr: { temperature: 'तापमान', rain: 'पावसाची शक्यता', rainfall: 'पाऊस', wind: 'वाऱ्याचा वेग' },
  ta: { temperature: 'வெப்பநிலை', rain: 'மழை வாய்ப்பு', rainfall: 'மழைப்பொழிவு', wind: 'காற்றின் வேகம்' },
  te: { temperature: 'ఉష్ణోగ్రత', rain: 'వర్షం పడే అవకాశం', rainfall: 'వర్షపాతం', wind: 'గాలి వేగం' },
  bn: { temperature: 'তাপমাত্রা', rain: 'বৃষ্টির সম্ভাবনা', rainfall: 'বৃষ্টিপাত', wind: 'বাতাসের গতি' },
  gu: { temperature: 'તાપમાન', rain: 'વરસાદની શક્યતા', rainfall: 'વરસાદ', wind: 'પવનની ઝડપ' },
  ml: { temperature: 'താപനില', rain: 'മഴയ്ക്കുള്ള സാധ്യത', rainfall: 'മഴയുടെ അളവ്', wind: 'കാറ്റിന്റെ വേഗം' },
  pa: { temperature: 'ਤਾਪਮਾਨ', rain: 'ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ', rainfall: 'ਵਰਖਾ', wind: 'ਹਵਾ ਦੀ ਗਤੀ' },
};

function compassLabel(deg) {
  if (deg == null || Number.isNaN(Number(deg))) return '—';
  const dirs = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
  return dirs[Math.round(Number(deg) / 45) % 8];
}

function uvCategory(uv) {
  if (uv == null) return '—';
  const n = Number(uv);
  if (n <= 2) return 'Low';
  if (n <= 5) return 'Moderate';
  if (n <= 7) return 'High';
  if (n <= 10) return 'Very High';
  return 'Extreme';
}

function getAtmosphericTheme(current) {
  const cond = (current?.condition || '').toLowerCase();
  const hour = new Date().getHours();
  const isNight = current?.is_day === false || hour >= 19 || hour < 6;
  if (/rain|drizzle|shower|thunder|storm/.test(cond)) return 'atmo-rain';
  if (isNight) return 'atmo-night';
  if (/cloud|overcast|fog|mist/.test(cond)) return 'atmo-cloudy';
  return 'atmo-sunny';
}

function Modal({ day, onClose, lang = 'en' }) {
  if (!day) return null;
  const ui = getUi(lang);
  const dayName = day.date ? formatWeekday(day.date, lang, day.day === 'Today' ? 0 : 1) : day.day;
  const condLabel = translateCondition(day.condition, lang);
  const uvCat = day.uv !== '—' ? translateUvCategory(uvCategory(day.uv), lang) : '';
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal glass-modal" onClick={(e) => e.stopPropagation()}>
        <button className="modal-close" onClick={onClose} aria-label="Close modal">
          <X size={18} />
        </button>
        <div className="modal-weather">{day.icon}</div>
        <p className="eyebrow">
          {dayName} · {day.date}
        </p>
        <h2>{condLabel}</h2>
        <div className="modal-temp">
          {day.temperature ?? Math.round((day.high + day.low) / 2)}°C{' '}
          <span>
            H: {day.high}° / L: {day.low}°
          </span>
        </div>
        <div className="detail-grid">
          {[
            [ui.rainProb, `${day.rain}%`],
            [ui.wind, `${day.wind} km/h`],
            [ui.humidity, `${day.humidity}%`],
            [ui.uvIndex, day.uv !== '—' ? `${day.uv} (${uvCat})` : '—'],
          ].map(([a, b]) => (
            <div key={a}>
              <small>{a}</small>
              <b>{b}</b>
            </div>
          ))}
        </div>
        <p className="muted">{ui.forecastModalNote}</p>
      </div>
    </div>
  );
}

export default function App() {
  const [page, setPage] = useState('Home');
  const [dark, setDark] = useState(false);
  const [city, setCity] = useState('Bengaluru');
  const [search, setSearch] = useState('');
  const [current, setCurrent] = useState(null);
  const [days, setDays] = useState(demoForecast);
  const [alerts, setAlerts] = useState(demoAlerts);
  const [zones, setZones] = useState(demoZones);
  const [coastal, setCoastal] = useState(demoCoastal);
  const [coords, setCoords] = useState([12.9716, 77.5946]);
  const [selected, setSelected] = useState(null);
  const [mapMode, setMapMode] = useState('temperature');
  const [cellKm, setCellKm] = useState(100);
  const [grid, setGrid] = useState([]);
  const [gridMode, setGridMode] = useState('unavailable');

  // Travel comparison state
  const [travelSearch, setTravelSearch] = useState('');
  const [travelCities, setTravelCities] = useState([]);
  const [travelError, setTravelError] = useState('');

  // Farming & Alerts state
  const [farmCrop, setFarmCrop] = useState('unspecified');
  const [farmData, setFarmData] = useState(null);
  const [localAlertData, setLocalAlertData] = useState(null);
  const [alertLocation, setAlertLocation] = useState('Bengaluru');
  const [preferredLanguage, setPreferredLanguage] = useState('en');
  const [farmBusy, setFarmBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const [locationStatus, setLocationStatus] = useState('Default location · Bengaluru');

  const load = async (lat = coords[0], lon = coords[1], location = city, lang = preferredLanguage) => {
    setLoading(true);
    try {
      const isSearch = lat == null || lon == null;
      const [bundle, z, c, localA] = await Promise.all([
        isSearch ? api.weatherBundleByLocation(location) : api.weatherBundle(lat, lon, location),
        api.zones(lat, lon, cellKm, location),
        api.coastalAlerts(lat, lon, location, lang),
        api.localAlerts(lat, lon, location, lang),
      ]);
      const w = bundle.weather;
      setCurrent(w);
      if (Number.isFinite(w.latitude) && Number.isFinite(w.longitude)) {
        setCoords([w.latitude, w.longitude]);
      }
      setDays(Array.isArray(bundle.forecast) && bundle.forecast.length ? bundle.forecast : demoForecast);
      setLocalAlertData(localA);
      setAlerts(Array.isArray(c) ? c : []);
      setZones([]);
      setGrid(Array.isArray(z?.cells) ? z.cells : []);
      setGridMode(z?.data_mode || 'unavailable');
      setCoastal(Array.isArray(c) ? c : []);
      setLocationStatus(`Live weather · ${w.location || location}`);
    } catch (err) {
      console.error('WeatherGPT API request failed:', err);
      setLocationStatus('Backend unavailable · showing demo data');
      setCurrent(null);
      setDays(demoForecast);
      setAlerts(demoAlerts);
      setZones(demoZones);
      setGrid([]);
      setGridMode('unavailable');
      setCoastal(demoCoastal);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // Preload quick travel comparison cities (Goa & Manali) cleanly
    Promise.allSettled([api.weatherBundleByLocation('Goa'), api.weatherBundleByLocation('Manali')]).then(
      (results) => {
        const loaded = results
          .filter((r) => r.status === 'fulfilled')
          .map((r) => ({ weather: r.value.weather, forecast: r.value.forecast }));
        if (loaded.length) setTravelCities(loaded);
      }
    );
  }, []);

  const locate = () => {
    if (!navigator.geolocation) {
      setLocationStatus('Geolocation not supported');
      return;
    }
    setLocationStatus('Getting your location…');
    navigator.geolocation.getCurrentPosition(
      (p) => {
        const c = [p.coords.latitude, p.coords.longitude];
        setCoords(c);
        setLocationStatus('Using your device location');
        load(c[0], c[1], city);
      },
      () => setLocationStatus('Location permission denied · showing Bengaluru'),
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const doSearch = () => {
    if (search.trim()) {
      const next = search.trim();
      setCity(next);
      setAlertLocation(next);
      setSearch('');
      setLocationStatus(`Searching weather for ${next}…`);
      load(null, null, next);
    }
  };

  const handleLanguageChange = (newLang) => {
    setPreferredLanguage(newLang);
  };

  const refreshGrid = async (km = cellKm) => {
    setCellKm(km);
    try {
      const result = await api.zones(coords[0], coords[1], km, city);
      setGrid(result.cells || []);
      setGridMode(result.data_mode || 'unavailable');
    } catch {
      setGrid([]);
      setGridMode('unavailable');
    }
  };

  const addTravelCity = async () => {
    if (!travelSearch.trim()) return;
    setTravelError('');
    try {
      const bundle = await api.weatherBundleByLocation(travelSearch.trim());
      setTravelCities((prev) => {
        const filtered = prev.filter(
          (item) => item.weather.location?.toLowerCase() !== bundle.weather.location?.toLowerCase()
        );
        return [{ weather: bundle.weather, forecast: bundle.forecast }, ...filtered].slice(0, 4);
      });
      setTravelSearch('');
    } catch {
      setTravelError('Could not retrieve a forecast for this destination. Check the spelling or backend connection.');
    }
  };

  const loadLocalAlerts = async (language = preferredLanguage, requestedLocation = alertLocation || city) => {
    try {
      setLocalAlertData(await api.localAlerts(null, null, requestedLocation, language));
    } catch (e) {
      let message = 'Unable to retrieve alerts.';
      try {
        const parsed = JSON.parse(String(e.message).replace(/^API \d+: /, ''));
        message = parsed.detail || message;
      } catch {}
      setLocalAlertData({ error: message });
    }
  };

  const fmtFarmDate = (iso) => {
    try {
      const lc = (preferredLanguage === 'od' ? 'or' : preferredLanguage) + '-IN';
      const loc = Intl.DateTimeFormat.supportedLocalesOf([lc]).length ? lc : 'en-IN';
      return new Date(iso + 'T12:00:00').toLocaleDateString(loc, { day: 'numeric', month: 'short' });
    } catch {
      return iso;
    }
  };

  const loadFarm = async () => {
    setFarmBusy(true);
    try {
      setFarmData(await api.farmingAdvisory(coords[0], coords[1], city, farmCrop, preferredLanguage));
    } catch {
      setFarmData({ error: 'Farming advisory service is unavailable. Start the backend and try again.' });
    } finally {
      setFarmBusy(false);
    }
  };

  useEffect(() => {
    loadLocalAlerts(preferredLanguage, city);
    setAlertLocation(city);
    api
      .coastalAlerts(coords[0], coords[1], city, preferredLanguage)
      .then((res) => {
        setCoastal(res);
        setAlerts(res);
      })
      .catch(() => {});
  }, [city, coords[0], coords[1], preferredLanguage]);

  useEffect(() => {
    if (page === 'Farming Weather') loadFarm();
  }, [page, city, coords[0], coords[1], preferredLanguage, farmCrop]);

  const aqi = fmt(current?.aqi ?? 42);
  const aqiCat = current?.aqi_category || (aqi <= 50 ? 'Good' : aqi <= 100 ? 'Moderate' : aqi <= 150 ? 'Sensitive' : 'Poor');
  const uvVal = current?.uv_index;
  const windDeg = current?.wind_direction_deg;
  const ui = getUi(preferredLanguage);
  const atmoTheme = useMemo(() => getAtmosphericTheme(current), [current]);
  const localizedPageMap = {
    Home: ui.navHome,
    'Weather Map': ui.navMap,
    '10-Day Forecast': ui.tenDayForecast,
    AQI: ui.navAqi,
    'Travel Weather': ui.navTravel,
    Alerts: ui.navAlerts,
    'Farming Weather': ui.navFarming,
    'Coastal Alerts': ui.navCoastal,
    'AI Chatbot': ui.navChat,
    Settings: ui.settings,
  };

  const homeLocalAlerts = localAlertData?.alerts?.length ? localAlertData.alerts : [];

  return (
    <div className={`app ${atmoTheme} ${dark ? 'dark' : ''}`}>
      <Sidebar
        page={page}
        setPage={setPage}
        dark={dark}
        setDark={setDark}
        preferredLanguage={preferredLanguage}
      />
      <main className="main">
        <header className="topbar">
          <div className="mobile-brand">
            <CloudSun size={20} /> WeatherGPT
          </div>
          <div className="topbar-controls">
            <div className="top-lang-wrap" title="Switch language">
              <Globe size={15} />
              <select
                className="lang-switcher"
                value={preferredLanguage}
                onChange={(e) => handleLanguageChange(e.target.value)}
                aria-label="Global language switcher"
              >
                {LANGUAGE_OPTIONS.map((opt) => (
                  <option key={opt.code} value={opt.code}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="top-location">
              <MapPin size={15} />
              <span>{current?.location || city}</span>
              <button onClick={locate} title="Use my device location" aria-label="Use my location">
                <LocateFixed size={15} />
              </button>
            </div>
          </div>
        </header>

        {page === 'AI Chatbot' ? (
          <Chat
            location={current?.location || city}
            coords={coords}
            preferredLanguage={preferredLanguage}
            setPreferredLanguage={handleLanguageChange}
            onBack={() => setPage('Home')}
          />
        ) : (
          <>
            <section className="hero glass-card">
              <div>
                <p className="eyebrow">{ui.eyebrow}</p>
                <h1>
                  {page === 'Home' ? (
                    <>
                      {ui.weatherIn} <span>{current?.location || city}</span>
                    </>
                  ) : (
                    <span>{localizedPageMap[page] || page}</span>
                  )}
                </h1>
                <p>{ui.heroSub}</p>
              </div>
              <div className="searchbar">
                <Search size={18} />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && doSearch()}
                  placeholder={ui.searchPlaceholder}
                />
                <button onClick={doSearch}>{ui.searchBtn}</button>
              </div>
            </section>

            {page === 'Home' && (
              <>
                <section className="top-grid">
                  <div className="current-card bento-hero">
                    <div className="current-main">
                      <div>
                        <p>
                          <MapPin size={15} /> {current?.location || city}
                          {current?.state_ut ? ` · ${current.state_ut}` : ''}
                        </p>
                        <strong>{current?.temperature ?? 28}°C</strong>
                        <h3>{translateCondition(current?.condition || 'Partly Cloudy', preferredLanguage)}</h3>
                        <span>
                          {ui.feelsLike} {current?.feels_like ?? current?.temperature ?? 28}°C · H: {current?.high ?? 30}°C · L:{' '}
                          {current?.low ?? 20}°C
                        </span>
                      </div>
                      <div className="big-weather">{current?.icon || '🌤️'}</div>
                    </div>

                    <div className="current-stats">
                      <div>
                        <Droplets size={16} />
                        <span>
                          {ui.humidity}
                          <b>{current?.humidity ?? 72}%</b>
                        </span>
                      </div>
                      <div>
                        <Wind size={16} />
                        <span>
                          {ui.wind}
                          <b>
                            {current?.wind_kph ?? 12} km/h {compassLabel(windDeg)}
                          </b>
                        </span>
                      </div>
                      <div>
                        <Sun size={16} />
                        <span>
                          {ui.uvIndex}
                          <b>
                            {uvVal != null
                              ? `${uvVal} (${translateUvCategory(uvCategory(uvVal), preferredLanguage)})`
                              : '—'}
                          </b>
                        </span>
                      </div>
                      <div>
                        <Sunrise size={16} />
                        <span>
                          {ui.sun}
                          <b>
                            {current?.sunrise || '06:15'} / {current?.sunset || '18:05'}
                          </b>
                        </span>
                      </div>
                    </div>
                    <small className="data-source">
                      {current?.source || 'Open-Meteo'} ·{' '}
                      {current?.observed_at ? new Date(current.observed_at).toLocaleTimeString() : '—'}
                      {current?.confidence ? ` · ${ui.confidence}: ${current.confidence}` : ''}
                    </small>
                  </div>

                  <div className="forecast-card card glass-card">
                    <div className="card-heading">
                      <h3>
                        <CalendarDays /> {ui.tenDayForecast}
                      </h3>
                      <button onClick={() => setPage('10-Day Forecast')}>
                        {ui.viewDetails} <ArrowRight size={15} />
                      </button>
                    </div>
                    <div className="forecast-strip">
                      {days.slice(0, 7).map((d, i) => (
                        <button className="forecast-day" key={i} onClick={() => setSelected(d)}>
                          <b>{formatWeekday(d.date, preferredLanguage, i)}</b>
                          <small>{d.date}</small>
                          <span>{d.icon}</span>
                          <strong>{d.temperature}°C</strong>
                          <small>
                            H: {d.high}° · L: {d.low}°
                          </small>
                          <small>
                            {ui.rain} {d.rain}%
                          </small>
                        </button>
                      ))}
                    </div>
                  </div>
                </section>

                <section className="dashboard-grid">
                  <div className="map-card card glass-card">
                    <div className="card-heading">
                      <h3>
                        <MapPin /> {ui.spatialMap}
                      </h3>
                      <div className="map-controls">
                        <button onClick={locate}>
                          <Navigation size={14} /> {ui.locate}
                        </button>
                      </div>
                    </div>
                    <div className="map-layer-controls">
                      <button
                        className={mapMode === 'temperature' ? 'active' : ''}
                        onClick={() => setMapMode('temperature')}
                      >
                        {ui.temperature}
                      </button>
                      <button
                        className={mapMode === 'rainfall' ? 'active' : ''}
                        onClick={() => setMapMode('rainfall')}
                      >
                        {ui.rainfall}
                      </button>
                      <button className={mapMode === 'risk' ? 'active' : ''} onClick={() => setMapMode('risk')}>
                        {ui.weatherRisk}
                      </button>
                      <select value={cellKm} onChange={(e) => refreshGrid(Number(e.target.value))}>
                        <option value={100}>{ui.grid100}</option>
                        <option value={200}>{ui.grid200}</option>
                      </select>
                    </div>
                    <div className="map-wrap">
                      <WeatherMap zones={zones} cells={grid} center={coords} layer={mapMode} cellKm={cellKm} />
                    </div>
                    <p className="map-note">
                      {current?.location || city} · {gridMode}. {ui.mapNoteSuffix}
                    </p>
                    <button className="text-action" onClick={() => setPage('Weather Map')}>
                      {ui.openFullMap} <ArrowRight size={15} />
                    </button>
                  </div>

                  <div className="aqi-card card glass-card">
                    <div className="card-heading">
                      <h3>
                        <Leaf /> {ui.airQualityUv}
                      </h3>
                      <button onClick={() => setPage('AQI')}>
                        {ui.details} <ArrowRight size={14} />
                      </button>
                    </div>
                    <div className="aqi-gauge">
                      <div className="gauge-inner">
                        <b>{aqi}</b>
                        <strong>{translateAqiCategory(aqiCat, preferredLanguage)}</strong>
                      </div>
                    </div>
                    <div className="mini-metrics-row">
                      <div>
                        <small>PM2.5</small>
                        <b>{current?.pm25 ?? '—'} µg/m³</b>
                      </div>
                      <div>
                        <small>PM10</small>
                        <b>{current?.pm10 ?? '—'} µg/m³</b>
                      </div>
                      <div>
                        <small>UV</small>
                        <b>{uvVal ?? '—'}</b>
                      </div>
                    </div>
                    <div className="wind-compass-chip">
                      <Compass size={14} />
                      <span>
                        {ui.wind} {current?.wind_kph ?? 12} km/h {compassLabel(windDeg)}
                        {current?.wind_gusts_kmh ? ` · ${ui.gusts} ${current.wind_gusts_kmh} km/h` : ''}
                      </span>
                    </div>
                  </div>

                  <div className="travel-card card glass-card">
                    <div className="card-heading">
                      <h3>
                        <Plane /> {ui.travelWeather}
                      </h3>
                      <button onClick={() => setPage('Travel Weather')}>
                        {ui.compare} <ArrowRight size={14} />
                      </button>
                    </div>
                    <div className="travel-pics">
                      {travelCities.length > 0 ? (
                        travelCities.slice(0, 2).map((t) => (
                          <div key={t.weather.location}>
                            <span>{t.weather.icon}</span>
                            <b>{t.weather.location}</b>
                            <strong>{Math.round(t.weather.temperature)}°C</strong>
                          </div>
                        ))
                      ) : (
                        <p className="muted">{ui.loadingCities}</p>
                      )}
                    </div>
                    <p className="muted">{ui.travelSub}</p>
                  </div>

                  <div className="alerts-card card glass-card">
                    <div className="card-heading">
                      <h3>
                        <Bell /> {ui.localCoastalAlerts}
                      </h3>
                      <button onClick={() => setPage('Alerts')}>
                        {ui.viewAll} <ArrowRight size={14} />
                      </button>
                    </div>
                    {homeLocalAlerts.slice(0, 2).map((a, i) => (
                      <div className={`alert-row ${String(a.severity || 'low').toLowerCase()}`} key={`loc-${i}`}>
                        <span className="alert-symbol">{a.severity === 'high' ? '⚠️' : '🌤️'}</span>
                        <div>
                          <b>{a.headline}</b>
                          <small>{a.location}</small>
                          <p>{a.detail}</p>
                        </div>
                        <label>{a.severity_label || a.severity}</label>
                      </div>
                    ))}
                    {alerts.slice(0, 2).map((a, i) => (
                      <div
                        className={`alert-row ${String(a.level || a.severity || 'Moderate').toLowerCase()}`}
                        key={`c-${i}`}
                      >
                        <span className="alert-symbol">🌊</span>
                        <div>
                          <b>{a.type || a.title}</b>
                          <small>{a.area || a.location}</small>
                          <p>{a.detail || a.description}</p>
                        </div>
                        <label>{a.level || a.severity || 'Info'}</label>
                      </div>
                    ))}
                  </div>

                  <div className="farm-card card glass-card">
                    <div className="card-heading">
                      <h3>
                        <Tractor /> {ui.farmingWeather}
                      </h3>
                      <button onClick={() => setPage('Farming Weather')}>
                        {ui.cropCalendar} <ArrowRight size={14} />
                      </button>
                    </div>
                    <div className="farm-content">
                      <span>🌱</span>
                      <div>
                        <b>{ui.farmingTitle}</b>
                        <p>{ui.farmingDesc}</p>
                      </div>
                    </div>
                  </div>

                  <div className="coastal-card card glass-card">
                    <div className="card-heading">
                      <h3>
                        <Waves /> {ui.coastalAlerts}
                      </h3>
                      <button onClick={() => setPage('Coastal Alerts')}>
                        {ui.viewAll} <ArrowRight size={14} />
                      </button>
                    </div>
                    <p>{ui.coastalDesc}</p>
                    {coastal.slice(0, 2).map((c, i) => (
                      <div className="coast-mini" key={i}>
                        <b>{c.name}</b>
                        <span className={`pill ${c.level.toLowerCase()}`}>{c.level}</span>
                        <small>{c.headline}</small>
                      </div>
                    ))}
                  </div>

                  <div className="chat-preview card glass-card">
                    <div className="bot-illustration">
                      <CloudSun size={42} />
                    </div>
                    <div className="chat-preview-text">
                      <h3>{ui.askAiTitle}</h3>
                      <p>{ui.askAiDesc}</p>
                      <button onClick={() => setPage('AI Chatbot')}>
                        {ui.openChat} <ArrowRight size={15} />
                      </button>
                    </div>
                  </div>
                </section>
              </>
            )}

            {page === 'Weather Map' && (
              <section className="page-card card glass-card">
                <div className="card-heading">
                  <h2>Spatial weather map</h2>
                  <button onClick={locate}>
                    <LocateFixed size={15} /> Use my location
                  </button>
                </div>
                <div className="map-layer-controls">
                  <button
                    className={mapMode === 'temperature' ? 'active' : ''}
                    onClick={() => setMapMode('temperature')}
                  >
                    Temperature
                  </button>
                  <button className={mapMode === 'rainfall' ? 'active' : ''} onClick={() => setMapMode('rainfall')}>
                    Rainfall
                  </button>
                  <button className={mapMode === 'risk' ? 'active' : ''} onClick={() => setMapMode('risk')}>
                    Weather Risk
                  </button>
                  <select value={cellKm} onChange={(e) => refreshGrid(Number(e.target.value))}>
                    <option value={100}>100 km grid</option>
                    <option value={200}>200 km grid</option>
                  </select>
                </div>
                <WeatherMap zones={zones} cells={grid} center={coords} layer={mapMode} cellKm={cellKm} />
                <p className="muted">
                  Grid status: {gridMode}. Values are forecast samples at grid-cell centres; use official IMD warnings
                  for safety decisions.
                </p>
              </section>
            )}

            {page === '10-Day Forecast' && (
              <section className="page-card card glass-card">
                <h2>10-Day forecast for {current?.location || city}</h2>
                <p className="muted">
                  Today shows the current temperature. Future days show expected daily averages, high/low, rain, wind,
                  and UV index.
                </p>
                <div className="forecast-list">
                  {days.map((d, i) => (
                    <button key={i} onClick={() => setSelected(d)}>
                      <span>{d.icon}</span>
                      <b>
                        {d.day} · {d.date}
                      </b>
                      <span>{d.condition}</span>
                      <b>{d.temperature}°C</b>
                      <small>
                        H {d.high}° · L {d.low}°
                      </small>
                      <small>
                        Rain {d.rain}% · Wind {d.wind} km/h · UV {d.uv}
                      </small>
                      <ArrowRight size={16} />
                    </button>
                  ))}
                </div>
              </section>
            )}

            {page === 'Alerts' && (
              <section className="page-card card glass-card">
                <h2>Local weather alerts</h2>
                <div className="travel-search">
                  <input
                    value={alertLocation}
                    onChange={(e) => setAlertLocation(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && loadLocalAlerts(preferredLanguage, alertLocation)}
                    placeholder="Enter city for alerts"
                  />
                  <select
                    value={preferredLanguage}
                    onChange={(e) => {
                      handleLanguageChange(e.target.value);
                      loadLocalAlerts(e.target.value, alertLocation);
                    }}
                  >
                    {LANGUAGE_OPTIONS.map((opt) => (
                      <option key={opt.code} value={opt.code}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                  <button onClick={() => loadLocalAlerts(preferredLanguage, alertLocation)}>Get alerts</button>
                </div>
                {localAlertData?.error && <p className="error-text">{localAlertData.error}</p>}
                {localAlertData?.translation_available === false && (
                  <p className="error-text">{getTranslationNotice(preferredLanguage)}</p>
                )}
                {localAlertData?.alerts?.map((a, i) => (
                  <div className="wide-alert" key={i}>
                    <Bell />
                    <div>
                      <b>{a.translation_available === false ? getTranslationNotice(preferredLanguage) : a.headline}</b>
                      <p>{a.translation_available === false ? '' : a.detail}</p>
                      <small>
                        {a.location} · {a.issued_at} · {a.source} · Data: {a.source_mode}
                      </small>
                    </div>
                    <span className={`pill ${a.severity}`}>{a.severity_label || a.severity}</span>
                  </div>
                ))}
                <p className="muted">
                  {localAlertData?.notice || 'Forecast-derived alerts are generated from retrieved weather thresholds.'}
                </p>
                <h3>Coastal bulletin records</h3>
                {alerts.map((a, i) => (
                  <div className="wide-alert" key={`coast-${i}`}>
                    <Waves />
                    <div>
                      <b>
                        {a.type || a.title} — {a.area || a.location}
                      </b>
                      <p>{a.detail || a.description}</p>
                      <small>
                        {a.time || a.issued_at || 'Issue time unavailable'} · {a.source || 'Coastal database record'}
                      </small>
                    </div>
                    <span className="pill moderate">{a.level || a.severity || 'Info'}</span>
                  </div>
                ))}
              </section>
            )}

            {page === 'Coastal Alerts' && (
              <section className="page-card card glass-card">
                <h2>Coastal and marine alerts</h2>
                {preferredLanguage !== 'en' && coastal.some((c) => !c.headline) && (
                  <p className="error-text">{getTranslationNotice(preferredLanguage)}</p>
                )}
                <p className="muted">
                  Coastal advisories combine forecast conditions with official IMD / INCOIS / port bulletins. Verify
                  harbour flags directly with INCOIS before departure.
                </p>
                {coastal.map((c, i) => (
                  <div className="wide-alert" key={i}>
                    <Waves />
                    <div>
                      <b>
                        {c.name}: {c.headline}
                      </b>
                      <p>{c.detail}</p>
                      {c.advisory && <p>{c.advisory}</p>}
                      <small>{c.source || 'Backend coastal alert record'}</small>
                    </div>
                    <span className={`pill ${c.level.toLowerCase()}`}>{c.level}</span>
                  </div>
                ))}
              </section>
            )}

            {page === 'AQI' && (
              <section className="page-card card glass-card">
                <h2>Air quality & UV near {current?.location || city}</h2>
                <div className="aqi-large">
                  {aqi}
                  <span>{aqiCat} (US AQI)</span>
                </div>
                <div className="detail-grid">
                  <div>
                    <small>PM2.5</small>
                    <b>{current?.pm25 ?? '—'} µg/m³</b>
                  </div>
                  <div>
                    <small>PM10</small>
                    <b>{current?.pm10 ?? '—'} µg/m³</b>
                  </div>
                  <div>
                    <small>UV Index</small>
                    <b>{uvVal != null ? `${uvVal} (${uvCategory(uvVal)})` : '—'}</b>
                  </div>
                  <div>
                    <small>Data Source</small>
                    <b>Open-Meteo Air Quality API</b>
                  </div>
                </div>
                <p className="muted">
                  {aqi <= 50
                    ? 'Air quality is satisfactory with little to no risk.'
                    : aqi <= 100
                    ? 'Acceptable air quality; unusually sensitive individuals should monitor symptoms.'
                    : 'Sensitive groups should reduce prolonged outdoor exertion and consider wearing an N95 mask.'}
                </p>
              </section>
            )}

            {page === 'Travel Weather' && (
              <section className="page-card card glass-card">
                <h2>Travel weather comparison</h2>
                <p className="muted">Add destinations to compare live temperatures, rain risk, wind, and AQI side-by-side.</p>
                <div className="travel-search">
                  <input
                    value={travelSearch}
                    onChange={(e) => setTravelSearch(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && addTravelCity()}
                    placeholder="Add destination (e.g. Goa, Mysuru, Mumbai, Kochi)"
                  />
                  <button onClick={addTravelCity}>
                    <Plus size={15} /> Compare city
                  </button>
                </div>
                {travelError && <p className="error-text">{travelError}</p>}
                <div className="travel-compare-grid">
                  {travelCities.map((item) => (
                    <div className="travel-compare-card" key={item.weather.location}>
                      <div className="travel-compare-head">
                        <div>
                          <small>{item.weather.state_ut || 'India'}</small>
                          <h3>{item.weather.location}</h3>
                        </div>
                        <span className="travel-icon">{item.weather.icon}</span>
                      </div>
                      <div className="travel-compare-temp">{item.weather.temperature}°C</div>
                      <p>{item.weather.condition}</p>
                      <div className="detail-grid">
                        <div>
                          <small>Rain chance</small>
                          <b>{item.weather.rain_probability ?? '—'}%</b>
                        </div>
                        <div>
                          <small>Wind</small>
                          <b>{item.weather.wind_kph} km/h</b>
                        </div>
                        <div>
                          <small>AQI</small>
                          <b>{item.weather.aqi ?? '—'}</b>
                        </div>
                        <div>
                          <small>UV</small>
                          <b>{item.weather.uv_index ?? '—'}</b>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {page === 'Farming Weather' && (
              <section className="page-card card glass-card">
                <h2>{farmData?.ui_labels?.title || 'Farming weather advisory'}</h2>
                <p className="muted">
                  {farmData?.ui_labels?.intro ||
                    'Choose a crop to see its usual sowing and harvest seasons, plus weather-suitable workdays for the next 10 days.'}
                </p>
                <div className="travel-search">
                  <select
                    value={preferredLanguage}
                    onChange={(e) => handleLanguageChange(e.target.value)}
                    aria-label="Advisory language"
                  >
                    {LANGUAGE_OPTIONS.map((opt) => (
                      <option key={opt.code} value={opt.code}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                  <select value={farmCrop} onChange={(e) => setFarmCrop(e.target.value)}>
                    <option value="unspecified">{farmData?.ui_labels?.select_crop || 'Select a crop'}</option>
                    <option>Rice</option>
                    <option>Maize</option>
                    <option>Ragi</option>
                    <option>Sugarcane</option>
                    <option>Cotton</option>
                    <option>Groundnut</option>
                    <option>Tomato</option>
                    <option>Millet</option>
                    <option>Wheat</option>
                    <option>Soybean</option>
                    <option>Potato</option>
                    <option>Chickpea</option>
                    <option>Onion</option>
                    <option>Turmeric</option>
                  </select>
                  <button onClick={loadFarm} disabled={farmBusy}>
                    {farmBusy ? farmData?.ui_labels?.loading || 'Loading…' : farmData?.ui_labels?.get_button || 'Get crop calendar & advisory'}
                  </button>
                </div>
                {farmData?.error && <p className="error-text">{farmData.error}</p>}
                {farmData?.translation_available === false && (
                  <p className="error-text">{getTranslationNotice(preferredLanguage)}</p>
                )}
                {farmData?.translation_partial && <p className="muted">{farmData.translation_notice}</p>}
                {farmData?.current && (
                  <>
                    <div className="detail-grid">
                      <div>
                        <small>{farmData?.ui_labels?.temperature || farmLabels[preferredLanguage]?.temperature || 'Temperature'}</small>
                        <b>{farmData.current.temperature_c}°C</b>
                      </div>
                      <div>
                        <small>{farmData?.ui_labels?.rain || farmLabels[preferredLanguage]?.rain || 'Rain probability'}</small>
                        <b>{farmData.current.rain_probability_pct}%</b>
                      </div>
                      <div>
                        <small>{farmData?.ui_labels?.rainfall || farmLabels[preferredLanguage]?.rainfall || 'Rainfall now'}</small>
                        <b>{farmData.current.rainfall_mm} mm</b>
                      </div>
                      <div>
                        <small>{farmData?.ui_labels?.wind || farmLabels[preferredLanguage]?.wind || 'Wind speed'}</small>
                        <b>{farmData.current.wind_kmh} km/h</b>
                      </div>
                    </div>
                    {farmData.translation_available !== false && (
                      <>
                        <div className="crop-calendar">
                          <h3>
                            {farmData.crop_plan?.name || farmCrop} · {farmData.ui_labels?.crop_calendar || 'Crop calendar'}
                          </h3>
                          <div className="crop-calendar-grid">
                            <div>
                              <small>{farmData.ui_labels?.best_sowing_period || 'Best sowing period'}</small>
                              <b>{farmData.crop_plan?.best_sowing_period}</b>
                            </div>
                            <div>
                              <small>{farmData.ui_labels?.usual_harvest_period || 'Usual harvest period'}</small>
                              <b>{farmData.crop_plan?.usual_harvest_period}</b>
                            </div>
                            <div>
                              <small>{farmData.ui_labels?.typical_duration || 'Typical crop duration'}</small>
                              <b>{farmData.crop_plan?.typical_duration}</b>
                            </div>
                            <div>
                              <small>{farmData.ui_labels?.current_season || 'Current season'}</small>
                              <b>{farmData.crop_plan?.season_status}</b>
                            </div>
                          </div>
                          <p className="muted">{farmData.crop_plan?.regional_note}</p>
                        </div>
                        <h3>{farmData.ui_labels?.weather_windows || 'Weather-suitable days in the next 10 days'}</h3>
                        <div className="crop-window-grid">
                          <div>
                            <small>{farmData.ui_labels?.sowing_days || 'Sowing / transplanting'}</small>
                            <b>
                              {farmData.next_10_day_windows?.sowing_or_transplanting_days?.length
                                ? farmData.next_10_day_windows.sowing_or_transplanting_days.map(fmtFarmDate).join(', ')
                                : farmData.ui_labels?.no_sowing_window || 'No suitable dry window identified'}
                            </b>
                          </div>
                          <div>
                            <small>{farmData.ui_labels?.harvest_days || 'Harvesting / drying'}</small>
                            <b>
                              {farmData.next_10_day_windows?.dry_harvest_days?.length
                                ? farmData.next_10_day_windows.dry_harvest_days.map(fmtFarmDate).join(', ')
                                : farmData.ui_labels?.no_harvest_window || 'No suitable dry window identified'}
                            </b>
                          </div>
                          <div>
                            <small>{farmData.ui_labels?.spraying_days || 'Calmer spraying window'}</small>
                            <b>
                              {farmData.next_10_day_windows?.calmer_spray_days?.length
                                ? farmData.next_10_day_windows.calmer_spray_days.map(fmtFarmDate).join(', ')
                                : farmData.ui_labels?.no_spray_window || 'No suitable calm window identified'}
                            </b>
                          </div>
                        </div>
                        <p className="muted">{farmData.next_10_day_windows?.note}</p>
                        {farmData.activities.map((a, i) => (
                          <div className="wide-alert farm-advice" key={i}>
                            <Leaf />
                            <div>
                              <b>{a.activity}</b>
                              <p>{a.advice}</p>
                            </div>
                          </div>
                        ))}
                        <small className="muted">{farmData.source}</small>
                      </>
                    )}
                  </>
                )}
              </section>
            )}

            {page === 'Settings' && (
              <section className="page-card card glass-card">
                <h2>Settings</h2>
                <p>Location preference: {locationStatus}</p>
                <button className="primary-btn" onClick={locate}>
                  Enable device location
                </button>
                <button className="primary-btn secondary" onClick={() => setDark(!dark)}>
                  Toggle dark mode
                </button>
                <p className="muted">
                  WeatherGPT · API: {import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}
                </p>
              </section>
            )}
          </>
        )}

        <footer className="app-footer">
          <span>
            {loading ? (
              <>
                <RefreshCw size={13} /> {ui.refreshing}
              </>
            ) : (
              ui.footerTitle
            )}
          </span>
          <span>{ui.footerDisclaimer}</span>
        </footer>
      </main>
      <Modal day={selected} onClose={() => setSelected(null)} lang={preferredLanguage} />
    </div>
  );
}
