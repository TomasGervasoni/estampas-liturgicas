"""Carrusel diario de remeras con estampas fandom originales (sin personajes, bandas ni marcas reales).
Cada estampa la dibuja FLUX en Cloudflare, lleva el título con letra de verdad y se imprime sobre fotos de remeras lisas (fandom/maquetas).

    python fandom.py [--tema gatos] [--publicar]
"""
import argparse
import csv
import json
import random
from datetime import date, datetime
from zoneinfo import ZoneInfo

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import cine
import publicar

CARPETA = cine.RAIZ / "fandom"
HISTORIAL = CARPETA / "historial.json"  # qué salió cada día, con semilla: sirve para no repetir y para rehacer una estampa
SALIDA = cine.RAIZ / "salida"
# maqueta: remera, centro y tope de la estampa, ancho (sobre 768x1344) y desde qué altura se recorta a 4:5
MAQUETAS = {
    "chico-0": ("negra", 382, 276, 372, 0), "percha-1": ("negra", 388, 436, 366, 215), "chica-0": ("negra", 384, 300, 344, 40), "piso-1": ("negra", 386, 436, 382, 270),
    "blanca-0": ("blanca", 388, 482, 374, 190), "percha-0": ("negra", 384, 446, 322, 230), "chica-blanca-0": ("blanca", 372, 338, 340, 60), "piso-0": ("negra", 388, 436, 372, 255),
}
# tema: (nombre para el texto, fuente, colores del título, estilo del dibujo, hashtags, estampas [(título, dibujo)])
TEMAS = {
    "terror": ("terror ochentoso", "Creepster-Regular", ("#E8FF4A", "#FF4B3E"), "1980s horror movie poster airbrush illustration, acid green and blood red highlights", "#Terror #HorrorFan #CineDeTerror", [
        ("NO ABRAS", "a rotten zombie hand bursting out of a grave holding a bunch of wilted roses"), ("REBOBINAR O MORIR", "a possessed VHS cassette with sharp teeth and tape tentacles"),
        ("ÚLTIMA FUNCIÓN", "a skeleton couple eating popcorn in old cinema seats"), ("ALGO RESPIRA", "a crooked haunted house with a giant glowing eye in the window under a full moon"),
        ("LUNA LLENA", "a howling werewolf in a torn plaid shirt in front of a huge moon"), ("CENA PARA DOS", "an elegant vampire woman drinking red juice from a crystal glass, bats around her"),
        ("LLAMADA PERDIDA", "a melting vintage rotary telephone with a clawed hand coming out of the receiver"), ("CAMPAMENTO MALDITO", "a burning campfire with ghostly faces in the smoke, pine trees and an old lantern")]),
    "mechas": ("mechas y robots", "BlackOpsOne-Regular", ("#FF5A36", "#F4F1E6"), "1990s anime mecha key art, clean ink lines, cel shading, technical details", "#Mecha #AnimeArgentina #Robots", [
        ("UNIDAD 07", "an original bulky battle robot with orange and white armor crouching, steam venting"), ("PILOTO SIN MIEDO", "a girl pilot in a worn flight suit sitting on the open palm of a giant robot"),
        ("ÓXIDO Y GLORIA", "an old rusty giant robot covered in vines and flowers in a meadow"), ("MODO COMBATE", "the head of an original samurai styled robot with glowing red visor, three quarter view"),
        ("TURNO NOCHE", "a small delivery robot carrying boxes under neon rain"), ("ÚLTIMO REACTOR", "a robot heart engine opened in exploded view with glowing core"),
        ("GIGANTE DORMIDO", "a colossal robot sleeping sitting against a mountain, tiny birds on its shoulder"), ("ALAS DE ACERO", "an original winged fighter robot diving with energy trails")]),
    "kaijus": ("kaijus y monstruos gigantes", "Bangers-Regular", ("#FFD23F", "#FF5A36"), "vintage japanese monster movie poster illustration, halftone texture, bold retro colors", "#Kaiju #MonstruosGigantes #CineBizarro", [
        ("ATAQUE AL OBELISCO", "a giant original axolotl monster with coral horns roaring among tiny skyscrapers"), ("CARPINCHO COLOSAL", "a gigantic calm capybara monster walking through a city, tiny helicopters around it"),
        ("PULPO REY", "a gigantic octopus with a golden crown wrapping its tentacles around a bridge"), ("ALERTA ROJA", "a huge armored beetle monster with glowing horns emerging from the sea"),
        ("POLILLA NUCLEAR", "a giant moth monster with skull patterned wings over city lights"), ("DUELO FINAL", "a giant gorilla sized armadillo monster fighting a three eyed sea serpent"),
        ("HAMBRE", "a colossal frog monster eating a train like a noodle"), ("NO MOLESTAR", "a gigantic mountain sized cat monster sleeping curled around a city block")]),
    "gamer": ("gamers retro", "PressStart2P-Regular", ("#5CF2FF", "#FF5CD6"), "pixel art illustration in 16-bit console style, crisp square pixels, limited neon palette", "#Gamer #RetroGaming #PixelArt", [
        ("UNA MÁS Y DUERMO", "a sleepy skeleton holding a generic game controller in front of a glowing tv"), ("GAME OVER", "a tombstone with a game controller, a candle and a tiny ghost"),
        ("VIDA EXTRA", "a big glossy pixel heart in a potion bottle with bubbles"), ("JEFE FINAL", "an original horned demon king on a throne made of old game cartridges"),
        ("INSERTE FICHA", "an arcade cabinet with legs and arms running, coins falling"), ("PAUSA MATE", "a pixel mate gourd with thermos and steam next to a game controller"),
        ("NIVEL LUNES", "a tiny knight facing a gigantic angry alarm clock"), ("MODO HISTORIA", "a pixel dragon curled around a stack of books and a sword")]),
    "metal": ("rock y metal", "MetalMania-Regular", ("#F4F1E6", "#C9C2B2"), "heavy metal band merch illustration, detailed black and white ink engraving with one deep red accent", "#Metalero #RockArgentino #HeavyMetal", [
        ("RUIDO ETERNO", "a skull with long hair screaming, crossed electric guitars behind"), ("MISA DE DISTORSIÓN", "a gothic cathedral made of amplifiers and speakers with lightning"),
        ("HUESO Y CUERDA", "a skeleton hand doing the horns sign wrapped in barbed wire and roses"), ("LA ÚLTIMA GIRA", "an old tour van driven by skeletons on a road of flames"),
        ("CUERVO NEGRO", "a big raven with spread wings holding a guitar pick in its beak"), ("DOBLE BOMBO", "a multi armed skeleton drummer playing furiously"),
        ("SANGRE Y VALVULAS", "an anatomical heart plugged into a guitar cable with sparks"), ("FURIA", "a snarling wolf head with a spiked collar and a cracked moon behind")]),
    "gatos": ("gatos épicos", "Bangers-Regular", ("#FFB4D9", "#FFF4DC"), "funny vintage bootleg rap tee illustration, detailed airbrush realistic cats, glow and lightning", "#GatosDeInstagram #CatLover #MichiFan", [
        ("MICHI SUPREMO", "a majestic fluffy orange cat wearing a royal cape and crown"), ("SIETE VIDAS", "a black cat riding a skateboard through flames"),
        ("GATO DE GUERRA", "a grey tabby cat in samurai armor holding a katana"), ("NO FUI YO", "a guilty white cat next to a broken flower vase with dramatic lightning"),
        ("ASTROMICHI", "a siamese cat astronaut floating in a galaxy with a fish shaped planet"), ("DJ BIGOTES", "a cat with big headphones scratching vinyl records, laser lights"),
        ("LA MAFIA DEL SOFÁ", "three cats in pinstripe suits sitting on a leather armchair"), ("BRUJICHI", "a black kitten in a witch hat stirring a bubbling cauldron")]),
    "perros": ("perros con actitud", "Bangers-Regular", ("#FFB347", "#FFF4DC"), "funny vintage bootleg rap tee illustration, detailed airbrush realistic dogs, glow and lightning", "#PerrosDeInstagram #DogLover #Perrunos", [
        ("EL DUEÑO DE CASA", "a proud caramel mixed breed dog sitting on a royal throne with a golden crown"), ("CUSTODIO DEL ASADO", "a mixed breed dog with sunglasses and a chef apron standing upright, holding a string of sausages and barbecue tongs, no grill, no fire"),
        ("SALCHICHA TURBO", "a dachshund with goggles riding a rocket through flames"), ("PERRO DE LA CUADRA", "a tough scruffy street dog with a red bandana, city street lamp behind"),
        ("CANICHE PESADO", "a white poodle in a leather jacket with chains, lightning"), ("NADIE ME DIJO NADA", "a guilty golden retriever surrounded by a destroyed sofa and flying feathers"),
        ("BAÑO NO", "a dramatic wet pug escaping from a bathtub full of foam"), ("GALGO SUPERSÓNICO", "a greyhound running at full speed with glowing light trails")]),
    "brujas": ("brujas y tarot", "UncialAntiqua-Regular", ("#E9C46A", "#F4E9CD"), "mystical tarot card engraving, fine gold line art with muted purple and teal, ornate frame", "#Brujas #Tarot #Astrologia", [
        ("LA LUNA", "a woman with moon phases for a crown and two wolves at her feet"), ("EL SOL", "a sun with a serene face over a field of sunflowers and a sleeping lion"),
        ("LA BRUJA", "a witch hand holding a crystal ball with a tiny storm inside"), ("EL GATO", "a black cat with a third eye sitting among candles and herbs"),
        ("LA MUERTE", "a smiling skeleton gardener watering blooming flowers"), ("LOS AMANTES", "two hands touching with ivy and stars connecting the fingers"),
        ("LA SUERTE", "a snake forming a wheel around an eye and dice"), ("EL COLGADO", "a bat hanging upside down reading a book, stars around it")]),
    "fantasia": ("fantasía épica", "UncialAntiqua-Regular", ("#F2B544", "#F4E9CD"), "epic dark fantasy book cover painting, dramatic rim light, rich detail", "#Fantasia #Rol #Dragones", [
        ("TIRÁ INICIATIVA", "a dragon curled around a giant glowing twenty sided die"), ("EL BARDO", "a frog bard playing a lute on a mushroom by moonlight"),
        ("NOCHE DE ROL", "a tavern table with candles, dice, maps and a tiny sleeping dragon"), ("ÚLTIMO CABALLERO", "a lone knight with a broken sword facing a colossal glowing eyed shadow"),
        ("MAGO CANSADO", "an exhausted old wizard asleep over spell books with sparks from his hat"), ("REINA DEL BOSQUE", "a deer headed queen with antlers full of flowers and fireflies"),
        ("MÍMICO", "a treasure chest monster with teeth and a long tongue holding a gold coin"), ("ESPADA VIVA", "an ancient sword stuck in a stone with roots and glowing runes")]),
    "espacio": ("espacio y astronautas", "BlackOpsOne-Regular", ("#FFB347", "#8FE3FF"), "retro futuristic 1970s space illustration, grainy gradients, vivid orange, teal and purple", "#Espacio #Astronauta #SciFi", [
        ("LEJOS DE TODO", "an astronaut sitting on a crescent moon fishing for stars"), ("MATE EN MARTE", "an astronaut drinking mate on a red planet next to a thermos"),
        ("SIN SEÑAL", "a floating astronaut tangled in headphone cables among planets"), ("JARDÍN ORBITAL", "an astronaut helmet full of blooming flowers and butterflies"),
        ("SALUDOS", "a friendly original three eyed alien waving from a small flying saucer"), ("RUTA CÓSMICA", "a vintage convertible car driving on the rings of a planet"),
        ("BALLENA ESTELAR", "a whale made of stars swimming through a nebula"), ("GRAVEDAD CERO", "an astronaut skateboarding along a comet tail")]),
    "dinos": ("dinosaurios", "Bangers-Regular", ("#B8F26B", "#FFF4DC"), "bold 1990s adventure cartoon tee illustration, thick outlines, saturated colors", "#Dinosaurios #DinoFan #Noventas", [
        ("EXTINTO PERO CON ONDA", "a tyrannosaurus with sunglasses playing an electric guitar"), ("BRAZOS CORTOS", "a sad tyrannosaurus trying to reach a slice of pizza"),
        ("TRICERATOPS MOTOR", "a triceratops biker riding a chopper motorcycle"), ("PATAGONIA SALVAJE", "a long necked titanosaur walking past snowy mountains"),
        ("RAPTOR SKATE", "a feathered raptor doing a skateboard trick"), ("HUEVO SORPRESA", "a baby dinosaur hatching from an egg with a tiny cap"),
        ("FÓSIL PERO FACHA", "a dinosaur skeleton flexing its muscles in a museum"), ("PTERO DELIVERY", "a pterodactyl delivering a food box through storm clouds")]),
    "cyber": ("cyberpunk", "BlackOpsOne-Regular", ("#FF3DAE", "#3DF5FF"), "cyberpunk anime illustration, neon magenta and cyan, glitch accents, wet reflections", "#Cyberpunk #SciFi #AnimeStyle", [
        ("SIN CONEXIÓN", "a hooded hacker woman with a cracked transparent visor and cables in her hair"), ("RAMEN 24 HS", "a tiny neon noodle stall run by a robot cook in the rain"),
        ("GEISHA.EXE", "an elegant android woman with porcelain face panels opening to reveal circuits"), ("MOTOQUERA", "a girl with a respirator mask on a futuristic motorcycle with light trails"),
        ("OJO POR OJO", "a cybernetic eye close up with a city reflected in the iris"), ("PERRO ROBOT", "a loyal robotic dog sitting under a flickering street lamp"),
        ("CIUDAD BAJA", "a vertical slum megacity with hanging cables and flying cars"), ("SISTEMA CAÍDO", "a broken android sitting against a wall with flowers growing from its chest")]),
    "abismo": ("terror cósmico y criaturas del mar", "MetalMania-Regular", ("#7FE7D0", "#F4F1E6"), "detailed vintage engraving with deep teal and bone white, ominous mood", "#TerrorCosmico #Oceano #DarkArt", [
        ("DESDE EL FONDO", "a colossal anglerfish luring a tiny diving bell with its light"), ("EL FARO", "a lighthouse wrapped by giant tentacles in a storm"),
        ("BUZO PERDIDO", "an antique diving helmet with an octopus living inside"), ("MAREA NEGRA", "a sailing ship riding a wave shaped like a screaming face"),
        ("MIL OJOS", "an unknowable creature made of eyes and wings above the ocean"), ("SIRENA ANTIGUA", "a skeletal mermaid holding a pearl with a glowing galaxy inside"),
        ("EL LLAMADO", "a whale skeleton swimming with lanterns hanging from its ribs"), ("NO MIRES ABAJO", "a small rowing boat above a gigantic open eye under the water")]),
}
FONDO = {"negra": "isolated on a pure solid black background, the edges fade into black", "blanca": "isolated on a pure solid white background, the edges fade into white"}


