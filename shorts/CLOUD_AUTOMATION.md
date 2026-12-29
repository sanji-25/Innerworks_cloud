# InnerWorks Cloud Automation & Cost Guide

This repository includes a subscription-independent, **$0/month** scheduled production pipeline using **GitHub Actions**, **Python 3.12**, **FFmpeg**, the original **C++ CPU 3D rasterizer**, and **free local MIT-licensed Piper TTS voices** (`en_US-lessac-medium`, `en_US-ryan-medium`, `en_US-ljspeech-medium`).

## 1. Recurring Schedule & Buffer

| Setting | Value |
|---|---|
| **Build Trigger (GitHub Actions + Cloud Trigger)** | Mon, Wed, Fri at **03:30 UTC** (**09:00 Asia/Kolkata**) — `.github/workflows/innerworks-shorts.yml` |
| **Content Mix** | **Mon & Wed:** Original InnerWorks animated stories · **Fri:** Eligible explicitly-licensed commentary (Fundamendals, Kaathadi Club, MrBeast, IShowSpeed) with verified CC-BY / written license proof — falling back to original animation when none qualifies |
| **YouTube Release Schedule** | Mon, Wed, Fri at **19:00 Asia/Kolkata** (**13:30 UTC**) |
| **Scheduling Buffer** | Maximum **1 future slot** beyond today (`publisher.py` `slot()`) |
| **Lead-Time Guard** | Same-day slot eligible only if > 2 hours remain |
| **Default Resolution & FPS** | **1080×1920** (exact 9:16, SAR 1:1), **30 FPS**, **900 frames** (**30.00 s**), H.264 + AAC 44.1 kHz stereo |
| **Legacy Demo Mode** | `bash shorts/run.sh demo` stays 720×1280 and is permanently blocked from uploading |

## 2. Operating Costs ($0 / month)

| Component | Tier | Estimated Cost |
|---|---|---|
| GitHub Actions (`ubuntu-latest`) | Public repo unlimited minutes (or 2,000 min/mo private; ~13 runs/mo ≈ 40–60 min/mo) | **$0** |
| Python + C++ Rasterizer + FFmpeg | Open-source local binaries | **$0** |
| Piper TTS (`lessac`, `ryan`, `ljspeech`) | Free MIT ONNX models cached in Actions | **$0** |
| Music Bed & SFX | Original procedural stereo synthesis (`shorts/audio_fx.py`) | **$0** |
| YouTube Data API v3 & Analytics API v2 | Standard free daily quota (10,000 units/day; 1 upload = ~1,600 units) | **$0** |
| Billing / Paid APIs / Subscriptions | None activated or required | **$0** |

> **Important:** A consumer **Google AI Pro / Gemini Pro** subscription does **not** include free paid Gemini API quota. This pipeline never assumes Gemini Pro provides API credits and uses zero paid API keys.

## 3. Honest Free-Infrastructure Limitations

1. **No autonomous creative writing or human ear inside bare GitHub Actions:** Scheduled GitHub Actions can test, render queued episodes in `shorts/queue/`, compute technical/loudness QC metrics, export thumbnails/metadata, inspect YouTube schedule/analytics, and publish *already-reviewed* episodes — **without your laptop or ChatGPT**. However, writing fresh trend-backed stories and genuinely watching/listening to approve `review.json` requires either an interactive/scheduled AI agent session (e.g. Antigravity `/automation`) or your review before setting `review.json`.
2. **Audio review integrity:** Automated tools can verify transcripts, peaks, clipping, silence, and LUFS loudness, **not** subjective vocal naturalness or timbre artifacts. Drafts stay held until listening review is completed.
3. **Public repo artifact visibility:** `sanji-25/Innerworks_cloud` is currently `PUBLIC`. GitHub Actions Artifacts on public repositories can be downloaded by signed-in GitHub users (secrets are never exposed). Make the repository private if you want draft MP4s strictly private (2,000 free min/month easily covers 3 Shorts/week).
4. **OAuth Testing 7-day expiry:** Google Cloud OAuth consent apps left in **Testing** expire refresh tokens every 7 days. Before unattended long-term publishing, complete Google's verification/production requirements or re-authorize weekly.
5. **Studio-only metrics:** `viewed vs swiped away` is not exposed by the public YouTube Analytics API v2; `shorts/analytics.py` reports `engagedViews`, `averageViewPercentage`, `shares`, `subscribersGained`, plus `likeCount`/`commentCount` from Data API v3 without fabricating missing fields.

## 4. Remaining One-Time Authentication Steps

To connect your **InnerWorks** YouTube channel securely (never commit tokens or paste them in chat):

1. On your trusted computer with a browser, create a Google Cloud project (**do not enable billing**). Enable **YouTube Data API v3** and **YouTube Analytics API**.
2. Create an OAuth **Desktop app** client JSON and save it outside the repository.
3. Run from `shorts/`:
   ```bash
   export IW_CHANNEL_ID="UCxxxxxxxxxxxxxxxxxxxxxx"
   python3 -m pip install -r requirements.txt
   python3 publisher.py auth /path/to/desktop-client.json
   ```
   Choose the **InnerWorks** channel owner account. Verify the exact channel ID & name match.
4. Add GitHub Repository Secrets (**Settings → Secrets and variables → Actions**):
   - `IW_CHANNEL_ID`: your exact `UC...` channel ID
   - `IW_YOUTUBE_JSON`: full contents of `~/.innerworks/youtube.token`
   - Leave `IW_LIVE` **unset** for safe draft-only operation. Only set `IW_LIVE=YES` once you have verified a dry-run, disabled competing publishers (including Apps Script triggers / ChatGPT scheduled tasks), and approved live release.
5. To verify auth without uploading, trigger **Actions → InnerWorks Shorts Automation → Run workflow → mode: `plan`**.

## 5. Adaptive Content Strategy (`shorts/analytics.py`)

Follows `shorts/AUTOMATION.md`:
- Compare pilot `engagedViews` and `averageViewPercentage` against the median of 5 comparable Shorts over their first 2 reporting calendar days.
- **Incomplete data (<5 comparables):** Produce a fresh standalone Part 1.
- **Low (below both medians):** Retire after Part 1 and diagnose opening hook (0–3 s) / pacing.
- **Average:** Continue for 2–3 parts depending on results.
- **High (≥ 1.5× median reach and ≥ median retention):** Extend to 4 parts (Part 5 only if results hold).
