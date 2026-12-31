# -*- coding: utf-8 -*-
r"""
DZMM 角色卡导出器 —— 图形界面版

    python app.py

做三件事:
    1. 内嵌 dzmm.ai（真实 WebView2 内核，搜索/切页签/翻页/登录 都照常可用）
    2. 鼠标悬停任意角色图 -> 出现「导出角色卡」按钮；点它就生成酒馆 v2 卡 PNG 存到本地
       Alt/⌘+点击图片 也直接导出；面板里还能开「直接点图片即导出」
    3. 右下角悬浮面板：改保存目录、写开场白、覆盖开关、导出当前页角色、查看日志

本文件依赖同目录的 dzmm_export.py（取数 / 组装 chara_card_v2 / 写 PNG）。
"""
import json
import os
import re
import subprocess
import sys
import threading
import traceback

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

try:
    import webview
except ImportError:
    print("缺少 pywebview，请先执行:  python -m pip install pywebview")
    raise

import dzmm_export as core   # noqa: E402

CONFIG_PATH = os.path.join(APP_DIR, "config.json")
INJECT_PATH = os.path.join(APP_DIR, "inject.js")
WEBVIEW_DATA = os.path.join(APP_DIR, "webview_data")
HOME_URL = "https://www.dzmm.ai/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0")

# Windows 用 WebView2(Edge)；macOS 用系统 WebKit；Linux 交给 pywebview 自己挑 gtk/qt
GUI_BY_PLATFORM = {"win32": "edgechromium", "darwin": "cocoa"}

DEFAULT_OUT = os.path.join(os.path.expanduser("~"), "Downloads", "DZMM角色卡")


def load_config():
    cfg = {"outdir": DEFAULT_OUT, "click_mode": True, "overwrite": False, "opener": "",
           "write_json": False, "long_reply": True, "proxy": "", "full_fields": True}
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def pick_window_size():
    """给一个肯定落在屏幕可视区里的 窗口尺寸 + 位置（pywebview 自己的居中在 200% 缩放下会跑到屏幕外）。"""
    sw, sh = 1440, 900
    try:
        import tkinter
        r = tkinter.Tk()
        r.withdraw()
        sw, sh = r.winfo_screenwidth(), r.winfo_screenheight()
        r.destroy()
    except Exception:
        pass
    w = max(980, min(1500, sw - 100))
    h = max(660, min(940, sh - 160))     # 留出任务栏 + 标题栏
    return w, h, 24, 24


