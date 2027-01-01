"""Narrow native daily-question editor API. No polling or media work until the page opens."""
import threading

import appsettings as A
import questions as Q
import settingsstudio as SS
import secretbox

_LOCK = threading.RLock()
_REVISIONS = {}  # per-field UI revision; prevents late background jobs overwriting newer edits
_COLORS = {"q_bg_color", "q_text_color", "q_accent"}
_ACTIONS = {"q_bg_load", "q_bg_clear", "q_arm", "q_now"}


def _values(s=None):
    s = A.load() if s is None else s
    keys = SS.question_keys() | {"q_channel_auto"}
    return {k: s[k] for k in keys}


def _state(schema=False):
    s = A.load()
    out = {"ok": True, "values": _values(s), "stats": Q.statistics(s,A.load_state().get("q_state",{}))}
    if schema:
        cards = []
        for i, card in enumerate(SS.question_cards(s)):
            if card["custom"] == "qnow":
                continue
            cards.append(dict(card, id="qgroup" + str(i)))
        out.update(cards=cards, defaults={k: A.DEFAULTS[k] for k in out["values"]},
                   extra={"pin": bool(s.get("pin_hash"))})
    return out


def _patch(data):
    patch = data.get("values")
    revision = data.get("revision")
    if not isinstance(patch, dict) or not isinstance(revision, int) or revision < 1:
        raise ValueError("Некоректні зміни налаштувань.")
    keys = SS.question_keys()
    if any(k not in keys for k in patch):
        raise ValueError("Це налаштування не належить конструктору.")
    with _LOCK, A._LOCK:
        changes = {k:v for k,v in patch.items() if revision > _REVISIONS.get(k,0)}
        for k,v in changes.items():
            if k in _COLORS and not A._HEX.fullmatch(str(v)):
                raise ValueError("Колір має бути у форматі #RRGGBB.")
        if changes:
            if "q_target" in changes and changes["q_target"] != A.load()["q_target"]:
                changes["q_channel_auto"] = False
            s = A.put(**changes)
            for k in changes:
                if k in keys:
                    _REVISIONS[k] = revision
        else:
            s = A.load()
    return {"ok":True,"values":_values(s),"stats":Q.statistics(s,A.load_state().get("q_state",{}))}


def handle(data):
    try:
        op = data.get("op")
        if op == "state":
            return _state(schema=True)
        if op == "patch":
            return _patch(data)
        if op == "stats":
            return {"ok":True,"stats":Q.statistics(A.load(),A.load_state().get("q_state",{}))}
        if op == "preview":
            # Snapshot as saved, no state/rotation consumption and no network send.
            s=A.load()
            r=Q.preview(s,data.get("text"),data.get("genre"),data.get("style_key"))
            r["stats"]=Q.statistics(s,A.load_state().get("q_state",{}))
            return r
        if op == "act" and data.get("a") in _ACTIONS:
            r = SS.action(data["a"], data)
            return dict(_state(), **r)
        return {"ok":False,"msg":"Невідома дія конструктора."}
    except Exception as exc:
        return {"ok":False,"msg":secretbox.mask(str(exc))[:400]}
