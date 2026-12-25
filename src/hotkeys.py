"""Клавіатура: гарячі клавіші сторінок і Ctrl+K — рядок команд (сторінки й кнопки поточної сторінки).

Працює через невидимий вбудований блок (components.html), який один раз вішає обробник клавіш
на саму сторінку панелі. Літери — за фізичною клавішею, тож однаково працює з українською розкладкою."""
import json

KEYS = {  # сторінка -> клавіша (код фізичної клавіші)
    "today": ("KeyT", "T"), "new": ("KeyN", "N"), "batch": ("KeyB", "B"), "files": ("KeyF", "F"),
    "queue": ("KeyQ", "Q"), "player": ("KeyP", "P"), "ads": ("KeyR", "R"), "history": ("KeyH", "H"),
    "settings": ("KeyS", "S"),
}

JS = r"""
<script>
(function () {
  const W = window.parent, D = W.document;
  W.__mlfPages = __PAGES__;
  W.__mlfNew = __NEW__;
  W.__mlfPosts = __POSTS__;
  if (W.__mlfKeys) return;
  W.__mlfKeys = true;
  const css = 'position:fixed;inset:0;z-index:999999;display:flex;align-items:flex-start;justify-content:center;'
            + 'padding-top:12vh;background:rgba(0,0,0,.28);backdrop-filter:blur(2px)';
  const box = 'width:min(560px,92vw);background:var(--card,#fff);color:var(--text,#111);border:1px solid var(--line2,#ddd);'
            + 'border-radius:14px;box-shadow:0 24px 60px -12px rgba(0,0,0,.35);overflow:hidden;font-family:var(--font-body,sans-serif)';
  let layer = null;
  const close = () => { if (layer) { layer.remove(); layer = null; } };
  const menu = () => Array.from(D.querySelectorAll('[data-testid="stSidebar"] [role="radiogroup"] label'));
  const go = (name) => { const l = menu().find(x => x.innerText.includes(name)); if (l) l.click(); };
  const typing = (e) => { const t = e.target; return t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable); };
  function buttons() {
    const seen = new Set(), out = [];
    D.querySelectorAll('[data-testid="stMain"] button, section.main button').forEach(b => {
      const t = (b.innerText || '').trim().replace(/\s+/g, ' ');
      if (!t || t.length < 2 || t.length > 60 || b.disabled || seen.has(t) || !b.offsetParent) return;
      seen.add(t); out.push({label: t, hint: 'кнопка на цій сторінці', run: () => b.click()});
    });
    return out.slice(0, 40);
  }
  function openPost(num) {  // 66: пост із Ctrl+K — відкрити Чергу й знайти його
    const q = W.__mlfPages.find(p => p.code === 'KeyQ');
    if (q) go(q.name);
    let tries = 0;
    const t = setInterval(() => {
      const inp = D.querySelector('input[placeholder*="номер поста"]');
      if (inp || ++tries > 40) {
        clearInterval(t);
        if (!inp) return;
        const set = Object.getOwnPropertyDescriptor(W.HTMLInputElement.prototype, 'value').set;
        set.call(inp, num); inp.dispatchEvent(new Event('input', {bubbles: true}));
        inp.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true}));
        inp.blur();
      }
    }, 150);
  }
  function palette() {
    close();
    const items = W.__mlfPages.map(p => ({label: p.name, hint: 'сторінка · ' + p.letter, run: () => go(p.name)}))
                   .concat((W.__mlfPosts || []).map(p => ({label: p.label, hint: 'пост · ' + p.when, run: () => openPost(p.num)})))
                   .concat(buttons());
    layer = D.createElement('div'); layer.style.cssText = css;
    layer.innerHTML = '<div style="' + box + '"><input placeholder="Куди перейти або що зробити…" style="width:100%;'
      + 'box-sizing:border-box;border:0;border-bottom:1px solid var(--line,#eee);padding:16px 18px;font-size:1rem;'
      + 'background:transparent;color:inherit;outline:none"><div class="l" style="max-height:52vh;overflow:auto;padding:6px"></div></div>';
    D.body.appendChild(layer);
    const input = layer.querySelector('input'), list = layer.querySelector('.l');
    let sel = 0, shown = [];
    function draw() {
      const q = input.value.trim().toLowerCase();
      shown = items.filter(i => !q || q.split(/\s+/).every(w => i.label.toLowerCase().includes(w))).slice(0, 14);
      sel = Math.min(sel, Math.max(0, shown.length - 1));
      list.innerHTML = shown.map((i, n) => '<div data-n="' + n + '" style="display:flex;justify-content:space-between;gap:12px;'
        + 'padding:9px 12px;border-radius:9px;cursor:pointer;' + (n === sel ? 'background:var(--accent-soft,#eef)' : '') + '">'
        + '<span>' + i.label.replace(/</g, '&lt;') + '</span><span style="color:var(--muted,#888);font-size:.8rem">'
        + i.hint + '</span></div>').join('') || '<div style="padding:12px;color:var(--muted,#888)">Нічого не знайдено</div>';
    }
    list.addEventListener('click', e => { const d = e.target.closest('[data-n]'); if (d) { const i = shown[+d.dataset.n]; close(); i.run(); } });
    layer.addEventListener('click', e => { if (e.target === layer) close(); });
    input.addEventListener('input', () => { sel = 0; draw(); });
    input.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown') { sel = Math.min(sel + 1, shown.length - 1); draw(); e.preventDefault(); }
      else if (e.key === 'ArrowUp') { sel = Math.max(sel - 1, 0); draw(); e.preventDefault(); }
      else if (e.key === 'Enter') { const i = shown[sel]; close(); if (i) i.run(); }
      else if (e.key === 'Escape') close();
      e.stopPropagation();
    });
    draw(); input.focus();
  }
  function help() {
    if (layer) { close(); return; }
    layer = D.createElement('div'); layer.style.cssText = css;
    const rows = W.__mlfPages.map(p => '<tr><td style="padding:5px 14px 5px 0"><kbd>' + p.letter + '</kbd></td><td>' + p.name + '</td></tr>').join('')
      + '<tr><td style="padding:5px 14px 5px 0"><kbd>Ctrl+K</kbd></td><td>рядок команд: сторінки й кнопки</td></tr>'
      + '<tr><td style="padding:5px 14px 5px 0"><kbd>/</kbd></td><td>до поля пошуку</td></tr>'
      + '<tr><td style="padding:5px 14px 5px 0"><kbd>?</kbd></td><td>ця підказка</td></tr>';
    layer.innerHTML = '<div style="' + box + ';padding:18px 22px"><b style="font-size:1.05rem">Клавіші</b>'
      + '<table style="margin-top:10px;font-size:.92rem">' + rows + '</table></div>';
    layer.addEventListener('click', close);
    D.body.appendChild(layer);
  }
  // 89: файли з Провідника, кинуті будь-куди у вікно, -> у поле файлів (або на «Новий пост»)
  let hint = null;
  const hasFiles = (e) => e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files');
  const onZone = (e) => e.target && e.target.closest && e.target.closest('[data-testid="stFileUploaderDropzone"], [data-testid="stFileUploader"]');
  const showHint = () => {
    if (hint) return;
    hint = D.createElement('div');
    hint.style.cssText = css + ';align-items:center;padding-top:0;pointer-events:none';
    hint.innerHTML = '<div style="' + box + ';padding:22px 28px;font-size:1.05rem;text-align:center">'
      + 'Відпусти — відео й пісні підуть у пост 🎵</div>';
    D.body.appendChild(hint);
  };
  const hideHint = () => { if (hint) { hint.remove(); hint = null; } };
  const fileInput = () => Array.from(D.querySelectorAll('input[type="file"]'))
      .find(i => i.multiple && /mp4|mp3/i.test(i.accept || ''));
  function putFiles(files) {
    const inp = fileInput();
    if (!inp) return false;
    const dt = new DataTransfer();
    files.forEach(f => dt.items.add(f));
    inp.files = dt.files;
    inp.dispatchEvent(new Event('change', {bubbles: true}));
    return true;
  }
  D.addEventListener('dragover', e => { if (hasFiles(e) && !onZone(e)) { e.preventDefault(); showHint(); } }, true);
  D.addEventListener('dragleave', e => { if (!e.relatedTarget) hideHint(); }, true);
  D.addEventListener('drop', e => {
    if (!hasFiles(e)) return;
    hideHint();
    if (onZone(e)) return;
    e.preventDefault(); e.stopPropagation();  // інакше вікно відкрило б сам файл замість панелі
    const files = Array.from(e.dataTransfer.files).filter(f => /\.(mp4|mp3)$/i.test(f.name));
    if (!files.length || putFiles(files)) return;
    if (W.__mlfNew) go(W.__mlfNew);
    let tries = 0;
    const t = setInterval(() => { if (putFiles(files) || ++tries > 40) clearInterval(t); }, 200);
  }, true);
  D.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && (e.code === 'KeyK')) { e.preventDefault(); palette(); return; }
    if (e.key === 'Escape') { close(); return; }
    if (typing(e) || e.ctrlKey || e.altKey || e.metaKey || layer) return;
    if (e.code === 'Slash' && e.shiftKey) { e.preventDefault(); help(); return; }
    if (e.code === 'Slash') {
      const i = D.querySelector('[data-testid="stMain"] input[type="text"], section.main input[type="text"]');
      if (i) { e.preventDefault(); i.focus(); }
      return;
    }
    if (e.shiftKey) return;
    const p = W.__mlfPages.find(p => p.code === e.code);
    if (p) { e.preventDefault(); go(p.name); }
  }, true);
})();
</script>
"""


def script(visible, pages_names, posts=None):
    """HTML для components.html: клавіші лише для сторінок, що є в меню. posts: [(номер, назва, коли)]."""
    pages = [{"name": pages_names[k], "code": KEYS[k][0], "letter": KEYS[k][1]} for k in visible if k in KEYS]
    new = pages_names.get("new", "") if "new" in visible else ""
    plist = [{"num": n, "label": f"№{n} · {t}"[:70], "when": w} for n, t, w in (posts or [])[:200]]
    return (JS.replace("__PAGES__", json.dumps(pages, ensure_ascii=False))
            .replace("__NEW__", json.dumps(new, ensure_ascii=False))
            .replace("__POSTS__", json.dumps(plist, ensure_ascii=False)))
