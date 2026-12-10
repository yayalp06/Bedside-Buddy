'use strict';
let defaults = {}, saved = {}, dirty = false;
const status = document.querySelector('#status');
async function load() {
  try {
    const r = await fetch('/wording');
    if (!r.ok) throw Error('The wording editor is not enabled.');
    ({defaults, saved} = await r.json());
    render();
  } catch (e) {
    status.textContent = e.message;
  }
}
function render() {
  const list = document.querySelector('#fields');
  list.replaceChildren();
  Object.entries(defaults).forEach(([key, original], i) => {
    const card = document.createElement('section');
    card.className = 'card wording-field';
    card.dataset.search = (original + ' ' + (saved[key] || '')).toLowerCase();
    const label = document.createElement('label');
    label.textContent = original;
    const input = document.createElement('textarea');
    input.value = saved[key] ?? original;
    input.maxLength = 3000;
    input.required = true;
    input.id = 'wording-' + i;
    input.addEventListener('input', () => {
      saved[key] = input.value;
      dirty = true;
      card.dataset.search = (original + ' ' + input.value).toLowerCase();
    });
    label.append(input);
    card.append(label);
    list.append(card);
  });
}
document.querySelector('#filter').oninput = e => {
  for (const card of document.querySelectorAll('.wording-field'))
    card.hidden = !card.dataset.search.includes(e.target.value.toLowerCase());
};
document.querySelector('#save').onclick = async e => {
  e.target.disabled = true;
  status.textContent = 'Saving…';
  try {
    const data = Object.fromEntries(Object.entries(saved).filter(([k, v]) => v !== defaults[k]));
    if (Object.values(data).some(v => !v.trim())) throw Error('Please keep each phrase nonempty.');
    const r = await fetch('/api/wording', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-Buddy-Request': '1'},
      body: JSON.stringify(data)
    });
    const j = await r.json();
    if (!r.ok) throw Error(j.error || 'Could not save.');
    dirty = false;
    status.textContent = 'Saved. Refresh your site preview to see the new wording.';
  } catch (e) {
    status.textContent = e.message;
  } finally {
    e.target.disabled = false;
  }
};
document.querySelector('#restore').onclick = () => {
  saved = {};
  dirty = true;
  render();
  document.querySelector('#filter').value = '';
  status.textContent =
      'Original wording restored in the editor. Save to apply it, or reload to discard.';
};
window.addEventListener('beforeunload', e => {
  if (dirty) {
    e.preventDefault();
    e.returnValue = '';
  }
});
load();
