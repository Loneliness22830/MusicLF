"""Soft-relief theme: native QML, real layout, no external posts or network."""
import os,sys,time,tempfile,json
from pathlib import Path
os.environ.update(QT_QPA_PLATFORM="offscreen",QT_QUICK_BACKEND="software")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QUrl,QCoreApplication,QEvent,QPointF
from PySide6.QtQml import QQmlApplicationEngine,QQmlExpression
from PySide6.QtQuick import QQuickItem,QQuickWindow

def run(folder):
    src=Path(__file__).resolve().parents[1]/"src";native=src/"native"
    sys.path[:0]=[str(src),str(native)]
    os.environ["MLF_ACCOUNT_DIR"]=str(folder)
    import poster
    poster.BASE,poster.QUEUE,poster.DONE=folder,folder/"queue",folder/"done"
    import tgbot_lite
    tgbot_lite.install()
    import appsettings as A,looks,bridge,todaystudio,settingsstudio
    A.put(mode="dark",mode_follow=False,auto_mode=False,look="brut",start_page="today",ui_motion=False)
    assert settingsstudio.action("look",{"name":"clay"})["ok"]
    assert A.load()["look"]=="clay" and A.load()["mode"]=="light"
    assert looks.key(A.load())=="clay" and looks.tokens("clay",False)["deco"]=="clay"
    assert looks.tokens("clay",True)["deco"]=="clay"
    assert any(x["k"]=="clay" for x in looks.brief(False))
    # These are test fixture values, never displayed to the real user.
    now=int(time.time()*1000)
    week={"days":[{"name":name,"date":f"{i+1}.01","off":i>4,"done":3 if i==0 else 0,"posts":[]} for i,name in enumerate(["Сьогодні","Завтра","Неділя","Понеділок","Вівторок","Середа","Четвер"])],"empty":3,"no_time":0}
    st={"ok":True,"day":"П’ятниця, 1 січня","paused":False,"now":now,"done":3,"week":week,"next":None,
        "todo":[],"holidays":[],"marks":[],"job":None,"msg":None,
        "stock":{"total":8,"planned":4.3,"folders":3.7,"until":"09.01","tone":"good","w1":.3,"w2":.26},
        "channel":{"subs":1128,"delta":28,"pts":[1000,1044,1058,1100,1128],"posts":21},
        "system":[["Telegram","good","Активний"],["Модератор","good","Працює"],["Черга","good","Готова"]]}
    todaystudio.handle=lambda data:st
    original=bridge.info
    bridge.info=lambda:dict(original(),setup=False,news=[],start="today",memory=False,upd=None,chan="@MusicLF")
    bridge.rail=lambda:{"ok":True,"rows":[["Бот","Готовий","good"]],"paused":False,"events":[]}
    app=QApplication([]);br=bridge.Bridge();engine=QQmlApplicationEngine()
    warnings=[];engine.warnings.connect(lambda rs:warnings.extend(x.toString() for x in rs))
    engine.rootContext().setContextProperty("backend",br)
    engine.addImportPath(str(native));engine.load(QUrl.fromLocalFile(str(native/"Main.qml")))
    win=engine.rootObjects()[0];win.resize(1360,860);win.show();win.requestActivate()
    def js(code):
        exp=QQmlExpression(engine.contextForObject(win),win,code)
        val,_=exp.evaluate();assert not exp.hasError(),exp.error().toString();return val
    def visit(item,name):
        if item.objectName()==name:return item
        for child in item.childItems():
            result=visit(child,name)
            if result:return result
        return None
    def find(name):return visit(win.contentItem(),name)
    def until(cond):
        end=time.monotonic()+12
        while not cond():
            assert time.monotonic()<end,warnings
            app.processEvents();time.sleep(.01)
    def settle(sec=.15):
        end=time.monotonic()+sec
        while time.monotonic()<end:app.processEvents();time.sleep(.01)
    try:
        until(lambda:find("clayHero") and find("clayDashboardMetrics"))
        assert js("Theme.clay && Theme.clayWide && Theme.navLeft===222")
        settle()
        assert find("navigationRail").width()==210
        assert find("clayDashboardMetrics").isVisible() and find("clayRelief")
        win.grabWindow().save("/tmp/mlf-clay-today-light.png")
        win.resize(980,640);settle()
        assert js("Theme.clay && !Theme.clayWide && Theme.navLeft===84")
        win.grabWindow().save("/tmp/mlf-clay-small-light.png")
        js("App.go('questions')");until(lambda:find("questionStudioPage"))
        until(lambda:js("pages.item.current"))
        assert find("clayRelief")
        win.grabWindow().save("/tmp/mlf-clay-questions.png")
        js("App.go('settings')");until(lambda:find("nativeSettings"))
        until(lambda:js("pages.item.rows.length>0"))
        assert js("pages.item.live.looks.some(x=>x.k==='clay')")
        js('pages.item.open("look")');settle(.4)
        win.grabWindow().save("/tmp/mlf-clay-gallery.png")
        js("App.go('player')");until(lambda:js("App.page==='player' && pages.item.loaded"))
        win.grabWindow().save("/tmp/mlf-clay-player.png")
        A.put(mode="dark",mode_follow=False,auto_mode=False);br.relook();settle()
        assert js("Theme.clay && Theme.dark")
        js("App.go('today')");win.resize(1360,860)
        until(lambda:find("clayHero"));settle();win.grabWindow().save("/tmp/mlf-clay-today-dark.png")
        A.put(performance_profile="eco");br.relook();settle()
        assert js("Theme.clay && Theme.eco")
        A.put(lite_mode=True);br.relook();settle();assert js("Theme.clay && Theme.lite")
        A.put(look="brut",lite_mode=False);br.relook();settle()
        assert js("!Theme.clay && Theme.look==='brut' && Theme.navLeft===72")
        assert not find("clayHero") or not find("clayHero").isVisible()
        assert not warnings,warnings
        print("OK: selectable Clay, light/dark, wide/compact nav, dashboard, question studio, player, normal/eco/lite, existing theme preserved.")
    finally:
        br._pool.waitForDone(4000);engine.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-clay-") as t:run(Path(t))
