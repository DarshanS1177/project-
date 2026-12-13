import React, { useState, useRef, useEffect } from 'react';
import { Send, Mic, MicOff, Volume2, CloudSun, ArrowLeft, Square } from 'lucide-react';
import { api } from '../services/api';

const welcome = {
  role: 'assistant',
  text: 'Hi! Ask me about the weather, local alerts, travel, farming, or sea conditions.',
};

const greetings = {
  hi: 'नमस्ते! मौसम, चेतावनी, यात्रा या खेती के बारे में पूछें।',
  kn: 'ನಮಸ್ಕಾರ! ಹವಾಮಾನ, ಎಚ್ಚರಿಕೆ, ಪ್ರಯಾಣ ಅಥವಾ ಕೃಷಿ ಬಗ್ಗೆ ಕೇಳಿ.',
  ta: 'வணக்கம்! வானிலை, எச்சரிக்கை, பயணம் அல்லது விவசாயம் பற்றி கேளுங்கள்.',
  te: 'నమస్కారం! వాతావరణం, హెచ్చరికలు, ప్రయాణం లేదా వ్యవసాయం గురించి అడగండి.',
  ml: 'നമസ്കാരം! കാലാവസ്ഥ, മുന്നറിയിപ്പ്, യാത്ര, കൃഷി എന്നിവയെക്കുറിച്ച് ചോദിക്കൂ.',
  mr: 'नमस्कार! हवामान, इशारे, प्रवास किंवा शेतीबद्दल विचारा.',
  bn: 'নমস্কার! আবহাওয়া, সতর্কতা, ভ্রমণ বা কৃষি সম্পর্কে জিজ্ঞাসা করুন.',
  gu: 'નમસ્તે! હવામાન, ચેતવણી, મુસાફરી અથવા ખેતી વિશે પૂછો.',
  pa: 'ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਮੌਸਮ, ਚੇਤਾਵਨੀ, ਯਾਤਰਾ ਜਾਂ ਖੇਤੀ ਬਾਰੇ ਪੁੱਛੋ।',
};

const SUPPORTED_SPEECH_LANGS = ['en', 'hi', 'kn', 'ta', 'te', 'ml', 'mr', 'bn', 'gu', 'pa'];