class Api:
    def __init__(self):
        self.cfg = load_config()
        core.set_default_proxy(self.cfg.get("proxy", ""))
        self._window = None      # 名字必须以下划线开头：pywebview 会反射 js_api，碰到 Window 对象会无限递归
        self.lock = threading.Lock()
        self.busy = set()
        os.makedirs(self.cfg["outdir"], exist_ok=True)

    # ---------------- 状态 ----------------
    def get_state(self):
        return {
            "outdir": self.cfg["outdir"],
            "click_mode": bool(self.cfg["click_mode"]),
            "overwrite": bool(self.cfg["overwrite"]),
            "opener": self.cfg.get("opener", ""),
            "long_reply": bool(self.cfg.get("long_reply", True)),
            "proxy": self.cfg.get("proxy", ""),
            "full_fields": bool(self.cfg.get("full_fields", True)),
        }

    def set_click_mode(self, on):
        self.cfg["click_mode"] = bool(on)
        save_config(self.cfg)
        return {"ok": True}

    def set_opener(self, text):
        """只保存用户在输入框里手动指定的开场白覆盖；自动抓到的开场白绝不写进这里。"""
        self.cfg["opener"] = str(text or "")
        save_config(self.cfg)
        return {"ok": True}

    def set_full_fields(self, on):
        self.cfg["full_fields"] = bool(on)
        save_config(self.cfg)
        return {"ok": True, "full_fields": self.cfg["full_fields"]}

    # ---------------- 网络与代理 ----------------
    def set_proxy(self, proxy):
        p = str(proxy or "").strip()
        if any(ch in p for ch in ("\r", "\n", "\t", " ")):
            return {"ok": False, "error": "代理设置里不能有空格或换行，正确示例：127.0.0.1:7890"}
        p = core._normalize_proxy(p)
        self.cfg["proxy"] = p
        save_config(self.cfg)
        core.set_default_proxy(p)
        return {"ok": True, "proxy": p}

    def test_network(self):
        try:
            return core.diagnose_network()
        except Exception as e:
            return {"ok": False, "results": [], "advice": "测试网络时出错：%s" % e}

    # ---------------- 目录 ----------------
    def choose_dir(self):
        try:
            fd = getattr(webview, "FileDialog", None)
            kind = fd.FOLDER if fd else 20          # 20 == FileDialog.FOLDER
            res = self._window.create_file_dialog(kind, directory=self.cfg["outdir"])
            if not res:
                return {"ok": False}
            path = res[0] if isinstance(res, (list, tuple)) else res
            self.cfg["outdir"] = str(path)
            save_config(self.cfg)
            os.makedirs(self.cfg["outdir"], exist_ok=True)
            return {"ok": True, "outdir": self.cfg["outdir"]}
        except Exception as e:
            return {"ok": False, "error": "无法打开目录选择器：%s（可手动改 config.json 里的 outdir）" % e}

    def open_outdir(self):
        """在系统文件管理器里打开导出目录（跨平台）。"""
        try:
            os.makedirs(self.cfg["outdir"], exist_ok=True)
            p = self.cfg["outdir"]
            if sys.platform.startswith("win"):
                os.startfile(p)                       # noqa: S606
            elif sys.platform == "darwin":
                subprocess.Popen(["open", p])
            else:
                subprocess.Popen(["xdg-open", p])
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ---------------- 对话分享 ----------------
    def get_checkpoints(self, card_id):
        """取这张卡的「对话分享」列表，返回 shareCode 给前端去 iframe 里挖开场白。"""
        m = re.search(r"(\d{3,})", str(card_id))
        if not m:
            return {"ok": False, "codes": [], "error": "无效的角色 id"}
        try:
            opening, need = core.opening_probe(int(m.group(1)))
            reason = None if (opening or need) else "no-checkpoint-opening"
            return {"ok": True, "opening": opening, "codes": need[:4], "reason": reason}
        except Exception as e:
            msg = str(e) if isinstance(e, RuntimeError) else "%s: %s" % (type(e).__name__, e)
            return {"ok": False, "opening": None, "codes": [], "error": msg}

    def get_long_reply_text(self):
        """给面板上的「复制要求文本」用：可以直接粘到酒馆的全局后历史指令/预设里。"""
        return {"ok": True, "text": core.LONG_REPLY_PHI}

    # ---------------- 导出 ----------------
    def export_card(self, card_id, opener="", overwrite=False, json_only=False, long_reply=True,
                    raw_candidates=None, crack_text="", qa_json=""):
        m = re.search(r"(\d{3,})", str(card_id))
        if not m:
            return {"ok": False, "error": "无效的角色 id：%s" % card_id}
        cid = int(m.group(1))

        with self.lock:
            if cid in self.busy:
                return {"ok": False, "error": "这个角色正在导出中"}
            self.busy.add(cid)
        try:
            opener = (opener or "").replace("\r\n", "\n").strip() or None
            try:
                extra_fields, extra_labels = core.extract_card_extra_fields(raw_candidates)
            except Exception:
                extra_fields, extra_labels = {}, []
            # 逆向破解：页内会话注入取回的模型背诵文本，解析回缺失的设定字段
            if crack_text:
                try:
                    cracked = core._parse_crack_dump(str(crack_text), "")
                    for k, v in cracked.items():
                        if v and not extra_fields.get(k):
                            extra_fields[k] = v
                    if cracked:
                        extra_labels = [cn for key, cn in core.EXTRA_FIELD_LABELS if extra_fields.get(key)]
                except Exception:
                    pass
            # 角色内问答还原：无状态模板卡的兜底通道，页内逐条问答取回的回答拼成字段
            if qa_json:
                try:
                    qa = json.loads(str(qa_json))
                    if isinstance(qa, dict):
                        if qa.get("personality") and not extra_fields.get("personality"):
                            extra_fields["personality"] = str(qa["personality"])
                        if qa.get("scenario") and not extra_fields.get("scenario"):
                            extra_fields["scenario"] = str(qa["scenario"])
                        if qa.get("world") and not extra_fields.get("character_book"):
                            extra_fields["character_book"] = {
                                "name": "",
                                "entries": [{"comment": "世界资料（角色问答还原）",
                                             "content": str(qa["world"]),
                                             "keys": [], "constant": True, "enabled": True}],
                            }
                        _qa_labels = (("personality", "性格"), ("scenario", "场景"),
                                      ("rules", "规矩忌讳"), ("world", "世界背景"))
                        combined = "\n\n".join("【%s】\n%s" % (cn, qa[k])
                                               for k, cn in _qa_labels if qa.get(k))
                        if combined and not extra_fields.get("system_prompt"):
                            extra_fields["system_prompt"] = combined
                        if any(extra_fields.get(k) for k in
                               ("personality", "scenario", "system_prompt", "character_book")):
                            extra_labels = [cn for key, cn in core.EXTRA_FIELD_LABELS
                                            if extra_fields.get(key)]
                except Exception:
                    pass
            outdir = self.cfg["outdir"]
            os.makedirs(outdir, exist_ok=True)
            # 接口有返回但一个完整设定字段都没解析出来时，把原始候选存盘，便于排查站方接口改动
            debug_file = None
            if raw_candidates and not any(extra_fields.get(k) for k in
                                          ("personality", "scenario", "system_prompt", "character_book")):
                try:
                    dbg_dir = os.path.join(outdir, "_raw_debug")
                    os.makedirs(dbg_dir, exist_ok=True)
                    debug_file = os.path.join(dbg_dir, "%d.json" % cid)
                    with open(debug_file, "w", encoding="utf-8") as f:
                        json.dump(raw_candidates, f, ensure_ascii=False, indent=1)
                except Exception:
                    debug_file = None
            path, d, st = core.export_one(
                cid, outdir, opener,
                write_json=self.cfg.get("write_json", False),
                skip_existing=not overwrite,
                json_only=bool(json_only),
                long_reply=bool(long_reply),
                extra_fields=extra_fields,
            )
            self.cfg["long_reply"] = bool(long_reply)
            # 注意：opener 参数是本次导出的最终开场白（含自动抓取的），不能存进手动覆盖 cfg['opener']，
            # 否则下次启动会把上一张卡的开场白套到所有新卡上。手动覆盖由 set_opener 单独保存。
            self.cfg["overwrite"] = bool(overwrite)
            save_config(self.cfg)
            return {"ok": True, "skipped": st == "skip", "name": d["name"],
                    "file": os.path.basename(path), "path": path,
                    "tags": d["tags"], "creator": d["creator"],
                    "extra_filled": extra_labels, "debug_file": debug_file}
        except Exception as e:
            traceback.print_exc()
            msg = str(e) if isinstance(e, RuntimeError) and str(e) else "%s: %s" % (type(e).__name__, e)
            return {"ok": False, "error": msg}
        finally:
            with self.lock:
                self.busy.discard(cid)