def inventar(tema, historial):
    """Cuando un tema ya salió, Gemini propone ocho estampas nuevas; si no contesta, vuelven las de siempre con otro dibujo."""
    base, hechas = TEMAS[tema][5], sorted({e["titulo"] for d in historial if d["tema"] == tema for e in d["estampas"]})
    if not hechas:
        return base
    r = cine.mirar(f"""Diseñás estampas ORIGINALES de remeras para fans de {TEMAS[tema][0]} en Argentina. Proponé 8 nuevas, distintas de estas: {', '.join(hechas)}.
Respondé JSON: [{{"titulo": "de 1 a 3 palabras en español rioplatense, con gracia", "dibujo": "short English description of one striking subject"}}].
Nada de personajes, sagas, bandas, clubes, marcas ni personas reales, ni nada sexual, político, religioso o de drogas. Seguí el tono de: {json.dumps(base[:3], ensure_ascii=False)}""", [])
    try:
        nuevas = [(e["titulo"].upper()[:26], e["dibujo"]) for e in r]
        assert len(nuevas) >= 6
        return nuevas
    except Exception:
        return base


def dibujar(tema, dibujo, remera, semilla):
    """Hasta tres intentos: se descarta lo que sale mal dibujado o se parece a algo que ya existe."""
    for i in range(3):
        im = cine.pedir_imagen(f"T-shirt graphic artwork, {TEMAS[tema][3]}: {dibujo}. Centered single composition, {FONDO[remera]}. No text, no letters, no logos, no watermark, no t-shirt, no mockup.", [], semilla + i, 896, 1120)
        v = cine.mirar("""This is an original t-shirt graphic. Answer JSON {"nota": 1 to 10, "copia": true or false}. nota: how striking and well drawn it is (3 or less if anatomy or objects are broken or there is gibberish text).
copia: true only if it clearly depicts an existing copyrighted character, a real person, a brand or a band logo.""", [im]) or {}
        if not v.get("copia") and v.get("nota", 7) > 4:
            return im, semilla + i, v.get("nota", 7)
    return None


