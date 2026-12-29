import os
import shutil
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile
from pathlib import Path

from fastapi import HTTPException


def run(config, cwd, *args):
    exe = shutil.which(config["ffmpeg"].strip('"'))
    if not exe or Path(exe).name.lower() not in ("ffmpeg", "ffmpeg.exe"):
        raise HTTPException(400, "找不到 FFmpeg，请在设置中填写 ffmpeg.exe 完整路径")
    try:
        subprocess.run([str(Path(exe).resolve()), "-nostdin", "-v", "error", *args],
                       cwd=cwd, check=True, timeout=7200)
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(400, "合成或编码检测失败，请检查素材、字幕滤镜和显卡驱动，或切换 CPU。详见终端")


def check(config):
    with TemporaryDirectory() as tmp:
        run(config, tmp, "-f", "lavfi", "-i", "color=s=1280x720", "-frames:v", "1",
            "-c:v", config["encoder"], "test.mp4")


def stamp(ms):
    seconds, ms = divmod(ms, 1000)
    minutes, sec = divmod(seconds, 60)
    return f"{minutes//60:02}:{minutes%60:02}:{sec:02},{ms:03}"


def produce(root, p, assets, config, action):
    if not p["shots"]:
        raise HTTPException(400, "请先添加分镜")
    files = {a["id"]: root / a["filename"] for a in assets}
    labels = {a["id"]: a["kind"] + "/" + a["filename"][:12] + "_" +
              "".join(c if c.isalnum() or c in ".-_" else "_" for c in a["name"]) for a in assets}
    labels[""] = "无"
    notes = [p["title"], "按顺序导入画面和配音，短素材循环或补静音，导入字幕.srt。",
             "背景音乐（循环，音量 15%）：" + labels[p["music"]]]
    subs, elapsed = [], 0
    for shot in p["shots"]:
        end = elapsed + round(shot["duration"] * 1000)
        span = f"{stamp(elapsed)} --> {stamp(end)}"
        line = " ".join(shot["narration"].splitlines())
        if line:
            subs.append(f"{len(subs)+1}\n{span}\n{line}\n\n")
        notes.append(f"镜头 {shot['number']}  {span}\n{shot['scene']}\n旁白：{line}\n画面：{labels[shot['visual']]}\n配音：{labels[shot['voice']]}")
        elapsed = end
    base = root / uuid4().hex
    if action == "export":
        result = base.with_suffix(".zip")
        with ZipFile(result, "x") as z:
            for key, file in files.items():
                z.write(file, labels[key])
            z.writestr("字幕.srt", "".join(subs))
            z.writestr("剪辑说明.txt", "\n\n".join(notes))
            z.writestr("脚本.txt", p["script"])
        return result

    result = base.with_suffix(".mp4")
    with TemporaryDirectory(dir=root) as tmp:
        work = Path(tmp)
        playlist = []
        for i, s in enumerate(p["shots"]):
            if not s["visual"]:
                raise HTTPException(400, f"请为镜头 {s['number']} 选择画面")
            voice = ["-i", files[s["voice"]]] if s["voice"] else [
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
            name = f"{i}.mkv"
            run(config, work, "-stream_loop", "-1", "-i", files[s["visual"]], *voice,
                "-map", "0:v:0", "-map", "1:a:0", "-t", str(s["duration"]),
                "-vf", "fps=30,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1",
                "-pix_fmt", "yuv420p", "-c:v", config["encoder"], "-af", "apad",
                "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", name)
            playlist.append(f"file '{name}'\nduration {s['duration']}\n")
        (work / "list.txt").write_text("".join(playlist), encoding="ascii")
        args = ["-f", "concat", "-safe", "1", "-i", "list.txt"]
        if p["music"]:
            args += ["-stream_loop", "-1", "-i", files[p["music"]], "-filter_complex",
                     "[1:a]volume=0.15[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                     "-map", "0:v", "-map", "[a]"]
        if subs:
            (work / "sub.srt").write_text("".join(subs), encoding="utf8")
            font = "Microsoft YaHei" if os.name == "nt" else "Noto Sans CJK SC"
            args += ["-vf", f"subtitles=sub.srt:force_style='FontName={font},FontSize=18'", "-c:v", config["encoder"]]
        else:
            args += ["-c:v", "copy"]
        run(config, work, *args, "-c:a", "aac", "-t", str(elapsed/1000), "-movflags", "+faststart", result)
    return result
