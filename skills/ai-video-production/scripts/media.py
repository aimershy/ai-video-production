"""Run one versioned generation request with an independently configured backend."""
import argparse
import base64
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import hosted


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
    os.replace(f.name, path)


def identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", value):
        raise ValueError("Use a short alphanumeric ID with optional - or _")
    return value


def project_file(root, value):
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Project asset is outside the project")
    return path


def register(root, args):
    asset_id = identifier(args.id)
    src = args.file.resolve()
    suffix = src.suffix.lower()
    if suffix not in {".png", ".webp", ".jpg", ".jpeg"}:
        raise ValueError("Expected a PNG, JPEG or WebP reference")
    data = src.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    folder = root / "references"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (digest + suffix)
    dest.write_bytes(data)
    save(folder / (asset_id + ".json"), dict(path=str(dest.relative_to(root).as_posix()),
         sha256=digest, scope=args.scope, note=args.note))
    print(asset_id)


def materialize(root, job):
    refs = []
    for binding in job.get("refs", []):
        record = read(root / "references" / (identifier(binding["id"]) + ".json"))
        path = project_file(root, record["path"])
        if hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError("Reference content changed: " + binding["id"])
        role = binding.get("role", "reference_image")
        if role not in {"reference_image", "first_frame", "last_frame"}:
            raise ValueError("Unknown reference role: " + role)
        refs.append(dict(id=binding["id"], role=role, file=str(path),
                         note=record["note"], scope=record["scope"], sha256=record["sha256"]))
    return refs


def data_url(path):
    file = Path(path)
    return "data:" + mimetypes.guess_type(file)[0] + ";base64," + base64.b64encode(file.read_bytes()).decode()


