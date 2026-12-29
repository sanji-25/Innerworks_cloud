# InnerWorks Shorts for Antigravity

Generate a narrated 30-second vertical animation with one command. The project includes an original CPU 3D renderer, an offline Kokoro voice cast, shot timing, one-word captions, a contact sheet, automated checks and a separate YouTube scheduler. No Roblox Studio, display, GPU or paid generation API is required. This workflow is independent of the root science-video prototype.

## First run

Open sanji-25/Innerworks_cloud on main in Google Antigravity. Select a trusted Linux environment (Ubuntu 24.04, Python 3.12 recommended) and paste this:

> Read shorts/README.md and the bundled roblox-in-this-town skill. Install missing free dependencies listed there. Run bash shorts/run.sh skills, then bash shorts/run.sh test and bash shorts/run.sh demo. Show me shorts/out/episode.mp4 and shorts/out/review.jpg. Do not publish this demo or modify any account settings.

On Debian or Ubuntu the system dependencies are available with:

    sudo apt-get update
    sudo apt-get install -y python3 python3-venv g++ ffmpeg fonts-dejavu-extra fonts-dejavu-core
    bash shorts/run.sh test
    bash shorts/run.sh demo

The runner creates shorts/.venv and downloads the model once per environment. Allow access to PyPI, GitHub Releases and their download hosts. Work from the repository root. Generated files are private scratch outputs, overwritten by the next render. Export them before closing an ephemeral environment.

## Comparing passes

