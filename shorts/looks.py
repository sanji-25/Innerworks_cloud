"""Compare original treatments on the same moving scene before a full render."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

P = Path(__file__).resolve().parent / 'out'
TIM = json.loads((P / 'timings.json').read_text())

def main():
    if TIM.get('renderer') == 'lantern_debt':
        from scenes.lantern_debt import LanternDebtRenderer
        r = LanternDebtRenderer(dict(TIM))
        options = ['amber_dusk', 'moonlit_jade', 'crimson_ember']
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf', 22)
        board = Image.new('RGB', (930, 1680), '#0f1626')
        draw = ImageDraw.Draw(board)
        for col, pal in enumerate(options):
            r._set_palette(pal)
            x = col * 310 + 5
            draw.text((x + 150, 28), pal.replace('_', ' ').upper(), fill='white', font=font, anchor='mm')
            for row, (beat, frac) in enumerate([(0, 0.25), (3, 0.56), (6, 0.45)]):
                ts = float(r.B[beat] + r.D[beat] * frac)
                frame = r.frame(ts)
                board.paste(frame.resize((300, 533), Image.Resampling.LANCZOS), (x, 56 + row * 542))
        board.save(P / 'looks.jpg', quality=94)
        print('Saved out/looks.jpg for', options)
        return

    import render as r
    options = ['sunset', 'ice', 'jade']
    font = ImageFont.truetype(r.F, 22)
    board = Image.new('RGB', (750, 1410), '#111827')
    draw = ImageDraw.Draw(board)
    for col, palette in enumerate(options):
        r.TIM['palette'] = palette
        r.CACHE.clear()
        x = col * 250 + 5
        draw.text((x + 120, 27), palette.upper(), fill='white', font=font, anchor='mm')
        for row, beat in enumerate((0, 2, 5)):
            time = r.B[beat] + r.D[beat] * (.31 if row != 2 else .74)
            frame = r.frame(time)
            board.paste(frame.resize((240, 427), Image.Resampling.LANCZOS), (x, 50 + row * 449))
    board.save(r.P / 'looks.jpg', quality=94)

if __name__ == '__main__':
    main()

