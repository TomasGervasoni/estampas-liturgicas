# El Taller: cómo se hace un capítulo

Serie de suspenso en 3D low-poly para @townurbanstyle. Sale una parte por día. Cada historia dura **24 partes**, cierra con un final y al día siguiente empieza otra. Todo corre en un Linux sin placa de video: un capítulo se filma en poco más de un minuto.

## Paso a paso

```bash
cd taller && npm i --silent && bash preparar.sh
```

1. Leé `historia.md` entero y `episodios/002/episodio.json`, que es el modelo.
2. Escribí `episodios/NNN/episodio.json`.
3. Voces, desde la raíz del repo: `taller/lanzar.sh voces-serie-N taller/episodios/NNN/episodio.json voces taller/episodios/NNN/tomas` (tarda unos minutos).
4. `python3 partir.py episodios/NNN/episodio.json "episodios/NNN/tomas/voz-dialogo-*.wav" episodios/NNN/voces`: claridad de 0.88 o más. Leé frase por frase que ninguna palabra haya quedado en la del vecino.
5. `python3 hablantes.py episodios/NNN`: todas "bien". Si no, regrabá la charla completa.
6. `python3 tiempos.py episodios/NNN && python3 filmar.py episodios/NNN hoja`: mirá `hoja.png` entera, dos cuadros por plano. Corregí y repetí hasta que quede bien.
7. `./render.sh episodios/NNN` y `python3 filmar.py episodios/NNN tapa SEGUNDO`.
8. `texto.txt`, con la misma forma que el del 002.
9. `./guardar.sh NNN`: queda en la rama `serie` y sale solo.
10. Agregá el renglón en `historia.md`, actualizá las preguntas abiertas y subí a `main` `episodio.json`, `texto.txt` e `historia.md`. Los videos y audios no van a `main`.

## Historias de 24 partes

La carpeta `NNN` y el número publicado no se reinician nunca. Historia = (NNN - 1) // 24 + 1. Parte = (NNN - 1) % 24 + 1. En `episodio.json`, `numero` es la parte (1 a 24) y `titulo` el nombre de la historia, en mayúsculas.

- Partes 1 a 6: se plantea. 7 a 12: se complica y cambia lo que creíamos. 13 a 18: lo peor. 19 a 23: se van respondiendo las preguntas abiertas. No abras preguntas nuevas después de la 20.
- **Parte 24: final de verdad.** Responde lo que quede y cierra a los personajes. La placa dice FIN sola; `pregunta` pasa a ser "Mañana, otra historia". En el texto, "Parte 24 | FINAL" y "Mañana empieza otra historia" en lugar de "Mañana, la parte N+1".
- **Parte 1 de una historia nueva:** otro título, otro lugar, otros personajes, otras voces y otro misterio, contado desde cero. Mismo look 3D, mismo ritmo y siempre con una remera importante en la trama. Variá el género (terror suave, policial, ciencia ficción, comedia de enredos), apto para todo público. No repitas la premisa de una anterior.
- Al empezar, agregá en `historia.md` una sección nueva con título, reglas del mundo, personajes con su voz, y el final ya pensado en dos renglones, para escribir hacia ahí. Las historias terminadas quedan resumidas en tres renglones.
- El hashtag `#ElTaller` cambia por el de la historia nueva.

## Historia

- 8 a 10 frases de 1 a 8 palabras, 22 a 30 s. Dos personajes con voz por capítulo: es el máximo de una grabación. Que se turnen y que no empiece siempre el mismo.
- **Abre resolviendo el final anterior en los primeros 3 segundos**, y que igual lo entienda quien no vio nada. Cierra con algo peor o más raro.
- Cada capítulo da **una respuesta y abre una pregunta**. Cada 5 o 6, un golpe grande que cambia lo que creíamos.
- Casi siempre hay una remera nueva: es el motor de la serie y lo que vende Town. Que el diseño se lea en un segundo.
- Variá: un capítulo gracioso cada tanto, uno en la calle, uno casi sin hablar, uno donde la remera salva a alguien. No repitas el mismo susto dos veces seguidas.
- Suspenso apto para todo público: sin sangre, armas, muertes en cámara, autolesiones, sexo, política ni religión. Nada de marcas, famosos ni personajes conocidos. No copies otras series.

## Voces

Fijas durante toda la historia. En El Taller: `caro` Aoede, `nico` Puck, `hombre` Algenib. Un personaje nuevo elige otra y queda anotado en `historia.md`. La charla se graba entera en un solo pedido; no les cambies tono ni velocidad. Si no hay cupo de Gemini, no uses otras voces: avisá y seguí al día siguiente.

## episodio.json

- `numero`, `gancho` {arriba, abajo, hasta}, `pregunta` (va en la placa final), `cola` (segundos entre la última frase y la placa).
- `gemini` (los dos personajes y su voz), `direccion`, `elenco` y `cortes`: [personaje, matiz, frase] y `pausa`, los segundos antes. Lo demás de `cortes` y `tomas` se copia igual: lo pide el grabador.
- `telefono`: quiénes suenan por teléfono. `etiquetas`: cartelito para quien habla sin verse.
- Los momentos son segundos o `{"linea": n, "palabra": k, "fin": true, "mas": s}`.
- `lluvia` y `tension`: curvas de [momento, nivel]. `sonidos`: trueno, pasos, persiana, vapor, pitido, latidos, portazo, golpe, bisagra, cuerdas, tictac, apagon, tela, susto, timbre.

Cada plano: `desde`, `set` (`calle` o `taller`), `camara`, `luz`, `actores`, `plancha`, `persiana` (0 cerrada, 1 abierta), `reloj`, `golpe` (sacudón), `caida` (la persiana cae de golpe), `apagon` (segundo en que se corta la luz), `dura` y `lineal`. Un par `[a, b]` va de a hasta b durante el plano; posiciones y giros también.

- Metros. En el taller, z va de 0 (persiana) a -8 (fondo). Mesa y plancha en z -4.1, altura 0.9. Reloj en la pared del fondo. En la calle, z de 0 (persiana) a 6; ahí `luz` usa `neon`, `farol`, `relleno`.
- `giro` 0 mira a la calle y 180 a la plancha. Los ojos de Caro están a 1.60 y los del hombre a 1.75. Un primer plano sale bien a 1.2 m con `fov` de 25 a 34, dejando aire arriba del sombrero.
- Actores: `miedo`, `ceja`, `enojo`, `parpado`, `ox`, `oy` (mirada), `hx`, `hy` (cabeza), `inc`, `paso` (camina), `tel`, `mano`, `codo`, `manod`, `codod`.
- `luz`: `puerta`, `contra`, `amb`, `cara` con `pos` y `color`. Más de 1.4 en `cara` quema la piel. Si la plancha tapa la cámara, `plancha: {"ver": false}`.
- `plancha`: `abre`, `remera`, `frente`, `espalda`, `vuelta`, `cartel`, `humo`, `luz`. Diseño: `{"tipo": "texto", "lineas": [...]}` o una función nueva en `DISENOS`, en `escena.js`.

Para otro lugar, objeto o personaje, agregalo en `escena.js` sin romper lo que hay. Si lo tocaste, volvé a sacar la hoja del capítulo anterior y mirá que siga igual.

## Publicación

`.github/workflows/taller.yml` publica al mediodía el capítulo que sigue, uno por día, si está en la rama `serie`. Para frenarlo: variable del repo `PUBLICAR_TALLER` en `false`. Desde Instagram no se puede borrar por código.
