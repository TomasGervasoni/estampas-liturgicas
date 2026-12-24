# Estampas litúrgicas

Genera y publica en Instagram cortos animados del Evangelio (con voces y subtítulos) y carruseles, según el año litúrgico (calendario de Argentina). Las fechas se calculan solas todos los años.

Cada campaña empieza 25 días antes de su fecha (`ANTICIPO` en `publicar.py`) y termina ese día. Pascua empieza 25 días antes del Domingo de Ramos.

- **Año litúrgico:** Adviento, Navidad, Bautismo del Señor, Cuaresma, Pascua, Pentecostés.
- **Fechas especiales:** Año Nuevo, Carnaval, vuelta al cole, set de jardín, Trabajador, 25 de Mayo, Corpus Christi, Padre, 9 de Julio, Amigo, San Cayetano, Niñez, Maestro, Primavera, Luján, Madre, Tradición, Inmaculada, Egresados.

Hay como mucho una publicación por día y al menos 3 días entre dos de la misma campaña. En Semana Santa solo sale Cuaresma, y el Viernes y Sábado Santo no se publica.
Plan completo: `python publicar.py --calendario`.

## Puesta en marcha

1. Subí esta carpeta a un repo **público** (Instagram descarga las fotos desde ahí; además, Actions es gratis).
2. En *Settings → Secrets and variables → Actions → Secrets*, cargá:

| Secret | De dónde sale |
|---|---|
| `CF_ACCOUNT_ID` | dash.cloudflare.com → Workers AI → Use REST API |
| `CF_API_TOKEN` | en esa misma pantalla, "Create a Workers AI API Token" |
| `HF_TOKEN` | huggingface.co/settings/tokens, tipo Read |
| `IG_USER_ID` | ID de la cuenta profesional de Instagram (ver abajo) |
| `IG_TOKEN` | token de usuario del sistema de Meta (ver abajo) |

3. *Actions → Publicar → Run workflow* con fecha `2026-12-26` (reel) y `2026-12-28` (carrusel). Descargá el resultado en "Artifacts". Con fecha nunca publica.
4. Si te gusta, creá la **variable** (no secret) `PUBLICAR` con valor `true`. Para pausar, borrala.

### Instagram

Hace falta una cuenta profesional vinculada a una página de Facebook.

1. developers.facebook.com → crear una app de negocio con el producto Instagram (API con inicio de sesión de Facebook).
2. business.facebook.com → Configuración → Usuarios del sistema → crear uno y asignarle la app, la página y la cuenta de Instagram.
3. Generar token, sin vencimiento, con `instagram_basic`, `instagram_content_publish`, `pages_read_engagement` y `pages_show_list`. Si Meta responde error de permisos, sumá `ads_management` y `ads_read`.
4. En el Explorador de la API Graph: `me/accounts?fields=instagram_business_account`. Ese `id` es `IG_USER_ID`.

## Qué se edita

- `contenido.py`: marca, WhatsApp, texto de cierre, días de publicación, estilo de dibujo, personajes e historias.
- Para sumar otra fecha: `FESTIVIDADES` en `contenido.py`.
- `disenos/<tiempo>/`: las estampas, en PNG con fondo transparente (en `set-jardin`, fotos del producto). Si hay varias, rotan.
- `musica/`: música de los reels. Solo pistas con licencia de uso comercial.

## Pendientes

- [ ] Ecommerce: agregar pago en destino (contra entrega) para estos productos. Cuando esté activo, sumarlo al texto de las publicaciones.
