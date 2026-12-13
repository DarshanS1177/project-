// Use an explicit URL when configured; otherwise use the same host that served the frontend.
// This makes the app work from a phone on the same Wi-Fi network (not phone-localhost).
const DEFAULT_API_HOST = typeof window !== 'undefined' ? window.location.hostname : 'localhost';
const BASE = (import.meta.env.VITE_API_BASE_URL || `${window.location.protocol}//${DEFAULT_API_HOST}:8000`).replace(/\/$/, '');

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`API ${res.status}: ${detail}`);
  }
  return res.json();
}

const locationQuery = (lat, lon, location = 'Bengaluru') =>
  lat != null && lon != null
    ? `lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}&location=${encodeURIComponent(location)}`
    : `location=${encodeURIComponent(location)}`;

const weatherPath = (lat, lon, location = 'Bengaluru') =>
  `/api/v1/weather?${locationQuery(lat, lon, location)}`;

const iconFor = (condition) =>
  /thunder|storm/i.test(condition || '')
    ? '⛈️'
    : /rain|drizzle|shower/i.test(condition || '')
    ? '🌧️'
    : /fog|mist/i.test(condition || '')
    ? '🌫️'
    : /cloud|overcast/i.test(condition || '')
    ? '⛅'
    : '☀️';

function mapWeather(payload) {
  const w = payload.weather || {};
  const today = w.daily_10_day?.[0] || {};
  return {
    location: w.location_name,
    latitude: w.latitude,
    longitude: w.longitude,
    state_ut: w.state_ut,
    rain_probability: w.rain_probability_pct,
    precipitation_mm: w.precipitation_mm,
    temperature: w.temp_c,
    feels_like: w.feels_like_c,
    condition: w.condition,
    icon: iconFor(w.condition),
    high: today.temp_max_c,
    low: today.temp_min_c,
    humidity: w.humidity_pct,
    wind_kph: w.wind_speed_kmh,
    wind_direction_deg: w.wind_direction_deg,
    wind_gusts_kmh: w.wind_gusts_kmh,
    uv_index: w.uv_index ?? today.uv_index_max ?? null,
    sunrise: w.sunrise ?? today.sunrise ?? null,
    sunset: w.sunset ?? today.sunset ?? null,
    is_day: w.is_day,
    aqi: w.aqi,
    aqi_category: w.aqi_category,
    pm25: w.pm25,
    pm10: w.pm10,
    source: (w.sources || []).map((s) => s.source_name).join(', ') || w.mode,
    observed_at: w.fetched_at,
    freshness: w.freshness,
    mode: w.mode,
    confidence: payload.confidence_label,
    confidence_score: payload.confidence_score,
    daily_10_day: w.daily_10_day,
    cards: payload.cards,
    coastal_summary: payload.coastal_summary,
  };
}

function mapForecast(payload) {
  return (payload.weather?.daily_10_day || []).map((d, i) => ({
    day:
      i === 0
        ? 'Today'
        : new Date(d.date + 'T12:00:00').toLocaleDateString('en-IN', { weekday: 'short' }),
    date: d.date,
    temperature: Math.round(
      i === 0
        ? payload.weather?.temp_c ?? d.temp_mean_c ?? (d.temp_max_c + d.temp_min_c) / 2
        : d.temp_mean_c ?? (d.temp_max_c + d.temp_min_c) / 2
    ),
    high: Math.round(d.temp_max_c),
    low: Math.round(d.temp_min_c),
    condition: d.condition,
    icon: iconFor(d.condition),
    rain: Math.round(d.rain_probability_pct),
    wind: Math.round(d.wind_speed_max_kmh),
    humidity: Math.round(payload.weather?.humidity_pct || 0),
    uv: d.uv_index_max != null ? d.uv_index_max : '—',
  }));
}

function mapCoastal(payload) {
  return (payload.active_alerts || []).map((a) => ({
    name: a.point_name,
    type: a.alert_type || 'Coastal alert',
    title: a.headline,
    headline: a.headline,
    area: `${a.point_name}, ${a.state_ut}`,
    detail: a.description,
    advisory: a.fishermen_advisory,
    level: a.severity || 'Info',
    time: a.issued_at,
    source: a.source,
  }));
}

