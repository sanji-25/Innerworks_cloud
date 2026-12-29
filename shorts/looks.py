"""Compare original treatments on the same moving scene before a full render."""
from PIL import Image, ImageDraw, ImageFont
import render as r

def main():
    options=['sunset','ice','jade']
    font=ImageFont.truetype(r.F,22)
    board=Image.new('RGB',(750,1410),'#111827')
    draw=ImageDraw.Draw(board)
    for col,palette in enumerate(options):
        r.TIM['palette']=palette
        r.CACHE.clear()
        x=col*250+5
        draw.text((x+120,27),palette.upper(),fill='white',font=font,anchor='mm')
        for row,beat in enumerate((0,2,5)):
            time=r.B[beat]+r.D[beat]*(.31 if row!=2 else .74)
            frame=r.frame(time)
            board.paste(frame.resize((240,427),Image.Resampling.LANCZOS),(x,50+row*449))
    board.save(r.P/'looks.jpg',quality=94)
if __name__=='__main__':main()
