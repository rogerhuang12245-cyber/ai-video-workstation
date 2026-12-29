import shutil
from uuid import uuid4
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, UploadFile, Form
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as WebError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, ConfigDict

import db
import media

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
db.init()


@app.middleware("http")
async def local(request: Request, call_next):
    if request.method != "GET" and request.headers.get("X-Studio") != "1":
        return JSONResponse({"detail": "请从工作台操作"}, 403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    return response


@app.exception_handler(Exception)
@app.exception_handler(WebError)
@app.exception_handler(RequestValidationError)
async def error(request, exc):
    if isinstance(exc, HTTPException):
        return JSONResponse({"detail": exc.detail}, exc.status_code)
    if isinstance(exc, RequestValidationError):
        return JSONResponse({"detail": "请检查必填项、镜头编号和时长"}, 422)
    if isinstance(exc, WebError):
        return JSONResponse({"detail": "请求有误或资源不存在"}, exc.status_code)
    return JSONResponse({"detail": "操作失败，请检查磁盘空间、文件权限和终端日志"}, 500)


class Model(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class Shot(Model):
    number: int = Field(gt=0, le=99999)
    scene: str = ""
    narration: str = ""
    duration: float = Field(ge=0.2, le=3600, multiple_of=0.1)
    visual: str = ""
    voice: str = ""


class Project(Model):
    title: str = Field(min_length=1, max_length=100)
    status: Literal["待制作", "制作中", "已完成"] = "待制作"
    script: str = ""
    shots: list[Shot] = []
    music: str = ""


class Prompt(Model):
    category: str = Field(min_length=1)
    content: str = Field(min_length=1)


class Settings(Model):
    ffmpeg: str = "ffmpeg"
    encoder: Literal["libx264", "h264_nvenc"] = "libx264"


@app.get("/api")
def state():
    return dict(projects=db.all_rows("project"), prompts=db.all_rows("prompt"),
                assets=db.all_rows("asset"), settings=settings())


def settings():
    return db.fetch("settings", "local", optional=True) or Settings().model_dump()


@app.put("/api/settings")
def configure(data: Settings):
    media.check(data.model_dump())
    db.save("settings", data.model_dump(), "local")
    return {"message": "已验证编码器并保存设置"}


@app.post("/api/projects")
def create(data: Project):
    return update_project("", data)


@app.put("/api/projects/{pid}")
def update_project(pid: str, data: Project):
    if pid:
        db.fetch("project", pid)
    data.shots.sort(key=lambda s: s.number)
    if len({s.number for s in data.shots}) != len(data.shots):
        raise HTTPException(400, "镜头编号不能重复")
    assets = {a["id"]: a["kind"] for a in db.assets(pid)}
    for key, kinds in [(data.music, ("音乐",))] + [
        pair for s in data.shots for pair in
        [(s.visual, ("图片", "视频")), (s.voice, ("配音",))]]:
        if key and assets.get(key) not in kinds:
            raise HTTPException(400, "素材类型不符或已移除，请重新选择")
    return db.save("project", data.model_dump(), pid)


@app.post("/api/prompts")
def prompt(data: Prompt):
    return db.save("prompt", data.model_dump())


@app.delete("/api/{group}/{key}")
def remove(group: Literal["project", "prompt", "asset"], key: str):
    row = db.fetch(group, key)
    if group == "asset":
        p = db.fetch("project", row["pid"])
        if key == p["music"] or any(key in (s["visual"], s["voice"]) for s in p["shots"]):
            raise HTTPException(409, "请先取消素材关联并保存项目")
    db.remove(group, key)
    return {"message": "已移除记录，已导入的文件保留在本地"}


types = {"图片": ".png .jpg .jpeg .webp .bmp", "视频": ".mp4 .mov .mkv .webm .avi",
         "配音": ".wav .mp3 .m4a .aac .flac .ogg"}
types["音乐"] = types["配音"]


@app.post("/api/projects/{pid}/assets")
def upload(pid: str, file: UploadFile, kind: str = Form()):
    db.fetch("project", pid)
    name = Path(file.filename.replace(chr(92), "/")).name
    ext = Path(name).suffix.lower()
    if ext not in types.get(kind, "").split():
        raise HTTPException(400, "格式与素材类型不匹配，请检查文件扩展名")
    filename = uuid4().hex + ext
    with (db.root / filename).open("xb") as out:
        shutil.copyfileobj(file.file, out)
    return db.save("asset", dict(pid=pid, kind=kind, name=name, filename=filename))


@app.get("/api/assets/{key}")
def download(key: str):
    a = db.fetch("asset", key)
    return FileResponse(db.root / a["filename"], filename=a["name"])


@app.post("/api/projects/{pid}/{action}")
def produce(pid: str, action: Literal["render", "export"]):
    p = db.fetch("project", pid)
    path = media.produce(db.root, p, db.assets(pid), settings(), action)
    return FileResponse(path, filename=path.name)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))
