---
name: seedance-video
description: Generate AI videos and images with Seedance, Wan, GPT Image or Nano Banana through yscRouter, a paid API. Use when the user asks to create, animate or render a video clip or an image from a prompt, a picture or reference files, or asks what one would cost.
license: MIT
compatibility: Needs Python 3.8+, internet access and a yscRouter API key in YSCROUTER_API_KEY.
---

# Seedance video

Run `scripts/yscrouter.py` in this skill's folder. It needs no packages. Every generation costs the user real money, so follow the steps in order.

## Before the first run

Check that the key exists without printing it:

```bash
test -n "$YSCROUTER_API_KEY" && echo "key is set" || echo "key is missing"
```

If it is missing, ask the user to create one at https://ysc666.xyz/keys (the smallest top-up is $5) and to set `YSCROUTER_API_KEY` in their shell. Never ask them to paste the key into the chat, never print it, and never write it to a file.

## Steps

1. **Show the price.** Run the command without `--yes`. It prints the estimate and charges nothing.

   ```bash
   python3 scripts/yscrouter.py video "A paper boat drifting down a rainy street, slow push-in, cinematic" --seconds 5 --resolution 720p
   ```

2. **Ask.** Tell the user the model, length, resolution and estimated cost, and wait for a yes. A clear budget in their request ("up to $2") counts as a yes within that amount; pass it as `--max-cost`.
3. **Generate.** Run the same command with `--yes`. It prints a task ID, waits up to 90 seconds and saves the file.
4. **If it is still running** (exit code 3), run the `wait` command it prints until it finishes. Most videos take a few minutes. Do not submit again: the task is already paid for.
5. **Report** the saved file and what it cost.

## Commands

| Need | Command |
|---|---|
| Models and current prices | `yscrouter.py models` |
| Text to video | `yscrouter.py video "prompt" --model seedance-2.6-flash --seconds 5 --resolution 720p --ratio 16:9` |
| Animate a picture | add `--first photo.png`, and optionally `--last end.png` |
| Guide characters, style or motion | add `--ref-image a.png`, `--ref-video b.mp4` or `--ref-audio c.mp3`; each can be repeated |
| With or without sound | `--audio` or `--no-audio` |
| Image | `yscrouter.py image "prompt" --model banana-pro --size 1K --n 1` |
| Pick up an earlier task | `yscrouter.py wait task_abc123` |

Links and local files both work. Local files are uploaded to yscRouter, so only send files the user chose. `--first` cannot be combined with reference files.

## Choosing a model

Prices change, so read them from `models` instead of memory.

- Trying out a prompt: `seedance-2.0-mini` in 480p, the lowest price per second.
- Most videos: `seedance-2.6-flash`, 720p or 1080p.
- 4K or many reference images: `seedance-2.6` or `seedance-2.5`.
- One clip longer than 30 seconds: `wan4`, up to 45 seconds.
- Images: `banana-pro` or `image-2.6`.

For several shots, make one cheap test first, show it, then continue with the rest.

## When something goes wrong

- **"could not read the price list" or another connection error**: your sandbox probably blocks network access. Ask the user to approve running this command with network access to ysc666.xyz. Do not work around the sandbox.
- **The key is missing although the user set it**: it must be set in the terminal before the agent starts, so the agent has to be restarted.
- **Exit code 1, "failed, not charged"**: tell the user the reason. Change the prompt or file before trying again; the same input usually fails again.
- **Exit code 4**: the submission may have gone through. Do not repeat it. Ask the user to check https://ysc666.xyz/usage-logs/task first.
- **Quota or balance error**: the user needs to add credit at https://ysc666.xyz/wallet. Top-ups are not refundable.
- **A file that will not load**: links must open without signing in. Try the local file instead.

yscRouter is a third-party platform and is not affiliated with ByteDance or the other model vendors.
