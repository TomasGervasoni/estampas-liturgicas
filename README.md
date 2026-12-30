# Estampas litúrgicas

Genera y publica en Instagram cortos animados del Evangelio (con voces y subtítulos) y carruseles, según el año litúrgico (calendario de Argentina). Las fechas se calculan solas todos los años.

Cada campaña empieza 25 días antes de su fecha (`ANTICIPO` en `publicar.py`) y termina ese día. Pascua empieza 25 días antes del Domingo de Ramos.

- **Año litúrgico:** Adviento, Navidad, Bautismo del Señor, Cuaresma, Pascua, Pentecostés.
- **Fechas especiales:** Año Nuevo, Carnaval, vuelta al cole, set de jardín, Trabajador, 25 de Mayo, Corpus Christi, Padre, 9 de Julio, Amigo, San Cayetano, Niñez, Maestro, Primavera, Luján, Madre, Tradición, Inmaculada, Egresados.

- **Cine** (`cine.py`): reels con look de película o anime, todo con video hecho por IA. A pedido.

Las campañas salen desde las 18:17. GitHub intenta cada hora y publica lo que falte del día. Hay como mucho una por día y al menos 3 días entre dos de la misma campaña. En Semana Santa solo sale Cuaresma, y el Viernes y Sábado Santo no se publica.
Plan completo: `python publicar.py --calendario`.

## Puesta en marcha

Los dibujos y la animación se generan dentro de GitHub Actions. Las voces salen de Gemini TTS (gratis) y cada frase se guarda en `voces/`, así que se piden una sola vez. Si Gemini falla o se queda sin cupo, pasa a Cloudflare y después a Kokoro, que corre en el mismo servidor y no tiene cupo.

El repo tiene que ser **público**: Instagram descarga las fotos desde ahí y, además, Actions es gratis.

En *Settings → Secrets and variables → Actions → Secrets*:

| Secret | De dónde sale |
|---|---|
| `GEMINI_API_KEY` | aistudio.google.com/apikey → Create API key |
| `CF_ACCOUNT_ID`, `CF_API_TOKEN` | Cloudflare → Workers AI |
| `HF_TOKEN` | huggingface.co/settings/tokens, tipo Read |
| `IG_TOKEN` | Meta (ver abajo) |

1. *Actions → Publicar → Run workflow* con una fecha, por ejemplo `2026-12-26`. El resultado queda en "Artifacts". Con fecha nunca publica.
2. Está **activa**: publica sola. Para pausarla, creá la **variable** (no secret) `PUBLICAR` con valor `false`; para reactivarla, borrala.

Hay hasta 4 publicaciones por semana (`DIAS` en `contenido.py`).

### Token de Instagram (Unified Login)

No hace falta página de Facebook ni revisión de Meta, y el token no vence.

1. Instagram: cuenta pública y profesional.
2. developers.facebook.com/apps → **Create app** → caso de uso **Manage messaging & content on Instagram** → conectar el portfolio comercial.
3. business.facebook.com → Configuración → Cuentas → Cuentas de Instagram → **Agregar**.
4. En la app: **Use cases → Customize → API setup with Unified login**.
5. **Create new configuration** → permisos `instagram_basic` e `instagram_content_publish`, vencimiento **nunca** → **Create from template** → **Use this configuration**.
6. **Generate access tokens → Add account** → agregar el usuario como **Instagram Tester**.
7. En instagram.com desde el navegador: Configuración → Permisos del sitio web → Apps y sitios web → Invitaciones de tester → aceptar.
8. Actualizar la página de la app → **Generate token** → elegir portfolio y cuenta → copiarlo (se muestra una sola vez) y cargarlo como `IG_TOKEN`.

### Panel de Town

`metricas.py` lee cada hora el perfil y los reels, y deja `instagram.json` en la rama `datos` (se pisa en cada corrida). De ahí lo toma la pestaña Contenido de Town. El token no sale de GitHub.

## Cine

