"""Tombola per Windows: mostra Tombola.html in una finestra sua e, se serve, in quella del pubblico.

L'exe lo costruisce GitHub (.github/workflows/exe.yml). Con --prova FILE apre le finestre, controlla e chiude.
"""
import base64
import ctypes
import functools
import http.server
import json
import os
import sys
import threading
import time

import webview

PORTA = 47821  # sempre la stessa: la partita salvata e' legata all'indirizzo
CARTELLA = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SITO = f"http://127.0.0.1:{PORTA}/"


class Servizio(http.server.SimpleHTTPRequestHandler):
    """Solo Tombola.html, solo per questo computer."""

    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{PORTA}" or self.path.split("?")[0] != "/Tombola.html":
            self.send_error(404)
            return
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


class Server(http.server.ThreadingHTTPServer):
    allow_reuse_address = False  # cosi' una seconda Tombola si accorge della prima


class Api:
    def __init__(self):
        self._regia = None
        self._pubblico = None

    def toggle_fullscreen(self, quale=None):
        w = self._pubblico if quale == "display" else self._regia
        if w:
            w.toggle_fullscreen()

    def display_is_open(self):
        return self._pubblico is not None

    def open_display(self, url):
        if not str(url).startswith(SITO):
            return {"error": "indirizzo non valido"}
        if self._pubblico:
            return {"ok": True}
        try:
            schermi = webview.screens
            altro = {"screen": schermi[1]} if len(schermi) > 1 else {}
            w = webview.create_window("Tombola - Pubblico", url, js_api=self, width=1280, height=720, background_color="#000000", **altro)
            w.events.closed += self._chiuso
            self._pubblico = w
            return {"ok": True}
        except Exception as e:  # il messaggio lo mostra la pagina
            return {"error": str(e)}

    def _chiuso(self):
        self._pubblico = None

    def push_display(self, testo):
        w = self._pubblico
        if w:
            dati = json.dumps(json.loads(testo))
            w.evaluate_js(f"window.__recv&&window.__recv({dati});0")

    def save_file(self, nome, dati):
        try:
            nome = os.path.basename(str(nome))
            est = os.path.splitext(nome)[1].lstrip(".")
            tipi = (f"File {est.upper()} (*.{est})", "Tutti i file (*.*)") if est.isalnum() else ("Tutti i file (*.*)",)
            dove = self._regia.create_file_dialog(webview.SAVE_DIALOG, save_filename=nome, file_types=tipi)
            if not dove:
                return {}
            with open(dove if isinstance(dove, str) else dove[0], "wb") as f:
                f.write(base64.b64decode(dati))
            return {"ok": True}
        except Exception as e:
            return {"error": str(e)}


def prova(api, uscita):
    """Controllo vero, usato da GitHub prima di pubblicare l'exe."""
    r = {}
    try:
        w = api._regia
        w.events.loaded.wait(60)
        time.sleep(4)
        r["mk"] = w.evaluate_js("(document.body.innerText.match(/CxAdGeM_Fp · (Mk \\S+)/)||[])[1]||''")
        r["vn"] = w.evaluate_js("window.tombolaVN")
        r["ponte"] = w.evaluate_js("['toggle_fullscreen','open_display','push_display','display_is_open','save_file'].filter(k=>typeof window.pywebview.api[k]!=='function').join()")
        w.evaluate_js("localStorage.setItem('prova_exe','1');document.getElementById('two').click();0")
        for _ in range(40):
            time.sleep(0.5)
            if api._pubblico and r["ponte"] == "":
                break
        time.sleep(8)
        r["pubblico"] = bool(api._pubblico and api._pubblico.evaluate_js("typeof window.__recv==='function'"))
        r["memoria"] = w.evaluate_js("localStorage.getItem('prova_exe')")
        api.toggle_fullscreen()
        time.sleep(2)
        r["intero"] = w.evaluate_js("innerHeight>=screen.height-3")
        w.evaluate_js("localStorage.removeItem('prova_exe');0")
    except Exception as e:
        r["errore"] = repr(e)
    with open(uscita, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False)
    os._exit(0)


def main():
    try:
        s = Server(("127.0.0.1", PORTA), functools.partial(Servizio, directory=CARTELLA))
    except OSError:
        ctypes.windll.user32.MessageBoxW(0, "La Tombola è già aperta.", "Tombola", 0x40)
        return
    threading.Thread(target=s.serve_forever, daemon=True).start()
    api = Api()
    api._regia = webview.create_window("Tombola", SITO + "Tombola.html", js_api=api, width=1280, height=820, min_size=(480, 480), maximized="--prova" not in sys.argv)

    def chiudi_tutto():
        if api._pubblico:
            api._pubblico.destroy()

    api._regia.events.closed += chiudi_tutto
    dati = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Tombola")
    extra = (prova, (api, sys.argv[sys.argv.index("--prova") + 1])) if "--prova" in sys.argv else (None, None)
    webview.start(extra[0], extra[1], private_mode=False, storage_path=dati)


if __name__ == "__main__":
    main()
