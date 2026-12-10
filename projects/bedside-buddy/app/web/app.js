'use strict';
let user = null;
let dictationController = null;
let chatDraft = '', draftTopic = null, chatInputMode = 'text';
// Session lifetime and microphone cleanup
function stopDictation() {
  if (dictationController) {
    dictationController.dispose();
    dictationController = null;
  }
}

let idleLockTimer = null, maximumLockTimer = null;
function lockDashboard(reason) {
  clearTimeout(idleLockTimer);
  clearTimeout(maximumLockTimer);
  user = null;
  resetMusic();
  stopDictation();
  chatDraft = '';
  draftTopic = null;
  stopSpeech();
  conversation = [];
  pendingRequest = null;
  cloudMode = false;
  chatGeneration++;
  document.querySelector('#panels').replaceChildren();
  document.querySelector('#workspace').hidden = true;
  document.querySelector('#login').hidden = false;
  updateNavigation();
  message(reason);
  api('logout').catch(() => {});
}
function refreshIdleLock() {
  if (!user) return;
  clearTimeout(idleLockTimer);
  idleLockTimer = setTimeout(
      () =>
          lockDashboard('Session locked after 15 minutes without activity. Please sign in again.'),
      15 * 60 * 1000);
}
function beginSessionLock() {
  clearTimeout(maximumLockTimer);
  refreshIdleLock();
  maximumLockTimer = setTimeout(
      () => lockDashboard('Session ended after 8 hours. Please sign in again.'),
      8 * 60 * 60 * 1000);
}
for (const event of ['pointerdown', 'keydown'])
  document.addEventListener(event, refreshIdleLock, {passive: true});

// Speech owns the animation lifecycle; stale callbacks cannot reopen the mouth.
let speechToken = 0;
let speechEnabled = true;
let activeSpeech = null;
let cloudPlayback = null;
let chosenVoiceURI = '';
try {
  chosenVoiceURI = localStorage.getItem('buddy-voice-uri') || '';
} catch (error) {
}
// Voice selection and narration
function availableBuddyVoices() {
  if (!('speechSynthesis' in window)) return [];
  return window.speechSynthesis.getVoices()
      .filter(
          voice => voice.localService && /^en(?:-|$)/i.test(voice.lang) &&
              !/^(?:Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Good News|Jester|Junior|Organ|Ralph|Superstar|Trinoids|Whisper|Wobble|Zarvox)$/i
                   .test(voice.name))
      .sort((a, b) => voiceQuality(b) - voiceQuality(a) || a.name.localeCompare(b.name));
}
function voiceQuality(voice) {
  return (/premium|enhanced|natural|neural/i.test(voice.name) ? 100 : 0) +
      (/ava|samantha|jenny|aria/i.test(voice.name) ? 20 : 0) +
      (/^en-US$/i.test(voice.lang) ? 10 : 0) + (voice.default ? 5 : 0);
}
function populateVoiceChoices() {
  const select = document.querySelector('#buddy-voice');
  if (!select) return;
  const voices = availableBuddyVoices();
  select.replaceChildren();
  const automatic = document.createElement('option');
  automatic.value = '';
  automatic.textContent =
      voices.length ? 'Recommended: ' + voices[0].name : 'Waiting for an on-device English voice';
  select.append(automatic);
  for (const voice of voices) {
    const option = document.createElement('option');
    option.value = voice.voiceURI;
    option.textContent = voice.name + ' · ' + voice.lang;
    select.append(option);
  }
  select.value = voices.some(voice => voice.voiceURI === chosenVoiceURI) ? chosenVoiceURI : '';
  select.disabled = !voices.length;
}
if ('speechSynthesis' in window)
  window.speechSynthesis.addEventListener('voiceschanged', populateVoiceChoices);

function stopSpeech() {
  speechToken++;
  activeSpeech = null;
  if (cloudPlayback) {
    cloudPlayback();
    cloudPlayback = null;
  }
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
  document.querySelector('.robot').classList.remove('speaking');
  document.querySelector('#robot-state').textContent = 'Ready to chat';
  document.querySelectorAll('[data-stop-speaking]').forEach(button => button.disabled = true);
}
const buddyDelivery = {
  conversation: {rate: .96, pitch: 1.04},
  story: {rate: .89, pitch: 1},
  joke: {rate: .97, pitch: 1.09},
};
function speechState(speaking, state = speaking ? 'Buddy is speaking' : 'Ready to chat') {
  document.querySelector('.robot').classList.toggle('speaking', speaking);
  document.querySelector('#robot-state').textContent = state;
  document.querySelectorAll('[data-stop-speaking]')
      .forEach(button => button.disabled = !speaking && state !== 'Preparing Buddy’s voice');
}
async function speakReply(text, {force = false, style = 'conversation'} = {}) {
  stopSpeech();
  if ((!speechEnabled && !force) || !text) return;
  pauseMusic();
  const token = speechToken;
  if (cloudMode && user?.role === 'patient' && text.length <= 4096) {
    const controller = new AbortController();
    let audio, url;
    cloudPlayback = () => {
      controller.abort();
      if (audio) {
        audio.pause();
        audio.removeAttribute('src');
      }
      if (url) URL.revokeObjectURL(url);
    };
    speechState(false, 'Preparing Buddy’s voice');
    try {
      const response = await fetch('/api/cloud-voice', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-Buddy-Request': '1'},
        body: JSON.stringify({text, style}),
        signal: controller.signal,
      });
      if (!response.ok) throw Error('Voice unavailable');
      const clip = await response.blob();
      if (token !== speechToken) return;
      url = URL.createObjectURL(clip);
      audio = new Audio(url);
      activeSpeech = audio;
      audio.onplaying = () => {
        if (token === speechToken) speechState(true);
      };
      audio.onended = audio.onerror = () => {
        if (token === speechToken) stopSpeech();
      };
      await audio.play();
      return;
    } catch (error) {
      if (token !== speechToken) return;
      cloudPlayback();
      cloudPlayback = null;
      activeSpeech = null;
      speechState(false);
    }
  }
  if (!('speechSynthesis' in window)) return;
  const voices = availableBuddyVoices();
  const voice = voices.find(item => item.voiceURI === chosenVoiceURI) || voices[0];
  if (!voice) {
    speechState(false, 'No on-device English voice available');
    return;
  }
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.voice = voice;
  activeSpeech = utterance;
  const delivery = buddyDelivery[style] ?? buddyDelivery.conversation;
  utterance.rate = delivery.rate;
  utterance.pitch = delivery.pitch;
  utterance.lang = voice.lang;
  const finish = () => {
    if (token !== speechToken) return;
    activeSpeech = null;
    speechState(false);
  };
  utterance.onstart = () => {
    if (token === speechToken) speechState(true);
  };
  utterance.onend = finish;
  utterance.onerror = finish;
  window.speechSynthesis.speak(utterance);
}
window.addEventListener('pagehide', stopSpeech);
window.addEventListener('pagehide', resetMusic);