def inject(window):
    """页面加载完成后注入我们的脚本（SPA 路由切换不会重载页面，脚本会一直活着）。"""
    def on_loaded():
        try:
            with open(INJECT_PATH, encoding="utf-8") as f:
                code = f.read()
        except Exception as e:
            print("读不到 inject.js:", e)
            return
        for i in range(6):
            try:
                window.run_js(code)
                return
            except Exception as e:
                print("注入第 %d 次失败: %s" % (i + 1, e))
                import time
                time.sleep(0.6)

    window.events.loaded += on_loaded
    return window


def start_selftest(window, api, grab_id=None, grab_share=None):
    """--selftest：等页面起来后，自动检查注入是否成功，并真实导出第一张卡。
    --grab <id> 可以指定测哪张卡的开场白抓取。"""
    def worker():
        import time
        # 站点页面很重，onload 有时十几秒才到；先等注入脚本就位再测
        for _ in range(70):
            time.sleep(1)
            try:
                if window.evaluate_js("!!(window.__dzmmKit && window.__dzmmKit.grabOpening)"):
                    break
            except Exception:
                pass
        time.sleep(1)
        try:
            info = window.evaluate_js(
                "JSON.stringify({kit: !!window.__dzmmKit, "
                "api: !!(window.pywebview && window.pywebview.api), "
                "links: document.querySelectorAll('a[href*=\"/character/\"]').length, "
                "imgs: document.images.length})")
            print("[SELFTEST] 页面状态:", info, flush=True)

            href = window.evaluate_js(
                "var a=document.querySelector('a[href*=\"/character/\"]');"
                "a? a.getAttribute('href') : ''")
            print("[SELFTEST] 第一张卡链接:", href, flush=True)
            m = re.search(r"(\d+)", str(href or ""))
            if not m:
                print("[SELFTEST] 没找到角色链接，失败", flush=True)
            else:
                res = api.export_card(m.group(1), "", False, False)
                print("[SELFTEST] 导出结果:", json.dumps(res, ensure_ascii=False), flush=True)

            panel = window.evaluate_js("!!document.getElementById('dzmmkit-panel')")
            btn = window.evaluate_js("!!document.getElementById('dzmmkit-export')")
            print("[SELFTEST] 悬浮面板:", panel, " 导出按钮:", btn, flush=True)

            if grab_id:
                m = re.match(r"(\d+)", str(grab_id))
            if grab_share:
                started2 = window.evaluate_js(
                    "(function(){var k=window.__dzmmKit; if(!k||!k.grabFromShare) return 'no-hook';"
                    "window.__dzmmGrab2='pending';"
                    "k.grabFromShare('%s',12000).then(function(r){"
                    "window.__dzmmGrab2=JSON.stringify({ok:r.ok,reason:r.reason,len:(r.text||'').length});"
                    "}).catch(function(e){window.__dzmmGrab2='ERR '+e;});"
                    "return 'started';})()" % grab_share)
                print("[SELFTEST] iframe 单分享测试启动:", started2, flush=True)
                time.sleep(20)
                print("[SELFTEST] iframe 单分享结果:",
                      window.evaluate_js("window.__dzmmGrab2"), flush=True)
            if m:
                started = window.evaluate_js(
                    "(function(){var k=window.__dzmmKit; if(!k||!k.grabOpening) return 'no-hook';"
                    "window.__dzmmGrab='pending';"
                    "k.grabOpening('%s').then(function(r){"
                    "window.__dzmmGrab=JSON.stringify({ok:r.ok,reason:r.reason,"
                    "len:(r.text||'').length,head:(r.text||'').slice(0,50)});"
                    "}).catch(function(e){window.__dzmmGrab='ERR '+e;});"
                    "return 'started';})()" % m.group(1))
                print("[SELFTEST] 开场白抓取启动:", started, flush=True)
                time.sleep(26)
                print("[SELFTEST] 开场白抓取结果:",
                      window.evaluate_js("window.__dzmmGrab"), flush=True)

            print("[SELFTEST] DONE", flush=True)
        except Exception:
            traceback.print_exc()
        finally:
            time.sleep(2)
            try:
                window.destroy()
            except Exception:
                pass

    threading.Thread(target=worker, daemon=True).start()