def estampa(im, titulo, tema, remera):
    """El dibujo con su título, como va a imprenta: sobre negro o sobre blanco."""
    _, fuente, (claro, acento), *_ = TEMAS[tema]
    base = "black" if remera == "negra" else "white"
    # se recorta el aire que deja la IA alrededor del dibujo, para que la estampa ocupe el pecho
    distinto = ImageChops.difference(im.filter(ImageFilter.GaussianBlur(4)), Image.new("RGB", im.size, base)).convert("L").point(lambda v: 255 * (v > 38))
    x0, y0, x1, y1 = distinto.getbbox() or (0, 0, *im.size)
    im = im.crop((max(0, x0 - 12), max(0, y0 - 12), min(im.width, x1 + 12), min(im.height, y1 + 12)))
    ancho = 1600
    alto = round(ancho * im.height / im.width)
    im = im.resize((ancho, alto), Image.LANCZOS)
    if remera == "blanca":
        claro, acento = "#17131F", "#C22F4E"
    lineas, palabras = [titulo], titulo.split()
    if len(titulo) > 11 and len(palabras) > 1:  # dos renglones lo más parejos posible
        k = min(range(1, len(palabras)), key=lambda k: abs(len(" ".join(palabras[:k])) - len(" ".join(palabras[k:]))))
        lineas = [" ".join(palabras[:k]), " ".join(palabras[k:])]
    letras = []
    for l in lineas:
        f = ImageFont.truetype(str(cine.RAIZ / f"fuentes/{fuente}.ttf"), 100)
        f = f.font_variant(size=min(380, int(100 * (ancho - 60) / f.getlength(l))))
        x0, y0, x1, y1 = f.getbbox(l, stroke_width=0)
        letras.append((l, f, x0, y0, x1, y1))
    alto_titulo = sum(y1 - y0 + 46 for *_, y0, _, y1 in letras)
    lienzo = Image.new("RGB", (ancho, alto + alto_titulo + 30), base)
    lienzo.paste(im, (0, alto_titulo + 30))
    d, y = ImageDraw.Draw(lienzo), 0
    for i, (l, f, x0, y0, x1, y1) in enumerate(letras):
        d.text(((ancho - x1 + x0) / 2 - x0, y - y0), l, font=f, fill=claro if i == 0 else acento)
        y += y1 - y0 + 46
    return lienzo