const $ = s => document.querySelector(s);
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
function message(t) {
  $('#message').textContent = t;
}
// JSON API client and shared dashboard rendering
async function api(path, data = {}, signal) {
  const r = await fetch('/api/' + path, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-Buddy-Request': '1'},
    body: JSON.stringify(data),
    signal
  });
  const j = await r.json();
  if (!r.ok) throw Error(j.error || 'Request failed');
  return j.data === undefined ? j : j.data;
}
const navigationSections = {
  "Talk with Buddy": "buddy-chat",
  "What would make today easier?": "buddy-request",
  "A little more like you": "buddy-preferences",
  "Your request history": "buddy-history",
  "A small moment of company": "buddy-entertainment",
  "People you choose": "buddy-permissions",
  "Your notes": "buddy-notes",
  "Local request queue": "buddy-queue",
  "Approved patient connections": "buddy-family"
};
function card(title, wide = false, previous = null) {
  const c = el('section', undefined, 'card' + (wide ? ' wide' : ''));
  for (const [label, id] of Object.entries(navigationSections))
    if (copyText(label) === title) c.id = id;
  c.append(el('h2', title));
  if (previous) previous.replaceWith(c);
  else $('#panels').append(c);
  return c;
}
function field(form, label, name, type = 'text', options) {
  const l = el('label', label);
  let n;
  if (options) {
    n = el('select');
    options.forEach(v => {
      const o = el('option', v);
      o.value = v;
      n.append(o);
    });
  } else
    n = el(type === 'textarea' ? 'textarea' : 'input');
  n.name = name;
  if (type !== 'textarea' && !options) n.type = type;
  n.required = true;
  if (type === 'textarea') n.maxLength = 4000;
  l.append(n);
  form.append(l);
  return n;
}
function form(c, button, fn) {
  const f = el('form');
  c.append(f);
  f.addEventListener('submit', async e => {
    e.preventDefault();
    const buttons = [...f.querySelectorAll('button')];
    buttons.forEach(b => b.disabled = true);
    try {
      await fn(Object.fromEntries(new FormData(f)));
      message('Saved in the local demo.');
      await refresh();
    } catch (e) {
      message(e.message);
    } finally {
      buttons.forEach(b => b.disabled = false);
    }
  });
  const submit = el('button', button);
  submit.type = 'submit';
  return [f, submit];
}
function requestItem(c, r) {
  const item = el('div', undefined, 'item');
  item.append(
      el('span', r.priority, 'pill ' + r.priority), el('span', r.status, 'pill'), el('p', r.text),
      el('p', `Request #${r.id} · Patient ${r.patient_id} · ${r.created_at} UTC`, 'small'));
  c.append(item);
  return item;
}
async function refresh() {
  if (!user) return;
  stopDictation();
  const identity = user, generation = chatGeneration;
  const state = await api('state');
  if (user !== identity || generation !== chatGeneration) return;
  $('#login').hidden = true;
  $('#workspace').hidden = false;
  $('#welcome').textContent = user.role === 'patient' ? 'Hello, ' + state.profile['Patient Name '] :
      user.role === 'family'                          ? 'Family connections' :
                                                        'Staff request desk';
  $('#panels').replaceChildren();
  if (user.role === 'patient')
    patient(state);
  else if (user.role === 'family')
    family(state);
  else {
    staff(state);
    await renderStaffOversight();
  }
  updateNavigation();
}
const roomPreferences = [
  ['room_temperature', 'Temperature', ['Cooler', 'Warmer']],
  ['room_lighting', 'Lighting', ['Dim', 'Soft lighting', 'Bright']],
  ['room_noise', 'Noise level', ['Quiet', 'Soft background sound']],
  ['room_daylight', 'Window shades', ['Open', 'Partly open', 'Closed']],
  ['room_privacy', 'Privacy curtain', ['Open when possible', 'Closed when possible']],
  ['room_tv_music', 'TV and music', ['Off', 'Low volume']],
  ['room_rest', 'Rest environment', ['Dim and quiet when possible', 'Usual room settings']],
  ['room_essentials', 'Essentials within reach', ['Left side', 'Right side']],
];

