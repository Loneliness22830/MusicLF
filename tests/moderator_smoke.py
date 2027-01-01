"""Isolated API simulation and real QML window. Never calls Telegram."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def run(folder):
    src = Path(__file__).resolve().parents[1] / "src"
    native = src / "native"
    sys.path[:0] = [str(native), str(src)]
    os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software", MLF_ACCOUNT_DIR=str(folder))
    import poster
    poster.BASE, poster.QUEUE, poster.DONE = folder, folder / "queue", folder / "done"
    import tgbot_lite
    tgbot_lite.install()
    import moderator as M
    import appsettings
    import bridge
    calls = []
    channel, group, bot, member, admin = -1001111111111, -1002222222222, 321123321, 11, 12
    token = str(bot) + ":" + "A" * 35
    primary = "123456789:" + "B" * 35
    M.botconfig.token = lambda: primary
    M.botconfig.channel = lambda: "@example"
    def fake(t, method, **kw):
        assert t == token
        calls.append((method, kw))
        if method == "getWebhookInfo":
            return {"url": ""}
        if method == "getMe":
            return {"is_bot": True, "id": bot, "username": "mod_test_bot"}
        if method == "getChat":
            if kw["chat_id"] == "@example":
                return {"type": "channel", "id": channel, "linked_chat_id": group}
            assert kw["chat_id"] == group
            return {"type": "supergroup", "id": group, "linked_chat_id": channel, "title": "Comments"}
        if method == "getChatMember":
            assert kw["chat_id"] == group
            if kw["user_id"] in (bot, admin):
                return {"status": "administrator", "can_delete_messages": True, "can_restrict_members": True}
            return {"status": "member"}
        assert kw["chat_id"] == group or (method == "sendMessage" and kw["chat_id"] in (admin,member)), kw
        return True
    M.api = fake
    starts=[]
    M.start_background=lambda: starts.append(True)
    assert not M.handle({"op":"connect","confirmed":True,"token":primary})["ok"]
    assert not M.handle({"op":"connect","confirmed":True,"token":token,"group":"-1003333333333"})["ok"]
    assert not M.handle({"op":"connect","token":token})["ok"]
    r = M.handle({"op":"connect","confirmed":True,"token":token})
    assert r["configured"] and not r["enabled"] and not r["auto"] and token not in json.dumps(r)
    assert M.handle({"op":"enable","confirmed":True})["enabled"] and starts
    assert M.handle({"op":"diagnose"})["diagnosis"].endswith("Webhook відсутній.")
    def event(i, text, uid=member, chat=group, **extra):
        d = {"chat":{"id":chat}, "from":{"id":uid,"first_name":"Tester"}, "message_id":i, "text":text,
             "date":int(time.time())}
        d.update(extra)
        return {"update_id":i,"message":d}
    def take(upd):
        d=M.store();M._process(M.config(),upd,d);M._save_store(d)
    take(event(1,"https://spam.invalid",chat=-1003333333333))
    take(event(2,"https://spam.invalid",is_automatic_forward=True))
    take(event(3,"https://spam.invalid",uid=admin))
    take(event(4,"https://youtu.be/example"))
    assert not [x for x in M.handle({})["items"] if x.get("kind") != "audit"]
    take(event(5,"https://spam.invalid"))
    take(event(6,"https://spam.invalid"))
    take(event(7,"https://spam.invalid"))
    assert len([x for x in M.handle({})["items"] if x.get("kind") != "audit"]) == 3 and not any(x[0]=="deleteMessage" for x in calls)
    ident=M.handle({})["items"][0]["id"]
    assert not M.handle({"op":"delete","id":ident})["ok"]
    assert M.handle({"op":"delete","confirmed":True,"id":ident})["ok"]
    assert not M.handle({"op":"delete","confirmed":True,"id":ident})["ok"]
    assert M.handle({"op":"settings","confirmed":True,"auto":True,"auto_warn":False,"words":"образа","domains":"youtu.be"})["ok"]
    take(event(8,"https://spam2.invalid"))
    take(event(9,"https://spam2.invalid"))
    take(event(10,"https://spam2.invalid"))
    assert M.handle({})["items"][0]["status"] == "auto_deleted"
    take(event(11,"образа"))
    assert M.handle({})["items"][0]["status"] == "pending"
    assert M.handle({"op":"settings","confirmed":True,"auto":False,"words":"образа","domains":"youtu.be"})["ok"]
    take(event(12,"/rules"))
    assert calls[-1][0] == "sendMessage"
    take(event(13,"/rules"))
    assert sum(x[0]=="sendMessage" for x in calls)==1
    take(event(14,"/ping@mod_test_bot",sender_chat={"id":channel}, **{"from":{"id":999,"is_bot":True}}))
    assert calls[-1][0]=="sendMessage" and "працює" in calls[-1][1]["text"]
    assert M.handle({})["received"] >= 1
    assert not M.handle({"op":"test"})["ok"]
    assert M.handle({"op":"test","confirmed":True})["ok"]
    assert "тест підключення" in calls[-1][1]["text"]
    assert M.handle({})["sent"]
    # Rules are returned only for a direct request, never with a warning.
    sent_count = sum(x[0]=="sendMessage" for x in calls)
    take(event(15,"I know the rules and I like this track"))
    take(event(16,"правила чату важливі"))
    assert sum(x[0]=="sendMessage" for x in calls)==sent_count
    take(event(17,"правила чату?",uid=21))
    assert calls[-1][0]=="sendMessage" and M.RULES in calls[-1][1]["text"]
    assert M._command("rules", "mod_test_bot") == "rules"
    assert M._command("дай правила чату", "mod_test_bot") == "rules"
    assert M._command("this is about rules", "mod_test_bot") == ""
    assert M.handle({"op":"settings","confirmed":True,"auto":False,"auto_warn":True,"words":"образа","domains":"youtu.be","mute_minutes":15})["ok"]
    before=sum(x[0]=="restrictChatMember" for x in calls)
    take(event(20,"образа"))
    assert M.handle({})["strikes"][0]["count"]==1
    assert M.RULES not in calls[-1][1]["text"] and "1/3" in calls[-1][1]["text"]
    take(event(20,"образа"))  # duplicate does not count
    assert M.handle({})["strikes"][0]["count"]==1
    take(event(21,"образа",uid=admin))
    assert M.handle({})["strikes"][0]["count"]==1
    take(event(22,"образа"))
    assert M.handle({})["strikes"][0]["count"]==2
    assert M.RULES not in calls[-1][1]["text"] and "2/3" in calls[-1][1]["text"]
    take(event(23,"образа"))
    assert sum(x[0]=="restrictChatMember" for x in calls)==before+1
    mute=[x[1] for x in calls if x[0]=="restrictChatMember"][-1]
    assert 898 <= mute["until_date"] - int(time.time()) <= 900
    assert not M.handle({})["strikes"]
    e=M.handle({})["items"][0]
    assert e["status"]=="auto_muted" and e["warning_count"]==3 and e["mute_minutes"]==15
    assert any(x["action"]=="Автопопередження" and x["ok"] for x in e["actions"])
    assert any(x["action"]=="Автоматичний мут" and x["ok"] for x in e["actions"])
    assert M.handle({"op":"settings","confirmed":True,"auto":False,"auto_warn":True,"words":"образа","domains":"youtu.be","mute_minutes":25})["ok"]
    for i in (24,25,26): take(event(i,"образа",uid=member))
    assert 1498 <= [x[1] for x in calls if x[0]=="restrictChatMember"][-1]["until_date"] - int(time.time()) <= 1500
    # Pairing requires code, private chat AND Telegram admin role.
    def dm(i,uid,text):
        u=event(i,text,uid=uid,chat=uid);u["message"]["chat"]["type"]="private";return u
    before=len(calls)
    take(dm(30,member,"/journal"))
    assert len(calls)==before
    assert not M.handle({"op":"pair"})["ok"]
    pair=M.handle({"op":"pair","confirmed":True})["pair_code"]
    assert pair.startswith("mod_")
    take(dm(31,member,"/start "+pair))
    assert M.handle({})["private_count"]==0
    take(event(32,"/start "+pair,uid=admin))
    assert M.handle({})["private_count"]==0 and not M.handle({})["pair_code"]
    pair=M.handle({"op":"pair","confirmed":True})["pair_code"]
    take(dm(33,admin,"/start "+pair))
    assert M.handle({})["private_count"]==1 and not M.handle({})["pair_code"]
    assert pair not in M.HISTORY.read_text() and pair not in M.CONFIG.read_text()
    take(dm(34,admin,"/journal"))
    assert calls[-1][1]["chat_id"]==admin and "Останні дії" in calls[-1][1]["text"]
    take(dm(35,admin,"/settings"))
    assert "25 хв" in calls[-1][1]["text"]
    assert M.handle({"op":"revoke","confirmed":True})["private_count"]==0
    before=len(calls);take(dm(36,admin,"/journal"));assert len(calls)==before
    # Failed mute retains the warning count and displays the failure rather than claiming success.
    from tgbot_lite import TelegramForbiddenError
    def fail_mute(t, method, **kw):
        if method == "restrictChatMember":
            raise TelegramForbiddenError("Forbidden")
        return fake(t,method,**kw)
    M.api=fail_mute
    for i in (37,38,39): take(event(i,"образа"))
    M.api=fake
    assert M.handle({})["items"][0]["status"]=="mute_failed"
    assert M.handle({})["strikes"][0]["count"]==3
    assert not M.handle({"op":"clear_strike","uid":member})["ok"]
    assert M.handle({"op":"clear_strike","confirmed":True,"uid":member})["strikes"]==[]
    # Local journal remains available after JSON reload; no rule link in automatic warnings.
    assert all(M.RULES not in x[1].get("text","") for x in calls if x[0]=="sendMessage" and "Попередження " in x[1].get("text",""))
    # Справжній цикл long polling: лише дозволені update типи, offset переживає перезапуск.
    polls = []
    def polling(t, method, **kw):
        if method != "getUpdates":
            return fake(t, method, **kw)
        polls.append(kw)
        if len(polls) == 2:
            raise SystemExit
        return [event(100, "https://spam.invalid"), event(101, "https://spam.invalid", chat=-1003333333333)]
    M.api = polling
    try:
        M._loop()
    except SystemExit:
        pass
    finally:
        M.api = fake
    assert polls[0]["allowed_updates"] == ["message", "edited_message"] and polls[0]["timeout"] == 10
    assert polls[1]["offset"] == 102
    assert M.store()["offsets"][M._key(M.config())] == 102

    app = QApplication([])
    appsettings.put(start_page="moderator", ui_motion=False, pin_hash="", mode_follow=False)
    original = bridge.info()
    bridge.info = lambda: dict(original, setup=False, news=[], start="moderator", memory=False, upd=None)
    bridge.rail = lambda: {"ok": False}
    backend = bridge.Bridge()
    engine = QQmlApplicationEngine()
    warnings = []
    engine.warnings.connect(lambda messages: warnings.extend(m.toString() for m in messages))
    engine.rootContext().setContextProperty("backend", backend)
    engine.addImportPath(str(native))
    engine.load(QUrl.fromLocalFile(str(native/"Main.qml")))
    win = engine.rootObjects()[0]
    win.resize(980,640);win.show();win.requestActivate()
    def until(fn):
        deadline=time.monotonic()+10
        while not fn():
            assert time.monotonic()<deadline,warnings
            app.processEvents();time.sleep(.01)
    def find(n):
        return win.findChild(QQuickItem,n)
    def click(n):
        b=find(n);assert b and b.isVisible() and b.isEnabled(),n
        QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,b.mapToScene(QPointF(b.width()/2,b.height()/2)).toPoint())
        app.processEvents()
    try:
        until(lambda:find("moderatorPage") and find("moderatorPage").property("loaded"))
        page=find("moderatorPage")
        page.setProperty("filt","pending")
        page.setProperty("selected",next(x["id"] for x in M.handle({})["items"] if x["status"] in M.REVIEW))
        app.processEvents()
        pending=M.handle({})["pending"]
        click("modDismiss")
        assert find("modConfirm").isVisible() and M.handle({})["pending"]==pending
        click("modCancel")
        assert M.handle({})["pending"]==pending
        click("modDismiss");click("modConfirm")
        until(lambda:not page.property("busy"))
        assert M.handle({})["pending"]==pending-1
        click("modToggle");click("modConfirm")
        until(lambda:not page.property("busy"))
        assert not M.handle({})["enabled"] and not M.handle({})["auto"]
        assert not warnings,warnings
        print("OK: direct rules, three warnings, configurable mute, failures, private pairing/revocation, audit, linked group, native UI")
    finally:
        backend._pool.waitForDone(4000)
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-mod-") as folder:
        run(Path(folder))
