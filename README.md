## InnerWorks 3D Shorts for Google Antigravity

[Start here](shorts/README.md) for the 30-second animation demo, scheduled production, channel authorization and quality review. Run `bash shorts/run.sh demo` in a Linux environment with the listed dependencies. The earlier science pipeline below is separate. Enable only one publisher.

# InnerWorks Cloud Factory (no-card prototype)
**Purpose:** run an independent English science-curiosity Shorts workflow without the owner's laptop or Dot. This is an experimental hobby prototype, not a guaranteed production host or guaranteed YouTube revenue.

## Architecture
1. Google Apps Script time trigger starts one daily job and polls only when a job is pending.
2. Authenticated Render free web service picks an unused source-backed topic, asks Cloudflare Workers AI to write a 6–8-shot narrative, checks it again with a separate editorial pass, generates detailed dimensional 3D backgrounds and recurring environment references with FLUX.2 klein-4b, directs a deterministic original stickman rig, narrates with Deepgram Aura-1, animates body, arms, legs, expressions, movement, props, camera tracking and captions with Pillow and FFmpeg and exports a vertical MP4.
3. Apps Script downloads the finished MP4, verifies the exact InnerWorks channel, uploads via the Advanced YouTube service, and optionally schedules the video on YouTube. The script itself retains used-topic IDs and an uncertainty marker to avoid duplicate uploads across Render restarts.
4. In the default test mode, one private video is uploaded and the system pauses until the owner watches it and explicitly turns on automatic publishing.

## Free-tier boundaries
Keep Cloudflare **Workers Free** and Render **Free** with no card/payment method. Do not enable paid tiers. Cloudflare gives a shared 10,000-neuron/day free allowance; the planned single episode is expected to fit comfortably, but actual billing/model availability must be checked in the dashboard and any 403/429 causes a skip. Render free web services have cold starts, may restart or be suspended, have no persistent disk, and are intended for hobby/test applications rather than production. The service only wakes for real render/status requests and does not run keepalive pings. It can time out or skip a day. Do not treat free capacity as guaranteed. Google Apps Script personal-account quotas apply; a request may fail; no refund or income guarantee. The Apps Script default Google Cloud project normally enables its API automatically, unlike standard Cloud projects. If YouTube rejects publishing due to project restrictions, stop and use Studio for manual scheduling; do not bypass compliance.

Relevant official docs:
- https://developers.cloudflare.com/workers-ai/platform/pricing/
- https://developers.cloudflare.com/workers-ai/models/flux-2-klein-4b/
- https://developers.cloudflare.com/workers-ai/models/aura-1/
- https://render.com/docs/free
- https://developers.google.com/apps-script/guides/services/advanced
- https://developers.google.com/apps-script/advanced/youtube
- https://developers.google.com/apps-script/guides/services/quotas

## Deployment (one-time)
1. Create a private source repository containing this project. Never commit keys.
2. Create the free Cloudflare account, use the Workers AI REST token guide to make a limited scoped API token for only Workers AI. Account ID and token go into Render environment secrets, not the repo/chat.
3. In Render create a **Free Web Service** from that repo, Docker runtime. Set environment variables `CF_ACCOUNT_ID`, `CF_AI_TOKEN`, and a newly generated random 32+ character `RENDER_SECRET`. Use the HTTPS onrender.com URL. Do not add a payment method. Do not expose these credentials in a public GitHub repo. Use a private repo.
4. Open https://script.google.com/ and create a **private** Apps Script project owned by the InnerWorks Google account. Put the contents of `apps-script/Code.gs` in Code.gs. Enable YouTube Data API v3 via Services +. In Project Settings show appsscript.json, replace its contents with the supplied manifest. Private script, no web-app deployment required.
5. Add Script Properties `RENDER_URL` (exact service URL), `RENDER_SECRET` (same secret; never paste token in source) `CHANNEL_ID` (your own channel ID, never the public repository) and `AUTO_PUBLISH=false`. The project has no direct Cloudflare key. Run `checkChannel()` and approve the one-time Google scopes only if the correct InnerWorks channel appears; if wrong channel, stop. The script checks the channel ID each time.
6. Run `install()` and then `startDaily()` to start a private test. The status poller runs every five minutes and will upload the ready video privately. Check Apps Script Executions and Studio. The engine must be tested with real Cloudflare credentials, Render limits, and the destination YouTube account before launch.
7. Inspect the first private Short, verify visuals, fact accuracy, pacing, audience settings and actual free-tier usage. If satisfied, run `enableAutopublish()`. The script makes one eligible video each day, scheduling 18:30 IST (changes to an hour later if needed). The first private test is not automatically published; publish it only if approved. To pause use `pausePublishing()` (no new public schedules) or `stopFactory()` (removes triggers; previously scheduled YouTube releases remain). The user controls those from Studio.
8. If an upload fails after beginning, the `UPLOAD_UNCERTAIN` marker blocks further posts until the owner checks Studio and reconciles the state. Never clear this automatically. If the content gate fails, the run skips rather than inventing filler. After 9 initial source-backed topics, new unique astronomy facts are selected from the official NASA APOD text RSS feed; no source media downloaded or copied.

## Quality
Detailed FLUX dimensional backgrounds + consistent custom round-head stick figures, 6–8 cinematic scenes, actual walking, running, pointing, jumping, reacting, floating, prop animation, camera tracking, 15fps rig animation encoded at 24fps, single-beat speech, large captions and level-controlled audio. It uses original stickman artwork and camera language, not a copy of another channel. The 3D-look world itself is generated as a still background, and the rig is animated in front of it; it does not promise arbitrary photorealistic image-to-video. Independent LLM review and technical checks help but cannot guarantee truth, taste, monetization eligibility or visual quality. The owner should periodically review videos and turn off autopublishing if quality drops; no imitation of real creators, copyrighted TV characters/music or recycled clips. Human approval is required for the first public release and to switch on unsupervised uploads.

## Local validation
`python -m unittest -v test_engine` uses no network; `node --check < apps-script/Code.gs` syntax-checks the script. The renderer was exercised with existing original illustrations and narration fixtures, not live provider-generated images. The free hosts, Cloudflare token, model generation, and real automated YouTube upload are still unverified until setup. 

### Character performance update

The renderer now uses shaded spherical heads, soft contact shadows, an articulated dark-line silhouette, time-aware gait and gestures, anticipation/recoil/follow-through, asymmetric faces, and larger reaction close-ups. Additional actions include reach, shrug, facepalm, inspect, and stumble. Dynamic high-contrast caption phrases accent important words. The rig runs at 20 FPS and exports a 24 FPS vertical MP4. The system still uses original backdrops, public factual sources, a private-first upload gate, and the same free-service scope. Cloud end-to-end performance remains to be verified.
