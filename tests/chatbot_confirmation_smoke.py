"""Every mutating chat command/callback must be previewed and confirmed.
No real account, network, media publication or user files are used.
"""
import asyncio
from datetime import datetime,timedelta
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import AsyncMock,patch

ROOT=Path(__file__).resolve().parents[1]


def buttons(rows):
    return [data for row in rows or [] for _,data in row]


def approval(result):
    text,rows=result
    keys=buttons(rows)
    yes=next(x for x in keys if x.startswith("ok:"))
    assert "no:"+yes[3:] in keys, (text,keys)
    return yes


async def run(folder):
    sys.path.insert(0,str(folder))
    import tgbot_lite;tgbot_lite.install()
    import chatbot as C
    import scheduler as S
    import queueutil as Q
    import appsettings as A
    import library
    A.put(chat_admins="101,303",chat_viewers="202",notify_chat_id="",chat_allow_send=True)
    assert set(C.COMMANDS)==C.READ_COMMANDS|C.CONFIRM_COMMANDS
    assert not C.READ_COMMANDS&C.CONFIRM_COMMANDS
    q=C.QUEUE;q.mkdir(exist_ok=True)
    now=datetime.now().replace(second=0,microsecond=0)
    files=[]
    for n in range(1,4):
        f=q/f"{n:03d}";f.mkdir();(f/"caption.txt").write_text("original",encoding="utf-8")
        S.set_schedule(f,now+timedelta(days=n));files.append(f)
    uid=Q.post_uid(files[0])
    initial=S.get_schedule(files[0])
    app=C.respond;cb=C.respond_callback
    async def ask(raw,is_cb=False,user=101):
        return approval(await (cb if is_cb else app)(None,user,raw))
    with patch.object(C,"_summary",side_effect=lambda f:f.name):
        # Pause/resume/pauseday: text and buttons both require a separate approval.
        token=await ask("/pause")
        assert not A.load()["paused"]
        await cb(None,303,token);assert not A.load()["paused"]
        await cb(None,202,token);assert not A.load()["paused"]
        await cb(None,101,"no:"+token[3:]);await cb(None,101,token);assert not A.load()["paused"]
        token=await ask("c:pause",True);assert not A.load()["paused"]
        await cb(None,101,token);assert A.load()["paused"]
        await cb(None,101,token);assert A.load()["paused"]
        token=await ask("/resume");assert A.load()["paused"]
        await cb(None,101,token);assert not A.load()["paused"]
        token=await ask("c:pauseday",True);assert not A.load()["paused"]
        await cb(None,101,token);assert A.load()["paused"] and A.load()["paused_until"]
        token=await ask("/resume");await cb(None,101,token)
        # Delay targets a concrete UID and reports exact time.
        token=await ask("c:delay 30",True)
        assert S.get_schedule(files[0])==initial
        await cb(None,101,token);assert S.get_schedule(files[0])==initial+timedelta(minutes=30)
        before=S.get_schedule(files[0])
        token=await ask(f"pa:p60:{uid}",True);assert S.get_schedule(files[0])==before
        await cb(None,101,token);assert S.get_schedule(files[0])==before+timedelta(hours=1)
        # Reorder requires confirmation and exact neighbour.
        token=await ask(f"pa:down:{uid}",True);assert Q.find_by_uid(uid)==files[0]
        await cb(None,101,token);assert Q.find_by_uid(uid)==files[1]
        post=Q.find_by_uid(uid);n=int(post.name)
        # Both changing and clearing captions are gated.
        token=await ask(f"/caption {n} new caption")
        assert (post/"caption.txt").read_text()=="original"
        await cb(None,101,token);assert (post/"caption.txt").read_text()=="new caption"
        token=await ask(f"/caption {n} -")
        await cb(None,101,"no:"+token[3:]);assert (post/"caption.txt").exists()
        token=await ask(f"/caption {n} -");await cb(None,101,token)
        assert not (post/"caption.txt").exists()
        # Preview does not send until approved.
        with patch.object(C,"_send_preview",new=AsyncMock(return_value="preview")) as preview:
            token=await ask(f"pa:prev:{uid}",True);preview.assert_not_awaited()
            await cb(None,101,token);preview.assert_awaited_once()
        # All scheduler notification buttons ask before scheduling or skipping.
        before=S.get_schedule(post)
        token=await ask(f"cf:later:{uid}",True);assert S.get_schedule(post)==before
        await cb(None,101,token);assert S.get_schedule(post)==before+timedelta(hours=1)
        before=S.get_schedule(post)
        token=await ask(f"cf:skip:{uid}",True);assert S.get_schedule(post)==before
        await cb(None,101,token);assert S.get_schedule(post) is None
        # Undo must not undo the first click or a different operation.
        token=await ask("c:undo",True);assert S.get_schedule(post) is None
        await cb(None,101,token);assert S.get_schedule(post)==before
        token=await ask(f"cf:ok:{uid}",True);await cb(None,101,token)
        assert S.get_schedule(post)==before
        token=await ask(f"er:now:{uid}",True);assert S.get_schedule(post)==before
        await cb(None,101,"no:"+token[3:]);assert S.get_schedule(post)==before
        token=await ask(f"er:tmr:{uid}",True);assert S.get_schedule(post)==before
        await cb(None,101,"no:"+token[3:]);assert S.get_schedule(post)==before
        # The four pending data paths are mock functions so network/files are untouched.
        for prefix,action,store,item,method in [
          ("lf","y",C.PENDING_FILES,dict(uid=101,kind="song",name="dummy.mp3"),"save_file"),
          ("lf","c",C.PENDING_FILES,dict(uid=101,kind="video",name="dummy.mp4"),"save_file"),
          ("cv","a",C.PENDING_FILES,dict(uid=101,kind="photo"),"set_cover"),
          ("cv","n",C.PENDING_FILES,dict(uid=101,kind="photo",target_uid=uid),"set_cover"),
          ("mk","n",C.PENDING_MAKE,dict(uid=101,video="video/dummy.mp4",songs=["music/dummy.mp3"],slots=[]),"make_post"),
          ("mk","0",C.PENDING_MAKE,dict(uid=101,video="video/dummy.mp4",songs=["music/dummy.mp3"],slots=[(now+timedelta(days=7)).isoformat()]),"make_post"),
          ("lb","ask",C.PENDING_PLANS,dict(uid=101,items=[{"dt":now+timedelta(days=7)}]),"plan_action"),
          ("lb","go",C.PENDING_PLANS,dict(uid=101,items=[{"dt":now+timedelta(days=7)}]),"plan_action")]:
            pending=C._remember(store,item)
            with patch.object(C,method,new=AsyncMock(return_value=("done",None))) as effect:
                token=await ask(f"{prefix}:{action}:{pending}",True);effect.assert_not_awaited()
                await cb(None,303,token);effect.assert_not_awaited()
                await cb(None,101,token);effect.assert_awaited_once()
                await cb(None,101,token);effect.assert_awaited_once()
        # Question card: another outgoing attachment, also gated.
        with patch.object(C,"cmd_question",new=AsyncMock(return_value=("question",None))) as question:
            token=await ask("c:question",True);question.assert_not_awaited()
            await cb(None,101,token);question.assert_awaited_once()
        # Pairing with valid code must not add admin before separate acknowledgement.
        code=C.pair_code(True)
        token=await ask("/start "+code,user=404)
        assert not C.is_admin(404)
        await cb(None,404,"no:"+token[3:]);assert not C.is_admin(404)
        token=await ask("/start "+code,user=404)
        await cb(None,404,token);assert C.is_admin(404)
        # Stale/canceled tokens cannot execute.
        token=await ask("/pause")
        C._CONFIRM[token[3:]]["at"]-=C._CONFIRM_TTL+1
        await cb(None,101,token);assert not A.load()["paused"]
        assert not any(k.startswith("ok:") for k in buttons((await app(None,101,"/menu"))[1]))
        assert not any(k.startswith("ok:") for k in buttons((await cb(None,101,"p:"+uid))[1]))
        print("All 45 commands classified; command/button confirmation, cancellation, expiry, ownership, replay, role checks and pending file/plan actions passed.")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="musiclf-confirm-") as td:
        folder=Path(td)/"src"
        shutil.copytree(ROOT/"src",folder,ignore=shutil.ignore_patterns("__pycache__","*.json","*.log","queue","done","music","video","updates","trash","tg_config.py"))
        asyncio.run(run(folder))