// Patient dashboard
function patient(s) {
  let c = card(copyText('What would make today easier?'));
  c.append(el('p', copyText('Create a demo request. No notification is sent to hospital staff.')));
  let [f, b] = form(c, copyText('Save request'), d => api('request', d));
  field(f, copyText('Your request'), 'text', 'textarea');
  field(f, copyText('Demo priority'), 'priority', 'text', ['routine', 'prompt', 'urgent']);
  f.append(b);
  c = card(copyText('Your request history'));
  if (!s.requests.length)
    c.append(
        el('p', copyText('No new demo requests yet. Original dataset scenarios remain separate.')));
  s.requests.forEach(r => requestItem(c, r));
  c = card(copyText('A little more like you'));
  for (const [key, label] of [
           ['preferred_activity', 'Favorite activity'], ['meal_preference', 'Meal preference']]) {
    const [f, b] =
        form(c, copyText('Save preference'), d => api('preference', {key, value: d.value}));
    field(f, label, 'value').value = s.preferences[key] || '';
    f.append(b);
  }
  c.append(el('h3', 'Room preferences'));
  c.append(el(
      'p',
      'Save what would make your room more comfortable. Assigned staff can review your choices. For essentials, choose where you prefer to keep items such as the call button and personal belongings.'));
  const [roomForm, saveRoom] =
      form(c, 'Save room preferences', choices => api('room-preferences', choices));
  for (const [key, label, options] of roomPreferences) {
    field(roomForm, label, key, 'text', ['No preference', ...options]).value =
        s.preferences[key] ?? 'No preference';
  }
  roomForm.append(saveRoom);
  c.append(el('h3', 'Entertainment permission'));
  let pair = form(
      c, copyText('Save entertainment permission'),
      d => api('preference', {key: 'entertainment_permission', value: d.value}));
  field(pair[0], copyText('May Buddy offer entertainment?'), 'value', 'text', ['no', 'yes']).value =
      s.preferences.entertainment_permission || 'no';
  pair[0].append(pair[1]);
  c = card(copyText('People you choose'));
  c.append(el(
      'p',
      copyText(
          'Your consent starts a staff review. Family access opens only after assigned staff approve it. You can withdraw consent at any time. Family sees your demo name and ID and can read updates and messages shared through this connection.')));
  let [ff, bb] = form(
      c, copyText('Submit family consent'),
      d => api('permission', {family_id: d.family_id, granted: d.choice === 'request approval'}));
  field(ff, copyText('Family account username'), 'family_id').value = 'family-demo';
  field(ff, copyText('Permission'), 'choice', 'text', ['withdraw consent', 'request approval']);
  ff.append(bb);
  s.permissions.forEach(
      x => c.append(
          el('p',
             `${x.family_id}: ${x.granted ? x.review_status : 'revoked'}${
                 x.review_reason ? ' — ' + x.review_reason : ''}`)));
  for (const permission of s.permissions.filter(
           item => item.granted && item.review_status === 'approved')) {
    const shared = el('section', undefined, 'item');
    shared.append(
        el('h3', 'Share with ' + permission.family_id),
        el('p', 'Mood check-ins, meal updates, and messages here are shared with this family account.'));
    c.append(shared);
    mountFamilyCommunication(shared, user.patient_id, permission.family_id, 'patient');
  }
  renderChat();
  c = card(copyText('A small moment of company'), true);
  c.append(el('p', copyText('Choose a joke or a short story.')));
  renderEntertainment(c);
  renderMusic(c);
  c = card(copyText('Your notes'), true);
  const [nf, nb] = form(c, copyText('Save note'), d => api('interaction', d));
  field(nf, copyText('A thought to remember (no AI reply)'), 'text', 'textarea');
  nf.append(nb);
  s.interactions.forEach(x => c.append(el('p', x.text, 'item')));
}
let musicPlayer = null;

function pauseMusic() {
  musicPlayer?.audio.pause();
}

function resetMusic() {
  musicPlayer?.dispose();
  musicPlayer = null;
}

function renderMusic(card) {
  if (!musicPlayer) {
    const section = el('section', undefined, 'item');
    section.append(el('h3', 'Music'));
    const label = el('label', 'Choose an instrumental track');
    const picker = el('select');
    label.append(picker);
    section.append(label);

    for (const [file, title] of [
           ['', 'Select a track'],
           ['window-light', 'Window Light · Soft keys'],
           ['evening-ferry', 'Evening Ferry · Slow arpeggio'],
           ['small-sunday', 'Small Sunday · Upbeat keys'],
         ]) {
      const option = el('option', title);
      option.value = file;
      picker.append(option);
    }

    const status = el('p', '', 'small');
    status.setAttribute('role', 'status');
    const audio = el('audio');
    audio.controls = true;
    audio.hidden = true;
    audio.volume = 0.45;
    audio.setAttribute('aria-label', 'Music playback');
    audio.addEventListener('play', () => {
      stopDictation();
      stopSpeech();
    });
    section.append(status, audio);

    let controller;
    let clipURL;
    function clearTrack() {
      controller?.abort();
      audio.pause();
      audio.hidden = true;
      audio.removeAttribute('src');
      audio.load();
      if (clipURL) URL.revokeObjectURL(clipURL);
      clipURL = null;
    }
    picker.onchange = async () => {
      clearTrack();
      if (!picker.value) {
        status.textContent = '';
        return;
      }
      controller = new AbortController();
      const {signal} = controller;
      status.textContent = 'Loading track…';
      try {
        const response = await fetch('/music/' + picker.value + '.wav', {signal});
        if (!response.ok) throw Error('Music unavailable');
        const clip = await response.blob();
        if (signal.aborted) return;
        clipURL = URL.createObjectURL(clip);
        audio.src = clipURL;
        audio.hidden = false;
        status.textContent = 'Ready to play.';
      } catch (error) {
        if (!signal.aborted) status.textContent = 'Could not load this track. Choose another to try again.';
      }
    };
    musicPlayer = {section, audio, dispose: clearTrack};
  }
  card.append(musicPlayer.section);
}