export default function Chat({
  onBack,
  location,
  coords,
  preferredLanguage = 'en',
  setPreferredLanguage = () => {},
}) {
  const [messages, setMessages] = useState([welcome]);
  const [input, setInput] = useState('');
  const lang = preferredLanguage === 'en' ? 'en-IN' : `${preferredLanguage}-IN`;
  const [role, setRole] = useState('general');
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [speechNotice, setSpeechNotice] = useState('');
  const [speakingId, setSpeakingId] = useState(null);

  const bottom = useRef(null);
  const audioRef = useRef(null);
  const recognitionRef = useRef(null);
  const manualStopRef = useRef(true);
  const baseInputRef = useRef('');
  const finalTranscriptRef = useRef('');
  const playRequestIdRef = useRef(0);
  const errorCountRef = useRef(0);

  const stopSpeaking = () => {
    playRequestIdRef.current += 1;
    window.speechSynthesis?.cancel();
    if (audioRef.current) {
      const source = audioRef.current.src;
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current = null;
      if (source?.startsWith('blob:')) URL.revokeObjectURL(source);
    }
    setSpeakingId(null);
  };

  const stopListening = () => {
    manualStopRef.current = true;
    if (recognitionRef.current) {
      try {
        recognitionRef.current.onend = null;
        recognitionRef.current.onresult = null;
        recognitionRef.current.onerror = null;
        recognitionRef.current.stop();
      } catch {}
      recognitionRef.current = null;
    }
    setListening(false);
  };

  useEffect(() => {
    setMessages((m) =>
      m.length === 1 ? [{ ...welcome, text: greetings[preferredLanguage] || welcome.text }] : m
    );
    // Cleanly stop any active voice/audio when language changes to avoid voice clash
    stopSpeaking();
    stopListening();
  }, [preferredLanguage]);

  useEffect(
    () => () => {
      stopSpeaking();
      stopListening();
    },
    []
  );

  const send = async (text = input) => {
    if (!text.trim() || busy) return;
    stopListening();
    stopSpeaking();
    const q = text.trim();
    setInput('');
    baseInputRef.current = '';
    finalTranscriptRef.current = '';
    setMessages((m) => [...m, { role: 'user', text: q }]);
    setBusy(true);
    try {
      const data = await api.ask({
        message: q,
        location,
        lat: coords?.[0],
        lon: coords?.[1],
        language: lang,
        role,
        history: messages.slice(-8).map((x) => ({ role: x.role, content: x.text })),
      });
      setMessages((m) => [
        ...m,
        {
          role: 'assistant',
          text: data.answer || data.response || 'The server returned no answer.',
          sources: data.sources || [],
          freshness: data.freshness,
          mode: data.drafter_mode || 'grounded',
          lang: data.detected_language,
        },
      ]);
    } catch (error) {
      const offline = {
        hi: 'अभी WeatherGPT सर्वर से संपर्क नहीं हो पा रहा है। कृपया बैकएंड शुरू करके फिर कोशिश करें।',
        kn: 'ಈಗ WeatherGPT ಸರ್ವರ್ ಸಂಪರ್ಕ ಸಾಧ್ಯವಾಗುತ್ತಿಲ್ಲ. ಬ್ಯಾಕೆಂಡ್ ಪ್ರಾರಂಭಿಸಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',
        ta: 'இப்போது WeatherGPT சேவையகத்தை அணுக முடியவில்லை. பின்னணிச் சேவையைத் தொடங்கி மீண்டும் முயற்சிக்கவும்.',
        te: 'ప్రస్తుతం WeatherGPT సర్వర్‌ను సంప్రదలేకపోతున్నాం. బ్యాకెండ్ ప్రారంభించి మళ్లీ ప్రయత్నించండి.',
        ml: 'ഇപ്പോൾ WeatherGPT സെർവറുമായി ബന്ധപ്പെടാനാകുന്നില്ല. ബാക്ക്എൻഡ് ആരംഭിച്ച് വീണ്ടും ശ്രമിക്കുക.',
        mr: 'सध्या WeatherGPT सर्व्हरशी संपर्क होत नाही. कृपया बॅकएंड सुरू करून पुन्हा प्रयत्न करा.',
        bn: 'এখন WeatherGPT সার্ভারে সংযোগ করা যাচ্ছে না। ব্যাকএন্ড চালু করে আবার চেষ্টা করুন।',
        gu: 'હાલમાં WeatherGPT સર્વર સાથે જોડાઈ શકાતું નથી. બેકએન્ડ શરૂ કરીને ફરી પ્રયાસ કરો.',
        pa: 'ਇਸ ਵੇਲੇ WeatherGPT ਸਰਵਰ ਨਾਲ ਸੰਪਰਕ ਨਹੀਂ ਹੋ ਰਿਹਾ। ਬੈਕਐਂਡ ਚਾਲੂ ਕਰਕੇ ਦੁਬਾਰਾ ਕੋਸ਼ਿਸ਼ ਕਰੋ।',
      };
      setMessages((m) => [
        ...m,
        {
          role: 'assistant',
          text: `${offline[preferredLanguage] || `WeatherGPT API is unavailable. Start the backend and try again for ${location}.`}\n\nTechnical detail: ${error?.message || 'Unknown network or server error'}`,
          mode: 'offline',
        },
      ]);
    }
    setBusy(false);
    setTimeout(() => bottom.current?.scrollIntoView({ behavior: 'smooth' }), 50);
  };

  const toggleVoice = () => {
    if (listening) {
      stopListening();
      setSpeechNotice('');
      return;
    }

    // Mutual exclusion: never allow TTS playback and mic recording at the same time
    stopSpeaking();

    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      setSpeechNotice('Voice input is not supported in this browser. Open http://localhost:5173 in Chrome or Edge.');
      return;
    }

    manualStopRef.current = false;
    errorCountRef.current = 0;
    baseInputRef.current = input.trim();
    finalTranscriptRef.current = '';
    setSpeechNotice('Listening continuously… speak naturally and click Stop when finished.');

    const startSession = () => {
      if (manualStopRef.current) return;
      const rec = new SR();
      recognitionRef.current = rec;
      rec.lang = lang;
      rec.continuous = true;
      rec.interimResults = true;
      rec.maxAlternatives = 1;

      rec.onresult = (event) => {
        errorCountRef.current = 0;
        let interim = '';
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const transcript = event.results[i][0].transcript;
          if (event.results[i].isFinal) {
            finalTranscriptRef.current = `${finalTranscriptRef.current} ${transcript}`.trim();
          } else {
            interim += transcript;
          }
        }
        const combined = [baseInputRef.current, finalTranscriptRef.current, interim.trim()]
          .filter(Boolean)
          .join(' ');
        setInput(combined);
      };

      rec.onerror = (event) => {
        const err = event.error;
        if (err === 'no-speech' || err === 'aborted') {
          return;
        }
        if (err === 'not-allowed' || err === 'service-not-allowed') {
          stopListening();
          setSpeechNotice('Microphone permission was denied. Allow mic access in browser site settings.');
          return;
        }
        if (err === 'audio-capture') {
          stopListening();
          setSpeechNotice('No working microphone was found. Check your system sound input settings.');
          return;
        }
        if (err === 'network') {
          stopListening();
          setSpeechNotice('Browser speech service unreachable. Use Chrome or Edge on http://localhost:5173.');
          return;
        }
        errorCountRef.current += 1;
        if (errorCountRef.current >= 3) {
          stopListening();
          setSpeechNotice('Voice recognition stopped due to repeated errors.');
        }
      };

      rec.onend = () => {
        if (!manualStopRef.current) {
          baseInputRef.current = [baseInputRef.current, finalTranscriptRef.current]
            .filter(Boolean)
            .join(' ');
          finalTranscriptRef.current = '';
          setTimeout(() => {
            if (!manualStopRef.current) {
              try {
                startSession();
              } catch {
                stopListening();
              }
            }
          }, 200);
        } else {
          setListening(false);
          recognitionRef.current = null;
        }
      };

      rec.start();
    };

    try {
      setListening(true);
      startSession();
    } catch {
      stopListening();
      setSpeechNotice('Could not start voice recognition.');
    }
  };

  const speak = async (text, l, id) => {
    if (speakingId === id) {
      stopSpeaking();
      return;
    }

    // Mutual exclusion: stop any active mic recording and cancel any previous audio
    stopListening();
    stopSpeaking();
    const myReqId = playRequestIdRef.current;
    setSpeechNotice('');

    const code = (l || preferredLanguage || 'en').split('-')[0].toLowerCase();
    if (SUPPORTED_SPEECH_LANGS.includes(code)) {
      try {
        const blob = await api.speech(text, code);
        if (playRequestIdRef.current !== myReqId) return;
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        audioRef.current = audio;
        audio.onended = () => {
          URL.revokeObjectURL(url);
          if (audioRef.current === audio) audioRef.current = null;
          setSpeakingId(null);
        };
        audio.onerror = () => {
          URL.revokeObjectURL(url);
          if (audioRef.current === audio) audioRef.current = null;
          setSpeakingId(null);
          setSpeechNotice('Audio could not be played. Please try again.');
        };
        setSpeakingId(id);
        await audio.play();
        return;
      } catch {
        if (playRequestIdRef.current !== myReqId) return;
        setSpeechNotice('Using your device voice for this reply.');
      }
    }

    if (playRequestIdRef.current !== myReqId) return;
    const synth = window.speechSynthesis;
    if (!synth || !window.SpeechSynthesisUtterance) {
      setSpeechNotice('Voice playback is not available in this browser.');
      return;
    }
    const locale = `${code}-IN`;
    const voices = synth.getVoices();
    const matching = voices.filter((v) => v.lang.toLowerCase().split('-')[0] === code);
    const voice =
      matching.find((v) => v.lang.toLowerCase() === locale.toLowerCase()) ||
      matching.find((v) => v.localService) ||
      matching[0];
    const u = new window.SpeechSynthesisUtterance(text);
    u.lang = locale;
    if (voice) u.voice = voice;
    u.rate = 0.95;
    u.pitch = 1;
    u.onstart = () => {
      if (playRequestIdRef.current === myReqId) {
        setSpeakingId(id);
        setSpeechNotice('');
      }
    };
    u.onend = () => {
      if (playRequestIdRef.current === myReqId) setSpeakingId(null);
    };
    u.onerror = () => {
      if (playRequestIdRef.current === myReqId) {
        setSpeakingId(null);
        setSpeechNotice('Voice playback is unavailable on this device.');
      }
    };
    synth.speak(u);
  };

  const handleBack = () => {
    stopSpeaking();
    stopListening();
    onBack();
  };

  return (
    <div className="chat-page">
      <div className="chat-top">
        <button className="icon-btn" onClick={handleBack} aria-label="Back to dashboard">
          <ArrowLeft size={18} />
        </button>
        <div className="bot-avatar">
          <CloudSun size={22} />
        </div>
        <div>
          <h2>WeatherGPT Assistant</h2>
          <p>Grounded in live Open-Meteo, Marine, AQI & RAG bulletins · {location}</p>
        </div>
        <select
          value={lang}
          onChange={(e) => setPreferredLanguage(e.target.value.replace('-IN', ''))}
          aria-label="Language"
        >
          <option value="en-IN">English</option>
          <option value="kn-IN">ಕನ್ನಡ (Kannada)</option>
          <option value="hi-IN">हिन्दी (Hindi)</option>
          <option value="ta-IN">தமிழ் (Tamil)</option>
          <option value="te-IN">తెలుగు (Telugu)</option>
          <option value="ml-IN">മലയാളം (Malayalam)</option>
          <option value="mr-IN">मराठी (Marathi)</option>
          <option value="bn-IN">বাংলা (Bengali)</option>
          <option value="gu-IN">ગુજરાતી (Gujarati)</option>
          <option value="pa-IN">ਪੰਜਾਬੀ (Punjabi)</option>
        </select>
        <select value={role} onChange={(e) => setRole(e.target.value)} aria-label="User role">
          <option value="general">General user</option>
          <option value="farmer">Farmer</option>
          <option value="fisherman">Fisher</option>
          <option value="coast_guard">Coast Guard</option>
          <option value="commuter">Commuter</option>
          <option value="student">Student</option>
        </select>
      </div>

      <div className="chat-notice">
        Live weather, marine waves, air quality & regional bulletins. Voice input stays active until you click Stop.
      </div>

      <div className="chat-messages">
        {messages.map((m, i) => (
          <div key={i} className={`message ${m.role}`}>
            <div>{m.text}</div>
            {m.role === 'assistant' && (
              <>
                {m.freshness && (
                  <small className="freshness-label">
                    {m.freshness.mode === 'fallback' ? 'Estimated sample weather' : 'Live grounded update'} ·{' '}
                    {new Date(m.freshness.updatedAt).toLocaleString()} ({m.freshness.status})
                  </small>
                )}
                <button className="speak-btn" onClick={() => speak(m.text, m.lang, i)}>
                  {speakingId === i ? (
                    <>
                      <Square size={13} /> Stop
                    </>
                  ) : (
                    <>
                      <Volume2 size={14} /> Listen
                    </>
                  )}
                </button>
                {m.sources?.length > 0 && (
                  <div className="sources">
                    Sources: {m.sources.map((s) => s.title || s.name).join(' · ')}
                  </div>
                )}
                {m.mode === 'offline' && <small className="offline-label">Offline fallback</small>}
              </>
            )}
          </div>
        ))}
        {busy && <div className="message assistant">Checking live weather & bulletins…</div>}
        {speechNotice && (
          <div className="voice-notice" role="status">
            {speechNotice}
          </div>
        )}
        <div ref={bottom} />
      </div>

      <div className="chat-compose">
        <button
          className={listening ? 'voice-btn recording' : 'voice-btn'}
          onClick={toggleVoice}
          title={listening ? 'Stop listening' : 'Start continuous voice input'}
          aria-label={listening ? 'Stop voice input' : 'Start voice input'}
        >
          {listening ? <MicOff size={19} /> : <Mic size={19} />}
        </button>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && send()}
          placeholder={
            listening
              ? 'Listening… click Stop when done or press Enter'
              : 'Ask about weather, farming, sea waves, or alerts…'
          }
        />
        <button className="send-btn" onClick={() => send()} disabled={busy} aria-label="Send message">
          <Send size={18} />
        </button>
      </div>
    </div>
  );
}