def main():
    import logging
    for _name in ("pywebview", "webview"):
        logging.getLogger(_name).setLevel(logging.WARNING)

    os.makedirs(WEBVIEW_DATA, exist_ok=True)
    os.makedirs(DEFAULT_OUT, exist_ok=True)

    # 站点的外部跳转（Telegram 等）交给系统浏览器；放行下载；不在调试模式弹 devtools
    for _k, _v in (("ALLOW_DOWNLOADS", True),
                   ("OPEN_EXTERNAL_LINKS_IN_BROWSER", True),
                   ("OPEN_DEVTOOLS_IN_DEBUG", False)):
        try:
            webview.settings[_k] = _v
        except Exception:
            pass

    api = Api()
    w, h, wx, wy = pick_window_size()
    window = webview.create_window(
        "DZMM 角色卡导出器",
        HOME_URL,
        js_api=api,
        width=w,
        height=h,
        x=wx,
        y=wy,
        min_size=(980, 640),
        text_select=True,
        zoomable=True,
    )
    api._window = window
    inject(window)

    if "--selftest" in sys.argv:
        grab_id = None
        grab_share = None
        if "--grab" in sys.argv:
            i = sys.argv.index("--grab")
            if i + 1 < len(sys.argv):
                grab_id = sys.argv[i + 1]
        if "--grabshare" in sys.argv:
            i = sys.argv.index("--grabshare")
            if i + 1 < len(sys.argv):
                grab_share = sys.argv[i + 1]
        start_selftest(window, api, grab_id, grab_share)

    # debug=True 是为了拿到右键菜单和 F5 刷新等浏览器加速键；devtools 已在上面的设置里关掉
    try:
        webview.start(gui=GUI_BY_PLATFORM.get(sys.platform), debug=True, private_mode=False,
                      storage_path=WEBVIEW_DATA, user_agent=UA)
    except Exception as e:
        traceback.print_exc()
        print("\n窗口内核启动失败：%s" % e)
        if sys.platform.startswith("win"):
            print("请确认已安装 Microsoft Edge WebView2 Runtime 后重试。")
        elif sys.platform == "darwin":
            print("macOS 需要 pywebview 的 WebKit 后端：python -m pip install pywebview")
        else:
            print("Linux 需要 GTK 或 Qt 后端，例如：python -m pip install 'pywebview[gtk]'")
        raise


if __name__ == "__main__":
    main()
