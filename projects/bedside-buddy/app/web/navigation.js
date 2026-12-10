'use strict';
// Local navigation guidance: no network requests, credentials, or saved chat history.
window.BuddyNavigation = {
  topics: [
    {
      id: 'signin',
      label: 'Sign in',
      roles: ['guest'],
      words: /sign.?in|log.?in|password|account/,
      text:
          'Use the sign-in form with your assigned demo username and the password chosen during setup. Patient accounts show companion tools; staff accounts show the request desk; family accounts show approved connections.',
      target: 'login'
    },
    {
      id: 'request',
      label: 'Make a request',
      roles: ['patient'],
      words: /request|water|blanket|comfort/,
      text:
          'Open What would make today easier?, enter your request, choose a demo priority, and select Save request. Chat can also draft a request, which you must confirm. This prototype does not notify hospital staff.',
      target: 'buddy-request'
    },
    {
      id: 'history',
      label: 'Track a request',
      roles: ['patient'],
      words: /history|track|status|saved request/,
      text:
          'Your request history shows saved requests and their status. Select Refresh after a staff member records a demo action.',
      target: 'buddy-history'
    },
    {
      id: 'preferences',
      label: 'Preferences & permissions',
      roles: ['patient'],
      words:
          /prefer|meal|activity|temperature|lighting|noise|shades|curtain|volume|within reach|entertainment permission/,
      text:
          'Open A little more like you to save your favorite activity, meal preference, room preferences, and entertainment permission.',
      target: 'buddy-preferences'
    },
    {
      id: 'family',
      label: 'Family connections',
      roles: ['patient', 'family'],
      words:
          /family|connect|grant|revoke|permission|mood|care update|message staff|message the patient/,
      text:
          'As a patient, use People you choose to submit family consent for assigned staff review, or withdraw consent. A family connection opens only after staff approval. After approval, family can read shared mood and care updates and message the patient or staff. Select Refresh updates and messages to check for replies.',
      patientTarget: 'buddy-permissions',
      target: 'buddy-family'
    },
    {
      id: 'chat',
      label: 'Talk with Buddy',
      roles: ['patient'],
      words: /chat|talk|conversation|voice|speak|mute/,
      text:
          'Open Talk with Buddy to type a message or choose a suggested prompt. Read-aloud and Stop speaking control Buddy’s voice.',
      target: 'buddy-chat'
    },
    {
      id: 'entertainment',
      label: 'Jokes and stories',
      roles: ['patient'],
      words: /joke|stor|entertain|permission.*entertain/,
      text:
          'Open A small moment of company. Allow entertainment under Preferences & permissions, then choose an audience and select a joke or story. Some unresolved scenarios can block entertainment. Stop & withdraw permission turns it off.',
      target: 'buddy-entertainment'
    },
    {
      id: 'notes',
      label: 'Save a note',
      roles: ['patient'],
      words: /note|remember/,
      text:
          'Open Your notes, type a thought, and select Save note. Notes are saved separately from the conversation.',
      target: 'buddy-notes'
    },
    {
      id: 'oversight',
      label: 'Review a patient dashboard',
      roles: ['staff'],
      words: /dashboard|oversight|review|approve|approval/,
      text:
          'Open Patient dashboard review, choose an assigned patient, and review saved conversation and activity. Family consent stays pending until you approve or deny it with a reason. Refresh review loads new activity.',
      target: 'buddy-oversight'
    },
    {
      id: 'queue',
      label: 'Staff request desk',
      roles: ['staff', 'admin'],
      words: /staff|queue|acknowledge|resolve/,
      text:
          'The Local request queue lists demo requests. Enter a staff note, choose acknowledge or resolve, and select Save staff action. Refresh reloads the queue.',
      target: 'buddy-queue'
    },
    {
      id: 'logout',
      label: 'Sign out',
      roles: ['patient', 'staff', 'admin', 'family'],
      words: /sign.?out|log.?out/,
      text:
          'Select Sign out in the workspace toolbar to end this session and clear the conversation. Saved requests and notes remain.',
      target: 'logout'
    }
  ],
  answer(raw, role = 'guest') {
    const text = String(raw || '').trim().slice(0, 500).toLowerCase();
    if (!text) return {text: 'Choose a topic below, or ask where to find something on the site.'};
    const matches = this.topics.filter(t => t.words.test(text));
    const topic = this.topics.find(t => t.id === text) ||
        matches.find(t => ['history', 'queue'].includes(t.id) && t.roles.includes(role)) ||
        matches.find(t => t.roles.includes(role)) || matches[0];
    if (!topic)
      return {
        text:
            'I can help you find sign-in, chat, requests, preferences, entertainment, notes, family connections, or the staff desk. Choose a topic below.'
      };
    if (!topic.roles.includes(role))
      return {
        text: role === 'guest' ?
            'Sign in first to use this feature. Choose the demo account for the role you want to explore.' :
            `That feature is not available in your ${
                role} view. Choose one of the topics below for this account.`,
        target: role === 'guest' ? 'login' : null
      };
    return {
      text: topic.text,
      target: role === 'patient' && topic.patientTarget ? topic.patientTarget : topic.target
    };
  },
  mount(root, getRole, onQuestion) {
    const panel = root.querySelector('#buddy-navigation');
    if (!panel) return;
    const input = panel.querySelector('input'), reply = panel.querySelector('[data-nav-reply]'),
          choices = panel.querySelector('[data-nav-topics]'),
          go = panel.querySelector('[data-nav-go]');
    let target = null;
    const show = raw => {
      const result = this.answer(raw, getRole());
      reply.textContent = result.text;
      target = result.target;
      go.hidden = !target;
      if (onQuestion && raw) onQuestion(raw, result.text);
    };
    const update = () => {
      choices.replaceChildren();
      for (const topic of this.topics.filter(t => t.roles.includes(getRole()))) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'secondary';
        b.textContent = topic.label;
        b.onclick = () => show(topic.id);
        choices.append(b);
      }
      show('');
      input.value = '';
    };
    panel.querySelector('form').onsubmit = e => {
      e.preventDefault();
      show(input.value);
    };
    go.onclick = () => {
      const destination = target && root.querySelector('#' + target);
      if (!destination || destination.hidden) {
        reply.textContent = 'That section is not available yet. Sign in and try again.';
        return;
      }
      destination.scrollIntoView({
        behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' :
                                                                                  'smooth',
        block: 'center'
      });
      const focus = destination.matches('button,input') ?
          destination :
          destination.querySelector('input,textarea,select,button');
      if (focus) focus.focus({preventScroll: true});
    };
    update();
    return update;
  }
};
