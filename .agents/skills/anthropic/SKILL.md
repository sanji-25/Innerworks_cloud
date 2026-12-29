---
name: anthropic
description: "Makes a quiet, film-like \"locked horizon\" animation for a reel, in the style of Anthropic's launch films. Use for /anthropic requests."
---

# InnerWorks · anthropic

Use the project-local Artem Novitckii animation pack. In a trusted Linux build checkout without publishing credentials, run the following from the repository root.

```bash
python3 animation-tools/install.py --check || python3 animation-tools/install.py
source animation-tools/env.sh
SKILL_DIR="$IW_ANIM_ROOT/skills/anthropic"
```

Read `.agents/animation-pack/skills/anthropic/SKILL.md` and use that directory as the base for all templates, scripts and references. Keep the environment exports in effect for build commands. Follow the linked recipe using original content. Use local tools and free voices only. Do not run global installers, use paid services, copy protected assets, or publish sample scenes. Render into a new scratch directory. Inspect the resulting frames and audio before delivery. For InnerWorks releases keep the existing 30-second format, review and publishing controls.

[Source and license](../../../animation-tools/README.md)
