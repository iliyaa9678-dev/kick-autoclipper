# Kick AutoClipper v2.1

Experimental archive-to-Telegram pipeline for the public Kick channel `poyouldige`.

## What it does
- Checks the channel VOD playlist every 30 minutes.
- Downloads the newest public VOD using yt-dlp.
- Ranks candidate moments using 5-second RMS audio energy windows.
- Produces up to two clips, each 30–60 seconds. Duration is variable: short spikes get shorter clips; sustained high-energy moments get longer clips.
- Uses FFmpeg to stack a webcam crop above a gameplay crop in a 1080x1920 frame.
- Sends MP4 clips to Telegram and records the processed VOD ID.

## Important limitations
- Experimental: Kick may change its public VOD pages/stream delivery and yt-dlp extraction may stop working.
- Only public VODs that yt-dlp can access are processed. Do not bypass access controls.
- Moment selection is an audio-loudness heuristic, not semantic AI. It may choose loud game effects rather than genuinely funny/skillful moments.
- The webcam is embedded in the same video frame, not a separate track. Fixed crop rectangles are required and may need calibration against a real VOD frame.
- The supplied screenshot shows webcam in the upper-left. The gameplay crop should avoid that overlay. Screenshot pixel coordinates are not guaranteed to match the actual VOD resolution, so do not copy pixel coordinates blindly.
- Large VODs may exceed free runner time, storage, bandwidth, or platform quotas. Free use is not guaranteed unlimited.
- Only edit/repost content with the creator's permission and in compliance with platform terms.

## Setup
1. Create a public GitHub repository and upload these files, preserving `.github/workflows/autoclip.yml`.
2. In Settings → Secrets and variables → Actions → Secrets, add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
3. In Settings → Secrets and variables → Actions → Variables, add integer values for `WEBCAM_X`, `WEBCAM_Y`, `WEBCAM_W`, `WEBCAM_H`, `GAME_X`, `GAME_Y`, `GAME_W`, `GAME_H`.
4. Open Actions → Kick AutoClipper → Run workflow.

Coordinates are pixel values in the actual downloaded VOD frame. The output layout reserves 570 px height for webcam and 1350 px for gameplay. Calibrate coordinates using a frame from the actual VOD, not the chat screenshot.

## Variable clip duration
The script selects between 30 and 60 seconds based on how many nearby 5-second audio windows remain above 55% of the candidate's RMS energy. This is a simple heuristic and can be improved later with speech transcription or visual event detection.