This workflow adapts [Baptiste O’Donovan’s tutorial](https://youtu.be/BmPheKM-Jgc) and its [resources](https://www.freshstack.ai/resources/claude-3d-animation). Run `bash shorts/run.sh skills` once per checkout for the optional [reverse-video](https://github.com/kelano86/reverse-video) and [style-short](https://github.com/kelano86/style-short) guides. The installer verifies pinned GitHub archives and extracts them with their licenses under .agents/skills. Reload the workspace if needed. It does not run their scripts or install their external dependencies. Keep the local copies out of Git. The built-in comparison tools work independently in fresh cloud jobs.

After a first make, inspect out/looks.jpg for the sunset, ice and jade versions of the same shots. Choose a palette and revise staging or timing. Run make again for the same episode, then `bash shorts/run.sh compare`. Check out/comparison.jpg for paired frames and out/direction.json for pace, estimated motion, level and peak measurements. Large frame differences can also reflect flashes or movement. They are not a cut count. Listen to out/listen.wav in order. It contains the first seven seconds of raw narration, timed narration and encoded mix with short gaps and approximate level matching. Review the entire MP4 too. The next render replaces these outputs. Cached voice takes are private.

## New stories

The recurring Antigravity agent is the writer and director. The shell alone renders a script and cannot research trends or independently judge visual quality. Borrowed Seconds uses four distinct synthetic voices. Set speakers in episode.json to one role per shot, using narrator, clockmaker, mira, shadow or guard. Narrator is the default. Keep roles consistent within a series. The clockmaker, Mira and shadow use speech energy to drive mouth opening when visible. Fast strikes use short shutter samples. Optional Blender 4.3 bakes a brass watch face with Cycles on the CPU. Install Blender on the host before running demo to use it. Without Blender, the procedural dial remains available. The rest of the film uses the project's articulated CPU renderer. Word timings are estimated per line. Full lip sync and exact word alignment are not included. Every new story needs fresh staging. The 3D style is original and the example is a starting point.

Use shorts/example.json as a schema for shorts/episode.json. The seven shot names, in any order, select town, mark, mentor, attack, catch, return or shadow. Each shot takes one narration line. The end card is automatic. Set palette to sunset, ice or jade. The SECONDS badge turns on the sample clock effects. Use a short ending (16 characters or fewer). Keep stable series and episode IDs. Run bash shorts/run.sh make. See AUTOMATION.md for directing, performance rules and review format.

## Connect the channel once

The Google account funding Antigravity can differ from the YouTube channel owner. A Studio browser login cannot authorize this program. Do not paste tokens in chat, commit them or put them in a public environment.

1. On a trusted computer with a browser, create a Google Cloud project and enable YouTube Data API v3 and YouTube Analytics API. Configure Google OAuth for the owner, create a Desktop app client and download its JSON outside the checkout. Review Google's consent, verification, API audit and quota requirements before relying on public releases. External apps left in Testing can lose authorization after seven days. Use only the free quota. Do not enable billing.
2. Get the exact InnerWorks channel ID from YouTube Studio. On the trusted computer with Python installed, run the following commands from shorts/ in a terminal. Replace the two placeholders. On Windows PowerShell use $env:IW_CHANNEL_ID="UC..." instead of export.

       python -m pip install -r requirements.txt
       export IW_CHANNEL_ID='UC...'
       python publisher.py auth /absolute/path/to/desktop-client.json

   Choose the InnerWorks owner and channel. This uses a browser on the same machine with loopback OAuth. The program checks both name and ID and saves a private file at ~/.innerworks/youtube.token. Store it like a password. For local runs keep this file on the host. For cloud use, only on a trusted private Antigravity environment, configure IW_CHANNEL_ID and the file's entire JSON as the protected environment secret IW_YOUTUBE_JSON. If safe secret storage is unavailable, use a trusted local automation instead. Never put credentials into setup scripts. Anyone able to edit code in a credentialed environment could access them. Use only reviewed code on main. Revoke access through Google Account if compromised.
3. Run bash shorts/run.sh plan in Antigravity. Check the channel and next slot. If the API cannot return channel data or analytics, fix access before enabling the schedule. A reviewable local demo does not demonstrate live publishing.
4. Disable competing publishers first, including the ChatGPT task “Produce and schedule InnerWorks Shorts” and any active Apps Script trigger for this channel. Keep existing YouTube Studio reservations. Set IW_LIVE to YES in the trusted environment only when ready. Leave unset for draft-only operation. Do not run parallel publishers.

## Turn on recurring production

In Antigravity Web with an eligible Google AI Pro account, open this project and submit:

> /automation Create one cloud automation every Monday, Wednesday and Friday at 09:00 Asia/Kolkata. In each fresh run, read and execute shorts/AUTOMATION.md end to end, using the bundled roblox-in-this-town skill. Prepare one original Short for the next eligible 19:00 IST release. Check YouTube before and after scheduling. If a prior upload is uncertain or any review fails, hold and report. Never purchase anything.

Confirm the trigger, time zone, connected environment and permissions in Antigravity. Local automations need the host available. Cloud capacity, persistent credentials and model quotas depend on the account. The first run may require tool approvals. Verify the first live result in Studio. No GitHub Action is enabled by this checkout.

Plan checks up to 200 recent uploads. It chooses today's slot with more than two hours of lead time, otherwise the next Monday, Wednesday or Friday, with a maximum of one future slot beyond today. A scheduled video uses private visibility plus publishAt. Existing slots and recently used scripts, titles and tags are checked again immediately before upload. Local marker files guard retries in the same workspace only. The API cannot prevent races between independent publishers. Check Studio after any uncertain upload, especially if a runner is replaced. Stop by disabling the automation and unsetting IW_LIVE. This does not cancel scheduled videos already in Studio.

## Second pilot

See [CLIPS.md](CLIPS.md) for original commentary over verified CC BY footage. This pilot shares InnerWorks release slots with the animation workflow. It requires its own opt-in and verified review.

## Credits and references

- [laSenu/roblox-in-this-town](https://github.com/laSenu/roblox-in-this-town), MIT. The original guide and license are bundled in .agents/skills/roblox-in-this-town. Its directing methods are adapted for this renderer.
- [Mr Quad's workflow](https://www.youtube.com/watch?v=tLwUxViXynU) inspired the multi-pass checks. No third-party footage, audio or character assets are included.
- [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx) and [model information](https://huggingface.co/hexgrad/Kokoro-82M). The pinned voice pack and model require roughly 354 MB on first use. Further renders use local assets and cached takes. No paid speech API.
- [Antigravity automations](https://antigravity.google/docs/commands/automation/) · [YouTube uploads](https://developers.google.com/youtube/v3/docs/videos/insert) · [OAuth](https://developers.google.com/identity/protocols/oauth2) · [YouTube Analytics](https://developers.google.com/youtube/analytics/channel_reports)