def api(cfg, route, payload=None):
    key = os.environ.get(cfg["key_env"])
    if not key:
        raise ValueError("Set environment variable " + cfg["key_env"])
    req = Request(cfg["base_url"].rstrip("/") + route,
                  data=json.dumps(payload).encode() if payload is not None else None,
                  headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urlopen(req, timeout=180) as response:
        return json.load(response)


def fetch(url, path):
    with urlopen(url, timeout=180) as src, path.open("wb") as out:
        shutil.copyfileobj(src, out)


def ark(action, job, cfg, output, task):
    kind = job["kind"]
    if action == "poll":
        result = api(cfg, "/contents/generations/tasks/" + quote(task, safe=""))
        status = result["status"]
        if status == "succeeded":
            fetch(result["content"]["video_url"], output)
            return {"status": "done"}
        if status in {"failed", "expired", "cancelled", "canceled"}:
            return {"status": "failed", "reason": str(result.get("error", status))}
        return {"status": "pending", "task_id": task}

    refs = job["refs"]
    instructions = [f"Image {i} ({r['role']}): {r['note']}" for i, r in enumerate(refs, 1)]
    prompt = "\n".join([job["prompt"], *instructions])
    options = {**cfg.get("options", {}), **job.get("options", {})}
    if kind == "image":
        if any(r["role"] != "reference_image" for r in refs):
            raise ValueError("Image edits use reference_image roles")
        payload = dict(options, model=cfg["model"], prompt=prompt, response_format="url")
        if refs:
            images = [data_url(r["file"]) for r in refs]
            payload["image"] = images[0] if len(images) == 1 else images
        result = api(cfg, "/images/generations", payload)
        fetch(result["data"][0]["url"], output)
        return {"status": "done"}

    roles = [r["role"] for r in refs]
    if "last_frame" in roles and "first_frame" not in roles:
        raise ValueError("A last frame needs a first frame")
    if any(roles.count(role) > 1 for role in ("first_frame", "last_frame")):
        raise ValueError("Only one first and one last frame are allowed")
    if "reference_image" in roles and "first_frame" in roles:
        raise ValueError("Select either frame control or multi-reference mode for Ark")
    content = [{"type": "text", "text": prompt}]
    for r in refs:
        content.append({"type": "image_url", "role": r["role"], "image_url": {"url": data_url(r["file"])}})
    result = api(cfg, "/contents/generations/tasks", dict(options, model=cfg["model"], content=content))
    return {"status": "pending", "task_id": result["id"]}


def call(action, job, cfg, output, task):
    if cfg["driver"] == "ark":
        return ark(action, job, cfg, output, task)
    if cfg["driver"] != "command":
        raise ValueError("Configure ark or command, or call the native tool from the agent")
    message = dict(action=action, job=job, model=cfg["model"], options=cfg.get("options", {}),
                   output=str(output), task_id=task)
    response = subprocess.run(cfg["command"], input=json.dumps(message), text=True,
                              encoding="utf-8", stdout=subprocess.PIPE, check=True)
    return json.loads(response.stdout)


def generate(root, args):
    job = read(args.request)
    kind = job["kind"]
    if kind not in {"image", "video"} or not job["prompt"].strip():
        raise ValueError("Expected an image or video request with a prompt")
    cfg = read(args.config)[kind]
    job["refs"] = materialize(root, job)
    folder = root / "jobs" / identifier(job["id"])
    folder.mkdir(parents=True, exist_ok=True)
    ext = ".mp4" if kind == "video" else cfg.get("extension", ".jpg")
    if ext not in {".mp4", ".jpg", ".png", ".webp"}:
        raise ValueError("Unsupported output extension")
    output = folder / ("result" + ext)
    partial = folder / ("partial" + ext)
    checkpoint = folder / "state.json"
    lock = folder / "running.lock"
    with lock.open("x"):
        pass
    try:
        fingerprint = hashlib.sha256(json.dumps([job, cfg], sort_keys=True).encode()).hexdigest()
        state = read(checkpoint) if checkpoint.exists() else {"status": "new", "fingerprint": fingerprint}
        if state["fingerprint"] != fingerprint:
            raise ValueError("Request, model or reference changed. Use a new versioned ID")
        while True:
            status = state["status"]
            if status == "done":
                if not output.is_file() or not output.stat().st_size:
                    raise ValueError("Completed output missing")
                print(output)
                return
            if status in {"submitting", "failed"}:
                raise ValueError("Check provider history before retrying: " + str(state))
            action = "poll" if status == "pending" else "submit"
            hosted_driver = cfg["driver"] in {"cloudflare", "magic-hour"}
            if action == "submit":
                if cfg["driver"] == "ark" and not os.environ.get(cfg["key_env"]):
                    raise ValueError("Set environment variable " + cfg["key_env"])
                if hosted_driver:
                    request = hosted.prepare(cfg, job)
                save(folder / "request.json", {"job": job, "driver": cfg["driver"], "model": cfg["model"]})
                state["status"] = "submitting"
                save(checkpoint, state)
            if hosted_driver and action == "submit":
                try:
                    reply = hosted.submit(cfg, request, partial)
                except HTTPError as exc:
                    if exc.code in {400, 401, 402, 403, 404, 413, 415, 422, 429}:
                        state["status"] = "new"
                        save(checkpoint, state)
                    raise
            elif hosted_driver:
                reply = hosted.poll(cfg, state["task_id"], partial)
            else:
                reply = call(action, job, cfg, partial, state.get("task_id"))
            if reply["status"] == "done":
                if not partial.is_file() or not partial.stat().st_size:
                    raise ValueError("Provider returned no artifact")
                partial.replace(output)
            elif reply["status"] == "pending":
                if not reply.get("task_id"):
                    raise ValueError("Missing task ID")
            elif reply["status"] != "failed":
                raise ValueError("Unexpected provider status")
            state.update(reply)
            save(checkpoint, state)
            if reply["status"] == "pending":
                if not args.wait:
                    print(json.dumps(reply))
                    return
                time.sleep(max(1, int(cfg.get("poll_seconds", 10))))
    finally:
        lock.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    ref = commands.add_parser("add-ref")
    ref.add_argument("id")
    ref.add_argument("file", type=Path)
    ref.add_argument("--scope", required=True, help="character:ID, scene:ID, prop:ID, style or shot:ID")
    ref.add_argument("--note", required=True, help="Which visual details to preserve")
    gen = commands.add_parser("generate")
    gen.add_argument("request", type=Path)
    gen.add_argument("--config", type=Path, required=True)
    gen.add_argument("--wait", action="store_true")
    args = parser.parse_args()
    root = args.project.resolve()
    (register if args.action == "add-ref" else generate)(root, args)


if __name__ == "__main__":
    main()
