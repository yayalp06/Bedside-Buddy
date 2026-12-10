'use strict';
window.BuddyDictation = {
  mount(form, input, send, {
    mode = 'text',
    onDraft = () => {},
    onMode = () => {},
    beforeListen = () => {},
    service = null
  } = {}) {
    const make = (tag, text) => {
      const node = document.createElement(tag);
      if (text) node.textContent = text;
      return node;
    };
    let disposed = false, token = 0, recognizer = null, deadline = null, available = 'checking',
        busy = false, baseDraft = '', active = false;
    let stream = null, audioContext = null, meterTimer = null, sawSound = false,
        selectedDevice = '';
    let localEngine = false, localChecked = false, chunks = [], sampleCount = 0, processor = null,
        recordSource = null, silentGain = null, transcriptionAbort = null;
    const tools = make('div');
    tools.className = 'input-methods';
    tools.setAttribute('role', 'group');
    tools.setAttribute('aria-label', 'Choose how to talk with Buddy');
    const type = make('button', 'Type a message'), speak = make('button', 'Speak to Buddy');
    type.type = speak.type = 'button';
    tools.append(type, speak);
    form.prepend(tools);
    const panel = make('div');
    panel.className = 'dictation-panel';
    const notice = make(
        'p',
        'Voice input uses on-device English dictation. Allow the microphone only when you want to speak. Review the text below, then press Send.');
    const state = make('p', 'Checking on-device voice input…');
    state.setAttribute('role', 'status');
    state.setAttribute('aria-live', 'polite');
    const start = make('button', 'Start listening'), stop = make('button', 'Stop listening'),
          cancel = make('button', 'Cancel dictation'),
          install = make('button', 'Download English speech pack');
    for (const button of [start, stop, cancel, install]) button.type = 'button';
    const micLabel = make('label', 'Microphone');
    const microphone = make('select');
    microphone.setAttribute('aria-label', 'Microphone input');
    const defaultMic = make('option', 'System default microphone');
    defaultMic.value = '';
    microphone.append(defaultMic);
    micLabel.append(microphone);
    const levelLabel = make('p', 'Microphone is off.');
    levelLabel.className = 'small';
    const level = make('meter');
    level.min = 0;
    level.max = 100;
    level.value = 0;
    level.hidden = true;
    level.setAttribute('aria-label', 'Microphone input level');
    microphone.onchange = () => {
      selectedDevice = microphone.value;
    };
    stop.className = cancel.className = install.className = 'secondary';
    panel.append(notice, micLabel, state, levelLabel, level, start, stop, cancel, install);
    tools.after(panel);
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    function visible() {
      return !disposed && form.isConnected;
    }
    function update() {
      panel.hidden = mode !== 'speech';
      type.setAttribute('aria-pressed', String(mode === 'text'));
      speak.setAttribute('aria-pressed', String(mode === 'speech'));
      type.className = mode === 'text' ? '' : 'secondary';
      speak.className = mode === 'speech' ? '' : 'secondary';
      microphone.disabled = active || busy;
      start.disabled = busy || available !== 'available' || active;
      stop.disabled = !active;
      cancel.disabled = !active && !recognizer;
      install.hidden = available !== 'downloadable';
      install.disabled = busy;
      input.readOnly = active || busy;
      send.disabled = active || busy;
    }
    function releaseMicrophone() {
      clearInterval(meterTimer);
      meterTimer = null;
      if (processor) {
        processor.onaudioprocess = null;
        try {
          processor.disconnect();
        } catch (error) {
        }
        processor = null;
      }
      for (const node of [recordSource, silentGain])
        if (node) {
          try {
            node.disconnect();
          } catch (error) {
          }
        }
      recordSource = null;
      silentGain = null;
      if (stream) {
        for (const track of stream.getTracks()) track.stop();
        stream = null;
      }
      if (audioContext) {
        try {
          const closing = audioContext.close();
          if (closing && closing.catch) closing.catch(() => {});
        } catch (error) {
        }
        audioContext = null;
      }
      level.value = 0;
      level.hidden = true;
      levelLabel.textContent = 'Microphone is off.';
    }
    function reset() {
      clearTimeout(deadline);
      deadline = null;
      recognizer = null;
      active = false;
      busy = false;
      releaseMicrophone();
      update();
    }
    async function listMicrophones(current) {
      if (!navigator.mediaDevices.enumerateDevices) return;
      try {
        const devices = await navigator.mediaDevices.enumerateDevices();
        if (!visible() || current !== token) return;
        microphone.replaceChildren();
        const option = make('option', 'System default microphone');
        option.value = '';
        microphone.append(option);
        for (const device of devices.filter(item => item.kind === 'audioinput')) {
          if (device.deviceId === 'default') continue;
          const entry = make('option', device.label || 'Microphone');
          entry.value = device.deviceId;
          microphone.append(entry);
        }
        microphone.value = selectedDevice;
      } catch (error) {
      }
    }
    function monitorMicrophone(current) {
      const Audio = window.AudioContext || window.webkitAudioContext;
      if (!Audio) {
        levelLabel.textContent =
            'Microphone connected. Input level is unavailable in this browser.';
        return;
      }
      try {
        audioContext = new Audio();
        audioContext.resume().catch(() => {});
        const source = audioContext.createMediaStreamSource(stream),
              analyser = audioContext.createAnalyser();
        analyser.fftSize = 256;
        source.connect(analyser);
        const samples = new Uint8Array(analyser.fftSize);
        level.hidden = false;
        meterTimer = setInterval(() => {
          if (!visible() || current !== token) return;
          analyser.getByteTimeDomainData(samples);
          let energy = 0;
          for (const sample of samples) energy += ((sample - 128) / 128) ** 2;
          const rms = Math.sqrt(energy / samples.length);
          level.value = Math.min(100, Math.round(rms * 800));
          if (rms > .008) sawSound = true;
          levelLabel.textContent = rms > .008 ?
              'Microphone sound detected.' :
              'Microphone connected. Speak and watch for the input level to move.';
        }, 150);
      } catch (error) {
        levelLabel.textContent = 'Microphone connected. Input level could not be displayed.';
      }
    }
    function abort(discard = false) {
      token++;
      if (transcriptionAbort) {
        transcriptionAbort.abort();
        transcriptionAbort = null;
      }
      chunks = [];
      sampleCount = 0;
      const current = recognizer;
      recognizer = null;
      clearTimeout(deadline);
      deadline = null;
      active = false;
      busy = false;
      if (current) {
        try {
          current.abort();
        } catch (error) {
        }
      }
      releaseMicrophone();
      if (discard) {
        input.value = baseDraft;
        onDraft(input.value);
      }
      update();
    }
    type.onclick = () => {
      abort();
      mode = 'text';
      onMode(mode);
      update();
      input.focus();
    };
    speak.onclick = () => {
      mode = 'speech';
      onMode(mode);
      update();
      if (available === 'checking' || available === 'downloading') check();
    };
    async function check() {
      if (service && !localChecked) {
        const current = ++token;
        busy = true;
        update();
        try {
          const status = await service.status();
          if (!visible() || current !== token) return;
          localChecked = true;
          if (status.available) {
            localEngine = true;
            available = 'available';
            busy = false;
            notice.textContent =
                'Record up to 30 seconds, then press Stop listening. The clip is transcribed by this program’s local speech engine, without a cloud service. Audio is not saved. Review the text before Send.';
            state.textContent =
                'Local speech engine ready. The microphone stays off until Start listening.';
            update();
            return;
          }
        } catch (error) {
          if (!visible() || current !== token) return;
          localChecked = true;
        }
        busy = false;
      }
      if (!Recognition || !('processLocally' in Recognition.prototype) ||
          typeof Recognition.available !== 'function') {
        available = 'unavailable';
        state.textContent =
            'On-device dictation is not available in this browser. You can still type your message. A supported desktop browser with an English speech pack is needed for Speak to Buddy.';
        update();
        return;
      }
      const current = ++token;
      busy = true;
      update();
      try {
        const result = await Recognition.available(
            {langs: ['en-US'], processLocally: true, quality: 'dictation'});
        if (!visible() || current !== token) return;
        available = result;
        state.textContent = result === 'available' ?
            'Ready. Your microphone stays off until you press Start listening.' :
            result === 'downloadable' ?
            'Download the English speech pack to enable on-device dictation. This downloads a browser language model; it does not start the microphone.' :
            result === 'downloading' ?
            'The browser is downloading its English speech pack. Switch to typing and try voice input again after it finishes.' :
            'On-device English dictation is unavailable. Please type your message.';
      } catch (error) {
        if (!visible() || current !== token) return;
        available = 'unavailable';
        state.textContent = 'Voice input could not be checked. Please type your message.';
      } finally {
        if (visible() && current === token) {
          busy = false;
          update();
        }
      }
    }
    install.onclick = async () => {
      if (busy || !Recognition || typeof Recognition.install !== 'function') return;
      const current = ++token;
      busy = true;
      state.textContent = 'Downloading the English speech pack. The microphone is off.';
      update();
      try {
        const success = await Recognition.install(
            {langs: ['en-US'], processLocally: true, quality: 'dictation'});
        if (!visible() || current !== token) return;
        if (!success) {
          busy = false;
          state.textContent = 'The download did not finish. You can retry or type your message.';
          update();
          return;
        }
        busy = false;
        await check();
      } catch (error) {
        if (visible() && current === token) {
          busy = false;
          state.textContent =
              'The speech pack could not be installed. You can still type your message.';
          update();
        }
      }
    };
    function localAudioPayload() {
      if (!audioContext || sampleCount < 1) throw Error('No audio captured');
      const combined = new Float32Array(sampleCount);
      let offset = 0;
      for (const chunk of chunks) {
        combined.set(chunk, offset);
        offset += chunk.length;
      }
      const step = audioContext.sampleRate / 16000, count = Math.floor(sampleCount / step),
            bytes = new Uint8Array(count * 2), view = new DataView(bytes.buffer);
      for (let i = 0; i < count; i++) {
        const position = i * step, left = Math.floor(position), fraction = position - left;
        const sample = Math.max(
            -1,
            Math.min(
                1,
                combined[left] * (1 - fraction) +
                    (combined[Math.min(left + 1, combined.length - 1)] || 0) * fraction));
        view.setInt16(i * 2, Math.round(sample < 0 ? sample * 32768 : sample * 32767), true);
      }
      let binary = '';
      for (let i = 0; i < bytes.length; i += 16384)
        binary += String.fromCharCode(...bytes.subarray(i, i + 16384));
      return {pcm: btoa(binary), sample_rate: 16000};
    }
    async function finishLocal() {
      if (!active) return;
      const current = token;
      active = false;
      busy = true;
      clearTimeout(deadline);
      state.textContent = 'Transcribing on this computer… Your message has not been sent to Buddy.';
      update();
      let payload;
      try {
        payload = localAudioPayload();
      } catch (error) {
        abort();
        state.textContent = 'No microphone audio was captured. Check the microphone and try again.';
        return;
      }
      releaseMicrophone();
      chunks = [];
      sampleCount = 0;
      if (!sawSound) {
        reset();
        state.textContent =
            'No microphone sound was detected. Check mute and the selected input, then try again.';
        return;
      }
      transcriptionAbort = new AbortController();
      try {
        const result = await service.transcribe(payload, transcriptionAbort.signal);
        if (!visible() || current !== token) return;
        const transcript = typeof result.text === 'string' ? result.text.trim() : '';
        if (transcript) {
          input.value = (baseDraft + (baseDraft.trim() ? ' ' : '') + transcript).slice(0, 1000);
          onDraft(input.value);
          state.textContent = 'Text is ready. Review or edit it, then press Send.';
        } else
          state.textContent =
              'Sound was captured, but the local engine could not recognize words. Try a short phrase closer to the microphone.';
      } catch (error) {
        if (visible() && current === token)
          state.textContent = error.name === 'AbortError' ?
              'Transcription cancelled.' :
              'Local transcription could not finish. Please try again or type your message.';
      } finally {
        payload = null;
        if (visible() && current === token) {
          transcriptionAbort = null;
          token++;
          reset();
        }
      }
    }
    function beginLocal(current) {
      if (!audioContext || typeof audioContext.createScriptProcessor !== 'function')
        throw Error('Audio capture not supported');
      chunks = [];
      sampleCount = 0;
      recordSource = audioContext.createMediaStreamSource(stream);
      processor = audioContext.createScriptProcessor(4096, 1, 1);
      silentGain = audioContext.createGain();
      silentGain.gain.value = 0;
      recordSource.connect(processor);
      processor.connect(silentGain);
      silentGain.connect(audioContext.destination);
      processor.onaudioprocess = event => {
        if (!visible() || current !== token || !active) return;
        const data = event.inputBuffer.getChannelData(0),
              remaining = Math.max(0, Math.floor(audioContext.sampleRate * 30) - sampleCount);
        if (!remaining) {
          finishLocal();
          return;
        }
        const copy = new Float32Array(data.subarray(0, remaining));
        chunks.push(copy);
        sampleCount += copy.length;
        let energy = 0;
        for (const value of copy) energy += value * value;
        if (Math.sqrt(energy / copy.length) > .008) sawSound = true;
        if (sampleCount >= audioContext.sampleRate * 30) finishLocal();
      };
      busy = false;
      active = true;
      state.textContent =
          'Listening and recording locally… Speak, then press Stop listening to turn your words into text.';
      update();
      deadline = setTimeout(() => {
        if (current === token && visible()) finishLocal();
      }, 30000);
    }
    function finishListening() {
      if (localEngine && active) return finishLocal();
      if (!recognizer) return;
      const current = token;
      state.textContent = 'Finishing dictation…';
      clearTimeout(deadline);
      deadline = setTimeout(() => {
        if (!visible() || current !== token) return;
        abort();
        state.textContent = input.value !== baseDraft ?
            'Listening stopped. Review or edit the text before sending.' :
            'The microphone stopped without a transcript. Check the selected microphone and try again.';
      }, 2500);
      try {
        recognizer.stop();
      } catch (error) {
        abort();
        state.textContent = 'Dictation stopped. Review your text before sending.';
      }
    }
    start.onclick = async () => {
      if (busy || active || available !== 'available' || !visible()) return;
      beforeListen();
      abort();
      baseDraft = input.value;
      sawSound = false;
      const current = ++token;
      const valid = () => visible() && current === token;
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        state.textContent =
            'This browser cannot open a microphone here. Open the program in a supported desktop browser, or type your message.';
        return;
      }
      const capture = localEngine ? {abort() {}, stop() {}} : new Recognition();
      capture.processLocally = true;
      capture.lang = 'en-US';
      capture.continuous = true;
      capture.interimResults = true;
      recognizer = capture;
      busy = true;
      state.textContent =
          'Allow microphone access in the browser or device prompt. Waiting for your microphone…';
      update();
      deadline = setTimeout(() => {
        if (!valid()) return;
        abort();
        state.textContent =
            'Microphone permission is still waiting. Check the browser and device microphone permissions, then try again.';
        state.dataset.error = 'permission-timeout';
      }, 15000);
      try {
        const opened = await navigator.mediaDevices.getUserMedia({
          audio: selectedDevice ?
              {deviceId: {exact: selectedDevice}, echoCancellation: true, noiseSuppression: true} :
              {echoCancellation: true, noiseSuppression: true},
          video: false
        });
        if (!valid()) {
          for (const track of opened.getTracks()) track.stop();
          return;
        }
        stream = opened;
        clearTimeout(deadline);
        const track = stream.getAudioTracks()[0];
        if (!track || track.readyState !== 'live') {
          abort();
          state.textContent =
              'The selected microphone is not supplying a live audio track. Check the input device and try again.';
          return;
        }
        levelLabel.textContent = 'Connected to ' + (track.label || 'your microphone') + '.';
        monitorMicrophone(current);
        listMicrophones(current);
        if (localEngine) {
          beginLocal(current);
          return;
        }
        capture.onstart = () => {
          if (!valid()) {
            try {
              capture.abort();
            } catch (error) {
            }
            return;
          }
          clearTimeout(deadline);
          busy = false;
          active = true;
          state.textContent =
              'Listening… Speak your message, then press Stop listening. Nothing is sent until you press Send.';
          state.dataset.error = '';
          update();
          deadline = setTimeout(() => {
            if (valid()) finishListening();
          }, 60000);
        };
        capture.onsoundstart = () => {
          if (valid()) sawSound = true;
        };
        capture.onresult = event => {
          if (!valid()) return;
          let transcript = '';
          for (let i = 0; i < event.results.length; i++) {
            const alternative = event.results[i][0];
            if (alternative && typeof alternative.transcript === 'string')
              transcript += alternative.transcript + ' ';
          }
          input.value =
              (baseDraft + (baseDraft.trim() ? ' ' : '') + transcript.trim()).slice(0, 1000);
          onDraft(input.value);
          if (input.value.length >= 1000) finishListening();
        };
        capture.onerror = event => {
          if (!valid()) return;
          const errors = {
            'not-allowed':
                'Microphone permission was not granted. Allow this site and browser in your device microphone settings, then retry.',
            'service-not-allowed':
                'This browser is not allowing on-device dictation. Use a supported desktop browser or type your message.',
            'audio-capture':
                'The microphone could not supply audio. Check its connection, input selection, and mute control.',
            'no-speech':
                'No speech was recognized. Check that the microphone level moves while you speak.',
            'language-not-supported':
                'The on-device English speech pack is unavailable. Please type your message.',
            'network':
                'On-device dictation could not continue. No cloud fallback was used. Please type your message.',
            'aborted': 'Dictation stopped. Review your text before sending.'
          };
          state.textContent = errors[event.error] ||
              'Dictation could not finish. Review your text or type your message.';
          state.dataset.error = event.error || 'recognition-error';
          token++;
          try {
            capture.abort();
          } catch (error) {
          }
          reset();
        };
        capture.onend = () => {
          if (!valid()) return;
          state.textContent = input.value !== baseDraft ?
              'Dictation finished. Review or edit the text, then press Send.' :
              sawSound ?
              'The microphone detected sound, but dictation produced no words. Try a short English phrase or a different microphone.' :
              'The microphone opened, but no sound was detected. Check mute, the selected input, and browser microphone permission.';
          token++;
          reset();
        };
        deadline = setTimeout(() => {
          if (!valid() || active) return;
          abort();
          state.textContent =
              'The microphone opened, but dictation did not start. Try a supported desktop browser or type your message.';
          state.dataset.error = 'recognition-start-timeout';
        }, 10000);
        capture.start(track);
      } catch (error) {
        if (!valid()) return;
        const messages = {
          NotAllowedError:
              'Microphone access was denied. Allow microphone access for this site and browser in your device settings, then try again.',
          NotFoundError: 'No microphone was found. Connect or select a microphone, then try again.',
          NotReadableError:
              'The microphone could not be opened. Check whether another application is using or blocking it.',
          OverconstrainedError:
              'The selected microphone is no longer available. Select the system default and try again.',
          InvalidStateError: 'The microphone track was not ready. Stop and retry dictation.',
          NotSupportedError:
              'This browser does not support this on-device audio input. Open the program in a supported desktop browser.'
        };
        state.textContent = messages[error.name] ||
            'Voice input could not start. Check your microphone or type your message.';
        state.dataset.error = error.name || 'microphone-error';
        abort();
      }
    };
    stop.onclick = finishListening;
    cancel.onclick = () => {
      abort(true);
      state.textContent = 'Dictation cancelled. Your original typed text was kept.';
    };
    function pageHidden() {
      if (document.hidden) abort();
    }
    const leave = () => abort();
    document.addEventListener('visibilitychange', pageHidden);
    window.addEventListener('pagehide', leave);
    update();
    check();
    return {
      cancel() {
        abort();
        state.textContent = 'Listening stopped. Review your text before sending.';
      },
      dispose() {
        disposed = true;
        abort();
        document.removeEventListener('visibilitychange', pageHidden);
        window.removeEventListener('pagehide', leave);
        start.disabled = true;
        stop.disabled = true;
        cancel.disabled = true;
        install.disabled = true;
      }
    };
  }
};
