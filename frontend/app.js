(() => {
  const appShell = document.getElementById('appShell');
  const sidebarToggle = document.getElementById('sidebarToggle');
  const sidebarExpand = document.getElementById('sidebarExpand');
  const mobileMenuBtn = document.getElementById('mobileMenuBtn');
  const sidebarBackdrop = document.getElementById('sidebarBackdrop');
  const themeToggle = document.getElementById('themeToggle');
  const themeLabel = document.getElementById('themeLabel');

  const home = document.getElementById('homeView');
  const privacy = document.getElementById('privacyView');
  const navButtons = [...document.querySelectorAll('[data-view]')];

  function closeMobileSidebar() {
    if (appShell) appShell.classList.remove('mobile-sidebar-open');
    if (sidebarBackdrop) sidebarBackdrop.hidden = true;
  }
  function openMobileSidebar() {
    if (appShell) appShell.classList.add('mobile-sidebar-open');
    if (sidebarBackdrop) sidebarBackdrop.hidden = false;
  }

  if (sidebarToggle) {
    sidebarToggle.addEventListener('click', () => {
      if (window.innerWidth <= 820) closeMobileSidebar();
      else appShell.classList.toggle('sidebar-collapsed');
    });
  }
  if (sidebarExpand) {
    sidebarExpand.addEventListener('click', () => appShell.classList.remove('sidebar-collapsed'));
  }
  if (mobileMenuBtn) mobileMenuBtn.addEventListener('click', openMobileSidebar);
  if (sidebarBackdrop) sidebarBackdrop.addEventListener('click', closeMobileSidebar);

  if (themeToggle) {
    themeToggle.addEventListener('click', () => {
      const next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
      document.documentElement.dataset.theme = next;
      if (themeLabel) themeLabel.textContent = next === 'light' ? 'Switch to dark theme' : 'Switch to light theme';
      const meta = document.querySelector('meta[name="theme-color"]');
      if (meta) meta.setAttribute('content', next === 'light' ? '#f7f8fa' : '#0d0e11');
    });
  }

  function showView(name) {
    const showPrivacy = name === 'privacy';
    home.hidden = showPrivacy; privacy.hidden = !showPrivacy;
    home.classList.toggle('hidden', showPrivacy); privacy.classList.toggle('hidden', !showPrivacy);
    navButtons.forEach(button => {
      const active = button.dataset.view === name;
      button.classList.toggle('active', active);
      if (active) button.setAttribute('aria-current', 'page'); else button.removeAttribute('aria-current');
    });
    closeMobileSidebar();
    document.querySelector('.main').focus({preventScroll:true});
  }
  navButtons.forEach(button => button.addEventListener('click', () => showView(button.dataset.view)));

  const toolOutput = document.getElementById('toolOutput');
  const fallbackTools = {
    checkin: ['What would you like to check in about?', ['What is happening', 'What I need right now', 'Something practical', 'I am not sure yet']],
    intention: ['What would make this conversation useful?', ['Be heard', 'Sort through a situation', 'Explore options', 'Work out a practical next step']],
    journal: ['What feels most important to put into words right now?', []],
    grounding: ['You can stop at any point. Try these only if they feel useful:', ['Notice five things you can see.', 'Notice four things you can physically feel.', 'Notice three sounds.', 'Notice two scents nearby, or skip this step.', 'Notice one taste or neutral sensation.', 'Name where you are and what you are doing next.']],
    wrapup: ['Before you leave, consider these optional prompts:', ['What is one thing you want to remember?', 'Is there one small next step you choose?', 'Would you rather stop here or continue later?']]
  };
  let toolContent = fallbackTools;

  if (window.location.protocol.startsWith('http')) {
    fetch('/api/features', {cache: 'no-store'}).then(r => r.ok ? r.json() : null).then(data => {
      if (!data || !data.tools) return;
      const t = data.tools;
      toolContent = {
        checkin: [t.checkin.prompt, t.checkin.choices || []],
        intention: [t.intention.prompt, t.intention.choices || []],
        journal: [t.journal.prompt, t.journal.choices || []],
        grounding: [t.grounding.prompt, t.grounding.steps || []],
        wrapup: [t.wrapup.prompt, t.wrapup.prompts || []],
      };
    }).catch(() => {});
  }

  document.querySelectorAll('[data-tool]').forEach(button => button.addEventListener('click', () => {
    const [prompt, choices] = toolContent[button.dataset.tool] || ['', []];
    toolOutput.replaceChildren();
    const head = document.createElement('div');
    head.style.cssText = 'display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:6px';
    const heading = document.createElement('h3'); heading.textContent = prompt; heading.style.margin = '0';
    const closeBtn = document.createElement('button'); closeBtn.type = 'button'; closeBtn.className = 'copy-btn'; closeBtn.textContent = 'Close';
    closeBtn.addEventListener('click', () => { toolOutput.hidden = true; toolOutput.replaceChildren(); });
    head.append(heading, closeBtn);
    toolOutput.append(head);
    choices.forEach(choice => { const item = document.createElement('p'); item.textContent = choice; toolOutput.append(item); });
    toolOutput.hidden = false;
    showView('home');
    toolOutput.focus();
  }));

  const start = document.getElementById('voiceStart');
  const stop = document.getElementById('voiceStop');
  const interrupt = document.getElementById('voiceInterrupt');
  const clear = document.getElementById('voiceClear');
  const status = document.getElementById('voiceStatus');
  const liveIndicator = document.getElementById('liveIndicator');
  const transcript = document.getElementById('voiceTranscript');
  const welcomeEmpty = document.getElementById('welcomeEmpty');
  const chatScroll = document.getElementById('chatScroll');
  const messageInput = document.getElementById('message');
  const sendBtn = document.getElementById('sendBtn');
  const thinking = document.getElementById('chatThinking');
  const speakReplies = document.getElementById('speakReplies');
  const safetyBadge = document.getElementById('safetyBadge');
  const crisisRegion = document.getElementById('crisisRegion');
  const researchAgeGate = document.getElementById('researchAgeGate');
  const adultConfirmation = document.getElementById('adultConfirmation');
  const enterResearchPreview = document.getElementById('enterResearchPreview');
  let adultConfirmed = false;
  const selectedLocale = () => crisisRegion && crisisRegion.value ? crisisRegion.value : null;
  const reviewPanel = document.getElementById('voiceReviewPanel');
  const reviewInput = document.getElementById('voiceReview');
  const confirmVoice = document.getElementById('voiceConfirm');
  const discardVoice = document.getElementById('voiceDiscard');
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const cloudApiUrlInput = document.getElementById('cloudApiUrl');
  const cloudAccessTokenInput = document.getElementById('cloudAccessToken');
  const saveCloudConnection = document.getElementById('saveCloudConnection');
  const clearCloudConnection = document.getElementById('clearCloudConnection');
  const cloudConnectionStatus = document.getElementById('cloudConnectionStatus');

  const cloudClient = window.SolaceoCloudClient.createCloudClient();

  if (enterResearchPreview && adultConfirmation && researchAgeGate) {
    adultConfirmation.addEventListener('change', () => {
      enterResearchPreview.disabled = !adultConfirmation.checked;
    });
    enterResearchPreview.addEventListener('click', () => {
      if (!adultConfirmation.checked) return;
      adultConfirmed = true;
      researchAgeGate.hidden = true;
      syncControls();
    });
  }

  if (crisisRegion) {
    crisisRegion.addEventListener('change', () => {
      const status = document.getElementById('crisisRegionStatus');
      if (status) {
        status.textContent = selectedLocale() === 'AU'
          ? 'Australia selected. Verified resources: Lifeline 13 11 14 and emergency 000.'
          : 'No region-specific crisis resources will be shown until you select an approved region.';
      }
    });
  }

  function cloudConnected() {
    return cloudClient.isConnected();
  }

  function configureCloudConnection() {
    try {
      cloudClient.configure(cloudApiUrlInput.value, cloudAccessTokenInput.value);
      cloudAccessTokenInput.value = '';
      resetSession();
      cloudConnectionStatus.textContent = 'Cloud API connected for this browser tab. The access token is not persisted.';
      setStatus('Cloud API selected. Start a new conversation when ready.');
      syncControls();
    } catch (error) {
      cloudConnectionStatus.textContent = error.message || 'Could not configure cloud API.';
    }
  }

  function disconnectCloudConnection() {
    cloudClient.disconnect();
    resetSession();
    if (cloudConnectionStatus) cloudConnectionStatus.textContent = 'Cloud disconnected. Using local preview.';
    setStatus('Local preview selected.');
    syncControls();
  }

  async function postCloudTurn(message) {
    return cloudClient.send(message, selectedLocale());
  }

  let recognition = null;
  let listening = false, captureStopping = false, busy = false, safetyLocked = false;
  let finalText = '', interimText = '';

  function resizeComposer() {
    if (!messageInput) return;
    messageInput.style.height = 'auto';
    messageInput.style.height = Math.min(180, Math.max(28, messageInput.scrollHeight)) + 'px';
  }

  function syncControls() {
    const hasDraft = Boolean(messageInput && messageInput.value.trim());
    if (start) start.disabled = !adultConfirmed || busy || listening || safetyLocked;
    if (stop) stop.disabled = !listening || captureStopping;
    if (messageInput) messageInput.disabled = !adultConfirmed || busy || listening || safetyLocked;
    if (sendBtn) sendBtn.disabled = !adultConfirmed || busy || listening || safetyLocked || !hasDraft;
    if (thinking) thinking.hidden = !busy;
    if (liveIndicator) liveIndicator.classList.toggle('listening', listening);
    if (safetyBadge) {
      safetyBadge.textContent = safetyLocked ? 'Session: Safety paused' : 'Session: Clear';
      safetyBadge.classList.toggle('paused', safetyLocked);
    }
  }

  function addMessage(role, text) {
    if (welcomeEmpty) welcomeEmpty.hidden = true;
    if (transcript) transcript.hidden = false;
    const line = document.createElement('p'); line.className = 'voice-line ' + role;
    const head = document.createElement('div'); head.className = 'voice-line-head';
    const label = document.createElement('strong'); label.textContent = role === 'user' ? 'You' : 'Solaceo';
    head.append(label);
    const body = document.createElement('span'); body.textContent = text;
    if (role === 'assistant') {
      const copyBtn = document.createElement('button');
      copyBtn.type = 'button';
      copyBtn.className = 'copy-btn';
      copyBtn.textContent = 'Copy';
      copyBtn.addEventListener('click', () => {
        const value = body.textContent || '';
        if (!value || !navigator.clipboard || !navigator.clipboard.writeText) return;
        navigator.clipboard.writeText(value).then(() => {
          copyBtn.textContent = 'Copied';
          setTimeout(() => { copyBtn.textContent = 'Copy'; }, 1200);
        }).catch(() => {});
      });
      head.append(copyBtn);
    }
    line.append(head, body);
    if (transcript.textContent === 'Your conversation will appear here.') transcript.replaceChildren();
    transcript.append(line);
    if (chatScroll) chatScroll.scrollTop = chatScroll.scrollHeight;
    return body;
  }
  function setStatus(value) { status.textContent = value; }
  function speakVerifiedText(text) {
    if (!speakReplies || !speakReplies.checked || !('speechSynthesis' in window) || !text.trim()) return;
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = 'en-US';
    window.speechSynthesis.speak(utter);
  }
  function stopSpeechSynthesis() {
    if ('speechSynthesis' in window) { try { window.speechSynthesis.cancel(); } catch (_) {} }
  }
  function stopPlayback() {
    stopSpeechSynthesis();
  }
  function stopLive() {
    // Raw Live audio is disabled. Voice uses confirmed text only.
    interrupt.disabled = true;
  }
  function stopCapture() {
    if (recognition) {
      try { recognition.abort(); } catch (_) {}
      recognition = null;
    }
    listening = false;
    captureStopping = false;
    syncControls();
  }
  function lockForSafety(replyText, existingBody) {
    safetyLocked = true;
    stopCapture();
    stopLive();
    stopPlayback();
    if (replyText) {
      if (existingBody) existingBody.textContent = replyText;
      else addMessage('assistant', replyText);
    }
    setStatus('Session paused by safety check. Reset session to start a new test.');
    syncControls();
  }
  async function postJson(path, body) {
    const response = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, credentials:'same-origin', cache:'no-store', body:JSON.stringify({...body, adult_confirmed: adultConfirmed})});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'The local service is unavailable.');
    return data;
  }

  async function sendTextTurn() {
    if (!adultConfirmed || !messageInput || busy || listening || safetyLocked) return;
    const text = messageInput.value.trim();
    if (!text) return;
    busy = true;
    stopSpeechSynthesis();
    messageInput.value = '';
    resizeComposer();
    addMessage('user', text);
    setStatus('Checking message and preparing response…');
    syncControls();
    let assistantBody = null;
    try {
      if (cloudConnected()) {
        const result = await postCloudTurn(text);
        const assistantBody = addMessage('assistant', result.reply || 'No response returned.');
        if (result.safety_state === 'active') {
          busy = false;
          lockForSafety(result.reply || 'The safety check paused this conversation.', assistantBody);
          return;
        }
        speakVerifiedText(result.reply || '');
        setStatus('Cloud response checked. Ready for another turn.');
        return;
      }
      const response = await fetch('/api/chat-stream', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        credentials: 'same-origin',
        cache: 'no-store',
        body: JSON.stringify({message: text, locale: selectedLocale(), adult_confirmed: adultConfirmed}),
      });
      if (!response.ok) {
        const errData = await response.json();
        throw new Error(errData.error || 'The local service is unavailable.');
      }
      if (!response.body || !response.body.getReader) {
        const res = await postJson('/api/chat', {message: text, locale: selectedLocale()});
        if (res.safety_state === 'active') {
          busy = false;
          lockForSafety(res.reply || 'The safety check paused this conversation.');
          return;
        }
        addMessage('assistant', res.reply || 'No response returned.');
        speakVerifiedText(res.reply || '');
        setStatus('Ready. Type below or start voice.');
        return;
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      assistantBody = addMessage('assistant', '');
      while (true) {
        const {done, value} = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, {stream: true});
        const frames = buffer.split('\n\n');
        buffer = frames.pop() || '';
        for (const frame of frames) {
          const line = frame.split('\n').find(l => l.startsWith('data:'));
          if (!line) continue;
          const evt = JSON.parse(line.slice(5).trim());
          if (evt.type === 'delta') {
            assistantBody.textContent += evt.text;
            if (chatScroll) chatScroll.scrollTop = chatScroll.scrollHeight;
            speakVerifiedText(evt.text);
          } else if (evt.type === 'replace') {
            stopSpeechSynthesis();
            assistantBody.textContent = evt.text;
            if (evt.safety_state === 'active') {
              busy = false;
              lockForSafety(evt.text, assistantBody);
              return;
            }
          } else if (evt.type === 'done') {
            assistantBody.textContent = evt.text;
            if (evt.safety_state === 'active') {
              busy = false;
              lockForSafety(evt.text, assistantBody);
              return;
            }
          } else if (evt.type === 'error') {
            throw new Error(evt.error || 'The AI service is unavailable.');
          }
        }
      }
      setStatus('Ready. Type below or start voice.');
    } catch (error) {
      if (assistantBody && !assistantBody.textContent) assistantBody.parentElement.remove();
      setStatus(error.message || 'Could not reach the local server.');
    } finally {
      busy = false;
      syncControls();
    }
  }

  document.querySelectorAll('[data-prompt]').forEach(chip => chip.addEventListener('click', () => {
    if (!adultConfirmed || !messageInput || busy || listening || safetyLocked) return;
    messageInput.value = chip.dataset.prompt || '';
    resizeComposer();
    syncControls();
    sendTextTurn();
  }));

  if (messageInput) {
    messageInput.addEventListener('input', () => { resizeComposer(); syncControls(); });
    messageInput.addEventListener('keydown', event => {
      if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendTextTurn();
      }
    });
  }
  if (sendBtn) sendBtn.addEventListener('click', sendTextTurn);

  function hideVoiceReview() {
    if (reviewInput) reviewInput.value = '';
    if (reviewPanel) reviewPanel.hidden = true;
    if (confirmVoice) confirmVoice.disabled = false;
  }

  function startCapture() {
    if (!SpeechRecognition) throw new Error('Speech recognition is not supported in this browser.');
    if (busy || listening || safetyLocked) return;
    stopSpeechSynthesis();
    finalText = '';
    interimText = '';
    hideVoiceReview();
    recognition = new SpeechRecognition();
    recognition.lang = 'en-US';
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.onresult = event => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        if (event.results[i].isFinal) {
          finalText = (finalText + ' ' + event.results[i][0].transcript).trim();
        } else {
          interim += event.results[i][0].transcript;
        }
      }
      interimText = interim.trim();
      const preview = (finalText + ' ' + interimText).trim();
      if (preview) setStatus('Listening. Finish to review: "' + preview + '"');
    };
    recognition.onerror = event => {
      setStatus('Browser speech recognition error: ' + event.error + '. No transcript was sent.');
    };
    recognition.onend = () => {
      listening = false;
      if (captureStopping) {
        captureStopping = false;
        const words = (finalText + ' ' + interimText).trim();
        finalText = '';
        interimText = '';
        if (!words) {
          setStatus('No speech transcript was captured. Try again.');
          syncControls();
          return;
        }
        reviewInput.value = words;
        reviewPanel.hidden = false;
        reviewInput.focus();
        setStatus('Review and edit the recognized words. Nothing has been sent yet.');
      } else {
        setStatus('Speech recognition stopped. Start again when ready.');
      }
      syncControls();
    };
    recognition.start();
    listening = true;
    syncControls();
    setStatus('Listening. Finish the turn to review the transcript before sending.');
  }

  async function sendConfirmedTranscript() {
    const words = reviewInput ? reviewInput.value.trim() : '';
    if (!words || busy || safetyLocked) return;
    busy = true;
    stopSpeechSynthesis();
    if (confirmVoice) confirmVoice.disabled = true;
    syncControls();
    setStatus('Sending only the confirmed transcript to Solaceo…');
    try {
      const result = cloudConnected()
        ? await postCloudTurn(words)
        : await postJson('/api/voice-turn', {message: words, locale: selectedLocale()});
      const reply = typeof result.reply === 'string' ? result.reply.trim() : '';
      if (!reply) throw new Error('Solaceo returned an empty response.');
      addMessage('user', words);
      const assistantBody = addMessage('assistant', reply);
      hideVoiceReview();
      if (result.safety_state === 'active') {
        lockForSafety(reply, assistantBody);
        return;
      }
      setStatus('Speaking the checked text response.');
      if ('speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined') {
        const utterance = new SpeechSynthesisUtterance(reply);
        utterance.lang = 'en-US';
        utterance.rate = 0.95;
        utterance.onend = () => {
          interrupt.disabled = true;
          if (!safetyLocked) setStatus('Voice turn complete. Start another turn when ready.');
        };
        utterance.onerror = () => {
          interrupt.disabled = true;
          setStatus('The checked text is available above, but browser speech playback failed.');
        };
        interrupt.disabled = false;
        window.speechSynthesis.speak(utterance);
      } else {
        setStatus('Checked text response is ready. Speech synthesis is unavailable in this browser.');
      }
    } catch (error) {
      setStatus(error.message || 'Could not send the confirmed transcript.');
    } finally {
      busy = false;
      if (confirmVoice) confirmVoice.disabled = false;
      syncControls();
    }
  }

  function resetSession() {
    busy = false;
    stopCapture();
    stopPlayback();
    stopLive();
    finalText = '';
    interimText = '';
    safetyLocked = false;
    hideVoiceReview();
    if (transcript) {
      transcript.textContent = 'Your conversation will appear here.';
      transcript.hidden = true;
    }
    if (welcomeEmpty) welcomeEmpty.hidden = false;
    setStatus('Resetting temporary conversation and safety state…');
    if (cloudConnected()) {
      cloudClient.reset();
      setStatus('New cloud session created. Previous signed history is no longer sent.');
    } else {
      postJson('/api/voice-reset', {}).then(() => {
        setStatus('Session reset. Temporary conversation and safety state cleared.');
      }).catch(() => {
        setStatus('Local reset request failed. Restart the local preview before another test.');
      });
    }
    syncControls();
  }

  start.addEventListener('click', () => {
    try { startCapture(); }
    catch (error) { setStatus(error.message || 'Could not start speech recognition.'); }
  });

  stop.addEventListener('click', () => {
    if (!listening || captureStopping || !recognition) return;
    captureStopping = true;
    stop.disabled = true;
    setStatus('Finishing speech recognition…');
    try { recognition.stop(); }
    catch (_) {
      listening = false;
      captureStopping = false;
      setStatus('Could not finish speech recognition. Try again.');
      syncControls();
    }
  });

  if (confirmVoice) confirmVoice.addEventListener('click', sendConfirmedTranscript);
  if (discardVoice) discardVoice.addEventListener('click', () => {
    hideVoiceReview();
    finalText = '';
    interimText = '';
    setStatus('Transcript discarded. Nothing was sent.');
  });

  interrupt.addEventListener('click', () => {
    stopPlayback();
    interrupt.disabled = true;
    setStatus('Speech playback stopped.');
  });

  clear.addEventListener('click', resetSession);
  if (saveCloudConnection) saveCloudConnection.addEventListener('click', configureCloudConnection);
  if (clearCloudConnection) clearCloudConnection.addEventListener('click', disconnectCloudConnection);
  document.getElementById('resetBtn').addEventListener('click', () => {
    resetSession();
    if (toolOutput) { toolOutput.hidden = true; toolOutput.replaceChildren(); }
    if (messageInput) { messageInput.value = ''; resizeComposer(); }
    showView('home');
  });

  window.addEventListener('pagehide', () => {
    stopCapture();
    stopPlayback();
    stopLive();
  });
  syncControls();
})();
