"""Cloudflare FLUX.2 multipart images and Magic Hour resumable image-to-video."""
import base64
import io
import json
import os
from pathlib import Path
import shutil
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
import uuid


def env(name):
    value = os.environ.get(name)
    if not value:
        raise ValueError("Set environment variable " + name)
    return value


def pillow():
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise ValueError("Cloudflare images require: python -m pip install Pillow") from exc
    return Image, ImageOps


def cloudflare_request(cfg, job, options):
    if job["kind"] != "image" or len(job["refs"]) > 4:
        raise ValueError("Cloudflare FLUX.2 accepts an image job with up to four references")
    if any(r["role"] != "reference_image" for r in job["refs"]):
        raise ValueError("Cloudflare images require reference_image bindings")
    if options.keys() - {"width", "height", "guidance", "seed"}:
        raise ValueError("FLUX.2 options are width, height, guidance and seed")
    token = env(cfg["key_env"])
    account = env(cfg["account_env"])
    image_module, ops = pillow()
    boundary = uuid.uuid4().hex
    body = io.BytesIO()

    def field(disposition, data):
        body.write(f'--{boundary}\r\nContent-Disposition: form-data; {disposition}\r\n\r\n'.encode())
        body.write(data)
        body.write(b"\r\n")

    notes = [f"Image {i}: {r['note']}" for i, r in enumerate(job["refs"])]
    field('name="prompt"', "\n".join([job["prompt"], *notes]).encode())
    for name, value in options.items():
        field(f'name="{name}"', str(value).encode())
    for i, ref in enumerate(job["refs"]):
        with image_module.open(ref["file"]) as original:
            preview = ops.exif_transpose(original).convert("RGBA")
            preview.thumbnail((511, 511), image_module.Resampling.LANCZOS)
            buf = io.BytesIO()
            preview.save(buf, format="PNG")
        field(f'name="input_image_{i}"; filename="ref{i}.png"\r\nContent-Type: image/png', buf.getvalue())
    body.write(f"--{boundary}--\r\n".encode())
    url = ("https://api.cloudflare.com/client/v4/accounts/" + quote(account, safe="") +
           "/ai/run/" + quote(cfg["model"], safe="@/"))
    return Request(url, data=body.getvalue(), headers={"Authorization": "Bearer " + token,
                   "Content-Type": "multipart/form-data; boundary=" + boundary})


def mh_request(cfg, route, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    return Request("https://api.magichour.ai/v1/" + route, data=data,
                   headers={"Authorization": "Bearer " + env(cfg["key_env"]), "Content-Type": "application/json"})


def json_response(request):
    with urlopen(request, timeout=180) as response:
        return json.load(response)


def https_url(value):
    if urlsplit(value).scheme != "https":
        raise ValueError("Expected an HTTPS asset URL")
    return value


def magic_hour_request(cfg, job, options):
    refs = job["refs"]
    roles = sorted(ref["role"] for ref in refs)
    if job["kind"] != "video" or roles not in (["first_frame"], ["first_frame", "last_frame"]):
        raise ValueError("Magic Hour requires one first_frame and an optional last_frame")
    if options.keys() - {"duration", "resolution", "audio"}:
        raise ValueError("Magic Hour options are duration, resolution and audio; compose the aspect ratio in the first frame")
    duration = options.pop("duration", 5)
    if not isinstance(duration, (float, int)) or not duration > 0:
        raise ValueError("Expected a positive duration in seconds")
    paths = [Path(r["file"]) for r in refs]
    items = [{"type": "image", "extension": path.suffix.lower().lstrip(".")} for path in paths]
    uploads = json_response(mh_request(cfg, "files/upload-urls", {"items": items}))["items"]
    if len(uploads) != len(paths):
        raise ValueError("Magic Hour returned an unexpected number of upload slots")
    assets = {}
    for path, ref, slot in zip(paths, refs, uploads):
        upload = Request(https_url(slot["upload_url"]), method="PUT", data=path.read_bytes(),
                         headers={"Content-Type": "application/octet-stream"})
        with urlopen(upload, timeout=180):
            pass
        key = "image_file_path" if ref["role"] == "first_frame" else "end_image_file_path"
        assets[key] = slot["file_path"]
    payload = dict(options, model=cfg["model"], assets=assets, name=job["id"],
                   end_seconds=duration, style={"prompt": job["prompt"]})
    return mh_request(cfg, "image-to-video", payload)


def prepare(cfg, job):
    options = {**cfg.get("options", {}), **job.get("options", {})}
    if cfg["driver"] == "cloudflare":
        if cfg.get("extension", ".jpg") != ".png":
            raise ValueError("Set Cloudflare extension to .png")
        return cloudflare_request(cfg, job, options)
    return magic_hour_request(cfg, job, options)


def submit(cfg, request, output):
    if cfg["driver"] == "magic-hour":
        return {"status": "pending", "task_id": json_response(request)["id"]}
    with urlopen(request, timeout=180) as response:
        if response.headers.get_content_type().startswith("image/"):
            data = response.read()
        else:
            result = json.load(response)
            data = base64.b64decode(result.get("result", result)["image"], validate=True)
    image_module, _ = pillow()
    with image_module.open(io.BytesIO(data)) as image:
        image.save(output, format="PNG")
    return {"status": "done"}


def poll(cfg, task, output):
    result = json_response(mh_request(cfg, "video-projects/" + quote(task, safe="")))
    status = result["status"]
    if status in {"queued", "rendering"}:
        return {"status": "pending", "task_id": task}
    if status == "complete":
        downloads = result.get("downloads") or []
        if not downloads:
            raise ValueError("No download available yet; poll the saved task again")
        with urlopen(https_url(downloads[0]["url"]), timeout=180) as response, output.open("wb") as dest:
            shutil.copyfileobj(response, dest)
        return {"status": "done"}
    if status in {"error", "canceled", "cancelled", "draft"}:
        return {"status": "failed", "reason": str(result.get("error") or status)}
    raise ValueError("Unrecognized Magic Hour status: " + status)