function renderEntertainment(card) {
  const audience = el('select');
  audience.setAttribute('aria-label', 'Audience');
  for (const [value, label] of [
           ['adult', 'Adult'], ['teen', 'Teen'], ['child_with_caregiver', 'Child with caregiver'],
           ['caregiver_read_aloud', 'Caregiver read-aloud']]) {
    const option = el('option', label);
    option.value = value;
    audience.append(option);
  }
  const actions = el('div', undefined, 'quick-actions');
  const output = el('div');
  output.setAttribute('aria-live', 'polite');
  const playback = el('div');
  playback.hidden = true;
  const replay = el('button', 'Read aloud again', 'secondary');
  replay.type = 'button';
  replay.disabled = !cloudMode && !('speechSynthesis' in window);
  const stop = el('button', 'Stop speaking', 'secondary');
  stop.type = 'button';
  stop.setAttribute('data-stop-speaking', '');
  stop.disabled = true;
  stop.onclick = stopSpeech;
  playback.append(replay, stop);
  let selection = 0;
  for (const kind of ['joke', 'story']) {
    const button = el('button', copyText('Read a ') + kind, 'secondary');
    button.type = 'button';
    button.onclick = async () => {
      const current = ++selection;
      const selectedAudience = audience.value;
      stopSpeech();
      playback.hidden = true;
      output.replaceChildren();
      try {
        const cloud = cloudMode;
        button.disabled = true;
        output.textContent = kind === 'story' ? 'Finding a story…' : 'Finding a joke…';
        const {items, reason} = await api(
            'content', {kind, audience: selectedAudience, explain: true, cloud});
        if (!card.isConnected || current !== selection) return;
        output.replaceChildren();
        if (!items.length) {
          const explanation = {
            permission:
                'Turn on entertainment permission under Preferences & permissions to read jokes and stories.',
            audience: 'There are no selections for this audience. Try another audience.',
          };
          output.append(el('p', explanation[reason] ?? 'Entertainment is unavailable right now.'));
          if (reason === 'permission') {
            const statusLink = el('a', 'Go to preferences');
            statusLink.href = '#buddy-preferences';
            output.append(statusLink);
          }
          return;
        }
        const item = items[Math.floor(Math.random() * items.length)];
        if (item.title) output.append(el('h3', item.title));
        if (cloud) output.append(el(
            'p', item.mode === 'ai' ? 'Created by AI' : 'From Buddy’s library',
            'small'));
        output.append(el('p', item.text));
        const narration = item.text;
        replay.onclick = () => speakReply(narration, {force: true, style: kind});
        playback.hidden = false;
        speakReply(narration, {style: kind});
        if (!cloud) await api(
            'dashboard-activity',
            {kind: 'entertainment', content_id: item.content_id, audience: selectedAudience});
      } catch (error) {
        if (card.isConnected && current === selection) output.textContent = error.message;
      } finally {
        if (card.isConnected) button.disabled = false;
      }
    };
    actions.append(button);
  }
  const withdraw = el('button', copyText('Stop & withdraw permission'), 'secondary');
  withdraw.type = 'button';
  withdraw.onclick = async () => {
    selection++;
    stopSpeech();
    output.replaceChildren();
    playback.hidden = true;
    withdraw.disabled = true;
    const buttons = actions.querySelectorAll('button');
    buttons.forEach(button => button.disabled = true);
    try {
      await api('preference', {key: 'entertainment_permission', value: 'no'});
      await refresh();
      message('Entertainment permission withdrawn.');
    } catch (error) {
      message(error.message);
      withdraw.disabled = false;
      buttons.forEach(button => button.disabled = false);
    }
  };
  card.append(audience, actions, output, playback, withdraw);
}
// Staff and family dashboards
function staff(rows) {
  const c = card(copyText('Local request queue'), true);
  c.append(el(
      'p',
      copyText(
          'Refresh to see new demo requests. Staff actions below are simulated. Source snapshots are not loaded into this queue.')));
  if (!rows.length) c.append(el('p', copyText('No new requests.')));
  rows.forEach(r => {
    const item = requestItem(c, r);
    if (r.status !== 'resolved') {
      const [f, b] = form(
          item, copyText('Save staff action'),
          d => api('acknowledge', {id: r.id, note: d.note, resolve: d.action === 'resolve'}));
      field(f, copyText('Staff note'), 'note', 'textarea');
      field(f, copyText('Action'), 'action', 'text', ['acknowledge', 'resolve']);
      f.append(b);
    }
  });
}
function family(rows) {
  const c = card(copyText('Approved patient connections'), true);
  c.append(el(
      'p',
      'See shared updates and send messages. Messages are checked when someone signs in and refreshes.'));
  if (!rows.length)
    c.append(el(
        'p',
        copyText(
            'No approved connections. The patient must consent and assigned staff must approve your access.')));
  for (const patient of rows) {
    const area = el('section', undefined, 'item');
    area.append(
        el('h3', patient.name), el('p', copyText('Demo patient ID: ') + patient.id, 'small'));
    c.append(area);
    mountFamilyCommunication(area, patient.id, user.id, 'family');
  }
}

const familyCommunicationLabels = {
  mood: 'Mood check-ins',
  meal: 'Meal updates',
  care: 'Care updates',
  patient: 'Messages with the patient',
  staff: 'Messages with staff',
};
const familyMoods = ['Doing well', 'Feeling okay', 'Tired', 'Feeling low', 'Could use company'];

