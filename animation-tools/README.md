# Animation skills for InnerWorks

Antigravity discovers the 16 project entries under [.agents/skills](../.agents/skills). These are adapters for [Artem Novitckii’s MIT-licensed collection](https://github.com/artemnovitckii/claude-animation-skills/tree/e225238a715e5533c0c8f1579eb159a2b849760a). The [license](LICENSE) is included. Each adapter points to the full pinned guide and its matching engine, fetched together into the ignored .agents/animation-pack directory. The project does not require Claude Code. Ask Antigravity for a skill by name in ordinary language.

## Setup

Open the repository root on main. Use a trusted, uncredentialed Linux build environment with Python 3.12, venv, FFmpeg, Node 22 or 24, npm and Chromium system libraries. The adapters install the local kit on first use. To preinstall everything including local voice generation and English word timing, run this in the repository root.

```bash
python3 animation-tools/install.py --voice
python3 animation-tools/install.py --check --voice
source animation-tools/env.sh
```

Omit --voice for the visual tools only. Allow several GB of disk space and internet access for initial downloads. The setup uses pinned upstream code, Playwright Chromium, Three.js, GSAP and HyperFrames. Voice setup adds Kokoro and the [sherpa-onnx export of NVIDIA Parakeet TDT 0.6B v2](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models) with [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) weights. Check upstream dependency and asset licenses for your intended release. No paid speech service or API key is needed. A new ephemeral worker may need to reinstall dependencies.

## Choose a skill

- For block-style or retro 3D scenes use roblox, minecraft, low-poly, ps2 or sims.
- For explainers use stick-figure, breakdown, kurzgesagt, vox, zach-3d-films or zach-d-films. The two zach names share an engine.
- For charts and motion design use graph, map-route, dan-koe, minimalistic-graphics or anthropic.

Try asking Antigravity to use low-poly to draft an original four-second shot of a courier at a floating railway station and show two preview frames. Keep original characters, designs and audio. Never upload a template demonstration.

## Quick visual check

After setup, in the same shell, create two local graph snapshots with synthetic test numbers.

```bash
work=$(mktemp -d)
printf '%s\n' '{"values":[0,3,7,12,16],"label":"Animation tools"}' > "$work/test.json"
python3 "$IW_ANIM_ROOT/skills/graph/build.py" "$work/test.json" --snap 1,3
ls "$work/test.snaps"
```

These tools create individual shots or drafts. They do not replace the existing 30-second production pipeline, review controls, channel settings or scheduled jobs. Keep publisher credentials outside the animation build environment.
