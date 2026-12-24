# Estampas litúrgicas

Genera y publica en Instagram cortos animados del Evangelio (con voces y subtítulos) y carruseles, según el año litúrgico (calendario de Argentina). Las fechas se calculan solas todos los años.

Cada campaña empieza 25 días antes de su fecha (`ANTICIPO` en `publicar.py`) y termina ese día. Pascua empieza 25 días antes del Domingo de Ramos.

- **Año litúrgico:** Adviento, Navidad, Bautismo del Señor, Cuaresma, Pascua, Pentecostés.
- **Fechas especiales:** Año Nuevo, Carnaval, vuelta al cole, set de jardín, Trabajador, 25 de Mayo, Corpus Christi, Padre, 9 de Julio, Amigo, San Cayetano, Niñez, Maestro, Primavera, Luján, Madre, Tradición, Inmaculada, Egresados.

Hay como mucho una publicación por día y al menos 3 días entre dos de la misma campaña. En Semana Santa solo sale Cuaresma, y el Viernes y Sábado Santo no se publica.
Plan completo: `python publicar.py --calendario`.

## Puesta en marcha

Los dibujos, la animación y las voces se generan dentro de GitHub Actions: no usan claves, cupos ni tokens.

1. El repo tiene que ser **público** (Instagram descarga las fotos desde ahí; además, Actions es gratis).
2. En *Settings → Secrets and variables → Actions → Secrets*, cargá `IG_USER_ID` e `IG_TOKEN` (ver abajo).
3. *Actions → Publicar → Run workflow* con una fecha, por ejemplo `2026-12-26`. El resultado queda en "Artifacts". Con fecha nunca publica.
4. Para activar, creá la **variable** (no secret) `PUBLICAR` con valor `true`. Para pausar, borrala.

Hay hasta 4 publicaciones por semana (`DIAS` en `contenido.py`).

### Instagram

Hace falta una cuenta profesional vinculada a una página de Facebook.

1. developers.facebook.com → crear una app de negocio con el producto Instagram (API con inicio de sesión de Facebook).
2. business.facebook.com → Configuración → Usuarios del sistema → crear uno y asignarle la app, la página y la cuenta de Instagram.
3. Generar token, sin vencimiento, con `instagram_basic`, `instagram_content_publish`, `pages_read_engagement` y `pages_show_list`. Si Meta responde error de permisos, sumá `ads_management` y `ads_read`.
4. En el Explorador de la API Graph: `me/accounts?fields=instagram_business_account`. Ese `id` es `IG_USER_ID`.

## Qué se edita

- `contenido.py`: marca, WhatsApp, texto de cierre, días de publicación, historias, ganchos y puesta en escena de cada una (`ESCENAS`).
- Para sumar otra fecha: `FESTIVIDADES` en `contenido.py`.
- `animacion.py`: el dibujo de personajes (`ELENCO`), fondos y objetos.
- `disenos/<tiempo>/`: las estampas, en PNG con fondo transparente (en `set-jardin`, fotos del producto). Si hay varias, rotan.
- `musica/`: música de los reels. Solo pistas con licencia de uso comercial.

## Pendientes

- [ ] Ecommerce: agregar pago en destino (contra entrega) para estos productos. Cuando esté activo, sumarlo al texto de las publicaciones.
