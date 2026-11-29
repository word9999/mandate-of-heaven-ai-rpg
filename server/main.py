"""웹 서버. 이 컴퓨터(127.0.0.1)에서만 접속할 수 있다."""

import json
import mimetypes
import os
import sys
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import save  # noqa: E402
import settings  # noqa: E402
from engine import creation  # noqa: E402
from game import Game, GameError  # noqa: E402

WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
GAME = Game()
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        return json.loads(self.rfile.read(n).decode("utf-8"))

    def do_GET(self):
        path = self.path.split("?")[0]
        try:
            if path == "/api/options":
                return self._send(200, creation.options())
            if path == "/api/settings":
                return self._send(200, settings.public_settings())
            if path == "/api/state":
                with LOCK:
                    return self._send(200, GAME.view())
            if path == "/api/saves":
                return self._send(200, save.list_saves())
            if path == "/api/characters":
                cur = save.game_id(GAME.world) if GAME.world is not None else None
                return self._send(200, {"characters": save.list_characters(), "current": cur})
            if path == "/api/map":
                with LOCK:
                    return self._send(200, GAME.map_data())
            if path == "/api/household":
                with LOCK:
                    return self._send(200, GAME.household())
            if path == "/api/people":
                with LOCK:
                    return self._send(200, GAME.people())
            if path == "/api/chronicle":
                with LOCK:
                    return self._send(200, GAME.chronicle())
            if path == "/api/java":
                from engine import javaquiz
                return self._send(200, javaquiz.progress_view())
            if path == "/api/afterlife":
                with LOCK:
                    return self._send(200, GAME.afterlife())
            return self._static(path)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            return self._send(500, {"error": f"서버 오류: {e}"})

    def _static(self, path):
        if path == "/":
            path = "/index.html"
        full = os.path.normpath(os.path.join(WEB_DIR, path.lstrip("/")))
        if not full.startswith(WEB_DIR) or not os.path.isfile(full):
            return self._send(404, {"error": "없음"})
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        with open(full, "rb") as f:
            return self._send(200, f.read(), ctype)

    def do_POST(self):
        path = self.path.split("?")[0]
        try:
            body = self._body()
            if path == "/api/settings":
                settings.save_settings(body)
                return self._send(200, settings.public_settings())
            with LOCK:
                if path == "/api/new_game":
                    view = GAME.new_game(body)
                    save.autosave(GAME)
                    return self._send(200, view)
                if path == "/api/choose":
                    view = GAME.choose(int(body.get("index", -1)), force=bool(body.get("force")))
                    if not view.get("limit_reached"):
                        save.autosave(GAME)
                    return self._send(200, view)
                if path == "/api/travel":
                    view = GAME.travel_to(str(body.get("dest") or ""))
                    if not view.get("limit_reached"):
                        save.autosave(GAME)
                    return self._send(200, view)
                if path == "/api/quiz":
                    view = GAME.answer_quiz(body.get("answers") or [])
                    save.autosave(GAME)
                    return self._send(200, view)
                if path == "/api/limit":
                    if body.get("action") == "continue":
                        settings.set_override()
                        return self._send(200, {"ok": True})
                    save.autosave(GAME)
                    return self._send(200, {"ok": True, "stopped": True})
                if path == "/api/save":
                    save.save_game(GAME, str(body.get("slot")))
                    return self._send(200, {"ok": True, "saves": save.list_saves()})
                if path == "/api/load":
                    save.load_game(GAME, str(body.get("slot")))
                    save.autosave(GAME)  # 예전 칸에서 불러온 인물도 이제부터 자기 파일로 이어진다
                    return self._send(200, GAME.view())
                if path == "/api/delete_save":
                    slot = str(body.get("slot") or "")
                    if slot == "auto":
                        raise ValueError("그 저장은 지울 수 없어요.")
                    if slot.startswith("char:") and GAME.world is not None and save.game_id(GAME.world) == slot[5:]:
                        GAME.world = None  # 지금 붙잡고 있는 인물이면 손에서 놓는다 (안 그러면 다음 자동 저장에 되살아난다)
                    save.delete_save(slot)
                    return self._send(200, {"ok": True})
            return self._send(404, {"error": "없음"})
        except (creation.CreationError, GameError, ValueError) as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            return self._send(500, {"error": f"서버 오류: {e}"})


def _find_app_browser():
    """주소창 없는 '앱 창'으로 띄울 브라우저 (Edge → Chrome)."""
    pf86, pf, local = os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""), os.environ.get("LOCALAPPDATA", "")
    for p in (os.path.join(pf86, "Microsoft", "Edge", "Application", "msedge.exe"),
              os.path.join(pf, "Microsoft", "Edge", "Application", "msedge.exe"),
              os.path.join(pf, "Google", "Chrome", "Application", "chrome.exe"),
              os.path.join(pf86, "Google", "Chrome", "Application", "chrome.exe"),
              os.path.join(local, "Google", "Chrome", "Application", "chrome.exe")):
        if p and os.path.exists(p):
            return p
    return None


def _run_app_window(url, server):
    """게임만 담긴 전용 창을 띄우고, 그 창을 닫으면 서버도 끈다."""
    import subprocess
    exe = _find_app_browser()
    if not exe:
        webbrowser.open(url)  # 앱 창을 띄울 브라우저가 없으면 보통 브라우저로
        return
    profile = os.path.join(settings.CONFIG_DIR, "app_window")  # 따로 쓰는 창 설정 (평소 브라우저와 섞이지 않음)
    os.makedirs(profile, exist_ok=True)
    proc = subprocess.Popen([exe, f"--app={url}", f"--user-data-dir={profile}", "--window-size=1440,920",
                             "--no-first-run", "--no-default-browser-check", "--disable-features=Translate"])

    def watch():
        proc.wait()
        server.shutdown()  # 창을 닫으면 게임도 끝 (자동 저장은 고를 때마다 이미 되어 있음)
    threading.Thread(target=watch, daemon=True).start()


def main():
    app_mode = "--app" in sys.argv
    if app_mode and (sys.stdout is None or "pythonw" in os.path.basename(sys.executable).lower()):
        # 창 없이 돌 때는 오류를 config/server.log에 남긴다
        os.makedirs(settings.CONFIG_DIR, exist_ok=True)
        log = open(os.path.join(settings.CONFIG_DIR, "server.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log
    port = 8184
    server = None
    for p in range(8184, 8194):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            port = p
            break
        except OSError:
            continue
    if server is None:
        print("빈 포트를 찾지 못했어요.")
        return
    url = f"http://127.0.0.1:{port}/"
    print(f"삼국지: 난세인생 서버가 켜졌어요 → {url}")
    print("이 창을 닫으면 게임이 꺼져요.")
    if app_mode:
        threading.Timer(0.5, lambda: _run_app_window(url, server)).start()
    elif "--no-browser" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
