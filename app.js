'use strict';
const $ = id => document.getElementById(id);
$('year').textContent = new Date().getFullYear();
const form = $('studio');
const permission = $('permission');
const checks = [...permission.querySelectorAll('input')];
function confirmUse(title, detail, transfer = true) {
  if (permission.open) return Promise.resolve(false);
  $('purpose').textContent = title;
  $('detail').textContent = detail;
  $('choices').hidden = !transfer;
  checks.forEach(box => box.checked = false);
  $('approve').disabled = transfer;
  permission.onchange = () => $('approve').disabled = transfer && !checks.every(box => box.checked);
  $('approve').onclick = () => permission.close('yes');
  $('decline').onclick = () => permission.close('no');
  permission.returnValue = 'no';
  return new Promise(resolve => {
    permission.onclose = () => {
      const approved = permission.returnValue === 'yes' && (!transfer || checks.every(box => box.checked));
      checks.forEach(box => box.checked = false);
      resolve(approved);
    };
    permission.showModal();
  });
}
async function grant(action) {
  const response = await fetch('/permission', {method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({action,terms:true,privacy:true,allow:true})});
  if (!response.ok) throw new Error('Permission unavailable. Wait a moment and try again.');
  return response.json();
}
async function cleanPhoto() {
  const image = $('photo');
  await image.decode();
  const canvas = document.createElement('canvas');
  const scale = Math.min(1, 2048 / Math.max(image.naturalWidth,image.naturalHeight));
  canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
  canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
  canvas.getContext('2d').drawImage(image,0,0,canvas.width,canvas.height);
  const png = await new Promise(resolve => canvas.toBlob(resolve,'image/png'));
  if (!png || png.type !== 'image/png') throw new Error('Cannot prepare this photo privately.');
  return png;
}
$('manage').onclick = () => {
  $('forget').disabled = busy;
  $('settings').showModal();
};
$('keep').onclick = () => $('settings').close();
$('forget').onclick = () => {
  if (busy) return;
  clearFile();
  form.reset();
  $('custom').hidden = true;
  $('count').textContent = '0 / 600';
  $('settings').close();
  status('Local selection and results cleared.');
};
let file, url, busy = false, previous = [], lastOptions = '';
const isVideo = () => file?.type === 'video/mp4';
function status(text = '') {
  $('status').textContent = text;
}
function clearResults() {
  previous = [];
  lastOptions = '';
  $('list').replaceChildren();
  $('results').hidden = true;
}
function clearFile() {
  if (busy) return;
  file = null;
  $('file').value = '';
  $('video').pause();
  $('video').removeAttribute('src');
  $('video').load();
  $('photo').removeAttribute('src');
  if (url) URL.revokeObjectURL(url);
  url = null;
  $('preview').hidden = true;
  $('empty').hidden = false;
  $('name').textContent = '';
  for (const input of form.querySelectorAll('input[type=radio]')) input.disabled = false;
  $('hint').textContent = '5 suggestions per photo · 3 short captions per video';
  clearResults();
  status();
}
async function selectFile(files) {
  if (busy || !files.length) return;
  const next = files[0];
  $('file').value = '';
  if (!await confirmUse('Allow a local preview?', 'Open this file in your browser to check its format and preview it? Nothing will be sent to the AI service.', false)) return;
  const movie = next.type === 'video/mp4';
  if (files.length !== 1) return status('Choose one file at a time.');
  if (!movie && !['image/jpeg','image/png','image/webp'].includes(next.type)) return status('Please use JPG, PNG, WebP or MP4.');
  if (!next.size || next.size > (movie ? 50 : 10)*1e6) return status('Choose a non-empty photo up to 10 MB or video up to 50 MB.');
  clearFile();
  const src = url = URL.createObjectURL(next);
  const media = document.createElement(movie ? 'video' : 'img');
  try {
    await new Promise((resolve,reject) => {
      media.onerror = reject;
      if (movie) {media.preload = 'metadata'; media.onloadedmetadata = resolve;}
      else media.onload = resolve;
      media.src = src;
    });
    if (src !== url) return;
    if (movie && !(media.duration > 0 && media.duration <= 60 && media.videoWidth)) {
      clearFile();
      return status('Choose an MP4 with video up to 60 seconds long.');
    }
  } catch {
    if (src !== url) return;
    clearFile();
    return status('Cannot preview this file. Choose another photo or a browser-compatible MP4.');
  }
  file = next;
  $('photo').hidden = movie;
  $('video').hidden = !movie;
  $(movie ? 'video' : 'photo').src = url;
  $('name').textContent = next.name;
  $('preview').hidden = false;
  $('empty').hidden = true;
  if (movie) {
    const choices = form.querySelectorAll('input[type=radio]');
    choices[0].checked = true;
    choices[1].disabled = choices[2].disabled = true;
    $('hint').textContent = 'Videos get 3 short captions. Audio is included.';
  } else $('hint').textContent = '5 captions · Best match first';
  status();
}
$('browse').onclick = () => $('file').click();
$('file').onchange = e => selectFile(e.target.files);
$('remove').onclick = () => {clearFile(); $('browse').focus();};
for (const type of ['dragover','drop']) window.addEventListener(type,e => e.preventDefault());
$('drop').ondragover = () => $('drop').classList.add('over');
$('drop').ondragleave = () => $('drop').classList.remove('over');
$('drop').ondrop = e => {
  $('drop').classList.remove('over');
  selectFile(e.dataTransfer.files);
};
$('help').onclick = () => $('guide').showModal();
$('close').onclick = () => $('guide').close();
$('note').oninput = () => $('count').textContent = $('note').value.length + ' / 600';
$('language').onchange = () => {
  $('custom').hidden = $('language').value !== 'Other';
  if (!$('custom').hidden) $('custom').focus();
};
function translator(value, source, p, copy) {
  const languages = {English:'en',Hindi:'hi',Bengali:'bn'};
  const original = Object.keys(languages).find(lang=>lang.toLowerCase()===source.trim().toLowerCase()) || source;
  const cache = new Map([[original,value]]);
  const bar = document.createElement('div');
  bar.className = 'translations';
  bar.setAttribute('role','group');
  bar.setAttribute('aria-label','Translate caption');
  bar.innerHTML = '<span>Translate</span>';
  const message = document.createElement('small');
  message.setAttribute('role','status');
  const buttons = new Map();
  function show(lang) {
    p.textContent = cache.get(lang);
    p.lang = Object.hasOwn(languages,lang) ? languages[lang] : '';
    copy.lastChild.textContent = 'Copy';
    for (const [name,button] of buttons) button.setAttribute('aria-pressed',String(lang===name));
  }
  for (const lang of new Set([original,...Object.keys(languages)])) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = lang===original ? 'Original · '+lang : lang;
    buttons.set(lang,button);
    bar.append(button);
    button.onclick = async () => {
      message.textContent = '';
      if (cache.has(lang)) return show(lang);
      if (busy || !await confirmUse('Translate into '+lang+'?', 'Send the original caption and target language to the external AI service. No photo, video or note will be sent.')) return;
      busy = true;
      message.textContent = 'Translating into '+lang+'…';
      for (const item of buttons.values()) item.disabled = true;
      try {
        const res = await fetch('/translate',{method:'POST',headers:{'Content-Type':'application/json','X-Consent':await grant('translate')},
          body:JSON.stringify({caption:value,target:lang})});
        const text = await res.json();
        if (!res.ok) {
          message.textContent = typeof text === 'string' ? text : 'Translation unavailable.';
          return;
        }
        cache.set(lang,text);
        show(lang);
        message.textContent = '';
      } catch {
        message.textContent = 'Translation unavailable. Restart the local server and try again.';
      } finally {
        busy = false;
        for (const item of buttons.values()) item.disabled = false;
      }
    };
  }
  show(original);
  bar.append(message);
  return bar;
}
function display(values, source) {
  $('list').replaceChildren();
  values.forEach((value,index) => {
    const card = document.createElement('article');
    const body = document.createElement('div');
    body.className = 'caption-body';
    const p = document.createElement('p');
    p.dir = 'auto';
    p.textContent = value;
    if (!index) {
      const label = document.createElement('b');
      label.textContent = 'AI recommended';
      body.append(label);
    }
    const copy = document.createElement('button');
    copy.innerHTML = '<svg><use href="#copy"/></svg><span>Copy</span>';
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(p.textContent);
        copy.lastChild.textContent = 'Copied';
        setTimeout(() => copy.lastChild.textContent = 'Copy',1800);
      } catch {
        const range = document.createRange();
        range.selectNodeContents(p.lastChild);
        window.getSelection().removeAllRanges();
        window.getSelection().addRange(range);
        copy.lastChild.textContent = 'Press Ctrl+C';
      }
    };
    body.append(p,translator(value,source,p,copy));
    card.append(body,copy);
    $('list').append(card);
  });
  $('results').hidden = false;
  $('title').focus({preventScroll:true});
  $('results').scrollIntoView({block:'start'});
}
$('again').onclick = () => form.requestSubmit();
form.onsubmit = async e => {
  e.preventDefault();
  if (busy) return;
  if (!file) {status('Choose a photo or video first.'); $('browse').focus(); return;}
  const language = $('custom').hidden ? $('language').value : $('custom').value.trim();
  if (!language) {status('Enter your preferred language.'); $('custom').focus(); return;}
  const opts = {language, style:$('style').value, note:$('note').value.trim(),length:new FormData(form).get('length')};
  const snapshot = JSON.stringify(opts);
  if (lastOptions === snapshot) opts.previous = previous.map(s=>s.slice(0,240));
  const media = isVideo() ? 'the video including sound and any remaining metadata' : 'a resized photo without embedded tags';
  const extra = opts.previous ? ' This also sends previous suggestions.' : '';
  if (!await confirmUse('Send for captions?', 'Send '+media+', your note and caption settings to the external AI service.'+extra)) return;
  const encoded = btoa(String.fromCharCode(...new TextEncoder().encode(JSON.stringify(opts))));
  const controls = [...form.querySelectorAll('button, input, textarea, select'), $('again')].filter(el=>!el.disabled);
  busy = true;
  controls.forEach(el=>el.disabled=true);
  $('video').pause();
  status();
  $('generate').lastChild.textContent = 'Writing captions…';
  $('again').textContent = 'Writing…';
  try {
    const body = isVideo() ? file : await cleanPhoto();
    const res = await fetch('/generate',{method:'POST',headers:{'X-Settings':encoded,'X-Consent':await grant('generate')},body});
    const data = await res.json();
    if (!res.ok) throw new Error(typeof data === 'string' ? data : 'Generation failed.');
    previous = data;
    lastOptions = snapshot;
    display(data,language);
  } catch (err) {
    status(err instanceof TypeError || err instanceof SyntaxError ? 'Cannot reach the local server. Restart Caption AI and try again.' : err.message);
    $('status').scrollIntoView({block:'center'});
  } finally {
    busy = false;
    controls.forEach(el=>el.disabled=false);
    $('generate').lastChild.textContent = 'Generate captions';
    $('again').textContent = 'Regenerate';
  }
};

