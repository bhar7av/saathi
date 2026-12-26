(() => {
  'use strict';

  const STORAGE = {
    session: 'saathi_session',
    language: 'saathi_language',
    readAloud: 'saathi_read_aloud',
    fontSize: 'saathi_font_size',
  };

  const UI = {
    en: {
      tagline: 'Your voice helper',
      newChat: 'New chat',
      language: 'Language',
      auto: 'Auto',
      readAloud: 'Read aloud',
      stopReading: 'Stop reading',
      welcomeTitle: 'Namaste, I am Saathi.',
      welcomeText: 'Tap the big microphone and ask me anything. I can help with WhatsApp, bills, medicine reminders, and more.',
      welcomeHint: 'You can speak in English or Hindi. I will ask a short question if I need more details.',
      mic: 'Tap & speak',
      stop: 'Stop',
      listening: 'Listening… tap Stop when you finish.',
      inputPlaceholder: 'Or type your question here…',
      send: 'Send',
      thinking: 'Saathi is thinking…',
      listeningNow: 'Saathi is listening…',
      privacy: 'Your conversation is stored on your Saathi server. Never share your OTP or PIN.',
      you: 'You',
      saathi: 'Saathi',
      clarify: 'One quick question',
      from: 'From:',
      voiceMessage: 'Voice message',
      providers: { local: 'Local AI', cloud: 'Cloud AI', fallback: 'Basic helper', safety: 'Safety helper' },
      status: { checking: 'Checking…', local: 'Local AI ready', cloud: 'Cloud AI ready', fallback: 'Basic mode', offline: 'Offline' },
      errors: {
        network: 'Could not reach Saathi. Please check that the server is running and try again.',
        voiceUnsupported: 'Voice recording is not supported in this browser. Please type your question below.',
        micDenied: 'Microphone permission was blocked. Please allow the microphone in your browser, or type your question below.',
        noMic: 'No microphone was found. Please type your question below.',
        voiceUnavailable: 'Voice input is not ready yet. Please type your question below.',
        noSpeech: 'I could not hear any speech. Please try again, or type your question.',
        generic: 'Something went wrong. Please try again.',
        empty: 'Please say or type something first.',
      },
    },
    hi: {
      tagline: 'आपका आवाज़ सहायक',
      newChat: 'नई बातचीत',
      language: 'भाषा',
      auto: 'ऑटो',
      readAloud: 'बोलकर सुनाएं',
      stopReading: 'पढ़ना रोकें',
      welcomeTitle: 'नमस्ते, मैं साथी हूँ।',
      welcomeText: 'बड़े माइक्रोफोन को दबाएं और कुछ भी पूछें। मैं WhatsApp, बिल, दवा की याद और बहुत कुछ में मदद कर सकता हूँ।',
      welcomeHint: 'आप अंग्रेज़ी या हिंदी में बोल सकते हैं। ज़्यादा जानकारी चाहिए तो मैं एक छोटा सवाल पूछूंगा।',
      mic: 'दबाकर बोलें',
      stop: 'रोकें',
      listening: 'सुन रहा हूँ… बोलने के बाद रोकें दबाएं।',
      inputPlaceholder: 'या अपना सवाल यहाँ टाइप करें…',
      send: 'भेजें',
      thinking: 'साथी सोच रहा है…',
      listeningNow: 'साथी सुन रहा है…',
      privacy: 'आपकी बातचीत आपके साथी सर्वर पर सेव रहती है। अपना OTP या PIN कभी किसी को न बताएं।',
      you: 'आप',
      saathi: 'साथी',
      clarify: 'एक छोटा सवाल',
      from: 'स्रोत:',
      voiceMessage: 'आवाज़ संदेश',
      providers: { local: 'लोकल AI', cloud: 'क्लाउड AI', fallback: 'बेसिक सहायक', safety: 'सुरक्षा सहायक' },
      status: { checking: 'जांच हो रही है…', local: 'लोकल AI तैयार', cloud: 'क्लाउड AI तैयार', fallback: 'बेसिक मोड', offline: 'ऑफ़लाइन' },
      errors: {
        network: 'साथी से संपर्क नहीं हो पा रहा। कृपया देखें कि सर्वर चालू है और फिर कोशिश करें।',
        voiceUnsupported: 'इस ब्राउज़र में आवाज़ रिकॉर्ड नहीं हो सकती। कृपया नीचे अपना सवाल टाइप करें।',
        micDenied: 'माइक्रोफोन की अनुमति नहीं मिली। कृपया ब्राउज़र में माइक्रोफोन की अनुमति दें, या नीचे सवाल टाइप करें।',
        noMic: 'कोई माइक्रोफोन नहीं मिला। कृपया नीचे अपना सवाल टाइप करें।',
        voiceUnavailable: 'आवाज़ से सुनना अभी तैयार नहीं है। कृपया नीचे अपना सवाल टाइप करें।',
        noSpeech: 'मुझे कोई आवाज़ नहीं सुनाई दी। कृपया फिर कोशिश करें, या अपना सवाल टाइप करें।',
        generic: 'कुछ गड़बड़ हो गई। कृपया फिर कोशिश करें।',
        empty: 'कृपया पहले कुछ बोलें या टाइप करें।',
      },
    },
  };

  class ApiError extends Error {
    constructor(message, status, detail) {
      super(message);
      this.name = 'ApiError';
      this.status = status;
      this.detail = detail;
    }
  }

  function clamp(value, min, max) {
    return Math.min(max, Math.max(min, value));
  }

  function newId() {
    if (window.crypto && typeof window.crypto.randomUUID === 'function') {
      return window.crypto.randomUUID();
    }
    return `s-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
  }

  function readStored(key, fallback) {
    try {
      const value = window.localStorage.getItem(key);
      return value === null ? fallback : value;
    } catch (error) {
      return fallback;
    }
  }

  function writeStored(key, value) {
    try {
      window.localStorage.setItem(key, String(value));
    } catch (error) {
      /* private mode: ignore */
    }
  }

  const storedLanguage = readStored(STORAGE.language, 'auto');
  const state = {
    sessionId: readStored(STORAGE.session, '') || newId(),
    language: ['auto', 'en', 'hi'].includes(storedLanguage) ? storedLanguage : 'auto',
    readAloud: readStored(STORAGE.readAloud, 'true') !== 'false',
    fontSize: clamp(Number(readStored(STORAGE.fontSize, '18')) || 18, 16, 26),
    lastResponseLang: null,
    busy: false,
    recording: false,
    discardRecording: false,
    mediaRecorder: null,
    chunks: [],
    stream: null,
    recordTimer: null,
    autoStopTimer: null,
    recordStartedAt: 0,
    statusKind: 'checking',
    toastTimer: null,
    speaking: false,
  };

  writeStored(STORAGE.session, state.sessionId);

  const $ = (id) => document.getElementById(id);
  const els = {
    tagline: $('tagline'),
    statusPill: $('statusPill'),
    statusText: $('statusText'),
    newChatBtn: $('newChatBtn'),
    newChatLabel: $('newChatLabel'),
    languageSelect: $('languageSelect'),
    languageLabel: $('languageLabel'),
    fontDown: $('fontDown'),
    fontUp: $('fontUp'),
    readAloudToggle: $('readAloudToggle'),
    readAloudLabel: $('readAloudLabel'),
    stopSpeakBtn: $('stopSpeakBtn'),
    stopSpeakLabel: $('stopSpeakLabel'),
    chat: $('chat'),
    welcome: $('welcome'),
    welcomeTitle: $('welcomeTitle'),
    welcomeText: $('welcomeText'),
    welcomeHint: $('welcomeHint'),
    quickChips: $('quickChips'),
    listeningBanner: $('listeningBanner'),
    listeningText: $('listeningText'),
    composer: $('composer'),
    micBtn: $('micBtn'),
    micLabel: $('micLabel'),
    textInput: $('textInput'),
    sendBtn: $('sendBtn'),
    sendLabel: $('sendLabel'),
    privacyNote: $('privacyNote'),
    toast: $('toast'),
  };

  let voicesCache = [];

  function uiLang() {
    if (state.language === 'hi' || state.language === 'en') return state.language;
    if (state.lastResponseLang === 'hi' || state.lastResponseLang === 'en') return state.lastResponseLang;
    return (navigator.language || 'en').toLowerCase().startsWith('hi') ? 'hi' : 'en';
  }

  function t() {
    return UI[uiLang()];
  }

  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, (char) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;',
    }[char]));
  }

  function scrollToBottom() {
    window.requestAnimationFrame(() => {
      els.chat.scrollTop = els.chat.scrollHeight;
    });
  }

  function hideWelcome() {
    els.welcome.hidden = true;
  }

  function renderStatus() {
    const strings = t();
    els.statusPill.className = `status-pill ${state.statusKind}`;
    els.statusText.textContent = strings.status[state.statusKind] || strings.status.checking;
  }

  function setStatus(kind) {
    state.statusKind = kind;
    renderStatus();
  }

  function applyFontSize() {
    document.documentElement.style.setProperty('--base-size', `${state.fontSize}px`);
    writeStored(STORAGE.fontSize, state.fontSize);
    els.fontDown.disabled = state.fontSize <= 16;
    els.fontUp.disabled = state.fontSize >= 26;
  }

  function refreshDynamicLabels() {
    const strings = t();
    document.querySelectorAll('.msg.user .msg-label').forEach((node) => {
      node.textContent = strings.you;
    });
    document.querySelectorAll('.msg.assistant .speaker').forEach((node) => {
      node.textContent = strings.saathi;
    });
    document.querySelectorAll('.provider-tag[data-provider]').forEach((node) => {
      const key = node.dataset.provider;
      node.textContent = strings.providers[key] || strings.providers.fallback;
    });
    document.querySelectorAll('.clarify-tag').forEach((node) => {
      node.textContent = strings.clarify;
    });
    document.querySelectorAll('.sources-label').forEach((node) => {
      node.textContent = strings.from;
    });
  }

  function updateUI() {
    const strings = t();
    document.documentElement.lang = uiLang();
    els.tagline.textContent = strings.tagline;
    els.newChatLabel.textContent = strings.newChat;
    els.languageLabel.textContent = strings.language;
    els.languageSelect.options[0].textContent = strings.auto;
    els.languageSelect.value = state.language;
    els.readAloudLabel.textContent = strings.readAloud;
    els.stopSpeakLabel.textContent = strings.stopReading;
    els.welcomeTitle.textContent = strings.welcomeTitle;
    els.welcomeText.textContent = strings.welcomeText;
    els.welcomeHint.textContent = strings.welcomeHint;
    els.textInput.placeholder = strings.inputPlaceholder;
    els.sendLabel.textContent = strings.send;
    els.privacyNote.textContent = strings.privacy;
    els.readAloudToggle.checked = state.readAloud;
    document.querySelectorAll('#quickChips .chip').forEach((chip) => {
      chip.textContent = uiLang() === 'hi' ? chip.dataset.hi : chip.dataset.en;
    });
    updateRecordingUI();
    refreshDynamicLabels();
    renderStatus();
  }

  function showToast(message, kind = 'info') {
    if (!message) return;
    window.clearTimeout(state.toastTimer);
    els.toast.textContent = message;
    els.toast.className = `toast ${kind === 'error' ? 'error' : ''}`.trim();
    els.toast.hidden = false;
    state.toastTimer = window.setTimeout(() => {
      els.toast.hidden = true;
    }, kind === 'error' ? 6500 : 4500);
  }

  function renderUser(text) {
    hideWelcome();
    const wrap = document.createElement('article');
    wrap.className = 'msg user';
    wrap.innerHTML = `<div class="msg-label">${escapeHtml(t().you)}</div><div class="bubble"><p>${escapeHtml(text)}</p></div>`;
    els.chat.appendChild(wrap);
    scrollToBottom();
  }

  function renderAssistant(data, options = {}) {
    const { speak: shouldSpeak = true } = options;
    hideWelcome();
    const strings = t();
    const provider = data.provider || 'fallback';
    const wrap = document.createElement('article');
    wrap.className = 'msg assistant';
    wrap.lang = data.language === 'hi' ? 'hi' : 'en';

    const label = document.createElement('div');
    label.className = 'msg-label';
    label.innerHTML = `<span class="speaker">${escapeHtml(strings.saathi)}</span><span class="provider-tag" data-provider="${escapeHtml(provider)}">${escapeHtml(strings.providers[provider] || strings.providers.fallback)}</span>`;

    const bubble = document.createElement('div');
    bubble.className = `bubble${data.needs_clarification ? ' clarify' : ''}`;

    if (data.needs_clarification) {
      bubble.innerHTML = `<div class="clarify-tag">${escapeHtml(strings.clarify)}</div><p>${escapeHtml(data.question || data.reply || '')}</p>`;
    } else {
      const parts = [];
      if (data.answer) {
        parts.push(`<p>${escapeHtml(data.answer)}</p>`);
      }
      if (Array.isArray(data.steps) && data.steps.length) {
        parts.push(`<ol class="steps">${data.steps.map((step) => `<li>${escapeHtml(step)}</li>`).join('')}</ol>`);
      }
      if (!parts.length) {
        parts.push(`<p>${escapeHtml(data.reply || '')}</p>`);
      }
      if (Array.isArray(data.sources) && data.sources.length) {
        const seen = new Set();
        const unique = [];
        for (const source of data.sources) {
          const key = source.source || source.title || '';
          if (!key || seen.has(key)) continue;
          seen.add(key);
          unique.push(source);
        }
        if (unique.length) {
          parts.push(
            `<div class="sources"><span class="sources-label">${escapeHtml(strings.from)}</span>${unique
              .map((source) => `<span class="source-chip">${escapeHtml(source.title || source.source || 'Guide')}</span>`)
              .join('')}</div>`
          );
        }
      }
      bubble.innerHTML = parts.join('');
    }

    wrap.appendChild(label);
    wrap.appendChild(bubble);
    els.chat.appendChild(wrap);
    scrollToBottom();

    if (shouldSpeak && state.readAloud) {
      speak(data.reply || data.question || '', data.language || uiLang());
    }
  }

  function renderError(message) {
    hideWelcome();
    const wrap = document.createElement('article');
    wrap.className = 'msg assistant';
    wrap.innerHTML = `<div class="msg-label"><span class="speaker">${escapeHtml(t().saathi)}</span></div><div class="bubble error"><p>${escapeHtml(message)}</p></div>`;
    els.chat.appendChild(wrap);
    scrollToBottom();
  }

  function showTyping(text) {
    removeTyping();
    const wrap = document.createElement('article');
    wrap.id = 'typingIndicator';
    wrap.className = 'msg assistant typing';
    wrap.innerHTML = `<div class="msg-label"><span class="speaker">${escapeHtml(t().saathi)}</span></div><div class="bubble"><span class="typing-dots" aria-hidden="true"><span></span><span></span><span></span></span><span>${escapeHtml(text || t().thinking)}</span></div>`;
    els.chat.appendChild(wrap);
    scrollToBottom();
  }

  function removeTyping() {
    const node = document.getElementById('typingIndicator');
    if (node) node.remove();
  }

  function setBusy(busy) {
    state.busy = busy;
    els.sendBtn.disabled = busy;
    els.micBtn.disabled = busy;
    els.newChatBtn.disabled = busy;
    els.chat.setAttribute('aria-busy', busy ? 'true' : 'false');
  }

  async function readJson(response) {
    try {
      return await response.json();
    } catch (error) {
      return null;
    }
  }

  function statusFromProvider(provider) {
    if (provider === 'local') setStatus('local');
    else if (provider === 'cloud') setStatus('cloud');
    else if (provider === 'fallback') setStatus('fallback');
  }

  function handleResponse(data) {
    if (state.language === 'auto' && (data.language === 'en' || data.language === 'hi')) {
      state.lastResponseLang = data.language;
      updateUI();
    }
    renderAssistant(data);
    if (data.provider) statusFromProvider(data.provider);
  }

  function handleError(error, context = 'chat') {
    const strings = t();
    let message = strings.errors.generic;
    if (error instanceof ApiError) {
      if (context === 'voice' && error.status === 503) message = strings.errors.voiceUnavailable;
      else if (context === 'voice' && error.status === 422) message = strings.errors.noSpeech;
      else if (error.detail) message = error.detail;
    } else if (error instanceof TypeError) {
      message = strings.errors.network;
    }
    renderError(message);
    showToast(message, 'error');
    if (context === 'voice') els.textInput.focus();
  }

  async function sendText(text) {
    if (state.busy) return;
    const message = String(text || '').trim();
    if (!message) {
      showToast(t().errors.empty);
      return;
    }

    stopSpeaking();
    renderUser(message);
    els.textInput.value = '';
    setBusy(true);
    showTyping(t().thinking);

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: state.sessionId,
          text: message,
          language: state.language,
        }),
      });
      const data = await readJson(response);
      if (!response.ok) {
        throw new ApiError(data?.detail || t().errors.generic, response.status, data?.detail);
      }
      removeTyping();
      handleResponse(data);
    } catch (error) {
      removeTyping();
      handleError(error, 'chat');
    } finally {
      setBusy(false);
    }
  }

  async function sendVoice(blob) {
    if (state.busy) return;
    stopSpeaking();
    setBusy(true);
    showTyping(t().listeningNow);

    const form = new FormData();
    const type = blob.type || 'audio/webm';
    const extension = type.includes('ogg') ? 'ogg' : type.includes('mp4') ? 'mp4' : type.includes('wav') ? 'wav' : 'webm';
    form.append('audio', blob, `voice.${extension}`);
    form.append('session_id', state.sessionId);
    form.append('language', state.language);

    try {
      const response = await fetch('/api/voice', { method: 'POST', body: form });
      const data = await readJson(response);
      if (!response.ok) {
        throw new ApiError(data?.detail || t().errors.generic, response.status, data?.detail);
      }
      removeTyping();
      renderUser(data.transcribed_text || t().voiceMessage);
      handleResponse(data);
    } catch (error) {
      removeTyping();
      handleError(error, 'voice');
    } finally {
      setBusy(false);
    }
  }

  // ------------------------------------------------------------- recording
  function pickMimeType() {
    if (!window.MediaRecorder || typeof window.MediaRecorder.isTypeSupported !== 'function') return '';
    const candidates = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'];
    return candidates.find((type) => window.MediaRecorder.isTypeSupported(type)) || '';
  }

  function updateListeningBanner() {
    if (!state.recording) return;
    const seconds = Math.max(0, Math.floor((Date.now() - state.recordStartedAt) / 1000));
    const minutes = Math.floor(seconds / 60);
    const remainder = String(seconds % 60).padStart(2, '0');
    els.listeningText.textContent = `${t().listening} (${minutes}:${remainder})`;
  }

  function updateRecordingUI() {
    const strings = t();
    els.micBtn.classList.toggle('recording', state.recording);
    els.micBtn.setAttribute('aria-pressed', state.recording ? 'true' : 'false');
    els.micLabel.textContent = state.recording ? strings.stop : strings.mic;
    els.micBtn.setAttribute('aria-label', state.recording ? strings.stop : strings.mic);
    els.listeningBanner.hidden = !state.recording;
    if (state.recording) updateListeningBanner();
  }

  function cleanupRecording() {
    state.recording = false;
    if (state.recordTimer) {
      window.clearInterval(state.recordTimer);
      state.recordTimer = null;
    }
    if (state.autoStopTimer) {
      window.clearTimeout(state.autoStopTimer);
      state.autoStopTimer = null;
    }
    if (state.stream) {
      state.stream.getTracks().forEach((track) => track.stop());
      state.stream = null;
    }
    state.mediaRecorder = null;
    state.chunks = [];
    updateRecordingUI();
  }

  async function startRecording() {
    if (state.busy || state.recording) return;
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      showToast(t().errors.voiceUnsupported, 'error');
      els.textInput.focus();
      return;
    }

    stopSpeaking();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      const mimeType = pickMimeType();
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);

      state.stream = stream;
      state.mediaRecorder = recorder;
      state.chunks = [];
      state.discardRecording = false;

      recorder.addEventListener('dataavailable', (event) => {
        if (event.data && event.data.size > 0) state.chunks.push(event.data);
      });

      recorder.addEventListener('stop', () => {
        const chunks = state.chunks.slice();
        const type = recorder.mimeType || mimeType || 'audio/webm';
        const discard = state.discardRecording;
        state.discardRecording = false;
        cleanupRecording();
        if (discard) return;
        const blob = new Blob(chunks, { type });
        if (blob.size > 0) sendVoice(blob);
        else showToast(t().errors.noSpeech, 'error');
      });

      recorder.addEventListener('error', () => {
        cleanupRecording();
        showToast(t().errors.generic, 'error');
      });

      recorder.start();
      state.recording = true;
      state.recordStartedAt = Date.now();
      updateRecordingUI();
      state.recordTimer = window.setInterval(updateListeningBanner, 1000);
      state.autoStopTimer = window.setTimeout(() => {
        if (state.recording) stopRecording();
      }, 30000);
    } catch (error) {
      cleanupRecording();
      let message = t().errors.generic;
      if (error && (error.name === 'NotAllowedError' || error.name === 'SecurityError')) {
        message = t().errors.micDenied;
      } else if (error && (error.name === 'NotFoundError' || error.name === 'DevicesNotFoundError' || error.name === 'NotReadableError')) {
        message = t().errors.noMic;
      }
      showToast(message, 'error');
      els.textInput.focus();
    }
  }

  function stopRecording() {
    if (!state.recording || !state.mediaRecorder) return;
    state.recording = false;
    updateRecordingUI();
    try {
      if (state.mediaRecorder.state !== 'inactive') state.mediaRecorder.stop();
    } catch (error) {
      cleanupRecording();
    }
  }

  function toggleRecording() {
    if (state.busy) return;
    if (state.recording) stopRecording();
    else startRecording();
  }

  // --------------------------------------------------------------- speech
  function loadVoices() {
    if (!('speechSynthesis' in window)) return;
    voicesCache = window.speechSynthesis.getVoices() || [];
  }

  function speak(text, language) {
    if (!text || !('speechSynthesis' in window)) return;
    try {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      const target = language === 'hi' ? 'hi-IN' : 'en-IN';
      utterance.lang = target;
      utterance.rate = 0.9;
      utterance.pitch = 1;

      if (!voicesCache.length) loadVoices();
      const voices = voicesCache.length ? voicesCache : window.speechSynthesis.getVoices();
      const exact = voices.find((voice) => (voice.lang || '').toLowerCase() === target.toLowerCase());
      const base = target.split('-')[0].toLowerCase();
      const partial = voices.find((voice) => (voice.lang || '').toLowerCase().startsWith(base));
      const voice = exact || partial;
      if (voice) utterance.voice = voice;

      utterance.onstart = () => {
        state.speaking = true;
        els.stopSpeakBtn.hidden = false;
      };
      const finish = () => {
        state.speaking = false;
        els.stopSpeakBtn.hidden = true;
      };
      utterance.onend = finish;
      utterance.onerror = finish;
      window.speechSynthesis.speak(utterance);
    } catch (error) {
      console.warn('Speech synthesis failed', error);
    }
  }

  function stopSpeaking() {
    if ('speechSynthesis' in window) {
      try {
        window.speechSynthesis.cancel();
      } catch (error) {
        /* ignore */
      }
    }
    state.speaking = false;
    els.stopSpeakBtn.hidden = true;
  }

  // -------------------------------------------------------------- history
  async function loadHistory() {
    try {
      const response = await fetch(`/api/history/${encodeURIComponent(state.sessionId)}`);
      if (!response.ok) return;
      const turns = await response.json();
      if (!Array.isArray(turns) || !turns.length) return;

      if (state.language === 'auto') {
        const lastAssistant = [...turns].reverse().find((turn) => turn.role === 'assistant');
        if (lastAssistant && (lastAssistant.language === 'en' || lastAssistant.language === 'hi')) {
          state.lastResponseLang = lastAssistant.language;
          updateUI();
        }
      }

      hideWelcome();
      for (const turn of turns) {
        if (turn.role === 'user') {
          renderUser(turn.text);
        } else {
          const meta = turn.meta || {};
          renderAssistant(
            {
              reply: turn.text,
              answer: meta.answer,
              steps: meta.steps || [],
              needs_clarification: Boolean(meta.needs_clarification),
              question: meta.question,
              sources: meta.sources || [],
              provider: meta.provider || 'fallback',
              language: turn.language || 'en',
            },
            { speak: false }
          );
        }
      }
    } catch (error) {
      /* Server may still be starting; the welcome screen stays visible. */
    }
  }

  function newChat() {
    if (state.busy) return;
    stopSpeaking();
    if (state.recording) {
      state.discardRecording = true;
      stopRecording();
    }
    state.sessionId = newId();
    writeStored(STORAGE.session, state.sessionId);
    state.lastResponseLang = null;
    els.chat.innerHTML = '';
    els.chat.appendChild(els.welcome);
    els.welcome.hidden = false;
    updateUI();
    els.textInput.focus();
  }

  async function refreshStatus() {
    try {
      const controller = new AbortController();
      const timer = window.setTimeout(() => controller.abort(), 5000);
      const response = await fetch('/api/health', { signal: controller.signal });
      window.clearTimeout(timer);
      if (!response.ok) throw new Error('health check failed');
      const data = await response.json();
      const order = data.llm?.order || [];
      const embeddingFallback = Boolean(data.embeddings?.fallback);
      if (order.includes('ollama') && !embeddingFallback) setStatus('local');
      else if (order.includes('openai')) setStatus('cloud');
      else setStatus('fallback');
    } catch (error) {
      setStatus('offline');
    }
  }

  // ---------------------------------------------------------------- events
  function bindEvents() {
    els.composer.addEventListener('submit', (event) => {
      event.preventDefault();
      sendText(els.textInput.value);
    });

    els.micBtn.addEventListener('click', toggleRecording);

    els.languageSelect.addEventListener('change', () => {
      state.language = els.languageSelect.value;
      writeStored(STORAGE.language, state.language);
      if (state.language !== 'auto') state.lastResponseLang = state.language;
      updateUI();
    });

    els.fontUp.addEventListener('click', () => {
      state.fontSize = clamp(state.fontSize + 2, 16, 26);
      applyFontSize();
    });

    els.fontDown.addEventListener('click', () => {
      state.fontSize = clamp(state.fontSize - 2, 16, 26);
      applyFontSize();
    });

    els.readAloudToggle.addEventListener('change', () => {
      state.readAloud = els.readAloudToggle.checked;
      writeStored(STORAGE.readAloud, state.readAloud);
      if (!state.readAloud) stopSpeaking();
    });

    els.stopSpeakBtn.addEventListener('click', stopSpeaking);
    els.newChatBtn.addEventListener('click', newChat);

    els.quickChips.addEventListener('click', (event) => {
      const chip = event.target.closest('.chip');
      if (!chip || state.busy) return;
      sendText(uiLang() === 'hi' ? chip.dataset.hi : chip.dataset.en);
    });

    document.addEventListener('keydown', (event) => {
      if (event.key !== 'Escape') return;
      if (state.recording) stopRecording();
      else stopSpeaking();
    });

    window.addEventListener('beforeunload', () => {
      if (state.recording && state.mediaRecorder) {
        state.discardRecording = true;
        try {
          state.mediaRecorder.stop();
        } catch (error) {
          /* ignore */
        }
      }
      stopSpeaking();
    });

    window.addEventListener('offline', () => setStatus('offline'));
    window.addEventListener('online', refreshStatus);
  }

  function init() {
    els.languageSelect.value = state.language;
    els.readAloudToggle.checked = state.readAloud;
    applyFontSize();

    if (!('speechSynthesis' in window)) {
      state.readAloud = false;
      els.readAloudToggle.checked = false;
      els.readAloudToggle.disabled = true;
    } else {
      loadVoices();
      window.speechSynthesis.onvoiceschanged = loadVoices;
    }

    bindEvents();
    updateUI();
    refreshStatus();
    loadHistory();
    window.setInterval(refreshStatus, 60000);

    if ('serviceWorker' in navigator) {
      window.addEventListener('load', () => {
        navigator.serviceWorker.register('/sw.js').catch(() => {});
      });
    }
  }

  init();
})();
