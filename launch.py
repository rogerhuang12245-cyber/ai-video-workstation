import threading
import time
import webbrowser
from urllib.request import urlopen

import uvicorn

URL = "http://127.0.0.1:8765/"


def browse():
    for _ in range(50):
        try:
            with urlopen(URL + "api", timeout=1) as response:
                if b'"projects"' in response.read():
                    webbrowser.open(URL)
                    return
        except OSError:
            pass
        time.sleep(.2)


if __name__ == "__main__":
    print("工作台地址", URL, "按 Ctrl+C 停止服务")
    threading.Thread(target=browse, daemon=True).start()
    uvicorn.run("app:app", host="127.0.0.1", port=8765)