// Family updates and conversations
function mountFamilyCommunication(parent, patientId, familyId, role) {
  const panel = el('div');
  const status = el('p');
  status.setAttribute('role', 'status');
  const content = el('div');
  const reload = el('button', 'Refresh updates and messages', 'secondary');
  reload.type = 'button';
  parent.append(panel);
  panel.append(reload, status, content);
  const connection = {patient_id: patientId, family_id: familyId};
  let busy = false;
  async function load() {
    if (busy) return;
    busy = true;
    reload.disabled = true;
    try {
      const data = await api('family-communication', connection);
      if (!panel.isConnected) return;
      content.replaceChildren();
      status.textContent = '';
      for (const [channel, entries] of Object.entries(data.channels)) {
        const section = el('section', undefined, 'item');
        const isMessage = channel === 'patient' || channel === 'staff';
        const readOnly = (role === 'staff' && channel === 'patient') ||
            (role === 'family' && !isMessage);
        const fullThread = role === 'staff' && isMessage;
        const staffThreadTitles = {
          patient: 'Patient and family messages',
          staff: 'Staff and family messages',
        };
        const title = (role === 'staff' && staffThreadTitles[channel]) ||
            familyCommunicationLabels[channel];
        section.append(el('h4', title));
        if (role === 'staff' && channel === 'patient') {
          section.append(el('p', 'Read-only. Reply to family in the staff conversation.', 'small'));
        }
        if (channel === 'patient' && role !== 'staff') {
          section.append(el('p', 'Staff assigned to this patient can read this conversation.', 'small'));
        }
        if (!entries.length) {
          section.append(el('p', isMessage ? 'No messages yet.' : 'No updates shared yet.'));
        }
        if (!fullThread && entries.length === 30)
          section.append(el('p', 'Showing the 30 most recent entries.', 'small'));
        for (const entry of [...entries].reverse()) {
          const item = el('div', undefined, 'item');
          const sender = {patient: 'Patient', staff: 'Staff', family: 'Family'}[entry.sender_role];
          const date = new Date(entry.created_at.replace(' ', 'T') + 'Z');
          item.append(
              el('p', sender + ' · ' + date.toLocaleString(), 'small'), el('p', entry.body));
          section.append(item);
        }
        if (!readOnly) {
          const f = el('form');
          const labels = {
            mood: 'How are you feeling?',
            meal: 'Meal update to share with family',
            care: 'Care update to share with family',
            patient: role === 'family' ? 'Message the patient' : 'Message family',
            staff: role === 'family' ? 'Message staff' : 'Message family',
          };
          const mood = channel === 'mood';
          const input =
              field(f, labels[channel], 'body', mood ? 'text' : 'textarea',
                    mood ? familyMoods : undefined);
          if (mood) input.selectedIndex = -1;
          const send = el('button', isMessage ? 'Send message' : 'Share update');
          f.append(send);
          f.onsubmit = async event => {
            event.preventDefault();
            if (busy) return;
            busy = true;
            send.disabled = true;
            reload.disabled = true;
            try {
              await api(
                  'family-post',
                  {...connection, channel, body: input.value, revision: data.revision});
            } catch (error) {
              status.textContent = error.message;
              send.disabled = false;
              reload.disabled = false;
              busy = false;
              return;
            }
            busy = false;
            await load();
            if (panel.isConnected && !status.textContent) {
              status.textContent = isMessage ? 'Message sent.' : 'Update shared.';
              status.tabIndex = -1;
              status.focus({preventScroll: true});
            }
          };
          section.append(f);
        }
        content.append(section);
      }
    } catch (error) {
      content.replaceChildren();
      status.textContent = error.message;
    } finally {
      busy = false;
      reload.disabled = false;
    }
  }
  reload.onclick = load;
  load();
}

$('#signin').onsubmit = async e => {
  e.preventDefault();
  try {
    user = await api('login', Object.fromEntries(new FormData(e.target)));
    beginSessionLock();
    stopDictation();
    chatDraft = '';
    draftTopic = null;
    chatInputMode = 'text';
    stopSpeech();
    conversation = [];
    pendingRequest = null;
    cloudMode = false;
    chatGeneration++;
    e.target.reset();
    message('');
    await refresh();
  } catch (e) {
    message(e.message);
  }
};
$('#refresh').onclick = () => refresh().catch(e => message(e.message));
$('#logout').onclick = async () => {
  try {
    await api('logout');
    clearTimeout(idleLockTimer);
    clearTimeout(maximumLockTimer);
    user = null;
    resetMusic();
    stopDictation();
    chatDraft = '';
    draftTopic = null;
    stopSpeech();
    conversation = [];
    pendingRequest = null;
    cloudMode = false;
    chatGeneration++;
    $('#panels').replaceChildren();
    $('#workspace').hidden = true;
    $('#login').hidden = false;
    updateNavigation();
    message('Signed out.');
  } catch (e) {
    message(e.message);
  }
};