`Actions → Cine → Run workflow`. Con **nombre** e **idea** hace un reel de esa idea; vacío, sigue con el que toca. No tiene horario: sale solo cuando se lo pide.

1. **Idea y guion:** Gemini (o Llama en Cloudflare) escribe `guiones/<nombre>.json`, mirando Google Trends de Argentina y sin repetir los anteriores.
2. **Imágenes:** FLUX.2 klein en Cloudflare. Ficha de cada personaje, dos opciones por toma, y Gemini elige la mejor.
3. **Movimiento:** LTX 2.5 en Hugging Face (`HF_TOKEN`). Cuenta gratis: unas 6 tomas de 5 segundos cada 24 horas. Si no alcanza, la próxima corrida sigue desde ahí.
4. **Montaje:** 60 cuadros por segundo con RIFE (`rife/`), la estampa real calcada sobre la remera, voces, música de `musica/cine/` con el golpe en la toma `golpe`, subtítulos y portada.
5. **Publica** como mucho uno por día. `guiones/<nombre>.jpg` es una hoja con todas las tomas, para revisar de un vistazo.

`guiones/cola.txt` tiene los que esperan turno, uno por renglón. Para pausar: la variable `PUBLICAR` en `false`.

## Fandom

`fandom.py`: un carrusel por día con 8 remeras de un fandom distinto (12 temas que rotan y perros una vez por semana; al repetir tema, Gemini propone estampas nuevas). Los dibujos son originales: nada de personajes, bandas ni marcas reales. Los temas y las estampas se editan en `TEMAS`.
Las estampas de cada día quedan para imprimir en **Releases → estampas-fandom** (`estampa-fecha-tema-número`). `fandom/hoja.jpg` muestra el último carrusel.
A mano: `Actions → Fandom → Run workflow`, con opciones como `--tema gatos --publicar`. Se pausa con la variable `PUBLICAR` en `false`.

## Amigo

`amigo.py`: reel diario "ese amigo que…", dibujado por código, con la remera del último carrusel fandom como sorpresa a mitad del video. Nueve frases, un plano por frase: gancho, tres exageraciones, la cargada, la remera, el giro, el remate y "etiquetalo".
Los guiones están en `GUIONES`, uno por tema; cuando un tema se repite, Gemini escribe otro. `fandom/amigo.jpg` muestra el último. A mano: `Actions → Amigo → Run workflow` con `--publicar`.

## Qué se edita

- `contenido.py`: marca, WhatsApp, texto de cierre, días de publicación, historias, ganchos y puesta en escena de cada una (`ESCENAS`).
- Para sumar otra fecha: `FESTIVIDADES` en `contenido.py`.
- `animacion.py`: el dibujo de personajes (`ELENCO`), fondos y objetos.
- `disenos/<tiempo>/`: las estampas, en PNG con fondo transparente (en `set-jardin`, fotos del producto). Si hay varias, rotan.
- `motor3d/`: los muñecos, lugares y cámaras en 3D (three.js en Chrome, sin placa de video ni IA). Si falla, sale con los dibujos planos de `animacion.py`.
- `musica/`: música de los reels por ánimo (`alegre`, `emotiva`, `folklore`), compuesta para este proyecto; va rotando. Para sumar, solo pistas con licencia de uso comercial.

## Pendientes

- [ ] Ecommerce: agregar pago en destino (contra entrega) para estos productos. Cuando esté activo, sumarlo al texto de las publicaciones.

## Cómo está armada cada historia

Gancho (el conflicto) → adelanto del final → inicio (quiénes son) → nudo + lazo abierto → diálogo → lazo abierto + desenlace → cierre (`TENSION`). Las bíblicas dicen y muestran su pasaje (`CITAS`). `paracaidas.py` es un corto especial, con escenas propias: `--campania paracaidas`. En pantalla, el subtítulo va de a pocas palabras, sincronizado con la voz, y cada personaje aparece con su nombre (`NOMBRES_PROPIOS`).
