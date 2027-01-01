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
        assert kw["chat_id"] == group, kw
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
    assert not M.handle({})["items"]
    take(event(5,"https://spam.invalid"))
    take(event(6,"https://spam.invalid"))
    take(event(7,"https://spam.invalid"))
    assert len(M.handle({})["items"]) == 3 and not any(x[0]=="deleteMessage" for x in calls)
    ident=M.handle({})["items"][0]["id"]
    assert not M.handle({"op":"delete","id":ident})["ok"]
    assert M.handle({"op":"delete","confirmed":True,"id":ident})["ok"]
    assert not M.handle({"op":"delete","confirmed":True,"id":ident})["ok"]
    assert M.handle({"op":"settings","confirmed":True,"auto":True,"words":"образа","domains":"youtu.be"})["ok"]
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
        print("OK: separate bot, linked group, admin exclusion, filters, spam, confirmation, rules, native UI")
    finally:
        backend._pool.waitForDone(4000)
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-mod-") as folder:
        run(Path(folder))
