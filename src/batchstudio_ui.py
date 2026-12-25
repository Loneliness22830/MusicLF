"""Вікно «Пакетно» (студія): малює iframe і приховану кнопку, через яку вікно просить перемалювати
решту програми (лічильники в меню) після створення постів. Логіка — у batchstudio.py."""
import html
import json

import streamlit as st
import streamlit.components.v1 as components

REFRESH_KEY = "bs_refresh"
HEIGHT = 900


def render(S, ok_tg=False):
    import audioserve
    import batchstudio
    import playerbar

    batchstudio.TG_OK["ok"] = bool(ok_tg)
    batchstudio.register()
    try:
        import lan

        lan_on = lan.is_open(st.get_option("server.address")) and bool(S.get("lan_access"))
    except Exception:
        lan_on = False
    port = audioserve.ensure(lan=lan_on)
    pal = playerbar.palette(S)
    msg = batchstudio.STATE.get("msg")
    if msg and msg.get("big") and not msg.get("cele"):
        msg["cele"] = True
        st.session_state["celebrate"] = "🎉 " + msg["text"].split(".")[0]
    body = (PAGE.replace("__VARS__", "".join(f"--{k}: {html.escape(str(v))};" for k, v in pal.items()))
            .replace("__LOADER__", playerbar.loader_js(pal))
            .replace("__PORT__", str(int(port))).replace("__KEY__", json.dumps(audioserve.KEY))
            .replace("__REFRESH__", json.dumps(REFRESH_KEY)).replace("__MODE__", json.dumps(S.get("mode", "dark"))))
    import space_style
    components.html(space_style.skin(body, S), height=HEIGHT, scrolling=False)
    st.markdown(f'<style>.st-key-{REFRESH_KEY} {{ display: none !important; }}</style><div class="css-only"></div>',
                unsafe_allow_html=True)
    st.button("refresh", key=REFRESH_KEY)  # натискає вікно після створення постів — оновлюються лічильники


PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
:root { --bg: #182533; --fill: #202b36; --text: #f5f5f5; --muted: #7f91a4; --line: rgba(255,255,255,.08); --accent: #5288c1; --on: #fff;
  __VARS__ --warn: #e5a03a; --bad: #e5484d; --good: #3fb67b; --r: 12px; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; background: transparent; color: var(--text); overflow: hidden; -webkit-font-smoothing: antialiased;
  font: 13.5px/1.35 'Segoe UI Variable Text', 'Segoe UI', 'Open Sans', Roboto, system-ui, sans-serif; user-select: none; }
button { font: inherit; color: inherit; background: none; border: 0; cursor: pointer; }
input { font: inherit; color: var(--text); }
svg { width: 16px; height: 16px; fill: currentColor; flex: none; }
.app { height: calc(100vh - 6px); min-height: 560px; display: grid; grid-template-rows: auto auto 1fr auto; background: var(--bg); border-radius: 14px;
  border: 1px solid var(--line); overflow: hidden; position: relative; }