let conversation = [];
let pendingRequest = null;
let cloudMode = false;
let chatBusy = false;
let chatGeneration = 0;
let selectedStaffPatient = null;
// Buddy conversation and confirmation flow
function renderChat() {
  const c = card(copyText('Talk with Buddy'), true, $('#buddy-chat'));
  c.append(el(
      'p',
      'Your submitted messages and Buddy’s replies are saved for review by staff assigned to your care. Clearing chat hides the conversation here but does not delete staff review records.',
      'notice'));
  const controls = el('div', undefined, 'chat-controls');
  const voiceLabel = el('label', 'Read Buddy’s replies, jokes, and stories aloud');
  const voice = el('input');
  voice.type = 'checkbox';
  voice.checked = speechEnabled;
  voice.disabled = !cloudMode && !('speechSynthesis' in window);
  voiceLabel.prepend(voice);
  voice.onchange = () => {
    speechEnabled = voice.checked;
    if (!speechEnabled) stopSpeech();
  };
  controls.append(voiceLabel);
  const voicePickerLabel = el('label', cloudMode ? 'On-device backup voice' : 'Buddy’s voice');
  const voicePicker = el('select');
  voicePicker.id = 'buddy-voice';
  voicePickerLabel.append(voicePicker);
  controls.append(voicePickerLabel);
  voicePicker.onchange = () => {
    chosenVoiceURI = voicePicker.value;
    stopSpeech();
    try {
      localStorage.setItem('buddy-voice-uri', chosenVoiceURI);
    } catch (error) {
    }
  };
  const sampleVoice = el('button', 'Preview voice', 'secondary');
  sampleVoice.type = 'button';
  sampleVoice.disabled = !cloudMode && !('speechSynthesis' in window);
  sampleVoice.onclick = () => speakReply(
      'Hi, I’m Buddy. I’m glad you’re here. We can chat, find something fun to do, or talk about what would make you more comfortable.',
      {force: true});
  controls.append(sampleVoice);
  controls.append(el(
      'p',
      cloudMode ?
          'Buddy uses the AI-generated Marin voice. If it is unavailable, Buddy tries your on-device voice.' :
          'Voice quality depends on the English voices installed on this device.',
      'small'));
  const stopVoice = el('button', 'Stop speaking', 'secondary');
  stopVoice.setAttribute('data-stop-speaking', '');
  stopVoice.type = 'button';
  stopVoice.disabled = !activeSpeech;
  stopVoice.onclick = stopSpeech;
  controls.append(stopVoice);
  if (!cloudMode && !('speechSynthesis' in window))
    controls.append(el('p', 'Read-aloud speech is unavailable in this browser.', 'small'));
  const aiControls = el('div', undefined, 'chat-controls');
  aiControls.hidden = true;
  const modeLabel = el('label', copyText('AI conversation for synthetic demo messages only'));
  const toggle = el('input');
  toggle.type = 'checkbox';
  toggle.checked = cloudMode;
  toggle.disabled = chatBusy;
  modeLabel.prepend(toggle);
  aiControls.append(
      modeLabel,
      el('p',
         'When AI conversation is on, OpenAI receives your messages, recent conversation, matching articles, the selected entertainment type and audience, and text Buddy reads aloud. Buddy uses an AI-generated voice. Use synthetic details only.',
         'small'));
  c.append(controls, aiControls);
  populateVoiceChoices();
  api('chat-status')
      .then(status => {
        if (c.isConnected && status.ai_available) aiControls.hidden = false;
      })
      .catch(() => {});
  toggle.onchange = () => {
    stopSpeech();
    cloudMode = toggle.checked;
    refresh().catch(error => message(error.message));
    message(
        cloudMode ? 'AI conversation enabled. Messages will be sent to OpenAI.' :
                    'AI conversation turned off.');
  };
  const log = el('div', undefined, 'chat-log');
  log.setAttribute('role', 'log');
  log.setAttribute('aria-label', 'Conversation with Buddy');
  log.setAttribute('aria-live', 'polite');
  c.append(log);
  if (!conversation.length)
    conversation.push({
      who: 'Buddy',
      text: copyText(
          "Hi, I’m Buddy. I’m glad you’re here. We can chat, find something fun to do, or talk about what would make you more comfortable.")
    });
  for (const m of conversation) {
    const bubble = el('div', undefined, 'bubble' + (m.who === 'You' ? ' you' : ''));
    bubble.append(el('strong', m.who + (m.mode === 'ai' ? ' · AI' : '')), el('span', m.text));
    if (m === conversation.at(-1) && m.who === 'Buddy' && !m.error &&
        (cloudMode || 'speechSynthesis' in window)) {
      const replay = el('button', 'Read reply aloud', 'secondary');
      replay.type = 'button';
      replay.onclick = () => speakReply(m.text, {force: true});
      bubble.append(replay);
    }
    if (m.sources && m.sources.length) {
      const refs = el('div', undefined, 'small');
      refs.append(el('strong', copyText('Library references')));
      m.sources.forEach(x => refs.append(el('p', x.title + ' — ' + x.source)));
      bubble.append(refs);
    }
    log.append(bubble);
  }
  const topics = el('div', undefined, 'buddy-topics');
  c.append(topics);
  const quick = el('div', undefined, 'quick-actions');
  c.append(quick);
  for (const text
           of ['I would like water', 'Keep me company', 'Help me relax', 'What can you do?']) {
    const b = el('button', text, 'secondary');
    b.type = 'button';
    b.disabled = chatBusy;
    b.onclick = () => sendChat(text);
    quick.append(b);
  }
  if (pendingRequest) {
    const box = el('div', undefined, 'pending-action');
    box.append(el('p', copyText('Draft request: ') + pendingRequest));
    const confirm = el('button', copyText('Confirm & save demo request'));
    confirm.onclick = async () => {
      confirm.disabled = true;
      try {
        const result = await api('request', {text: pendingRequest, priority: 'routine'});
        if (!box.isConnected) return;
        pendingRequest = null;
        const reply = 'Saved as demo request #' + result.id +
            '. This app has not notified staff. You can follow its status in your request history.';
        conversation.push({who: 'Buddy', text: reply});
        speakReply(reply);
        await refresh();
      } catch (e) {
        message(e.message);
        confirm.disabled = false;
      }
    };
    const cancel = el('button', copyText('Cancel'), 'secondary');
    cancel.onclick = () => {
      pendingRequest = null;
      refresh().catch(e => message(e.message));
    };
    box.append(confirm, cancel);
    c.append(box);
  }
  if (chatBusy) c.append(el('p', copyText('Buddy is thinking…'), 'small'));
  const f = el('form', undefined, 'chat-compose chat-compose-multimodal');
  const input = field(f, 'Your message to Buddy', 'chat', 'textarea');
  input.maxLength = 1000;
  input.placeholder = 'Type here, or choose Speak to Buddy…';
  input.value = chatDraft;
  input.oninput = () => {
    chatDraft = input.value;
    draftTopic = null;
  };
  const send = el('button', copyText('Send'));
  send.disabled = chatBusy;
  input.disabled = chatBusy;
  f.append(send);
  f.onsubmit = e => {
    e.preventDefault();
    sendChat(input.value, draftTopic);
  };
  c.append(f);
  if (!chatBusy)
    dictationController = window.BuddyDictation.mount(f, input, send, {
      mode: chatInputMode,
      onMode: mode => {
        chatInputMode = mode;
      },
      onDraft: text => {
        chatDraft = text;
        draftTopic = null;
      },
      beforeListen: () => {
        pauseMusic();
        stopSpeech();
      },
      service: {
        status: () => api('speech-status'),
        transcribe: (data, signal) => api('transcribe', data, signal)
      }
    });
  renderTopicChoices(topics, input);
  const clear = el('button', copyText('Clear conversation'), 'secondary');
  clear.disabled = chatBusy;
  clear.onclick = async () => {
    try {
      await api('chat-clear');
      stopDictation();
      chatDraft = '';
      draftTopic = null;
      stopSpeech();
      conversation = [];
      pendingRequest = null;
      chatGeneration++;
      await refresh();
      message('Conversation cleared. Saved notes, requests, and staff review records remain.');
    } catch (e) {
      message(e.message);
    }
  };
  c.append(clear);
  log.scrollTop = log.scrollHeight;
  return input;
}
async function sendChat(raw, topicId = null) {
  const text = raw.trim();
  if (!text || chatBusy) return;
  stopDictation();
  stopSpeech();
  chatDraft = '';
  draftTopic = null;
  const generation = chatGeneration;
  chatBusy = true;
  pendingRequest = null;
  conversation.push({who: 'You', text});
  let narration;
  renderChat();
  try {
    const result = await api('chat', {text, cloud: cloudMode, topic_id: topicId});
    if (generation !== chatGeneration) return;
    conversation.push(
        {who: 'Buddy', text: result.reply, mode: result.mode, sources: result.sources});
    narration = result.reply;
    pendingRequest = result.draft_request || null;
    conversation = conversation.slice(-40);
    message('');
  } catch (e) {
    if (generation === chatGeneration) {
      conversation.push({who: 'Buddy', text: e.message, error: true});
      message(e.message);
    }
  } finally {
    chatBusy = false;
    if (generation === chatGeneration && $('#buddy-chat')) {
      const input = renderChat();
      if (document.activeElement === document.body && chatInputMode === 'text')
        input.focus({preventScroll: true});
      if (narration) speakReply(narration);
    }
  }
}

