"""Render a reusable kinetic title shot from its frame clock using Pillow and FFmpeg."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont


def render_card(output, title, font_path, size, fps, seconds):
    width, height = size
    count = round(seconds * fps)
    if fps < 1 or count < 2 or min(size) < 32 or width % 2 or height % 2:
        raise ValueError("Use positive FPS, even dimensions >= 32 and at least two frames")
    font_size = min(width, height) // 9
    font = ImageFont.truetype(str(font_path), font_size)
    if font.getlength(title) > width * .84:
        font_size = max(1, int(font_size * width * .84 / font.getlength(title)))
        font = ImageFont.truetype(str(font_path), font_size)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        clip = Path(directory) / "card.mp4"
        command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
                   "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-framerate", str(fps),
                   "-i", "pipe:0", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                   "-movflags", "+faststart", str(clip)]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
            try:
                for index in range(count):
                    t = min(1, index / max(1, (count - 1) * .40))
                    ease = 1 - (1 - t) ** 3
                    frame = Image.new("RGB", size, (18, 24, 33))
                    draw = ImageDraw.Draw(frame)
                    y = round(height * (.50 + .06 * (1 - ease)))
                    ink = tuple(round(a + (b - a) * ease) for a, b in zip((18, 24, 33), (246, 240, 225)))
                    draw.text((width // 2, y), title, font=font, fill=ink, anchor="mm")
                    radius = round(width * .10 * ease)
                    if radius:
                        line_y = round(height / 2 + font_size * .85)
                        draw.line((width // 2 - radius, line_y, width // 2 + radius, line_y),
                                  fill=(216, 168, 92), width=max(1, height // 240))
                    process.stdin.write(frame.tobytes())
            finally:
                process.stdin.close()
            if process.wait():
                raise RuntimeError("FFmpeg could not render title card")
        clip.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--text", required=True)
    parser.add_argument("--font", type=Path, required=True)
    parser.add_argument("--size", nargs=2, type=int, default=[1080, 1920], metavar=("WIDTH", "HEIGHT"))
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--seconds", type=float, default=2)
    args = parser.parse_args()
    render_card(args.output, args.text, args.font, args.size, args.fps, args.seconds)
