---
name: low-poly
description: "Makes a PS1/N64-era low-poly 3D animation for a reel, in the style of \"low poly shorts\". Use for /low-poly requests."
---

# InnerWorks · low-poly

Use the project-local Artem Novitckii animation pack. In a trusted Linux build checkout without publishing credentials, run the following from the repository root.

```bash
python3 animation-tools/install.py --check || python3 animation-tools/install.py
source animation-tools/env.sh
SKILL_DIR="$IW_ANIM_ROOT/skills/low-poly"
```

Read `.agents/animation-pack/skills/low-poly/SKILL.md` and use that directory as the base for all templates, scripts and references. Keep the environment exports in effect for build commands. Follow the linked recipe using original content. Use local tools and free voices only. Do not run global installers, use paid services, copy protected assets, or publish sample scenes. Render into a new scratch directory. Inspect the resulting frames and audio before delivery. For InnerWorks releases keep the existing 30-second format, review and publishing controls.

[Source and license](../../../animation-tools/README.md)