def imprimir(arte, maqueta):
    """La estampa sobre la foto: el negro (o el blanco) desaparece en la tela y los pliegues le hacen sombra."""
    remera, cx, tope, ancho, corte = MAQUETAS[maqueta]
    k = 1080 / 768
    foto = Image.open(CARPETA / f"maquetas/{maqueta}.jpg").convert("RGB")
    foto = np.asarray(foto.resize((1080, round(1344 * k)), Image.LANCZOS)).astype(np.float32)
    alto_max = 1.42 * ancho * k
    escala = min(ancho * k / arte.width, alto_max / arte.height)
    a = np.asarray(arte.resize((round(arte.width * escala), round(arte.height * escala)), Image.LANCZOS)).astype(np.float32)
    y, x = round(tope * k), round(cx * k - a.shape[1] / 2)
    zona = foto[y:y + a.shape[0], x:x + a.shape[1]]
    gris = Image.fromarray(zona.mean(2).clip(0, 255).astype(np.uint8))
    tela = np.asarray(gris.filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
    media = np.asarray(gris.filter(ImageFilter.GaussianBlur(60))).astype(np.float32)
    if remera == "negra":
        luz = np.clip(1 + (tela - media) / 60, .72, 1.12)[..., None]
        a = np.clip((a - 14) * 255 / 241, 0, 255) * .93 * luz
        zona[:] = 255 - (255 - zona) * (255 - np.clip(a, 0, 255)) / 255
    else:
        a = np.clip(a * 255 / 243, 0, 255)
        zona[:] = zona * (a * .96 + 255 * .04) / 255
    arriba = round(corte * k)
    return Image.fromarray(foto[arriba:arriba + 1350].clip(0, 255).astype(np.uint8))


def elegir(historial, hoy):
    """Los perros van una vez por semana, porque en la zona hay muchos; el resto de los días, el tema que hace más que no sale."""
    ultima = {d["tema"]: d["fecha"] for d in historial}
    if (date.fromisoformat(hoy) - date.fromisoformat(ultima.get("perros", "2000-01-01"))).days >= 7:
        return "perros"
    return min((t for t in TEMAS if t != "perros"), key=lambda t: ultima.get(t, ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tema", choices=TEMAS)
    ap.add_argument("--publicar", action="store_true")
    a = ap.parse_args()
    hoy = str(datetime.now(ZoneInfo("America/Argentina/Cordoba")).date())
    registro = publicar.REGISTRO
    if a.publicar and any(f["tiempo"] == "fandom" and f["fecha"] == hoy for f in csv.DictReader(registro.open(encoding="utf-8"))):
        print("El de hoy ya salió.")
        return
    historial = json.loads(HISTORIAL.read_text(encoding="utf-8")) if HISTORIAL.exists() else []
    tema = a.tema or elegir(historial, hoy)
    print("tema", tema, flush=True)
    semilla = 100 * len(historial) + 7
    listas = []
    for i, (titulo, dibujo) in enumerate(inventar(tema, historial)[:len(MAQUETAS)]):
        maqueta = list(MAQUETAS)[i]
        r = dibujar(tema, dibujo, MAQUETAS[maqueta][0], semilla + 10 * i)
        print("estampa", titulo, r[2] if r else "descartada", flush=True)
        if r:
            listas.append((r[2], maqueta, titulo, dibujo, r[1], estampa(r[0], titulo, tema, MAQUETAS[maqueta][0])))
    assert len(listas) >= 4, "salieron muy pocas estampas buenas"
    mejor = max(listas, key=lambda e: e[0])
    listas = [mejor] + [e for e in listas if e is not mejor]  # la más fuerte va primera
    SALIDA.mkdir(exist_ok=True)
    fotos, hoja = [], Image.new("RGB", (4 * 270, 2 * 338))
    for i, (_, maqueta, titulo, _, _, arte) in enumerate(listas):
        fotos.append(SALIDA / f"fandom-{i + 1}.jpg")
        im = imprimir(arte, maqueta)
        im.save(fotos[-1], quality=93)
        arte.save(SALIDA / f"estampa-{hoy}-{tema}-{i + 1}.jpg", quality=95)
        hoja.paste(im.resize((270, 338)), (i % 4 * 270, i // 4 * 338))
    hoja.save(CARPETA / "hoja.jpg", quality=82)
    if not a.publicar:
        return
    nombre, etiquetas = TEMAS[tema][0], TEMAS[tema][4]
    pregunta = random.Random(hoy).choice(["¿Con cuál te quedás? Decinos el número 👇", "Elegí una y etiquetá a quien te la tiene que regalar 👇", "¿Cuál va directo a tu placard? Comentá el número 👇", "Ordenalas de la mejor a la peor 👇"])
    texto = (f"Remeras para fans de {nombre} 🖤\n\n" + "\n".join(f"{i + 1}. {e[2].capitalize()}" for i, e in enumerate(listas)) +
             f"\n\n{pregunta}\n\n🔗 ¿Tenés otra idea? {publicar.PROPIO}: link en la bio o WhatsApp al +{publicar.WHATSAPP}\n\nDiseños originales. Imágenes ilustrativas hechas con IA.\n\n{etiquetas} #RemerasEstampadas #EstampadoDTF #Streetwear #Cordoba #TownEstiloUrbano")
    media = publicar.publicar("carrusel", fotos, texto)
    with registro.open("a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([hoy, "fandom", "carrusel", media])
    historial.append({"fecha": hoy, "tema": tema, "estampas": [{"titulo": e[2], "dibujo": e[3], "semilla": e[4], "maqueta": e[1]} for e in listas]})
    HISTORIAL.write_text(json.dumps(historial, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Publicado: {media}")


if __name__ == "__main__":
    main()