export const api = {
  async currentWeather(lat = 12.9716, lon = 77.5946, location = 'Bengaluru') {
    const p = await request(weatherPath(lat, lon, location));
    return mapWeather(p);
  },
  async forecast(lat = 12.9716, lon = 77.5946, location = 'Bengaluru') {
    const p = await request(weatherPath(lat, lon, location));
    return mapForecast(p);
  },
  async weatherBundle(lat = 12.9716, lon = 77.5946, location = 'Bengaluru') {
    const p = await request(weatherPath(lat, lon, location));
    return { weather: mapWeather(p), forecast: mapForecast(p), raw: p };
  },
  async weatherBundleByLocation(location) {
    const p = await request(weatherPath(null, null, location));
    return { weather: mapWeather(p), forecast: mapForecast(p), raw: p };
  },
  async localAlerts(lat, lon, location, language = 'en') {
    const q = new URLSearchParams({ location, language });
    if (lat != null && lon != null) {
      q.set('lat', lat);
      q.set('lon', lon);
    }
    return request(`/api/v1/alerts/local?${q.toString()}`);
  },
  async alerts(lat = 12.9716, lon = 77.5946, location = 'Bengaluru', language = 'en') {
    const q = new URLSearchParams({ language });
    const base = locationQuery(lat, lon, location);
    return mapCoastal(await request(`/api/v1/alerts/coastal?${base}&${q.toString()}`));
  },
  async zones(lat = 12.9716, lon = 77.5946, cellKm = 100, location = 'Bengaluru') {
    return request(`/api/v1/weather/map-grid?${locationQuery(lat, lon, location)}&cell_km=${cellKm}`);
  },
  async farmingAdvisory(lat, lon, location, crop = 'unspecified', language = 'en') {
    const q = new URLSearchParams({ location, crop, language });
    if (lat != null && lon != null) {
      q.set('lat', lat);
      q.set('lon', lon);
    }
    return request(`/api/v1/farming/advisory?${q.toString()}`);
  },
  async currentWeatherByLocation(location) {
    const p = await request(weatherPath(null, null, location));
    return mapWeather(p);
  },
  async forecastByLocation(location) {
    const p = await request(weatherPath(null, null, location));
    return mapForecast(p);
  },
  async coastalAlerts(lat = 12.9716, lon = 77.5946, location = 'Bengaluru', language = 'en') {
    const q = new URLSearchParams({ language });
    const base = locationQuery(lat, lon, location);
    return mapCoastal(await request(`/api/v1/alerts/coastal?${base}&${q.toString()}`));
  },
  async ask(payload) {
    const body = {
      query: payload.query || payload.message,
      location: payload.location,
      language: (payload.language || 'en').split('-')[0],
      role: payload.role || 'general',
      history: payload.history || [],
    };
    if (payload.lat != null && payload.lon != null) {
      body.lat = payload.lat;
      body.lon = payload.lon;
    }
    const p = await request('/api/v1/chat', {
      method: 'POST',
      body: JSON.stringify(body),
    });
    const weatherSources = (p.weather?.sources || []).map((s) => ({
      title: s.source_name,
      name: s.source_name,
      source_mode: s.source_mode,
    }));
    return {
      ...p,
      answer: p.localized_answer || p.answer,
      sources: [...(p.bulletins || []), ...weatherSources],
      freshness: p.weather
        ? { status: p.weather.freshness, updatedAt: p.weather.fetched_at, mode: p.weather.mode }
        : undefined,
    };
  },
  async speech(text, language) {
    const res = await fetch(`${BASE}/api/v1/chat/speech`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, language: (language || 'en').split('-')[0] }),
    });
    if (!res.ok) throw new Error(`Speech API ${res.status}`);
    return res.blob();
  },
  async ingestBulletin(bulletins) {
    return request('/api/v1/rag/ingest', {
      method: 'POST',
      body: JSON.stringify({ bulletins }),
    });
  },
  health() {
    return request('/health');
  },
};

export const API_BASE = BASE;