$('#stop-navigation-speech').onclick = stopSpeech;
const updateNavigation =
    window.BuddyNavigation.mount(document, () => user ? user.role : 'guest', (question, answer) => {
      speakReply(answer);
      if (user && user.role === 'patient')
        api('dashboard-activity', {kind: 'navigation', question, answer})
            .catch(
                () => message(
                    'Navigation help is available, but activity could not be recorded. Refresh and try again.'));
    });

async function renderStaffOversight() {
  const c = card('Patient dashboard review', true);
  c.id = 'buddy-oversight';
  c.append(el(
      'p',
      'Access is limited to patients assigned to this staff account. Submitted chat, notes, preferences, requests, entertainment selections, and navigation questions are available for review. Use Refresh review for the latest saved activity.'));
  const roster = await api('staff-patients');
  if (!c.isConnected) return;
  if (!roster.length) {
    c.append(el('p', 'No patients assigned. An administrator must assign patient access.'));
    return;
  }
  const label = el('label', 'Assigned patient');
  const select = el('select');
  for (const patient of roster) {
    const option = el(
        'option',
        patient.id + ' · ' + patient.name +
            (patient.pending_reviews ? ' · ' + patient.pending_reviews + ' family review pending' :
                                       ''));
    option.value = patient.id;
    select.append(option);
  }
  select.value =
      roster.some(x => x.id === selectedStaffPatient) ? selectedStaffPatient : roster[0].id;
  label.append(select);
  c.append(label);
  const reload = el('button', 'Refresh review', 'secondary');
  reload.type = 'button';
  c.append(reload);
  const detail = el('div');
  c.append(detail);
  let sequence = 0;
  async function load() {
    const current = ++sequence;
    selectedStaffPatient = select.value;
    reload.disabled = true;
    detail.replaceChildren(el('p', 'Loading patient dashboard…'));
    try {
      const data = await api('staff-dashboard', {patient_id: select.value});
      if (current !== sequence || !c.isConnected) return;
      draw(data);
    } catch (error) {
      if (current === sequence) detail.replaceChildren(el('p', error.message));
    } finally {
      if (current === sequence) reload.disabled = false;
    }
  }
  function draw(data) {
    detail.replaceChildren(el('h3', data.profile['Patient Name '] + ' · ' + data.patient_id));
    const pending =
        data.permissions.filter(item => item.granted && item.review_status === 'pending').length;
    select.options[select.selectedIndex].textContent = data.patient_id + ' · ' +
        data.profile['Patient Name '] + (pending ? ' · ' + pending + ' family review pending' : '');
    detail.append(el(
        'p',
        'Staff review is logged. Activity includes submitted actions, not unsent typing. Previously unrecorded conversations cannot be recovered.'));
    detail.append(el('h3', 'Family access decisions'));
    if (!data.permissions.length) detail.append(el('p', 'No family consent requests.'));
    for (const permission of data.permissions) {
      const box = el('div', undefined, 'item');
      box.append(
          el('p',
             permission.family_id + ' · ' +
                 (permission.granted ? permission.review_status : 'patient consent withdrawn')));
      if (permission.review_reason) box.append(el('p', permission.review_reason));
      if (permission.granted && ['pending', 'approved'].includes(permission.review_status)) {
        const f = el('form');
        const reason = field(f, 'Decision reason', 'reason', 'textarea');
        reason.maxLength = 4000;
        const decision = field(
            f, 'Staff decision', 'decision', 'text',
            permission.review_status === 'approved' ? ['revoked'] : ['approved', 'denied']);
        const save = el('button', 'Save staff decision');
        f.append(save);
        f.onsubmit = async event => {
          event.preventDefault();
          save.disabled = true;
          try {
            await api('family-review', {
              patient_id: data.patient_id,
              family_id: permission.family_id,
              decision: decision.value,
              reason: reason.value,
              revision: permission.revision
            });
            await load();
          } catch (error) {
            message(error.message);
            save.disabled = false;
          }
        };
        box.append(f);
      }
      detail.append(box);
    }
    for (const permission of data.permissions.filter(
             item => item.granted && item.review_status === 'approved')) {
      const shared = el('section', undefined, 'item');
      shared.append(
          el('h3', 'Family updates for ' + permission.family_id),
          el('p', 'Updates and messages here are shared with this family account.'));
      detail.append(shared);
      mountFamilyCommunication(shared, data.patient_id, permission.family_id, 'staff');
    }
    detail.append(el('h3', 'Saved preferences'));
    for (const [key, value] of Object.entries(data.preferences))
      detail.append(el(
          'p', (roomPreferences.find(([roomKey]) => roomKey === key)?.[1] ?? key) + ': ' + value));
    if (!Object.keys(data.preferences).length) detail.append(el('p', 'No preferences saved.'));
    detail.append(el('h3', 'Patient notes'));
    for (const note of data.notes)
      detail.append(el('p', note.created_at + ' UTC · ' + note.text, 'item'));
    if (!data.notes.length) detail.append(el('p', 'No notes saved.'));
    detail.append(el('h3', 'Request history'));
    for (const request of data.requests) requestItem(detail, request);
    if (!data.requests.length) detail.append(el('p', 'No requests saved.'));
    detail.append(el('h3', 'Original synthetic profile'));
    const profile = el('details');
    profile.append(el('summary', 'View profile fields'));
    for (const [key, value] of Object.entries(data.profile))
      profile.append(el('p', key + ': ' + value));
    detail.append(profile);
    detail.append(el('h3', 'Staff actions and family review history'));
    for (const action of data.staff_actions)
      detail.append(
          el('p',
             action.created_at + ' UTC · ' + action.staff_id + ' · Request #' + action.request_id +
                 ' · ' + action.note));
    for (const review of data.family_reviews)
      detail.append(
          el('p',
             review.created_at + ' UTC · ' + review.reviewer + ' · ' + review.family_id + ' · ' +
                 review.decision + ' · ' + review.reason));
    detail.append(el('h3', 'Conversation and dashboard activity'));
    const activity = el('div');
    detail.append(activity);
    appendActivity(activity, data.activity);
    let before = data.next_before;
    const older = el('button', 'Load older activity', 'secondary');
    older.type = 'button';
    older.hidden = !before;
    older.onclick = async () => {
      older.disabled = true;
      try {
        const page = await api('staff-dashboard', {patient_id: data.patient_id, before});
        if (!activity.isConnected) return;
        appendActivity(activity, page.activity);
        before = page.next_before;
        older.hidden = !before;
      } catch (error) {
        message(error.message);
      } finally {
        older.disabled = false;
      }
    };
    detail.append(older);
  }
  function appendActivity(container, events) {
    if (!events.length && !container.children.length)
      container.append(el('p', 'No activity recorded yet.'));
    for (const event of events) {
      const item = el('article', undefined, 'item');
      item.append(
          el('strong', event.kind.replaceAll('_', ' ') + ' · ' + event.actor),
          el('p', event.created_at + ' UTC', 'small'));
      for (const [key, value] of Object.entries(event.payload))
        item.append(
            el('p', key + ': ' + (typeof value === 'object' ? JSON.stringify(value) : value)));
      container.append(item);
    }
  }
  select.onchange = load;
  reload.onclick = load;
  await load();
}

