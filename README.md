# Seedance video skill for Codex, Claude Code and other coding agents

Ask your coding agent for a video or an image and get the file back. Works with Seedance 2.6, 2.5 and 2.0, Wan 3.0, GPT Image, Nano Banana and more, through one API key.

> Make a 5-second vertical clip of a skincare bottle rising out of water. Keep it under $0.50.

The agent shows you the price first, generates only after you agree, waits for the result and saves it in your project.

**Before you install:** the skill is free and open source, but it calls [yscRouter](https://ysc666.xyz/en/), a paid third-party API platform. We run it, and this repo is ours. There is no free credit, the smallest top-up is $5, and top-ups are not refundable. Failed tasks are not charged.

[中文说明](#中文说明)

## Install

```bash
npx skills add 15249287611/seedance-video-skill -g
```

Pick your agents when it asks. To install by hand, copy the folder `skills/seedance-video` to:

| Agent | Folder |
|---|---|
| Codex | `~/.agents/skills/seedance-video` |
| Claude Code | `~/.claude/skills/seedance-video` |

You need Python 3.8 or newer. There are no packages to install.

## Add your key

1. [Sign up](https://ysc666.xyz/sign-up) and add credit in your [Wallet](https://ysc666.xyz/wallet).
2. Create a key on the [API Keys](https://ysc666.xyz/keys) page.
3. Set it in the shell where you start your agent:

```bash
export YSCROUTER_API_KEY="sk-..."
```

Do not paste the key into the chat. Anyone who has it can spend your balance. If your agent was already running, restart it so it sees the variable.

Codex blocks network access in its default sandbox, so approve the command when it asks.

## Use it

Just ask. If the agent does not pick the skill by itself, name it: `$seedance-video` in Codex, `/seedance-video` in Claude Code.

- "What would a 10-second 1080p Seedance clip cost?"
- "Animate `hero.png` with a slow push-in, 5 seconds, 720p."
- "Test this prompt in 480p first, then make the final version in 1080p. Budget $1."

You can also run the script yourself:

```bash
cd skills/seedance-video
python3 scripts/yscrouter.py models
python3 scripts/yscrouter.py video "A paper boat drifting down a rainy street"          # price only
python3 scripts/yscrouter.py video "A paper boat drifting down a rainy street" --yes    # generate
```

## How it protects your balance

- Without `--yes` it only prints the price. Nothing is submitted.
- `--max-cost 0.50` refuses anything that could cost more.
- A submission is sent once and never repeated automatically, so a network problem cannot charge you twice.
- If your agent stops waiting, `yscrouter.py wait TASK_ID` picks the task up again at no extra cost.
- Prices are read from yscRouter each time. If the price list cannot be read, nothing is submitted.
- The key is only sent to yscRouter and is never printed or saved.

Local files you name, such as `--first photo.png`, are uploaded to yscRouter and passed to the model provider. Do not send confidential material.

## Tests

```bash
python3 -m unittest discover -s tests
```

They run against a local stand-in for the API and cost nothing.

## 中文说明

给 Codex、Claude Code 等编程工具用的视频生成技能。装好后直接说「帮我生成一段 5 秒的竖屏视频」，它会先报价，你同意后再生成，完成后把文件存到项目里。支持 Seedance、Wan、GPT Image、Nano Banana 等模型。

技能免费开源，生成要用 [yscRouter](https://ysc666.xyz) 的付费接口，这是我们自己的平台。没有免费额度，最低充值 $5，充值后不退款，任务失败不收费。

1. 安装：`npx skills add 15249287611/seedance-video-skill -g`
2. 在 [API 密钥](https://ysc666.xyz/keys)页面新建密钥，在终端里设置 `export YSCROUTER_API_KEY="sk-..."`，不要把密钥贴进对话。
3. 直接提要求，例如「先用 480P 试一下这段提示词，预算 $1」。

详细说明见 https://ysc666.xyz/guide/seedance-skill-codex-claude-code/ 。

## License

MIT. yscRouter is an independent platform and is not affiliated with ByteDance, OpenAI, Anthropic or the other companies named here.
