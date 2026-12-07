// Builds the BarDeck train layout and the install prompt in the browser. Nothing is sent anywhere.
const $ = (id) => document.getElementById(id);
const BASE = 'https://stevendevmosaic.github.io/bardeck/recipes/';
const ARROW = '→';
const codes = () => ['s1', 's2', 's3', 's4'].map((i) => $(i).value.trim().toUpperCase()).filter(Boolean);

function fillSelects() {
  const c = codes();
  for (const id of ['r1f', 'r1t', 'r2f', 'r2t']) {
    const sel = $(id), keep = sel.value;
    sel.innerHTML = '<option value="">(none)</option>' + c.map((x) => '<option>' + x + '</option>').join('');
    if (c.includes(keep)) sel.value = keep;
  }
}

function tap(a, b) {
  return 'open:https://www.realtimetrains.co.uk/search/simple/gb-nr:' + a + (b ? '/to/gb-nr:' + b : '');
}

function layout() {
  const c = codes(), kids = [];
  const live = (title, args, a, b) => ({
    title: title, symbol: 'tram.fill', action: 'live',
    argument: '~/BarDeckRecipes/train.py ' + args, refresh: 30, onTap: tap(a, b)
  });
  for (const x of c) kids.push(live(x, x, x));
  for (const n of ['r1', 'r2']) {
    const f = $(n + 'f').value, t = $(n + 't').value;
    if (f && t && f !== t) {
      kids.push(live(f + ARROW + t, f + ' ' + t, f, t));
      if ($(n + 'b').checked) kids.push(live(t + ARROW + f, t + ' ' + f, t, f));
    }
  }
  return { bardeckLayout: 1, exportedWith: '1.4', layout: { buttons: [{ title: 'Trains', symbol: 'tram.fill', action: 'group', children: kids }] } };
}

function valid() {
  const raw = ['s1', 's2', 's3', 's4'].map((i) => $(i).value.trim()).filter(Boolean);
  const bad = raw.filter((x) => !/^[A-Za-z]{3}$/.test(x));
  const dup = new Set(raw.map((x) => x.toUpperCase())).size !== raw.length;
  $('err').textContent = bad.length ? 'Codes are exactly three letters (not: ' + bad.join(', ') + ').'
    : dup ? 'Each station should be different.' : '';
  return raw.length > 0 && !bad.length && !dup;
}

function render() {
  fillSelects();
  if (!valid()) { $('prompt').textContent = 'Enter at least one valid station above.'; return; }
  const c = codes(), json = JSON.stringify(layout(), null, 1);
  $('prompt').textContent =
'I use BarDeck, a floating button bar for macOS. Please set up its UK train-times recipe for me.\n\n' +
'My stations (National Rail codes): ' + c.join(', ') + '\n\n' +
'Do these steps in order:\n' +
'1. Download ' + BASE + 'train.py with curl into ~/BarDeckRecipes/train.py (create the folder) and run chmod +x on it. Do NOT run it yet. First read it and tell me in plain words what it does and which websites it contacts, then wait for my OK.\n' +
'2. When I say OK, test it by running ~/BarDeckRecipes/train.py once for each of my stations (for example: ~/BarDeckRecipes/train.py ' + c[0] + ') and tell me what each prints. Each should print one line of JSON. If a code says "Bad code" or "No data", tell me which and ask me to check it.\n' +
'3. Save the layout below exactly as ~/BarDeckRecipes/trains-layout.json:\n' + json + '\n' +
'4. Then tell me to: open BarDeck\'s menu, choose "Import layout...", pick ~/BarDeckRecipes/trains-layout.json, press "Add to my layout", and tap "Allow" on each new button after reading its command.\n\n' +
'Only create the files named above. No accounts or passwords are needed for any of this.';
}

for (const id of ['s1', 's2', 's3', 's4', 'r1f', 'r1t', 'r2f', 'r2t', 'r1b', 'r2b']) $(id).addEventListener('input', render);

$('copy').addEventListener('click', async () => {
  if (!valid()) return;
  try { await navigator.clipboard.writeText($('prompt').textContent); $('copy').textContent = 'Copied'; }
  catch (e) { $('copy').textContent = 'Select the text and copy it'; }
  setTimeout(() => { $('copy').textContent = 'Copy the prompt'; }, 2000);
});

$('dl').addEventListener('click', () => {
  if (!valid()) return;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(layout(), null, 1)], { type: 'application/json' }));
  a.download = 'trains-layout.json';
  a.click();
});

// Start with an example the visitor can overwrite; route 1 follows the first two stations until they choose their own.
$('s1').value = 'CBL'; $('s2').value = 'GLC';
fillSelects(); $('r1f').value = 'CBL'; $('r1t').value = 'GLC';
let touched = false;
for (const id of ['r1f', 'r1t']) $(id).addEventListener('change', () => { touched = true; });
for (const id of ['s1', 's2']) $(id).addEventListener('input', () => {
  if (touched) return;
  fillSelects();
  const c = codes();
  if (c.length > 1) { $('r1f').value = c[0]; $('r1t').value = c[1]; render(); }
});
render();
