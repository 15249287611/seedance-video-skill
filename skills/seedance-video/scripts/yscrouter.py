#!/usr/bin/env python3
"""Generate videos and images with yscRouter (https://ysc666.xyz). Python 3.8+, no packages needed.

  yscrouter.py models                                  list models and current prices
  yscrouter.py video "a paper boat in the rain"        show the price only, nothing is charged
  yscrouter.py video "a paper boat in the rain" --yes  generate and save the video
  yscrouter.py image "a ginger cat, watercolor" --yes  generate and save an image
  yscrouter.py wait task_abc123                        pick up a task you already paid for

The key is read from YSCROUTER_API_KEY and is only ever sent to yscRouter.
Exit codes: 0 done, 1 failed, 2 wrong options, 3 still running (use `wait`), 4 result of the submission unknown.
"""
import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("YSCROUTER_BASE_URL", "https://ysc666.xyz").rstrip("/")
AGENT = "yscrouter-skill/1.0"
MB = 1024 * 1024
POLL = float(os.environ.get("YSCROUTER_POLL_SECONDS", "8"))
MEDIA = {  # extension: (MIME type, size limit in MB)
    "jpg": ("image/jpeg", 20), "jpeg": ("image/jpeg", 20), "png": ("image/png", 20), "webp": ("image/webp", 20),
    "mp4": ("video/mp4", 30), "mov": ("video/quicktime", 30), "webm": ("video/webm", 30),
    "mp3": ("audio/mpeg", 20), "wav": ("audio/wav", 20), "m4a": ("audio/mp4", 20),
}


class Stop(Exception):
    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


