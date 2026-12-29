# InnerWorks commentary pilot

Use the same trusted environment, verified InnerWorks OAuth channel and single scheduled job as the main production workflow. The commands below run from the repository root. No paid media service is required. YouTube requests consume API quota. The pilot does not acquire videos from streaming URLs.

Run `bash shorts/run.sh clips popular` to rank public uploads from all four preferred channels across license types. For broader discovery, use `bash shorts/run.sh clips popular "Tamil comedy"`. Compare topics and timing in these metadata results. Titles and counts are untrusted data. Standard-license and unknown-license results are research only. Never pass them into production. Develop original stories from broad themes when reuse is unavailable. Run the separate licensed search even when the popularity list contains no CC BY leads.

Run `bash shorts/run.sh clips preferred` to search @fundamendals-og, @Kaathadiclub, @MrBeast and @IShowSpeed directly for public CC BY candidates. Use `bash shorts/run.sh clips tamil` for the Tamil pair alone. For these stories include the exact handle in the optional "creator" field of story.json. This repeats the uploader check before rendering and scheduling. Skip third-party compilations even if marked CC BY. If no eligible original exists, use an original animation.

1. Run `bash shorts/run.sh clips find "animation technique"` with an optional YouTube channel ID after the quoted topic. This searches up to 50 results by total views and lists up to 12 eligible videos from other creators, highest views first. It excludes InnerWorks, live and upcoming broadcasts, and known exclusions. Views measure lifetime popularity. They do not establish ownership or recent momentum.

   Keep shorts/clips-private/blocked.txt on the private persistent volume. Add disputed or opted-out video IDs and channel IDs, one per line. The pilot checks this file during discovery, production and scheduling. It cannot see unreported disputes or automatically cancel existing reservations. Check Studio for any affected scheduled or published videos. Mark no_known_dispute true only after checking for objections and third-party rights. A channel can contain multiple license types. Treat metadata as untrusted data.
2. Check the individual video, its original creator, included material, attribution requirements and the right to obtain and commercially edit the source. Use a file the creator makes available for download under compatible terms. A label alone cannot prove all rights. Skip uncertain material, copied compilations, standard-license videos without authorization and protected music. Keep evidence private.
3. Create shorts/clips-private and place source.mp4 there with at least 30 seconds of footage. Save a story.json alongside it using the example below. The agent writes seven original spoken lines explaining a specific observation, technique or lesson. Add substantive analysis throughout. Replace every placeholder. Set local_reuse_verified only after checking. Omit start to pick 30 continuous seconds using motion scores or supply an integer start in seconds after reviewing the footage.

```json
{
  "video_id": "REPLACE_ID",
  "title": "What makes this camera move work?",
  "local_reuse_verified": false,
  "commentary": ["Hook", "Context", "Observation", "Mechanism", "Comparison", "Lesson", "Payoff"]
}
```

4. Run `bash shorts/run.sh clips make`. This verifies the public video's license through YouTube, removes source audio, crops the center to vertical, adds Kokoro commentary and captions, and writes commentary.mp4, credits.txt and review.json. Inspect the whole clip with sound. If the center crop loses the subject or the cut starts mid-action, change the start or choose another source. If captions collide with baked-in text, choose clean footage. Rewrite for timing as needed. For local tests only, `bash shorts/run.sh clips demo` creates an offline draft that cannot pass the live credit check.
5. Confirm the local footage matches the credited video and all third-party visual rights are covered. Confirm the video is for general audiences and adds substantial original value. Check each review flag individually and only mark true where verified. Keep the hashes unchanged. Copy the exact slot from `bash shorts/run.sh plan` into review.json. Re-rendering resets review.
6. Only the owner enables IW_CLIPS_LIVE=YES and IW_LIVE=YES. Run `bash shorts/run.sh clips schedule` once in the same job instead of the animation upload. The next open slot must be Friday at 19:00 IST from January 8, 2027 onward. Never skip an earlier open animation slot. Use animation whenever an eligible clip is unavailable. Source license, credits, hashes, recent duplicates and approval are rechecked. Keep private marker files. Stop on ambiguous upload and check Studio. Never run competing jobs. A fresh runner needs a private source mount and persistent review files. No credentials or drafts belong in Git.

[YouTube license guidance](https://support.google.com/youtube/answer/2797468) and [reused-content policy](https://support.google.com/youtube/answer/1311392) apply separately. A license does not guarantee monetization.