async function renderTopicChoices(container, input) {
  container.append(
      el('h3', 'What can we talk about?'),
      el('p',
         'Choose a topic to start a question, then press Send. You can also type or speak in your own words.'));
  const content = el('div');
  container.append(content);
  content.append(el('p', 'Loading Buddy’s topics…', 'small'));
  try {
    const topics = await api('knowledge-topics');
    if (!container.isConnected) return;
    content.replaceChildren();
    const prompts = {
      quiet: 'Can we take a quiet pause?',
      music: 'Let’s talk about music.',
      garden: 'Can we imagine a little garden together?',
      reading: 'Let’s talk about books.',
      games: 'What word games can we try?',
      requests: 'How do comfort requests work?'
    };
    function topicButton(topic) {
      const button = el('button', topic.title, 'secondary');
      button.type = 'button';
      button.disabled = chatBusy;
      button.onclick = () => {
        if (dictationController) dictationController.cancel();
        chatDraft = prompts[topic.id] || 'Tell me about ' + topic.title.toLowerCase() + '.';
        draftTopic = topic.id;
        input.value = chatDraft;
        input.focus();
      };
      return button;
    }
    const suggested = el('div', undefined, 'topic-buttons');
    for (const id of ['quiet', 'music', 'garden', 'reading', 'games', 'requests']) {
      const topic = topics.find(item => item.id === id);
      if (topic) suggested.append(topicButton(topic));
    }
    content.append(suggested);
    const browse = el('details');
    browse.append(el('summary', 'Browse all ' + topics.length + ' topics'));
    const label = el('label', 'Find a topic');
    const search = el('input');
    search.type = 'search';
    search.placeholder = 'Music, family, space…';
    label.append(search);
    browse.append(label);
    const list = el('div', undefined, 'topic-buttons');
    browse.append(list);
    const empty = el('p', 'No matching topics. Try another word.', 'small');
    empty.hidden = true;
    browse.append(empty);
    for (const topic of topics) {
      const button = topicButton(topic);
      button.dataset.topic = topic.title.toLowerCase();
      list.append(button);
    }
    search.oninput = () => {
      let visible = 0;
      for (const button of list.children) {
        button.hidden = !button.dataset.topic.includes(search.value.trim().toLowerCase());
        if (!button.hidden) visible++;
      }
      empty.hidden = visible > 0;
    };
    content.append(browse);
    if (!topics.length)
      content.append(
          el('p', 'No articles have been added yet. You can still ask how the site works.'));
  } catch (error) {
    if (container.isConnected)
      content.replaceChildren(
          el('p',
             'Topics could not load. Refresh to try again. You can still type your own question.'));
  }
}
window.addEventListener('pagehide', stopDictation);