class KeepKeyHome(urllib.request.HTTPRedirectHandler):
    """Drop the key when a download is redirected to another host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new and urllib.parse.urlsplit(newurl).netloc != urllib.parse.urlsplit(req.full_url).netloc:
            new.remove_header("Authorization")
        return new


opener = urllib.request.build_opener(KeepKeyHome)


def check_base():
    parts = urllib.parse.urlsplit(BASE)
    if parts.scheme != "https" and parts.hostname not in ("127.0.0.1", "localhost"):
        raise Stop(2, "YSCROUTER_BASE_URL must start with https://")


def key():
    value = os.environ.get("YSCROUTER_API_KEY", "").strip()
    if not value:
        raise Stop(2, "YSCROUTER_API_KEY is not set. Create a key at https://ysc666.xyz/keys and set it in your shell, not in the chat.")
    return value


def request(method, path, body=None, auth=True, timeout=60):
    headers = {"User-Agent": AGENT, "Accept": "application/json"}
    if auth:
        headers["Authorization"] = "Bearer " + key()
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    return opener.open(urllib.request.Request(BASE + path, data=data, headers=headers, method=method), timeout=timeout)


def reason(error):
    """The plain message inside an HTTP error."""
    raw = error.read(65536).decode("utf-8", "replace")
    try:
        body = json.loads(raw)
    except ValueError:
        return "HTTP %d" % error.code
    if isinstance(body, dict):
        inner = body.get("error") if isinstance(body.get("error"), dict) else body
        return "%s (HTTP %d)" % (inner.get("message") or "request failed", error.code)
    return "HTTP %d" % error.code


def prices():
    try:
        with request("GET", "/guide/prices.json", auth=False, timeout=30) as r:
            return json.load(r)["models"]
    except (OSError, ValueError, KeyError) as e:
        raise Stop(1, "could not read the price list, so nothing was submitted: %s" % e)


def usd(value):
    return "$" + ("%.4f" % value).rstrip("0").rstrip(".") if value < 1 else "$%.2f" % value


def pick(models, name, kind):
    spec = models.get(name)
    if not spec or spec["kind"] != kind:
        raise Stop(2, "unknown %s model %s. Choose one of: %s" % (kind, name, ", ".join(m for m, s in models.items() if s["kind"] == kind)))
    return spec


def tier(spec, value, what):
    for name, price in spec["tiers"].items():
        if name.lower() == value.lower():
            return name, price
    raise Stop(2, "%s must be one of: %s" % (what, ", ".join(spec["tiers"])))


def media(value, kinds):
    """A public link stays as it is; a local file becomes a base64 data URL."""
    if value.lower().startswith(("http://", "https://")):
        return value
    path = os.path.expanduser(value)
    known = MEDIA.get(os.path.splitext(path)[1].lower().lstrip("."))
    if not known or known[0].split("/")[0] != kinds:
        raise Stop(2, "%s is not a supported %s file" % (value, kinds))
    if not os.path.isfile(path):
        raise Stop(2, "file not found: %s" % value)
    if os.path.getsize(path) > known[1] * MB:
        raise Stop(2, "%s is larger than %d MB; use a public link instead" % (value, known[1]))
    with open(path, "rb") as f:
        return "data:%s;base64,%s" % (known[0], base64.b64encode(f.read()).decode())


def free_name(path):
    """Never overwrite an existing file: video.mp4, video-2.mp4, ..."""
    stem, ext = os.path.splitext(path)
    n, out = 2, path
    while os.path.exists(out):
        out, n = "%s-%d%s" % (stem, n, ext), n + 1
    return out


def save(url, path, auth=False):
    path = free_name(path)
    headers = {"User-Agent": AGENT}
    if auth:
        headers["Authorization"] = "Bearer " + key()
    part = path + ".part"
    try:
        with opener.open(urllib.request.Request(url, headers=headers), timeout=300) as r, open(part, "wb") as f:
            while True:
                chunk = r.read(MB)
                if not chunk:
                    break
                f.write(chunk)
        os.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)
    print("saved: " + path)


def submit(path, body):
    # Sent once and never repeated: a second submission would be a second charge.
    try:
        with request("POST", path, body, timeout=120) as r:
            task = json.load(r)
    except urllib.error.HTTPError as e:
        text = reason(e)
        if e.code >= 500:
            raise Stop(4, "%s. The task may still have been created. Check https://ysc666.xyz/usage-logs/task before you submit again." % text)
        raise Stop(1, "not submitted: %s" % text)
    except (OSError, ValueError) as e:
        raise Stop(4, "no clear answer (%s). The task may have been created. Check https://ysc666.xyz/usage-logs/task before you submit again." % e)
    if not isinstance(task, dict) or not task.get("id"):
        raise Stop(4, "the reply has no task id. Check https://ysc666.xyz/usage-logs/task before you submit again.")
    print("task: " + task["id"], flush=True)
    return task["id"]


def wait(task_id, seconds, out):
    """Reading a task is free, so network problems, 429 and 5xx are simply tried again."""
    safe, end, shown = urllib.parse.quote(task_id, safe=""), time.time() + seconds, None
    while True:
        task = None
        try:
            with request("GET", "/yscrouter/v1/tasks/" + safe, timeout=30) as r:
                task = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise Stop(1, reason(e))
        except (OSError, ValueError):
            pass
        if task:
            status = task.get("status")
            line = "%s %s%%" % (status, task.get("progress", 0))
            if line != shown:
                print(line, flush=True)
                shown = line
            if status == "failed":
                raise Stop(1, "failed, not charged: %s" % ((task.get("error") or {}).get("message") or "no reason given"))
            if status == "completed":
                return collect(task_id, task, out)
        if time.time() >= end:
            raise Stop(3, "still running. It is already paid for, so do not submit it again. Continue with: python3 %s wait %s" % (sys.argv[0], task_id))
        time.sleep(min(POLL, max(0.2, end - time.time())))


def collect(task_id, task, out):
    images = [x["url"] for x in task.get("data") or [] if isinstance(x, dict) and x.get("url")]
    if images:
        for url in images:
            ext = os.path.splitext(urllib.parse.urlsplit(url).path)[1] or ".png"
            save(url, out or "image" + ext)
    elif task.get("url"):
        save(task["url"], out or "video.mp4")
    else:
        save(BASE + "/v1/videos/%s/content" % urllib.parse.quote(task_id, safe=""), out or "video.mp4", auth=True)


def confirm(a, cost, lines):
    print("\n".join(lines))
    if a.max_cost is not None and cost > a.max_cost + 1e-9:
        raise Stop(2, "this is over --max-cost %s; nothing was submitted" % usd(a.max_cost))
    if not a.yes:
        print("Nothing was submitted or charged. Run the same command with --yes to generate.")
    return a.yes


def cmd_models(a):
    for name, s in prices().items():
        if a.kind and s["kind"] != a.kind:
            continue
        rates = ", ".join("%s %s" % (t, usd(p)) for t, p in s["tiers"].items())
        extra = "; %d-%d s; up to %s reference images/videos/audio" % (s["seconds"][0], s["seconds"][1], "/".join(map(str, s["refs"]))) if s["kind"] == "video" else "; up to %d reference images" % s["refs"]
        print("%s (%s): %s per %s%s" % (name, s["title"], rates, s["unit"], extra))


def cmd_video(a):
    spec = pick(prices(), a.model, "video")
    res, price = tier(spec, a.resolution, "--resolution")
    low, high = spec["seconds"]
    if not low <= a.seconds <= high:
        raise Stop(2, "--seconds for %s must be from %d to %d" % (a.model, low, high))
    if a.ratio not in spec["ratios"]:
        raise Stop(2, "--ratio must be one of: %s" % ", ".join(spec["ratios"]))
    groups = [("image", a.ref_image), ("video", a.ref_video), ("audio", a.ref_audio)]
    if a.last and not a.first:
        raise Stop(2, "--last needs --first")
    if a.first and any(g for _, g in groups):
        raise Stop(2, "--first and --last cannot be combined with reference files")
    for (kind, given), limit in zip(groups, spec["refs"]):
        if len(given) > limit:
            raise Stop(2, "%s takes at most %d reference %s files" % (a.model, limit, kind))
    cost = price if spec["unit"] == "video" else price * a.seconds
    lines = ["%s, %s, %d s, %s" % (a.model, res, a.seconds, a.ratio), "estimated cost: %s" % usd(cost)]
    if a.ref_video and spec["ref_video_billed"]:
        cost += price * 30
        lines.append("Reference video seconds are billed too, up to 30 s. Up to %s is reserved and the unused part comes back." % usd(cost))
    if not confirm(a, cost, lines):
        return
    body = {"model": a.model, "prompt": a.prompt, "seconds": a.seconds, "resolution": res, "aspect_ratio": a.ratio}
    if a.first:
        body["input_reference"] = media(a.first, "image")
    if a.last:
        body["last_frame"] = media(a.last, "image")
    for kind, given in groups:
        if given:
            body["reference_%s_urls" % kind] = [media(x, kind) for x in given]
    if a.audio is not None:
        body["generate_audio"] = a.audio
    wait(submit("/v1/videos", body), a.wait, a.out)


def cmd_image(a):
    spec = pick(prices(), a.model, "image")
    size, price = tier(spec, a.size, "--size")
    if not 1 <= a.n <= 4:
        raise Stop(2, "--n must be from 1 to 4")
    if len(a.ref_image) > spec["refs"]:
        raise Stop(2, "%s takes at most %d reference images" % (a.model, spec["refs"]))
    cost = price * a.n
    if not confirm(a, cost, ["%s, %s, %d image(s)" % (a.model, size, a.n), "estimated cost: %s" % usd(cost)]):
        return
    body = {"model": a.model, "prompt": a.prompt, "size": size, "n": a.n}
    if a.ratio:
        body["aspect_ratio"] = a.ratio
    if a.ref_image:
        body["image_urls"] = [media(x, "image") for x in a.ref_image]
    wait(submit("/yscrouter/v1/images", body), a.wait, a.out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("models", help="list models and prices")
    m.add_argument("--kind", choices=["video", "image"])
    m.set_defaults(run=cmd_models)
    paid = argparse.ArgumentParser(add_help=False)
    paid.add_argument("prompt")
    paid.add_argument("--yes", action="store_true", help="really submit; without it only the price is shown")
    paid.add_argument("--max-cost", type=float, help="refuse to submit above this many US dollars")
    paid.add_argument("--wait", type=int, default=90, help="seconds to wait before handing over to `wait` (default 90)")
    paid.add_argument("--out", help="file to save to; an existing file is never overwritten")
    paid.add_argument("--ref-image", action="append", default=[], help="link or local file, can be repeated")
    v = sub.add_parser("video", parents=[paid], help="generate a video")
    v.add_argument("--model", default="seedance-2.6-flash")
    v.add_argument("--seconds", type=int, default=5)
    v.add_argument("--resolution", default="720p")
    v.add_argument("--ratio", default="16:9")
    v.add_argument("--first", help="first frame: link or local image")
    v.add_argument("--last", help="last frame, needs --first")
    v.add_argument("--ref-video", action="append", default=[])
    v.add_argument("--ref-audio", action="append", default=[])
    v.add_argument("--audio", dest="audio", action="store_true", default=None, help="ask for sound")
    v.add_argument("--no-audio", dest="audio", action="store_false", help="ask for a silent video")
    v.set_defaults(run=cmd_video)
    i = sub.add_parser("image", parents=[paid], help="generate images")
    i.add_argument("--model", default="banana-pro")
    i.add_argument("--size", default="1K")
    i.add_argument("--n", type=int, default=1)
    i.add_argument("--ratio")
    i.set_defaults(run=cmd_image)
    w = sub.add_parser("wait", help="wait for a task and download it")
    w.add_argument("task")
    w.add_argument("--wait", type=int, default=90)
    w.add_argument("--out")
    w.set_defaults(run=lambda a: wait(a.task, a.wait, a.out))
    a = p.parse_args(argv)
    try:
        check_base()
        a.run(a)
        return 0
    except Stop as e:
        print("error: %s" % e if e.code != 3 else str(e), file=sys.stderr)
        return e.code
    except OSError as e:
        print("error: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