/* ---- верх ---- */
.top { display: flex; align-items: center; gap: 6px 14px; padding: 10px 14px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.stat { display: flex; align-items: baseline; gap: 5px; color: var(--muted); font-size: 12.5px; white-space: nowrap; }
.stat b { color: var(--text); font-size: 15px; font-weight: 600; font-variant-numeric: tabular-nums; }
.stat.warn b { color: var(--warn); }
.grow { flex: 1; }
.tb { display: inline-flex; align-items: center; gap: 6px; height: 30px; padding: 0 11px; border-radius: 8px; color: var(--muted);
  white-space: nowrap; transition: background .12s, color .12s; }
.tb:hover { background: var(--fill); color: var(--text); }
.tb.solid { background: var(--fill); color: var(--text); }
.tb.solid:hover { background: color-mix(in srgb, var(--text) 10%, var(--fill)); }
.tb.acc { background: var(--accent); color: var(--on); font-weight: 600; }
.tb.acc:hover { filter: brightness(1.08); }
.tb[disabled] { opacity: .45; cursor: default; }
.vsep { width: 1px; height: 20px; background: var(--line); }
/* ---- параметри ---- */
.params { display: flex; align-items: center; gap: 14px; padding: 9px 14px; border-bottom: 1px solid var(--line); flex-wrap: wrap;
  background: color-mix(in srgb, var(--fill) 45%, transparent); }
.pl { color: var(--muted); font-size: 12px; margin-right: 6px; }
.seg { display: inline-flex; background: var(--fill); border-radius: 8px; padding: 2px; }
.seg button { height: 26px; padding: 0 11px; border-radius: 6px; color: var(--muted); font-size: 12.5px; white-space: nowrap; }
.seg button:hover { color: var(--text); }
.seg button.on { background: var(--bg); color: var(--text); box-shadow: 0 1px 2px rgba(0,0,0,.25); font-weight: 600; }
.grp { display: inline-flex; align-items: center; }
.step { display: inline-flex; align-items: center; background: var(--fill); border-radius: 8px; height: 30px; }
.step button { width: 28px; height: 30px; color: var(--muted); font-size: 16px; } .step button:hover { color: var(--text); }
.step span { min-width: 54px; text-align: center; font-variant-numeric: tabular-nums; }
.step span small { color: var(--muted); }
.field { background: var(--fill); border: 0; border-radius: 8px; height: 30px; padding: 0 9px; outline: none; color-scheme: dark; }
.light .field { color-scheme: light; }
.field:focus { box-shadow: 0 0 0 1.5px var(--accent); }
.chips { display: inline-flex; gap: 4px; flex-wrap: wrap; align-items: center; }
.tchip { display: inline-flex; align-items: center; gap: 2px; height: 26px; padding: 0 4px 0 9px; border-radius: 13px;
  background: color-mix(in srgb, var(--accent) 18%, transparent); color: var(--text); font-variant-numeric: tabular-nums; font-size: 12.5px; }
.tchip button { width: 18px; height: 18px; border-radius: 50%; color: var(--muted); font-size: 12px; line-height: 1; }
.tchip button:hover { background: var(--line); color: var(--text); }
.addt { width: 80px; height: 26px; }
.dd { position: relative; }
.ddm { position: absolute; top: calc(100% + 5px); left: 0; z-index: 30; min-width: 180px; background: var(--bg); border: 1px solid var(--line);
  border-radius: 10px; padding: 5px; box-shadow: 0 16px 40px -10px rgba(0,0,0,.6); display: none; }
.dd.open .ddm { display: block; }
.ddm button { display: flex; width: 100%; justify-content: space-between; padding: 7px 10px; border-radius: 7px; text-align: left; white-space: nowrap; }
.ddm button:hover { background: var(--fill); } .ddm button.on { color: var(--accent); } .ddm button.on::after { content: "✓"; margin-left: 12px; }
/* ---- основна частина ---- */
.main { display: grid; grid-template-columns: minmax(330px, 34%) 1fr; min-height: 0; }
.list { border-right: 1px solid var(--line); display: flex; flex-direction: column; min-height: 0; }
.lhead { display: flex; align-items: center; gap: 8px; padding: 9px 12px 8px 14px; color: var(--muted); font-size: 12px; }
.lhead b { color: var(--text); font-size: 13px; }
.rows { flex: 1; overflow-y: auto; padding: 0 6px 6px; }
.rows::-webkit-scrollbar, .pick::-webkit-scrollbar, .detail::-webkit-scrollbar { width: 8px; }
.rows::-webkit-scrollbar-thumb, .pick::-webkit-scrollbar-thumb, .detail::-webkit-scrollbar-thumb { background: var(--line); border-radius: 8px; }
.row { display: grid; grid-template-columns: 22px 54px 1fr 38px; gap: 10px; align-items: center; padding: 7px 8px; border-radius: 10px;
  cursor: pointer; position: relative; }
.row:hover { background: color-mix(in srgb, var(--fill) 70%, transparent); }
.row.sel { background: var(--fill); }
.row.sel::before { content: ""; position: absolute; left: 0; top: 10px; bottom: 10px; width: 3px; border-radius: 3px; background: var(--accent); }
.row.off .th, .row.off .txt { opacity: .4; }
.no { color: var(--muted); font-size: 12px; text-align: center; font-variant-numeric: tabular-nums; }
.th { width: 54px; height: 54px; border-radius: 8px; background: var(--fill) center / cover; position: relative; display: flex;
  align-items: center; justify-content: center; color: var(--muted); font-size: 18px; }
.th i { position: absolute; right: -4px; bottom: -4px; font-style: normal; font-size: 11px; background: var(--warn); color: #1b1b1b;
  border-radius: 9px; padding: 1px 5px; font-weight: 700; border: 2px solid var(--bg); }
.th i.ok { background: var(--good); color: #fff; }
.txt { min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.txt b { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.txt span { color: var(--muted); font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.txt em { font-style: normal; color: var(--accent); font-size: 12px; font-variant-numeric: tabular-nums; }
.txt em.past { color: var(--warn); }
.sw { width: 34px; height: 20px; border-radius: 10px; background: var(--line); position: relative; transition: background .15s; flex: none; }
.sw::after { content: ""; position: absolute; top: 2px; left: 2px; width: 16px; height: 16px; border-radius: 50%; background: #fff;
  transition: transform .15s; box-shadow: 0 1px 2px rgba(0,0,0,.3); }
.sw.on { background: var(--accent); } .sw.on::after { transform: translateX(14px); }
.addp { margin: 4px 12px 10px; height: 34px; border-radius: 9px; border: 1px dashed var(--line); color: var(--muted); }
.addp:hover { color: var(--text); border-color: var(--muted); }
/* ---- деталі ---- */
.detail { overflow-y: auto; padding: 14px 18px 18px; min-height: 0; }
.dhead { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
.dhead h2 { font-size: 17px; font-weight: 650; }
.why { display: flex; gap: 6px; flex-wrap: wrap; }
.why span { font-size: 11.5px; color: var(--muted); background: var(--fill); border-radius: 10px; padding: 2px 8px; }
.why span.good { color: var(--good); }
.media { display: grid; grid-template-columns: auto 1fr; gap: 16px; align-items: start; margin-bottom: 14px; }
.vbox { width: clamp(230px, 22vw, 300px); aspect-ratio: 9 / 16; max-height: 410px; background: #000; border-radius: 12px; overflow: hidden; position: relative; }
.vbox.wide { width: clamp(340px, 34vw, 520px); aspect-ratio: 16 / 9; }
.vbox video { width: 100%; height: 100%; object-fit: contain; background: #000; display: block; }
.vbox .ph { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; flex-direction: column; gap: 8px;
  color: #cfd6de; font-size: 12.5px; background: #000 center / cover; text-align: center; padding: 12px; }
.vbox .ph button { background: rgba(0,0,0,.55); color: #fff; border-radius: 50%; width: 54px; height: 54px; display: flex;
  align-items: center; justify-content: center; backdrop-filter: blur(4px); }
.vbox .ph button svg { width: 26px; height: 26px; }
.spin { width: 22px; height: 22px; border-radius: 50%; border: 2.5px solid rgba(255,255,255,.25); border-top-color: #fff; animation: sp 0.8s linear infinite; }
@keyframes sp { to { transform: rotate(360deg); } }
.side { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.sec { background: color-mix(in srgb, var(--fill) 60%, transparent); border-radius: var(--r); padding: 10px 12px; }
.sec.warn { background: color-mix(in srgb, var(--warn) 12%, transparent); box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--warn) 35%, transparent); }
.stt { display: flex; align-items: center; gap: 8px; color: var(--muted); font-size: 11.5px; text-transform: uppercase; letter-spacing: .05em;
  margin-bottom: 7px; font-weight: 600; }
.stt .grow { flex: 1; }
.stt .lnk { text-transform: none; letter-spacing: 0; font-weight: 500; color: var(--accent); font-size: 12.5px; padding: 2px 6px; border-radius: 6px; }
.stt .lnk:hover { background: var(--line); }
.warn .stt { color: var(--warn); }
.item { display: grid; grid-template-columns: 40px 1fr auto auto; gap: 10px; align-items: center; }
.cv { width: 40px; height: 40px; border-radius: 7px; background: var(--fill) center / cover; display: flex; align-items: center;
  justify-content: center; color: var(--muted); }
.nm { min-width: 0; } .nm b { display: block; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.nm span { display: block; color: var(--muted); font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.dur { color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums; }
.pbtn { width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: var(--text);
  background: var(--fill); }
.pbtn:hover { background: var(--accent); color: var(--on); }
.pbtn.on { background: var(--accent); color: var(--on); }
.empty1 { color: var(--muted); font-size: 12.5px; padding: 4px 0; }
.pickw { margin-top: 9px; }
.pickbar { display: flex; gap: 6px; align-items: center; margin-bottom: 6px; flex-wrap: wrap; }
.q { flex: 1; min-width: 140px; background: var(--bg); border: 0; border-radius: 8px; height: 30px; padding: 0 10px; outline: none; }
.q:focus { box-shadow: 0 0 0 1.5px var(--accent); }
.pick { max-height: 260px; overflow-y: auto; background: var(--bg); border-radius: 10px; padding: 4px; }
.pr { display: grid; grid-template-columns: 30px 36px 1fr auto 74px; gap: 9px; align-items: center; padding: 4px 6px; border-radius: 8px; }
.pr:hover { background: var(--fill); }
.pr.cur { background: color-mix(in srgb, var(--accent) 15%, transparent); }
.pr .cv { width: 36px; height: 36px; border-radius: 6px; }
.pr .pbtn { width: 28px; height: 28px; background: transparent; color: var(--muted); }
.pr .pbtn:hover, .pr .pbtn.on { background: var(--accent); color: var(--on); }
.pr .tag { font-size: 11px; color: var(--muted); }
.pr .use { height: 26px; border-radius: 7px; background: var(--fill); font-size: 12px; font-weight: 600; }
.pr .use:hover, .pr.cur .use { background: var(--accent); color: var(--on); }
.pr.busy { opacity: .45; }
.pr.snd { grid-template-columns: 30px 36px 1fr auto 74px auto; }
.pr .fn { font-style: normal; opacity: .75; }
.del { min-width: 28px; height: 28px; border-radius: 7px; color: var(--muted); font-size: 13px; padding: 0 4px; }
.del:hover { background: color-mix(in srgb, var(--bad) 18%, transparent); color: var(--bad); }
.del.ask { background: var(--bad); color: #fff; padding: 0 9px; font-size: 12px; font-weight: 600; }
.pr .busytag { color: var(--warn); font-size: 11px; }
.when { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.note { font-size: 12px; color: var(--muted); margin-top: 6px; line-height: 1.4; }
.note code { background: var(--bg); border-radius: 5px; padding: 1px 5px; color: var(--text); font-family: inherit; }
.vline { display: flex; gap: 8px; flex-wrap: wrap; color: var(--muted); font-size: 12.5px; margin-top: 2px; }
.vline b { color: var(--text); font-weight: 600; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.badge { display: inline-flex; align-items: center; gap: 4px; border-radius: 10px; padding: 1px 8px; font-size: 11.5px; font-weight: 600; }
.badge.warn { background: color-mix(in srgb, var(--warn) 20%, transparent); color: var(--warn); }
.badge.good { background: color-mix(in srgb, var(--good) 18%, transparent); color: var(--good); }
/* ---- низ ---- */
.foot { display: flex; align-items: center; gap: 8px 14px; padding: 10px 14px; flex-wrap: wrap;
  border-top: 1px solid var(--line); background: color-mix(in srgb, var(--fill) 45%, transparent); }
.sum { display: flex; gap: 4px 14px; flex-wrap: wrap; min-width: 0; flex: 1 1 320px; }
.acts { display: flex; align-items: center; gap: 8px 12px; flex-wrap: wrap; justify-content: flex-end; margin-left: auto; }
.errs { flex-basis: 100%; }
.sum .stat b { font-size: 14px; }
.errs { color: var(--bad); font-size: 12.5px; display: flex; flex-direction: column; gap: 2px; }
.errs:empty { display: none; }
.big { height: 38px; padding: 0 20px; border-radius: 10px; font-weight: 650; font-size: 14px; }
.chk { display: inline-flex; align-items: center; gap: 8px; color: var(--text); cursor: pointer; font-size: 12.5px; }
.banner { margin: 0 14px; margin-top: 10px; padding: 8px 12px; border-radius: 10px; background: color-mix(in srgb, var(--accent) 14%, transparent);
  font-size: 12.5px; display: flex; align-items: center; gap: 10px; }
.toast { position: absolute; left: 50%; bottom: 70px; transform: translateX(-50%) translateY(10px); background: var(--text); color: var(--bg);
  padding: 10px 16px; border-radius: 10px; font-size: 13px; z-index: 50; box-shadow: 0 12px 32px -8px rgba(0,0,0,.5); opacity: 0;
  pointer-events: none; transition: opacity .2s, transform .2s; max-width: 80%; }
.toast.show { opacity: 1; transform: translateX(-50%); }
.toast.error { background: var(--bad); color: #fff; } .toast.warn { background: var(--warn); color: #1b1b1b; }
.job { position: absolute; inset: 0; background: color-mix(in srgb, var(--bg) 82%, transparent); backdrop-filter: blur(3px); z-index: 40;
  display: none; align-items: center; justify-content: center; }
.job.show { display: flex; }
.jbox { width: 420px; background: var(--bg); border: 1px solid var(--line); border-radius: 14px; padding: 20px 22px;
  box-shadow: 0 24px 60px -16px rgba(0,0,0,.6); }
.jbox h3 { font-size: 15px; margin-bottom: 4px; } .jbox p { color: var(--muted); font-size: 12.5px; min-height: 18px; }
.jbar { height: 6px; background: var(--fill); border-radius: 4px; overflow: hidden; margin-top: 12px; }
.jbar i { display: block; height: 100%; width: 0; background: var(--accent); transition: width .3s; }
.void { height: 100%; display: flex; align-items: center; justify-content: center; flex-direction: column; gap: 10px; color: var(--muted);
  text-align: center; padding: 30px; }
.void b { color: var(--text); font-size: 16px; }
@media (max-width: 1250px) {
  .main { grid-template-columns: minmax(280px, 38%) 1fr; }
  .media { grid-template-columns: 1fr; } .vbox, .vbox.wide { width: 100%; max-height: 300px; aspect-ratio: auto; height: 300px; }
}
@media (max-width: 760px) {
  .app { height: auto; min-height: 0; overflow: visible; } html, body { overflow: auto; }
  .main { grid-template-columns: 1fr; } .list { border-right: 0; border-bottom: 1px solid var(--line); }
  .rows { max-height: 320px; } .detail { overflow: visible; }
  .vbox, .vbox.wide { height: 240px; }
  .params .grow { display: none; }
}
</style></head><body>
<div class="app" id="app"><div class="void"><div class="spin" style="border-color: var(--line); border-top-color: var(--accent)"></div>Завантажую…</div></div>
<audio id="au" preload="none"></audio>
<script>__LOADER__</script>
<script>
const PORT = __PORT__, KEY = __KEY__, REFRESH = __REFRESH__, MODE = __MODE__;
const W = window.parent, $ = id => document.getElementById(id), au = $('au');
const HOST = (() => { try { return W.location.hostname || '127.0.0.1'; } catch (e) { return '127.0.0.1'; } })();
const BASE = 'http://' + (HOST.includes(':') ? '[' + HOST + ']' : HOST) + ':' + PORT;
if (MODE === 'light') document.body.classList.add('light');
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const fmt = s => { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const size = n => n > 1e9 ? (n / 1e9).toFixed(1) + ' ГБ' : n > 1e6 ? Math.round(n / 1e6) + ' МБ' : Math.round(n / 1e3) + ' КБ';
const LS = (() => { try { return W.localStorage; } catch (e) { return null; } })();
const lget = (k, d) => { try { const v = LS && LS.getItem('mlf_bs_' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } };
const lset = (k, v) => { try { LS && LS.setItem('mlf_bs_' + k, JSON.stringify(v)); } catch (e) {} };
const IC = {
  play: '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>', pause: '<svg viewBox="0 0 24 24"><path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/></svg>',
  dice: '<svg viewBox="0 0 24 24"><path d="M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zm2.5 3A1.5 1.5 0 1 0 9 7.5 1.5 1.5 0 0 0 7.5 6zm9 9a1.5 1.5 0 1 0 1.5 1.5 1.5 1.5 0 0 0-1.5-1.5zm-4.5-4.5A1.5 1.5 0 1 0 13.5 12 1.5 1.5 0 0 0 12 10.5zM7.5 15A1.5 1.5 0 1 0 9 16.5 1.5 1.5 0 0 0 7.5 15zm9-9A1.5 1.5 0 1 0 18 7.5 1.5 1.5 0 0 0 16.5 6z"/></svg>',
  folder: '<svg viewBox="0 0 24 24"><path d="M10 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-8l-2-2z"/></svg>',
  refresh: '<svg viewBox="0 0 24 24"><path d="M17.65 6.35A7.96 7.96 0 0 0 12 4a8 8 0 1 0 7.73 10h-2.08A6 6 0 1 1 12 6c1.66 0 3.14.69 4.22 1.78L13 11h7V4l-2.35 2.35z"/></svg>',
  spark: '<svg viewBox="0 0 24 24"><path d="M12 2l2.4 6.6L21 11l-6.6 2.4L12 20l-2.4-6.6L3 11l6.6-2.4z"/></svg>',
  bolt: '<svg viewBox="0 0 24 24"><path d="M7 2v11h3v9l7-12h-4l4-8z"/></svg>',
  inbox: '<svg viewBox="0 0 24 24"><path d="M19 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V5a2 2 0 0 0-2-2zm0 12h-4a3 3 0 0 1-6 0H5V5h14v10z"/></svg>',
};
const WD = ['нд', 'пн', 'вт', 'ср', 'чт', 'пт', 'сб'];
let S = null, sel = lget('sel', 0), pick = null, q = '', playing = null, sndSrc = lget('snd_src', 'sounds'), sndMode = 'chorus',
    vcache = {}, lastJob = false, pollT = null, busy = false;

async function api(op, extra = {}) {
  try {
    const r = await fetch(BASE + '/j/' + KEY + '/bs', {method: 'POST', body: JSON.stringify(Object.assign({op}, extra))});
    const j = await r.json();
    if (j.note) toast(j.note, j.note_ok ? '' : 'warn');
    if (j.ok === false && j.msg) toast(j.msg, 'error');
    return j;
  } catch (e) { toast('Програма не відповідає — онови сторінку', 'error'); return null; }
}
async function act(op, extra = {}, full) {
  const j = await api(op, Object.assign(full ? {full: true} : {}, extra));
  if (j && j.items) merge(j);
}
function merge(j) {
  if (!S || j.videos) S = j; else Object.assign(S, j);
  if (sel >= S.items.length) sel = Math.max(0, S.items.length - 1);
  draw(); schedule();
}
function toast(text, kind) {
  let t = document.querySelector('.toast'); if (!t) { t = document.createElement('div'); document.getElementById('app').appendChild(t); }
  t.className = 'toast ' + (kind || ''); t.textContent = text; requestAnimationFrame(() => t.classList.add('show'));
  clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove('show'), kind === 'error' ? 6000 : 3800);
}
function schedule() {
  clearTimeout(pollT);
  const need = S && (S.job || S.items.some(it => it.video && !(S.probe[it.video])));
  if (need) pollT = setTimeout(async () => {
    const j = await api('state', {full: false});
    if (!j) return;
    const wasJob = !!S.job;
    if (wasJob && !j.job) {  // створення завершено
      const full = await api('state'); if (full) merge(full); else merge(j);
      if (S.msg) { toast(S.msg.text, S.msg.kind); api('seen'); }
      try { const b = W.document.querySelector('.st-key-' + REFRESH + ' button'); if (b) b.click(); } catch (e) {}
      return;
    }
    merge(j);
  }, S.job ? 600 : 1500);
}
/* ---------- допоміжне ---------- */
const songBy = rel => (S.songs || []).find(s => s.rel === rel);
const vidBy = rel => (S.videos || []).find(v => v.rel === rel);
const per = () => (S.params || {}).per || '1';
const usedBy = (rel, skip) => { for (let i = 0; i < S.items.length; i++) { if (i === skip) continue; const it = S.items[i];
  if (!it.on) continue; if (it.video === rel || (it.songs || []).includes(rel) || it.d8 === rel) return i + 1; } return 0; };
function whenText(v) {
  if (!v) return 'без часу · за чергою';
  const d = new Date(v), now = new Date(), t = v.slice(11, 16);
  const day = new Date(d.getFullYear(), d.getMonth(), d.getDate()), today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const diff = Math.round((day - today) / 864e5);
  const dl = diff === 0 ? 'сьогодні' : diff === 1 ? 'завтра' : WD[d.getDay()] + ' ' + String(d.getDate()).padStart(2, '0') + '.' + String(d.getMonth() + 1).padStart(2, '0');
  return dl + ' · ' + t;
}
const isPast = v => v && new Date(v) < new Date();
function songLine(it) {
  const names = (it.songs || []).map(r => { const s = songBy(r); return s ? (s.a ? s.a + ' — ' : '') + s.t : '⚠ файлу немає'; });
  let t = names.join(' + ') || 'без пісні';
  if (it.d8 !== null && it.d8 !== undefined) t += ' + 🌀';
  return t;
}
function silentOf(rel) { const p = S.probe[rel]; return p ? p.sil : null; }
/* ---------- малювання ---------- */
function draw() {
  const app = $('app');
  if (!S) return;
  const keepScroll = {rows: $('rows') ? $('rows').scrollTop : 0, det: $('detail') ? $('detail').scrollTop : 0, pick: $('pick') ? $('pick').scrollTop : 0};
  const focusQ = document.activeElement && document.activeElement.id === 'q';
  const oldVid = document.querySelector('#vbox video'), oldWide = $('vbox') && $('vbox').classList.contains('wide');
  const c = S.counts, p = S.params || {};
  const head = `<div class="top">
      <div class="stat"><b>${c.videos}</b>відео</div><div class="stat"><b>${c.songs}</b>пісень</div>
      <div class="stat"><b>${c.sounds}</b>звуків для відео</div>
      ${c.dup ? `<div class="stat warn" title="Ці файли вже стоять у постах черги"><b>${c.dup}</b>уже в постах</div>` : ''}
      ${c.silent ? `<div class="stat warn" title="Відео без звуку (або з тихою доріжкою) у пропозиції не беруться. Додати звук можна в «Провіднику»."><b>${c.silent}</b>без звуку — не пропоную</div>` : ''}
      ${c.busy ? `<div class="stat"><b>${c.busy}</b>ще копіюються</div>` : ''}
      <div class="grow"></div>
      <button class="tb" data-open="video" title="Відео для постів">${IC.folder}${esc(S.dirs.video)}</button>
      <button class="tb" data-open="music" title="Пісні для постів — переїжджають у пост">${IC.folder}${esc(S.dirs.music)}</button>
      <button class="tb" data-open="sounds" title="Пісні, які накладаються на відео без звуку. Звідси нічого не забирається">${IC.folder}${esc(S.dirs.sounds)}</button>
      <button class="tb" data-open="inbox" title="Кидай сюди будь-які відео й пісні. По папках video і music вони розкладаються лише тоді, коли ти натиснеш «Розкласти»">${IC.inbox}${esc(S.dirs.inbox)}${c.inbox ? ' · ' + c.inbox : ''}</button>
      ${c.inbox ? `<button class="tb solid" id="inboxgo" title="Перенести файли з inbox у video й music (m4a, wav, mov… — перетворити)">Розкласти inbox (${c.inbox})</button>` : ''}
      <span class="vsep"></span>
      <button class="tb" id="refresh" title="Перечитати папки">${IC.refresh}</button>
    </div>`;
  if (!S.videos.length && !S.songs.length) {
    app.innerHTML = head + `<div class="void" style="grid-row: 2 / 5"><b>У папках поки порожньо</b>
      Відео (mp4) клади в папку <b style="font-size:13px">${esc(S.dirs.video)}</b>, пісні (mp3) — в <b style="font-size:13px">${esc(S.dirs.music)}</b>.<br>
      Або надішли їх боту в Telegram.</div>`;
    bindTop(); return;
  }
  const perB = Object.entries(S.per_names).map(([k, l]) => `<button data-per="${k}" class="${p.per === k ? 'on' : ''}">${esc(l)}</button>`).join('');
  const times = (p.times || []).map(t => `<span class="tchip">${t}<button data-rmt="${t}" title="Прибрати">✕</button></span>`).join('');
  const params = `<div class="params">
      <span class="grp"><span class="pl">У пості</span><span class="seg">${perB}</span></span>
      <span class="grp"><span class="pl">Спосіб</span><span class="dd" id="modedd"><button class="tb solid" id="modeb">${esc(S.modes[p.mode] || '')} ▾</button>
        <span class="ddm">${Object.entries(S.modes).map(([k, l]) => `<button data-mode="${k}" class="${p.mode === k ? 'on' : ''}">${esc(l)}</button>`).join('')}</span></span></span>
      <span class="grp"><span class="pl">Постів</span><span class="step"><button id="cm">−</button><span>${p.count}<small> / ${p.max}</small></span><button id="cp">+</button></span></span>
      <span class="grp"><span class="pl">З</span><input type="date" class="field" id="start" value="${p.start}"></span>
      <span class="grp"><span class="pl">О</span><span class="chips">${times || '<span class="pl">без часу</span>'}<input type="time" class="field addt" id="addt" step="900" title="Додати час публікації"></span></span>
      <span class="grow"></span>
      <button class="tb solid" id="again" title="Скласти пропозиції заново, з іншим порядком пісень">${IC.spark}Інші варіанти</button>
    </div>`;
  const items = S.items;
  const rows = items.map((it, i) => {
    const v = vidBy(it.video), pr = S.probe[it.video] || {}, th = pr.th ? `style="background-image:url('${BASE + pr.th}')"` : '';
    const sil = pr.sil, badge = sil ? (it.snd ? '<i class="ok">♫</i>' : '<i>🔇</i>') : '';
    const name = v ? v.name.replace(/\.[^.]+$/, '') : (it.video ? '⚠ відео немає' : 'без відео');
    return `<div class="row${i === sel ? ' sel' : ''}${it.on ? '' : ' off'}" data-i="${i}"><div class="no">${i + 1}</div>
      <div class="th" ${th}>${th ? '' : '🎬'}${badge}</div>
      <div class="txt"><b>${esc(name)}</b><span>♫ ${esc(songLine(it))}</span><em class="${isPast(it.dt) ? 'past' : ''}">${esc(whenText(it.dt))}</em></div>
      <button class="sw${it.on ? ' on' : ''}" data-on="${i}" title="${it.on ? 'Пост буде створено' : 'Не створювати'}"></button></div>`;
  }).join('');
  const nOn = items.filter(x => x.on).length;
  const list = `<aside class="list"><div class="lhead"><b>Пости</b> ${nOn} з ${items.length}<span class="grow"></span>
      <button class="tb" id="allon" title="Увімкнути всі">усі</button><button class="tb" id="alloff" title="Вимкнути всі">жоден</button></div>
      <div class="rows" id="rows">${rows || '<div class="empty1" style="padding:14px">Пропозицій немає</div>'}</div>
      <button class="addp" id="addp">＋ Ще пост</button></aside>`;
  const banner = S.new ? `<div class="banner">У папках з'явились нові файли (${S.new}). <button class="tb solid" id="again2">${IC.spark}Скласти з ними</button></div>` : '';
  const ent = items.filter(x => x.on), dts = ent.map(x => x.dt).filter(Boolean).sort();
  const nFiles = ent.reduce((n, x) => n + (x.video ? 1 : 0) + (x.songs || []).length + (x.d8 ? 1 : 0), 0);
  const make8 = ent.filter(x => x.d8 === '').length, nSnd = ent.filter(x => x.snd && silentOf(x.video)).length;
  const days = dts.length ? Math.round((new Date(dts[dts.length - 1].slice(0, 10)) - new Date(dts[0].slice(0, 10))) / 864e5) + 1 : 0;
  const past = ent.filter(x => isPast(x.dt)).length;
  const tgt = S.has_test ? `<span class="seg"><button data-tgt="main" class="${S.target === 'main' ? 'on' : ''}">📢 Основний</button><button data-tgt="test" class="${S.target === 'test' ? 'on' : ''}">🧪 Тестовий</button></span>` : '';
  const push = S.tg_ok && dts.length ? `<label class="chk" title="Пости вийдуть самі, навіть коли ПК вимкнений"><span class="sw${S.push ? ' on' : ''}" id="push"></span>☁ одразу в Telegram</label>` : '';
  const week = S.week ? `<button class="tb solid" id="week" title="Пости з папок на 7 днів у твої звичні години, зайняті пропускаються">${IC.bolt}Тиждень · ${S.week.n} (${S.week.from}–${S.week.to})</button>` : '';
  const errs = (S.errors || []).map(e => `<div>⚠ ${esc(e)}</div>`).join('') + (past ? `<div style="color:var(--warn)">Час ${past} пост(ів) уже минув — вийдуть одразу після створення.</div>` : '');
  const foot = `<div class="foot"><div class="sum">
      <div class="stat"><b>${nOn}</b>постів</div><div class="stat"><b>${nFiles}</b>файлів забере</div>
      ${make8 ? `<div class="stat"><b>${make8}</b>8D зробить програма</div>` : ''}
      ${nSnd ? `<div class="stat"><b>${nSnd}</b>звук на відео</div>` : ''}
      ${days ? `<div class="stat"><b>${days}</b>дн.: ${esc(whenText(dts[0]))} → ${esc(whenText(dts[dts.length - 1]))}</div>` : ''}
    </div><div class="acts">${week}${tgt}${push}
    <button class="tb acc big" id="create" ${(S.errors || []).length || !nOn ? 'disabled' : ''}>✓ Створити ${nOn} ${nOn === 1 ? 'пост' : 'постів'}</button></div>
    <div class="errs">${errs}</div></div>`;
  app.innerHTML = head + params + `<div style="display:flex;flex-direction:column;min-height:0">${banner}<div class="main" style="flex:1">${list}<section class="detail" id="detail">${detail()}</section></div></div>` + foot + jobBox();
  bindTop(); bind();
  if ($('rows')) $('rows').scrollTop = keepScroll.rows;
  if ($('detail')) $('detail').scrollTop = keepScroll.det;
  if ($('pick')) $('pick').scrollTop = keepScroll.pick;
  if (focusQ && $('q')) { const e = $('q'); e.focus(); e.setSelectionRange(e.value.length, e.value.length); }
  const it0 = S.items[sel];
  setTimeout(fitFrame, 0);
  if (oldVid && it0 && oldVid.dataset.rel === it0.video && $('vbox')) {  // відео, що грає, не перезапускаємо
    if ($('vph')) $('vph').remove(); $('vbox').appendChild(oldVid); if (oldWide) $('vbox').classList.add('wide');
  } else setVideo();
}
function jobBox() {
  const j = S.job; if (!j) return '<div class="job" id="job"></div>';
  const pct = Math.min(96, Math.round(100 * (j.n || 0) / Math.max(1, j.total || 1)));
  return `<div class="job show" id="job"><div class="jbox"><h3>Створюю пости…</h3><p>${esc(j.step || '')}</p><div class="jbar"><i style="width:${pct}%"></i></div></div></div>`;
}
function srow(s, i, cur, kind, extra = '') {  // рядок пісні в списку вибору
  const on = playing === s.u && !au.paused;
  const used = kind !== 'snd' ? usedBy(s.rel, sel) : 0;
  const own = kind === 'snd' && sndSrc === 'sounds';
  return `<div class="pr${cur ? ' cur' : ''}${used ? ' busy' : ''}${own ? ' snd' : ''}"><button class="pbtn${on ? ' on' : ''}" data-play="${esc(s.u)}" data-k="${kind}" title="Послухати">${on ? IC.pause : IC.play}</button>
    <div class="cv" ${s.c ? `style="background-image:url('${BASE + s.c}')"` : ''}>${s.c ? '' : '♫'}</div>
    <div class="nm" title="${esc(s.n || '')}"><b>${esc(s.t)}</b><span>${esc(s.a || '')}${own && s.n ? `<i class="fn">${s.a ? ' · ' : ''}${esc(s.n)}</i>` : ''}${used ? ` <span class="busytag">· уже в пості ${used}</span>` : ''}${extra}</span></div>
    <span class="dur">${s.d ? fmt(s.d) : ''}</span><button class="use" data-use="${i}" data-k="${kind}">${cur ? '✓ Обрано' : 'Обрати'}</button>
    ${own ? `<button class="del" data-del="${esc(s.p)}" title="Прибрати з папки sounds (у кошик)">🗑</button>` : ''}</div>`;
}
function itemRow(s, kind, j) {
  if (!s) return `<div class="empty1">${kind === 'd8' ? '⚙ 8D зробить програма з пісні вище' + (S.ffmpeg ? '' : ' (потрібен ffmpeg)') : '— не обрано —'}</div>`;
  const on = playing === s.u && !au.paused;
  return `<div class="item"><div class="cv" ${s.c ? `style="background-image:url('${BASE + s.c}')"` : ''}>${s.c ? '' : '♫'}</div>
    <div class="nm"><b>${esc(s.t)}</b><span>${esc(s.a || '')}</span></div><span class="dur">${s.d ? fmt(s.d) : ''}</span>
    <button class="pbtn${on ? ' on' : ''}" data-play="${esc(s.u)}" data-k="${kind}" title="Послухати">${on ? IC.pause : IC.play}</button></div>`;
}
function pickList(kind, j) {
  const it = S.items[sel];
  return `<div class="pickw"><div class="pickbar"><input class="q" id="q" placeholder="Пошук пісні чи виконавця" value="${esc(q)}">
    ${kind === 'snd' ? `<span class="seg"><button data-ss="sounds" class="${sndSrc === 'sounds' ? 'on' : ''}">${esc(S.dirs.sounds)} · ${S.sounds.length}</button><button data-ss="music" class="${sndSrc === 'music' ? 'on' : ''}">${esc(S.dirs.music)}</button></span>` : ''}
    </div><div class="pick" id="pick">${pickRows(kind, j)}</div></div>`;
}
function sndPool() {
  return sndSrc === 'sounds' ? S.sounds.map(s => Object.assign({}, s, {key: s.p}))
    : S.songs.filter(s => !s.e8).map(s => Object.assign({}, s, {key: '@music/' + s.rel}));
}
function pickRows(kind, j) {
  const it = S.items[sel]; const f = q.toLowerCase();
  let pool, cur;
  if (kind === 'song') { pool = S.songs.filter(s => per() !== '8d' || !s.e8); cur = (it.songs || [])[j]; }
  else if (kind === 'd8') { pool = S.songs.filter(s => s.e8); cur = it.d8; }
  else { pool = sndPool(); cur = it.snd && it.snd.key; }
  const rows = [];
  pool.forEach((s, i) => {
    if (f && !(s.t + ' ' + (s.a || '')).toLowerCase().includes(f)) return;
    const isCur = kind === 'snd' ? s.key === cur : s.rel === cur;
    rows.push(srow(s, i, isCur, kind));
  });
  if (kind === 'd8') rows.unshift(`<div class="pr${it.d8 === '' ? ' cur' : ''}"><span></span><div class="cv">⚙</div><div class="nm"><b>Зробить програма</b><span>8D з пісні цього поста${S.ffmpeg ? '' : ' · потрібен ffmpeg'}</span></div><span></span><button class="use" data-use="-1" data-k="d8">${it.d8 === '' ? '✓ Обрано' : 'Обрати'}</button></div>`);
  let empty = '';
  if (!pool.length) empty = kind === 'snd' && sndSrc === 'sounds'
    ? `<div class="empty1" style="padding:12px">У папці «${esc(S.dirs.sounds)}» поки порожньо. Поклади туди пісні, які підходять до таких відео — і вони з'являться тут.<div class="note"><code>${esc(S.dirs.sounds_path)}</code></div><button class="tb solid" data-open="sounds" style="margin-top:8px">${IC.folder}Відкрити папку</button></div>`
    : '<div class="empty1" style="padding:12px">Немає файлів</div>';
  return rows.join('') || empty || '<div class="empty1" style="padding:12px">Нічого не знайдено</div>';
}
function detail() {
  const it = S.items[sel];
  if (!it) return '<div class="void">Обери пост ліворуч</div>';
  const v = vidBy(it.video), pr = S.probe[it.video] || null, sil = pr ? pr.sil : null;
  const why = (it.why || []).map(w => `<span class="${/пасує|вже ставив|зайшло/.test(w) ? 'good' : ''}">${esc(w)}</span>`).join('');
  const vinfo = v ? `<div class="vline"><b title="${esc(v.name)}">${esc(v.name)}</b></div><div class="vline">${pr && pr.dur ? '<span>' + fmt(pr.dur) + '</span>' : ''}<span>${size(v.size)}</span>
     ${sil === true ? '<span class="badge warn">🔇 без звуку</span>' : sil === false ? '<span class="badge good">🔊 зі звуком</span>' : '<span>перевіряю звук…</span>'}</div>` : '<div class="empty1">Пост без відео</div>';
  const vb = v ? `<div class="vbox" id="vbox"><div class="ph" id="vph" ${pr && pr.th ? `style="background-image:url('${BASE + pr.th}')"` : ''}><button id="vplay" title="Переглянути">${IC.play}</button></div></div>` : '';
  const pv = per() === '2' ? [0, 1] : [0];
  const songSecs = pv.map(j => {
    const s = songBy((it.songs || [])[j]);
    const open = pick && pick.kind === 'song' && pick.j === j;
    return `<div class="sec"><div class="stt">♫ ${pv.length > 1 ? 'Пісня ' + (j + 1) : 'Пісня'}<span class="grow"></span>
      ${j === 0 ? `<button class="lnk" id="reroll" title="Інша вільна пісня">🎲 Інша</button>` : ''}
      <button class="lnk" data-pick="song" data-j="${j}">${open ? 'Згорнути' : 'Змінити'}</button></div>${itemRow(s, 'song')}${open ? pickList('song', j) : ''}</div>`;
  }).join('');
  const d8 = (it.d8 !== null && it.d8 !== undefined) ? (() => {
    const open = pick && pick.kind === 'd8';
    return `<div class="sec"><div class="stt">🌀 8D-версія<span class="grow"></span><button class="lnk" data-pick="d8">${open ? 'Згорнути' : 'Змінити'}</button></div>
      ${itemRow(it.d8 ? songBy(it.d8) : null, 'd8')}${open ? pickList('d8') : ''}</div>`; })() : '';
  let snd = '';
  if (v && sil === true) {
    const ch = it.snd, chosen = ch || null;
    const open = !ch || (pick && pick.kind === 'snd');
    snd = `<div class="sec warn"><div class="stt">🔇 У відео немає звуку — яку пісню накласти?<span class="grow"></span>
        ${ch ? `<button class="lnk" data-pick="snd">${open ? 'Згорнути' : 'Змінити'}</button><button class="lnk" id="sndx" title="Не накладати — тоді візьметься фрагмент пісні поста">✕</button>` : ''}</div>
      ${ch ? itemRow(chosen, 'snd') : ''}
      <div class="when" style="margin-top:${ch ? 8 : 0}px"><span class="pl">Звідки в пісні</span><span class="seg">
        <button data-smode="chorus" class="${(ch ? ch.mode : sndMode) === 'chorus' ? 'on' : ''}">З приспіву</button><button data-smode="start" class="${(ch ? ch.mode : sndMode) === 'start' ? 'on' : ''}">З початку</button></span>
        <span class="note" style="margin:0">▶ грає саме той шматок, що ляже на відео</span></div>
      ${open ? pickList('snd') : ''}
      ${ch ? '' : '<div class="note">Не обереш — програма візьме фрагмент пісні самого поста.</div>'}</div>`;
  }
  const dt = it.dt || '';
  const when = `<div class="sec"><div class="stt">🗓 Коли</div><div class="when">
      <input type="date" class="field" id="ddate" value="${dt.slice(0, 10)}"><input type="time" class="field" id="dtime" step="300" value="${dt.slice(11, 16)}">
      ${dt ? '<button class="tb" id="notime" title="Пост без часу — вийде за чергою">без часу</button>' : '<span class="pl">без часу — вийде за чергою</span>'}
      ${isPast(dt) ? '<span class="badge warn">час уже минув</span>' : ''}</div></div>`;
  const vopen = pick && pick.kind === 'video';
  const vids = vopen ? `<div class="pick" id="pick" style="margin-top:8px">${vidRows()}</div>` : '';
  return `<div class="dhead"><h2>Пост ${sel + 1}</h2><div class="why">${why}</div><span class="grow" style="flex:1"></span>
      <label class="chk"><span class="sw${it.on ? ' on' : ''}" data-on="${sel}"></span>${it.on ? 'буде створено' : 'не створювати'}</label></div>
    <div class="media">${vb}<div class="side">
      <div class="sec"><div class="stt">🎬 Відео<span class="grow"></span><button class="lnk" data-pick="video">${vopen ? 'Згорнути' : 'Змінити'}</button></div>${vinfo}${vopen ? `<div class="pickbar" style="margin-top:8px"><input class="q" id="q" placeholder="Пошук відео" value="${esc(q)}"></div>` + vids : ''}</div>
      ${snd}${songSecs}${d8}${when}</div></div>`;
}
function vidRows() {
  const it = S.items[sel];
  return S.videos.filter(x => !q || x.name.toLowerCase().includes(q.toLowerCase())).map(x => {
      const pr2 = S.probe[x.rel] || {}, used = usedBy(x.rel, sel), cur = x.rel === it.video;
      return `<div class="pr${cur ? ' cur' : ''}${used ? ' busy' : ''}" style="grid-template-columns: 48px 1fr auto 74px"><div class="cv" style="width:48px;height:48px;${pr2.th ? `background-image:url('${BASE + pr2.th}')` : ''}">${pr2.th ? '' : '🎬'}</div>
        <div class="nm"><b>${esc(x.name)}</b><span>${size(x.size)}${pr2.sil ? ' · 🔇 без звуку' : ''}${used ? ` <span class="busytag">· уже в пості ${used}</span>` : ''}</span></div>
        <span class="dur">${pr2.dur ? fmt(pr2.dur) : ''}</span><button class="use" data-vid="${esc(x.rel)}">${cur ? '✓ Обрано' : 'Обрати'}</button></div>`; }).join('') || '<div class="empty1" style="padding:12px">Нічого не знайдено</div>';
}
/* ---------- відео ---------- */
function setVideo() {
  const it = S.items[sel]; const vb = $('vbox'); if (!vb || !it) return;
  const v = vidBy(it.video); if (!v) return;
  const pr = S.probe[it.video];
  if (pr && pr.dur) {  // вертикальне чи горизонтальне — з мініатюри
    const img = new Image(); img.onload = () => { if (img.width > img.height) vb.classList.add('wide'); }; if (pr.th) img.src = BASE + pr.th;
  }
  const c = vcache[it.video];
  if (c && c.u && c.play) showVideo(c.u, true);
}
function showVideo(u, auto) {
  const vb = $('vbox'); if (!vb) return;
  const ph = $('vph'); if (ph) ph.remove();
  let vid = vb.querySelector('video');
  if (!vid) { vid = document.createElement('video'); vid.controls = true; vid.playsInline = true; vb.appendChild(vid); }
  if (vid.getAttribute('src') !== BASE + u) vid.src = BASE + u;
  vid.dataset.rel = S.items[sel].video;
  vid.onplay = () => { au.pause(); try { W.__mlf && W.__mlf.au.pause(); } catch (e) {} };
  vid.onerror = () => { toast('Відео не відкривається тут. Спробуй відкрити папку й переглянути у звичайному плеєрі.', 'error'); };
  if (auto) vid.play().catch(() => {});
}
async function playVideo() {
  const it = S.items[sel]; if (!it || !it.video) return;
  const rel = it.video;
  const ph = $('vph'); if (ph) ph.innerHTML = '<div class="spin"></div><span>Готую перегляд…</span>';
  const r = await api('vplay', {rel});
  if (!r || !r.ok) { if ($('vph')) $('vph').innerHTML = '<span>Не вдалося відкрити відео</span>'; return; }
  vcache[rel] = {u: r.u, play: true};
  if (S.items[sel] && S.items[sel].video === rel) showVideo(r.u, true);
}
/* ---------- звук (прослуховування) ---------- */
function startAt(s) {
  const it = S.items[sel], pr = S.probe[it.video] || {}, vd = pr.dur || 15;
  const mode = it.snd ? it.snd.mode : sndMode;
  if (mode === 'start' || !s.d) return 0;
  return Math.max(0, Math.min(s.d * 0.33, s.d - vd - 1));
}
let fragEnd = 0;
function playUrl(u, kind) {
  if (!u) return;
  if (playing === u && !au.paused) { au.pause(); return; }
  try { W.__mlf && W.__mlf.au.pause(); } catch (e) {}
  document.querySelectorAll('video').forEach(v => v.pause());
  const s = (S.songs.find(x => x.u === u)) || (S.sounds.find(x => x.u === u)) || {};
  playing = u; au.src = BASE + u; fragEnd = 0;
  au.onloadedmetadata = () => {
    if (!s.d && isFinite(au.duration)) s.d = Math.round(au.duration);
    if (kind === 'snd') { const st0 = startAt(s); au.currentTime = st0; const pr = S.probe[S.items[sel].video] || {}; fragEnd = st0 + (pr.dur || 15); }
    au.play().catch(() => {});
  };
  au.load(); redrawPlay();
}
au.ontimeupdate = () => { if (fragEnd && au.currentTime >= fragEnd) { au.pause(); fragEnd = 0; } };
au.onplay = au.onpause = () => redrawPlay();
function redrawPlay() {
  document.querySelectorAll('[data-play]').forEach(b => { const on = b.dataset.play === playing && !au.paused; b.classList.toggle('on', on); b.innerHTML = on ? IC.pause : IC.play; });
}
/* ---------- події ---------- */
function bindTop() {
  if ($('inboxgo')) $('inboxgo').onclick = () => {
    const b = $('inboxgo');
    if (b.dataset.ask) { act('inbox', {}, true); return; }
    b.dataset.ask = 1; b.classList.add('acc'); b.textContent = 'Точно розкласти ' + S.counts.inbox + ' файл(ів) по video і music? Натисни ще раз';
    setTimeout(() => { if ($('inboxgo')) draw(); }, 4500);
  };
  document.querySelectorAll('[data-open]').forEach(b => b.onclick = async () => { const r = await api('open', {which: b.dataset.open}); if (r && !r.ok) toast('Відкрий папку вручну: ' + r.msg); });
  if ($('refresh')) $('refresh').onclick = () => act('refresh', {}, true);
}
let cntT = null;
function bind() {
  document.querySelectorAll('[data-per]').forEach(b => b.onclick = () => { pick = null; act('params', {set: {per: b.dataset.per}}); });
  $('modeb').onclick = e => { e.stopPropagation(); $('modedd').classList.toggle('open'); };
  document.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => act('params', {set: {mode: b.dataset.mode}}));
  const setCount = d => { const p = S.params; p.count = Math.max(1, Math.min(p.max, p.count + d)); draw(); clearTimeout(cntT); cntT = setTimeout(() => act('params', {set: {count: p.count}}), 450); };
  $('cm').onclick = () => setCount(-1); $('cp').onclick = () => setCount(1);
  $('start').onchange = e => act('params', {set: {start: e.target.value}});
  $('addt').onchange = e => { const t = e.target.value; if (t && t.length === 5) act('params', {set: {times: [...(S.params.times || []), t]}}); };
  document.querySelectorAll('[data-rmt]').forEach(b => b.onclick = () => act('params', {set: {times: S.params.times.filter(t => t !== b.dataset.rmt)}}));
  $('again').onclick = () => act('again'); if ($('again2')) $('again2').onclick = () => act('again');
  $('rows').onclick = e => {
    const sw = e.target.closest('[data-on]'); if (sw) { const i = +sw.dataset.on; S.items[i].on = !S.items[i].on; draw(); act('item', {i, set: {on: S.items[i].on}}); return; }
    const r = e.target.closest('.row'); if (!r) return; sel = +r.dataset.i; lset('sel', sel); pick = null; q = ''; au.pause(); draw();
  };
  $('allon').onclick = () => act('all', {on: true}); $('alloff').onclick = () => act('all', {on: false});
  $('addp').onclick = async () => { await act('add'); sel = S.items.length - 1; lset('sel', sel); draw(); const r = $('rows'); r.scrollTop = r.scrollHeight; };
  const det = $('detail');
  det.onclick = e => {
    const t = e.target;
    const sw = t.closest('[data-on]'); if (sw) { const i = +sw.dataset.on; S.items[i].on = !S.items[i].on; draw(); act('item', {i, set: {on: S.items[i].on}}); return; }
    if (t.closest('#vplay')) { playVideo(); return; }
    const pk = t.closest('[data-pick]'); if (pk) { const k = pk.dataset.pick, j = +(pk.dataset.j || 0);
      pick = (pick && pick.kind === k && pick.j === j) ? null : {kind: k, j}; q = ''; draw(); if ($('q')) $('q').focus(); return; }
    if (t.closest('#reroll')) { act('reroll', {i: sel}); return; }
    const pl = t.closest('[data-play]'); if (pl) { playUrl(pl.dataset.play, pl.dataset.k); return; }
    const ss = t.closest('[data-ss]'); if (ss) { sndSrc = ss.dataset.ss; lset('snd_src', sndSrc); draw(); return; }
    const sm = t.closest('[data-smode]'); if (sm) { sndMode = sm.dataset.smode; const it = S.items[sel];
      if (it.snd) { act('item', {i: sel, set: {snd: {key: it.snd.key, mode: sndMode}}}); } else draw(); return; }
    if (t.closest('#sndx')) { act('item', {i: sel, set: {snd: null}}); pick = null; return; }
    if (t.closest('#notime')) { act('item', {i: sel, set: {dt: null}}); return; }
    const vd = t.closest('[data-vid]'); if (vd) { pick = null; q = ''; act('item', {i: sel, set: {video: vd.dataset.vid}}); return; }
    const dl = t.closest('[data-del]'); if (dl) {
      if (dl.classList.contains('ask')) { au.pause(); act('delsound', {p: dl.dataset.del}); return; }
      document.querySelectorAll('.del.ask').forEach(x => { x.classList.remove('ask'); x.textContent = '🗑'; });
      dl.classList.add('ask'); dl.textContent = 'Видалити?';
      setTimeout(() => { if (dl.isConnected) { dl.classList.remove('ask'); dl.textContent = '🗑'; } }, 4000);
      return;
    }
    const u = t.closest('[data-use]'); if (u) {
      const k = u.dataset.k, i = +u.dataset.use, it = S.items[sel];
      if (k === 'song') { const pool = S.songs.filter(s => per() !== '8d' || !s.e8); act('item', {i: sel, set: {song: pool[i].rel, j: pick ? pick.j : 0}}); pick = null; }
      else if (k === 'd8') { const pool = S.songs.filter(s => s.e8); act('item', {i: sel, set: {d8: i < 0 ? '' : pool[i].rel}}); pick = null; }
      else if (k === 'snd') { const s = sndPool()[i];
        au.pause(); act('item', {i: sel, set: {snd: {key: s.key, mode: it.snd ? it.snd.mode : sndMode}}}); pick = null; }
      return;
    }
  };
  det.oninput = e => { if (e.target.id === 'q') { q = e.target.value; const p = $('pick');
    if (p && pick) p.innerHTML = pick.kind === 'video' ? vidRows() : pickRows(pick.kind, pick.j); } };
  det.onchange = e => {
    if (e.target.id === 'ddate' || e.target.id === 'dtime') {
      const d = $('ddate').value, t = $('dtime').value || '12:00';
      if (d) act('item', {i: sel, set: {dt: d + 'T' + t}});
    }
  };
  document.querySelectorAll('[data-tgt]').forEach(b => b.onclick = () => act('target', {target: b.dataset.tgt, push: S.push}));
  if ($('push')) $('push').onclick = () => act('target', {target: S.target, push: !S.push});
  $('create').onclick = () => { if (!$('create').disabled) act('create', {push: S.push}); };
  if ($('week')) $('week').onclick = () => {
    const b = $('week');
    if (b.dataset.ask) { act('week'); return; }
    b.dataset.ask = 1; b.classList.add('acc'); b.innerHTML = IC.bolt + 'Точно створити ' + S.week.n + ' пост(ів)? Натисни ще раз';
    setTimeout(() => { if ($('week')) draw(); }, 4000);
  };
}
document.addEventListener('click', e => { const dd = $('modedd'); if (dd && !dd.contains(e.target)) dd.classList.remove('open'); });
document.addEventListener('keydown', e => {
  if (!S || e.target.tagName === 'INPUT') return;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(0, Math.min(S.items.length - 1, sel + (e.key === 'ArrowDown' ? 1 : -1))); lset('sel', sel); pick = null; draw();
    const r = document.querySelector('.row.sel'); if (r) r.scrollIntoView({block: 'nearest'}); }
});
/* висота вікна — під екран: від верху вікна до низу екрана (з урахуванням масштабу програми) */
function fitFrame() {
  try {
    const fe = window.frameElement; if (!fe) return;
    const z = fe.getBoundingClientRect().height / Math.max(1, fe.offsetHeight) || 1;
    const narrow = window.innerWidth <= 760;
    let h;
    if (narrow) h = Math.max(600, $('app').scrollHeight + 8);
    else h = Math.max(560, Math.min(1400, (W.innerHeight - 28) / z));
    W.document.documentElement.style.setProperty('--mlf-fit-h', Math.round(h) + 'px');
  } catch (e) {}
}
W.addEventListener('resize', fitFrame); window.addEventListener('resize', fitFrame);
setInterval(fitFrame, 1500);
(async () => { const j = await api('state'); if (j && j.items) merge(j); else $('app').innerHTML = '<div class="void"><b>Не вдалося завантажити</b>Онови сторінку.</div>'; })();
</script></body></html>"""
