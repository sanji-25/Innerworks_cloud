# Source from the repository root after running install.py.
export IW_ANIM_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.agents/animation-pack" && pwd)"
export KIT="$IW_ANIM_ROOT/kit"
for shell in "${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}"/chromium_headless_shell-1148/chrome-linux/headless_shell; do
  if [ -x "$shell" ]; then export HYPERFRAMES_BROWSER_PATH="$shell"; fi
done
export GL=swiftshader
