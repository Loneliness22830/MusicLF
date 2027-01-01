"""Exercise the Telegram command router with a disposable local queue; never connects to Telegram."""
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def callbacks(rows):
    return [data for row in rows or [] for _, data in row]


async def run(folder):
    sys.path.insert(0,str(folder))
    import tgbot_lite
    tgbot_lite.install()
    import chatbot as C
    import scheduler as S
    import appsettings as A
    import queueutil as Q
    import stats
    import botconfig
    import tg_schedule

    A.put(chat_admins="101,303",chat_viewers="202",notify_chat_id="",chat_allow_send=True)
    q = C.QUEUE
    q.mkdir(exist_ok=True)
    base = datetime.now().replace(second=0,microsecond=0)
    posts = []
    for k in range(1,12):
        p = q / f"{k:03d}"
        p.mkdir()
        (p/"caption.txt").write_text(f"fixture {k}",encoding="utf-8")
        posts.append(p)
        if k != 2:
            S.set_schedule(p,base + timedelta(minutes=-30 if k == 1 else 120+10*k))
    uid = Q.post_uid(posts[0])
    Q.set_target(posts[0],"test")
    cloud = folder/"fake_cloud"; cloud.mkdir()
    events = [(cloud,base+timedelta(days=1),[1])]
    published = [{"folder":cloud,"dt":base-timedelta(days=1),"via":"test"}]
    app = C.respond
    cb = C.respond_callback
    with patch.object(C,"_summary",side_effect=lambda f:f.name), \
         patch.object(tg_schedule,"list_scheduled",return_value=events), \
         patch.object(stats,"published_posts",return_value=published), \
         patch.object(botconfig,"is_configured",return_value=False):
        assert len(C.COMMANDS)>=45
        assert set(c for c,_ in C.COMMAND_MENU).issubset(C.COMMANDS)
        assert len({c for c,_ in C.COMMAND_MENU})==len(C.COMMAND_MENU)
        # No network, no bot account necessary. Verify every menu submenu.
        for who in (101,202):
            for group in ["","queue","calendar","stats","library","system","misc"]:
                text,rows = await app(None,who,"/menu "+group)
                assert text and all(len(x.encode())<=64 for x in callbacks(rows))
                if who==202:
                    assert all(x.startswith("p:") or x.split()[0][2:] in C.VIEW_ONLY_CMDS for x in callbacks(rows))
            _,rows=await app(None,who,"/help")
            assert rows
        text,rows=await app(None,202,"/queue due")
        assert "001" in text and "002" not in text
        assert f"p:{uid}" in callbacks(rows)
        text,rows=await cb(None,202,"p:"+uid)
        assert "Пост №001" in text and not any(x.startswith(("pa:","ok:")) for x in callbacks(rows))
        assert "Лише" in (await cb(None,202,"pa:del:"+uid))[0] or "перегляду" in (await cb(None,202,"pa:del:"+uid))[0]
        assert (await cb(None,999,"p:"+uid)) is None
        assert "002" in (await app(None,101,"/unscheduled"))[0]
        assert "сторінка" in (await app(None,101,"/queue 2"))[0].lower()
        assert "Telegram: 1" in (await app(None,101,"/tomorrow"))[0]
        assert "fake_cloud" in (await app(None,101,"/cloud"))[0]
        assert "fake_cloud" in (await app(None,202,"/recent"))[0]
        assert "Захист від сну" in (await app(None,101,"/health"))[0]
        # Scheduling requires the same user, stable UID, a fresh single-use token.
        chosen=base+timedelta(days=2)
        text,rows=await app(None,101,f"/schedule 2 {chosen:%Y-%m-%d %H:%M}")
        token=next(x for x in callbacks(rows) if x.startswith("ok:"))
        assert S.get_schedule(posts[1]) is None
        await cb(None,303,token)
        assert S.get_schedule(posts[1]) is None
        await cb(None,202,token)
        assert S.get_schedule(posts[1]) is None
        text,_=await cb(None,101,token)
        assert "Час призначено" in text and S.get_schedule(posts[1])==chosen
        assert "застаріло" in (await cb(None,101,token))[0]
        # Reject a stale time confirmation rather than overwriting another change.
        t2=base+timedelta(days=3)
        _,rows=await app(None,101,f"/schedule 2 {t2:%Y-%m-%d %H:%M}")
        token=next(x for x in callbacks(rows) if x.startswith("ok:"))
        S.set_schedule(posts[1],chosen+timedelta(hours=1))
        assert "змінилась" in (await cb(None,101,token))[0]
        # Natural language scheduling also asks before changing state.
        before=S.get_schedule(posts[1])
        with patch.object(C,"_nl_plan",return_value={"post":2,"when":base+timedelta(days=6)}):
            _,rows=await app(None,101,"пост 2 на наступний тиждень")
        assert any(x.startswith("ok:") for x in callbacks(rows)) and S.get_schedule(posts[1])==before
        # A post with a changed channel or UID is never claimed or sent.
        try:
            S.send_folder(posts[0],expected_uid="not-the-post")
            raise AssertionError("Wrong UID accepted")
        except S.SendError:
            pass
        try:
            S.send_folder(posts[0],expected_uid=uid,expected_target="main")
            raise AssertionError("Wrong channel accepted")
        except S.SendError:
            pass
        _,rows=await app(None,101,"/send")
        token=next(x for x in callbacks(rows) if x.startswith("ok:"))
        sent=[]
        def send(f, **kw):
            sent.append((f,kw))
        with patch.object(S,"send_folder",side_effect=send):
            await cb(None,303,token)
            assert not sent
            await cb(None,101,token)
            assert len(sent)==1 and sent[0][1]=={"expected_uid":uid,"expected_target":"test"}
            await cb(None,101,token)
            await cb(None,101,"x:send:"+uid)
            assert len(sent)==1
        # Prevent stale full-queue shifts.
        _,rows=await app(None,101,"/shift 15")
        token=next(x for x in callbacks(rows) if x.startswith("ok:"))
        S.set_schedule(posts[-1],base+timedelta(days=5))
        assert "змінилася" in (await cb(None,101,token))[0]
        # Confirmation cannot be reused to delete a different numbered post.
        _,rows=await cb(None,101,"pa:del:"+uid)
        token=next(x for x in callbacks(rows) if x.startswith("ok:"))
        assert posts[0].exists()
        await cb(None,303,token)
        assert posts[0].exists()
        # No live deletion is necessary for this test.
        assert "Стара кнопка" in (await cb(None,101,"pa:delok:"+uid))[0]
        assert posts[0].exists()
        # Test the actual Telegram adapter through fake Bot API objects.
        import aiogram
        from types import SimpleNamespace as NS
        delivered = []
        class FakeBot:
            def __init__(self, token):
                self.session = NS(close=self.close)
            async def close(self): pass
            async def get_me(self): return NS(username="mock_musiclf")
            async def set_my_commands(self,commands):
                assert len(commands) >= 40
                assert all(len(c["description"]) <= 256 for c in commands)
            async def send_chat_action(self,*args,**kw): pass
        class Msg:
            def __init__(self,who,chat_type,text):
                self.from_user = NS(id=who)
                self.chat = NS(id=who,type=chat_type)
                self.text,self.caption,self.voice = text,None,None
                self.video = self.audio = self.document = self.photo = None
            async def answer(self,text,**kw):
                delivered.append((self.chat.type,self.from_user.id,text,kw))
            async def edit_text(self,text,**kw):
                await self.answer(text,**kw)
        class CB:
            def __init__(self,who,chat_type,data):
                self.from_user=NS(id=who)
                self.message=Msg(who,chat_type,None)
                self.data=data
            async def answer(self): pass
        class FakeDP:
            def __init__(self): self.handlers={}
            def _add(self,name):
                def wrap(fn):
                    self.handlers[name]=fn
                    return fn
                return wrap
            def message(self): return self._add("message")
            def callback_query(self): return self._add("callback_query")
            def chat_member(self): return self._add("chat_member")
            async def stop_polling(self): pass
            async def start_polling(self,bot,**kw):
                assert set(kw["allowed_updates"]) == {"message","callback_query","chat_member"}
                await self.handlers["message"](Msg(101,"private","/menu"))
                await self.handlers["callback_query"](CB(101,"private","c:menu calendar"))
                await self.handlers["callback_query"](CB(202,"private","c:queue due"))
                await self.handlers["callback_query"](CB(101,"group","c:pause"))
                await self.handlers["message"](Msg(101,"group","/send"))
        with patch.object(aiogram,"Bot",FakeBot),patch.object(aiogram,"Dispatcher",FakeDP),patch.object(C,"_config_key",return_value=("mock",True)):
            await C._session("mock")
        assert len(delivered)==3,delivered
        assert all(x[0]=="private" for x in delivered)
        assert not A.load()["paused"]
        assert "Керування" in delivered[0][2] and "Розклад" in delivered[1][2]
        assert all(len(button["callback_data"].encode()) <= 64
                   for _,_,_,kw in delivered for row in kw["reply_markup"]["inline_keyboard"] for button in row)
        print("Bot smoke: grouped menus, reader permissions, queue filters, calendar, cloud, archive, diagnostics, one-time schedule/send/delete confirmation and race guards passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="musiclf-bot-") as td:
        folder=Path(td)/"src"
        shutil.copytree(ROOT/"src",folder,ignore=shutil.ignore_patterns("__pycache__","*.json","*.log","queue","done","music","video","updates","trash","tg_config.py"))
        asyncio.run(run(folder))
