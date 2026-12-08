"""Render an approved edit decision list. Times are seconds, relative paths use the EDL folder."""
import argparse
import json
import math
import os
import shutil
from pathlib import Path
import subprocess
import tempfile


def run(*args, cwd=None):
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True, cwd=cwd)


def probe(path):
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                                   "-of", "json", str(path)])
    return json.loads(raw)


def render(edl, output):
    edit = json.loads(edl.read_text(encoding="utf-8-sig"))
    width, height = edit["size"]
    fps = int(edit.get("fps", 24))
    if fps <= 0 or not all(isinstance(x, int) and x > 0 and x % 2 == 0 for x in (width, height)):
        raise ValueError("Expected positive FPS and even dimensions")
    if not edit["shots"]:
        raise ValueError("No approved cuts")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp)
        listing = []
        expected = 0
        for i, shot in enumerate(edit["shots"]):
            path = edl.parent / shot["file"]
            info = probe(path)
            start, end = float(shot["in"]), float(shot["out"])
            video = next(s for s in info["streams"] if s["codec_type"] == "video")
            if not 0 <= start < end <= float(video.get("duration", info["format"]["duration"])) + 0.001:
                raise ValueError(f"Cut {i + 1} outside source media")
            frames = round((end - start) * fps)
            if frames < 1:
                raise ValueError("Cut is shorter than a frame")
            duration = frames / fps
            expected += duration
            source = ["-ss", start, "-i", path]
            audio = "0:a:0"
            if not shot.get("audio", True) or not any(s["codec_type"] == "audio" for s in info["streams"]):
                source += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
                audio = "1:a:0"
            filt = (f"fps={fps},scale={width}:{height}:force_original_aspect_ratio=decrease,"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,tpad=stop_mode=clone:stop_duration=0.1")
            part = folder / f"clip{i}.mkv"
            run(*source, "-t", duration, "-map", "0:v:0", "-map", audio, "-vf", filt, "-af", "apad",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", "-ar", 48000, "-ac", 2, part)
            listing.append(f"file '{part.name}'")
        index = folder / "cuts.txt"
        index.write_text("\n".join(listing), encoding="utf-8")
        join = ["-f", "concat", "-safe", "1", "-i", index.name]
        if edit.get("music"):
            music = edit["music"]
            gain = float(music.get("gain", 0.25))
            offset = float(music.get("start", 0))
            if not math.isfinite(gain) or gain < 0 or not math.isfinite(offset) or offset < 0:
                raise ValueError("Invalid music gain or offset")
            join += ["-stream_loop", "-1", "-ss", offset, "-i", edl.parent / music["file"],
                     "-filter_complex", f"[1:a]volume={gain}[m];[0:a][m]amix=duration=first:normalize=0,alimiter=latency=1[a]",
                     "-map", "0:v:0", "-map", "[a]"]
        final = folder / "final.mp4"
        video_codec = ["-c:v", "copy"]
        if edit.get("subtitles"):
            shutil.copyfile(edl.parent / edit["subtitles"], folder / "captions.srt")
            video_codec = ["-vf", "subtitles=captions.srt", "-c:v", "libx264", "-pix_fmt", "yuv420p"]
        run(*join, "-t", expected, *video_codec, "-c:a", "aac", "-movflags", "+faststart", final, cwd=folder)
        result = probe(final)
        if abs(float(result["format"]["duration"]) - expected) > 2 / fps:
            raise ValueError("Render duration mismatch")
        os.replace(final, output)
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edl", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(args.edl.resolve(), args.output.resolve())
