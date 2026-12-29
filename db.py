import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

root = Path(os.getenv("STUDIO_DATA", Path(__file__).parent / "data")).resolve()


@contextmanager
def connection():
    con = sqlite3.connect(root / "studio.db", timeout=15)
    try:
        with con:
            yield con
    finally:
        con.close()


def init():
    root.mkdir(parents=True, exist_ok=True)
    with connection() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS records(
                    kind TEXT, id TEXT PRIMARY KEY, body TEXT NOT NULL)""")


def all_rows(kind):
    with connection() as con:
        return [json.loads(row[0]) for row in con.execute(
            "SELECT body FROM records WHERE kind=? ORDER BY rowid DESC", (kind,))]


def assets(pid):
    return [a for a in all_rows("asset") if a["pid"] == pid]


def fetch(kind, key, optional=False):
    with connection() as con:
        row = con.execute("SELECT body FROM records WHERE kind=? AND id=?", (kind, key)).fetchone()
    if row:
        return json.loads(row[0])
    if not optional:
        raise HTTPException(404, "记录不存在，请刷新页面")


def save(kind, body, key=""):
    key = key or uuid4().hex
    body = dict(body, id=key)
    with connection() as con:
        con.execute("INSERT OR REPLACE INTO records VALUES(?,?,?)",
                    (kind, key, json.dumps(body, ensure_ascii=False)))
    return body


def remove(kind, key):
    with connection() as con:
        if kind == "project":
            con.execute("DELETE FROM records WHERE kind='asset' AND json_extract(body,'$.pid')=?", (key,))
        con.execute("DELETE FROM records WHERE kind=? AND id=?", (kind, key))


if __name__ == "__main__":
    init()
    print("数据库已就绪")
