"""Estampas de Town en SVG: `diseno(cinta, arriba, abajo, paleta)`. Las letras se dibujan con las fuentes de fuentes/."""
import io
import math
from pathlib import Path

from PIL import Image, ImageFont

FUENTES = Path(__file__).parent / "fuentes"
N,C,G,R,T="#1B2350","#FFF4DC","#F2B544","#E4573D","#2E8F8A"
def P(d,f="none",s="none",w=0): return f'<path d="{d}" fill="{f}" stroke="{s}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'
def O(x,y,r,f,s="none",w=0): return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" stroke="{s}" stroke-width="{w}"/>'
def fuego(x,y,r,c,n=14):
    o=""
    for i in range(n):
        a=2*math.pi*i/n; q=r*(1 if i%2 else .7); o+=P(f"M{x+r*.3*math.cos(a):.1f} {y+r*.3*math.sin(a):.1f} L{x+q*math.cos(a):.1f} {y+q*math.sin(a):.1f}",s=c,w=11)+O(x+(q+17)*math.cos(a),y+(q+17)*math.sin(a),8,c)
    return o
def letras(t,y,size,color,arco,ancho,borde=26):
    # texto en arco: cada letra se gira sobre un círculo
    f=ImageFont.truetype(str(FUENTES / "AlfaSlabOne-Regular.ttf"),200); w=[f.getlength(c)/200*size+size*.03 for c in t]; tot=sum(w); k=min(1,ancho/tot); size*=k; w=[x*k for x in w]; tot*=k
    o=""; x=-tot/2
    for paso in (0,1):
        x=-tot/2
        for c,q in zip(t,w):
            a=(x+q/2)/arco; px=500+arco*math.sin(a); py=y+arco*(1-math.cos(a)); est=f'stroke="{N}" stroke-width="{borde}" stroke-linejoin="round"' if not paso else ""
            o+=f'<g transform="translate({px:.1f} {py:.1f}) rotate({math.degrees(a):.2f})"><text x="0" y="0" text-anchor="middle" font-family="Alfa Slab One" font-size="{size:.1f}" fill="{N if not paso else color}" {est}>{c}</text></g>'; x+=q
    return o
def diseno(nombre,arriba='FAMILIA',abajo='2027',pal=0):
    A=[(G,'#F08A4B',R,'#B93A4A',T),('#8FCAD0','#4FA3AC','#2E8F8A','#1F6B63',G),('#FFD0C2','#F59A94','#E4577A','#A83A6B',G),('#F6D68A','#F2B544','#C98A45','#7A4A2E',T)][pal]; Z=(R,'#1F6B8F','#C93A6B','#2E8F8A')[pal]; Z2=('#A83A2A','#154F6B','#962A50','#1F6B63')[pal]
    s=""
    # sol retro a rayas con borde
    s+=O(500,560,352,N)
    for i,c in enumerate(A): s+=O(500,560,330-i*58,c)
    s+=O(500,560,40,C)
    s+=fuego(205,300,92,G)+fuego(795,300,92,R)+fuego(500,130,78,T,12)
    s+=letras(arriba,430,205,C,1100,800,30)
    # cinta con el nombre
    s+=P("M70 620 L200 590 V760 L70 790 L125 700Z",Z2,N,16)+P("M930 620 L800 590 V760 L930 790 L875 700Z",Z2,N,16)
    s+=P("M130 560 Q500 500 870 560 V745 Q500 685 130 745Z",Z,N,18)
    tam=min(158,158*8.2/max(6.2,len(nombre)+.6))
    s+=f'<text x="500" y="{684+tam*.02:.0f}" text-anchor="middle" font-family="Pacifico" font-size="{tam:.0f}" fill="{C}">{nombre}</text>'
    s+=letras(abajo,965 if len(abajo)<6 else 935,250 if len(abajo)<6 else 170,G,4000,640 if len(abajo)<6 else 860,30)
    for x in (150,850) if len(abajo)<6 else (): s+=P("M"+" L".join(f"{x+(44 if i%2==0 else 19)*math.sin(math.pi*i/5):.1f} {895-(44 if i%2==0 else 19)*math.cos(math.pi*i/5):.1f}" for i in range(10))+"Z",G,N,12)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="30 20 940 990">{s}</svg>'


def png(*args, ancho=800):
    import shutil
    import subprocess

    import cairosvg
    casa = Path.home() / ".fonts"
    if not (casa / "Pacifico-Regular.ttf").exists():  # cairo solo ve fuentes instaladas
        casa.mkdir(exist_ok=True)
        for f in ("Pacifico-Regular.ttf", "AlfaSlabOne-Regular.ttf"):
            shutil.copy(FUENTES / f, casa)
        subprocess.run(["fc-cache", "-f"], check=False)
    return Image.open(io.BytesIO(cairosvg.svg2png(diseno(*args).encode(), output_width=ancho))).convert("RGBA")
