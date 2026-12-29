---
name: zach-3d-films
description: "Makes a 3D cartoon \"what if\" explainer short (9:16) entirely in code with three.js, in the style of Zack D. Use for /zach-3d-films requests."
---

# InnerWorks · zach-3d-films

Use the project-local Artem Novitckii animation pack. In a trusted Linux build checkout without publishing credentials, run the following from the repository root.

```bash
python3 animation-tools/install.py --check --voice || python3 animation-tools/install.py --voice
source animation-tools/env.sh
SKILL_DIR="$IW_ANIM_ROOT/skills/zach-3d-films"
```

Read `.agents/animation-pack/skills/zach-3d-films/SKILL.md` and use that directory as the base for all templates, scripts and references. Keep the environment exports in effect for build commands. Follow the linked recipe using original content. Use local tools and free voices only. Do not run global installers, use paid services, copy protected assets, or publish sample scenes. Render into a new scratch directory. Inspect the resulting frames and audio before delivery. For InnerWorks releases keep the existing 30-second format, review and publishing controls.

[Source and license](../../../animation-tools/README.md)
