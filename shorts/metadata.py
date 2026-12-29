"""Generate publishing metadata and clean/hero thumbnail frames for InnerWorks Shorts."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from engine3d import FONT_COND, FONT_BOLD

OUT = Path('out')


def build_metadata(tim: dict, slot_iso: str | None = None) -> dict:
    """Create SEO-ready YouTube metadata without touching live account settings."""
    series = tim.get('series', 'InnerWorks Stories')
    part = int(tim.get('part', 1))
    title = tim.get('title', '').strip()
    if '#Shorts' not in title and len(title) <= 88:
        title = f"{title} #Shorts"

    hashtags = tim.get('hashtags') or ['#Shorts', '#Animation', '#InThisTown', '#3DAnimation', '#Storytime']
    clean_tags = [h if h.startswith('#') else '#' + h for h in hashtags]
    hash_line = ' '.join(dict.fromkeys(clean_tags))

    voices = tim.get('voices_used', {})
    if voices:
        nar_lbl = voices.get('narrator', 'Piper TTS')
        ch_lbl = voices.get('character', '')
        voice_note = f"Synthetic voices: {nar_lbl}" + (f" & {ch_lbl}" if ch_lbl and ch_lbl != nar_lbl else '') + " (local Piper, free MIT models)."
    else:
        voice_note = "Synthetic narration with Piper (LJ Speech)."

    desc = (
        f"{tim.get('description', '').strip()}\n\n"
        f"Series: {series} (Part {part})\n"
        f"Original InnerWorks 3D animation. Original procedural music & sound effects. {voice_note}\n\n"
        f"{hash_line}"
    )

    from publisher import fingerprint
    meta = {
        'id': tim['id'],
        'series': series,
        'part': part,
        'episode_number': tim.get('number', part),
        'title': title,
        'description': desc,
        'hashtags': list(dict.fromkeys(clean_tags)),
        'tags': ['iw-' + tim['id'], 'script-' + fingerprint(tim), series, f'Part {part}', 'InnerWorks', '3D Animation', 'Story Shorts'],
        'category_id': '1',
        'default_language': 'en',
        'self_declared_made_for_kids': False,
        'recommended_slot_ist': slot_iso or 'Mon/Wed/Fri 19:00 Asia/Kolkata (run plan for exact open slot)',
        'thumbnails': {
            'clean': 'out/thumbnail_clean.jpg',
            'hero': 'out/thumbnail.jpg',
        },
        'resolution': f"{tim.get('out_w', 720)}x{tim.get('out_h', 1280)}",
        'fps': 30,
        'duration_seconds': 30.0,
    }
    (OUT / 'metadata.json').write_text(json.dumps(meta, indent=2))
    return meta


def export_thumbnails(tim: dict, frame_fn):
    """Render crisp clean & hooked 1080x1920 thumbnail-ready frames from the peak visual moment."""
    hook_t = float(tim.get('thumbnail_time', 0.25))
    # Clean frame without caption overlay
    clean = frame_fn(hook_t, show_caption=False)
    clean_enh = ImageEnhance.Contrast(ImageEnhance.Color(clean).enhance(1.08)).enhance(1.06)
    clean_enh.save(OUT / 'thumbnail_clean.jpg', quality=95)

    # Hero thumbnail with bold crisp title badge in upper third
    hero = clean_enh.copy()
    d = ImageDraw.Draw(hero, 'RGBA')
    W, H = hero.size
    sc = H / 1920.0
    label = tim.get('thumbnail_text', tim.get('ending', 'WATCH TILL END')).upper()
    sub = f"{tim.get('series', 'INNERWORKS').upper()} · EP {tim.get('part', 1)}"
    f_big = ImageFont.truetype(FONT_COND, int(104 * sc))
    while f_big.getlength(label) > W * 0.84:
        f_big = ImageFont.truetype(FONT_COND, f_big.size - 4)
    f_sub = ImageFont.truetype(FONT_BOLD, int(40 * sc))
    # Subtle top gradient scrim so text pops on any frame
    scrim = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(int(H * 0.28)):
        a = int(160 * (1.0 - y / (H * 0.28)) ** 1.4)
        sd.line((0, y, W, y), fill=(8, 12, 24, a))
    hero = Image.alpha_composite(hero.convert('RGBA'), scrim).convert('RGB')
    d = ImageDraw.Draw(hero, 'RGBA')
    d.text((W // 2, int(H * 0.11)), sub, font=f_sub, fill='#FFD166', anchor='mm',
           stroke_width=max(2, int(6 * sc)), stroke_fill='#0E1220')
    d.text((W // 2, int(H * 0.185)), label, font=f_big, fill='#FFFFFF', anchor='mm',
           stroke_width=max(4, int(12 * sc)), stroke_fill='#0E1220')
    hero.save(OUT / 'thumbnail.jpg', quality=95)
    print('Exported thumbnail_clean.jpg and thumbnail.jpg')
