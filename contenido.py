"""Todo lo editable: marca, frecuencia, estilo, personajes e historias. El código está en publicar.py."""

MARCA = "Town Estilo Urbano"
WHATSAPP = "5493521410753"
CIERRE = "Adquirí tu prenda en la bio"
DIAS = {1, 3, 6}  # días de publicación: 0=lunes ... 6=domingo (martes, jueves y domingo)

# Estilo propio de dibujo (en inglés: el modelo de imagen lo entiende mejor).
ESTILO = ("Original hand-painted 2D animated film still, storybook gouache look, soft brown outlines, rounded shapes, "
          "large warm expressive eyes, glowing pastel sky, gentle light, reverent and tender mood. "
          "Not photorealistic. No text, no letters, no logos, no watermark.")

# (voz, dibujo). Voces: "f" femenina, "m" masculina.
PERSONAJES = {
    "Jesús": ("m", "Jesus, a man in his thirties with long dark brown hair, short beard, cream tunic and red mantle"),
    "María": ("f", "the Virgin Mary, a young woman with dark hair under a light blue veil and white tunic"),
    "José": ("m", "Saint Joseph, a man in his thirties with short brown hair and beard, ochre tunic and brown mantle"),
    "Gabriel": ("m", "the angel Gabriel, a serene young man in a glowing white robe with soft luminous wings"),
    "Isabel": ("f", "Saint Elizabeth, an elderly pregnant woman with grey hair under a mustard veil"),
    "Juan": ("m", "John the Baptist, a thin man with long messy dark hair and beard, camel hair tunic and leather belt"),
    "Andrés": ("m", "the apostle Andrew, a young fisherman with curly black hair, short beard and green tunic"),
    "Pedro": ("m", "the apostle Peter, a sturdy fisherman with short curly grey hair, thick beard and blue tunic"),
    "Tomás": ("m", "the apostle Thomas, a slim man with straight brown hair, thin beard and dark green tunic"),
    "Magdalena": ("f", "Mary Magdalene, a woman with long auburn hair, a coral veil and a beige tunic"),
    "Samaritana": ("f", "the Samaritan woman, a woman with black braided hair, a purple veil and a clay water jar"),
    "Verónica": ("f", "Veronica, a woman with brown hair, a grey veil and a white cloth in her hands"),
    "Simón": ("m", "Simon of Cyrene, a strong dark-skinned man with short black hair and a rust colored tunic"),
    "Hijo": ("m", "the prodigal son, a thin young man with messy hair and torn dusty clothes"),
    "Padre": ("m", "the father of the parable, an old man with white hair and beard and a wine colored robe"),
    "Cleofás": ("m", "the disciple Cleopas, a middle-aged man with a round face, brown beard and a travel cloak"),
    "Pastor": ("m", "a young shepherd with a wool vest, a wooden staff and a lamb in his arms"),
    "Abuela": ("f", "a sweet modern Argentine grandmother with short white hair, glasses and a floral dress"),
    "Nieto": ("m", "a modern Argentine man in his twenties with curly black hair and a light shirt"),
    "Hermano": ("m", "a modern Argentine man in his forties with short brown hair, a beard and a blue shirt"),
    "Amiga": ("f", "a modern Argentine woman in her thirties with long dark hair and a yellow dress"),
    "Fiel": ("f", "a humble old woman of the first Christian community with a white veil and brown tunic"),
}

# Fechas especiales fuera del año litúrgico. "desde" y "hasta" en mes-día, inclusive; "hasta" es el día de la fiesta.
# Para sumar una: agregala acá, escribí sus historias abajo y poné la estampa en disenos/<nombre>/.
FESTIVIDADES = {
    "anio-nuevo": {"desde": "12-26", "hasta": "01-01", "nombre": "el Año Nuevo", "hashtags": "#AñoNuevo #FelizAñoNuevo", "evangelio": "Ap 21, 5",
                   "grupo": "families, friends and neighbours of all ages celebrating together on a decorated street at night with fireworks"},
}

# (título, lugar, escena inicial, narrador, personaje 1, qué dice, personaje 2, qué dice, escena final, cierre)
HISTORIAS = {
    "anio-nuevo": [
        ("La silla de más", "a long family table in a courtyard on a warm summer night", "a grandmother sets one extra chair at the table",
         "Cada fin de año, la abuela pone una silla de más.", "Nieto", "Abu, ¿para quién es esa silla?", "Abuela", "Para el que llegue. Siempre llega alguien.",
         "a shy neighbour arrives and everybody welcomes him with hugs", "Que este año nuevo haya lugar para todos."),
        ("El abrazo pendiente", "the front door of a house on New Year's Eve", "a man stands hesitating outside a lit house at night",
         "Hacía mucho que no se hablaban.", "Hermano", "No quería empezar otro año sin vos.", "Amiga", "Te estábamos esperando, hermano.",
         "brother and sister hug at the door while fireworks light up the sky", "Todavía estás a tiempo de ese abrazo."),
        ("Las doce", "a hilltop with a small chapel overlooking a town at midnight", "a group of friends waits for midnight with a lantern",
         "Faltaba un minuto para las doce.", "Nieto", "¿Qué le pedís al año que viene?", "Amiga", "Nada. Quiero dar gracias por ustedes.",
         "friends hold hands giving thanks while fireworks bloom in the sky", "Gracias por lo vivido. Bienvenido lo nuevo."),
    ],
    "adviento": [
        ("El sí de María", "a small stone house in Nazareth at dawn", "Mary prays by a window as golden light fills the room",
         "En un pueblo pequeño, una joven recibe una noticia inmensa.", "Gabriel", "No temas, María. Dios está contigo.", "María", "Hágase en mí según tu palabra.",
         "Mary kneels in peace while the angel bows before her", "Un sí humilde puede cambiarlo todo."),
        ("El sueño de José", "a humble carpenter workshop at night under the stars", "Joseph sits awake, worried, beside his tools",
         "José no entendía. Y esa noche, casi no durmió.", "Gabriel", "José, no tengas miedo de recibirla.", "José", "Entonces, prepararé la casa.",
         "Joseph happily builds a small wooden cradle", "Esperar también es hacer lugar."),
        ("El abrazo de Isabel", "a green hill village in Judea with a stone doorway", "Mary arrives walking with a small bundle",
         "María cruzó las montañas para ayudar a su prima.", "Isabel", "¡Bendita tú entre las mujeres!", "María", "Mi alma canta la grandeza del Señor.",
         "both women embrace, smiling with tears", "La alegría crece cuando se comparte."),
        ("Camino a Belén", "a dusty road at sunset with Bethlehem far away", "Joseph leads a donkey carrying Mary",
         "El viaje era largo, y no tenían dónde dormir.", "José", "Ya no queda lugar en ninguna casa.", "María", "Dios sabrá dónde nacer.",
         "they walk towards a small stable lit by one star", "Este Adviento, hacele lugar."),
    ],
    "navidad": [
        ("La noche de los pastores", "a field near Bethlehem under a starry night sky", "shepherds sit around a small fire with their sheep",
         "Era una noche como cualquier otra. Hasta que el cielo se abrió.", "Gabriel", "Les traigo una gran alegría: hoy les nació un Salvador.", "Pastor", "¡Vamos a Belén! ¡Vamos ya!",
         "the shepherds kneel before the baby Jesus in the manger with Mary and Joseph", "Dios eligió a los sencillos para dar la noticia."),
        ("Lo pusieron en un pesebre", "a small stable at night with warm lantern light", "Mary holds the newborn baby Jesus wrapped in cloth",
         "No hubo palacio. Hubo paja, frío y muchísimo amor.", "José", "No pude darle una cuna.", "María", "Le diste un hogar.",
         "Joseph and Mary look at the sleeping baby in the manger", "Donde hay amor, vuelve a ser Navidad."),
        ("El regalo del pastor", "a stable in Bethlehem at dawn", "a young shepherd stands shyly at the stable door",
         "Todos llevaban algo. Él pensó que no tenía nada.", "Pastor", "Solo tengo este corderito.", "María", "Le trajiste tu corazón.",
         "the shepherd places the lamb beside the manger", "Lo poco que das con amor, es muchísimo."),
    ],
    "bautismo": [
        ("La voz en el desierto", "the desert beside the Jordan river at sunrise", "John the Baptist speaks to a crowd on the river bank",
         "En el desierto, una voz despertaba los corazones.", "Andrés", "Juan, ¿eres tú el que esperamos?", "Juan", "Viene uno más grande que yo. Preparen el camino.",
         "people step into the river while John points to the horizon", "Hoy nos toca a nosotros preparar el camino."),
        ("El Jordán", "the shallow waters of the Jordan river in golden light", "Jesus walks into the river towards John",
         "Jesús se puso en la fila, como uno más.", "Juan", "Soy yo el que necesita que tú me bautices.", "Jesús", "Déjame hacerlo así. Es lo que Dios quiere.",
         "John baptizes Jesus as the sky opens and a white dove descends", "Este es mi Hijo muy amado."),
        ("Este es el Cordero", "a path beside the Jordan river in the afternoon", "Jesus walks by while John and Andrew watch him",
         "Juan lo vio pasar, y supo que era Él.", "Juan", "Miren: este es el Cordero de Dios.", "Andrés", "Maestro, quiero seguirte.",
         "Andrew walks beside Jesus along the river", "Es necesario que Él crezca, y que yo disminuya."),
    ],
    "cuaresma": [
        ("El abrazo del Padre", "a long road leading to a country house at sunset", "a ragged young man walks slowly towards home",
         "Se había ido lejos. Volvía sin nada.", "Hijo", "Padre, ya no merezco llamarme hijo tuyo.", "Padre", "Estabas perdido, y te encontramos. ¡Hagamos fiesta!",
         "the old father runs and hugs his son tightly", "Todavía estaba lejos, y ya lo esperaban."),
        ("Agua viva", "an old stone well under the midday sun", "a woman arrives alone at the well where Jesus is resting",
         "Iba sola al pozo, para que nadie la mirara.", "Jesús", "El que beba del agua que yo doy, no tendrá más sed.", "Samaritana", "Señor, dame de esa agua.",
         "the woman leaves her jar and runs joyfully to her village", "Hay una sed que solo Dios sacia."),
        ("Cuarenta días", "a vast rocky desert at dawn", "Jesus walks alone through the desert",
         "Cuarenta días a solas con Dios. Después, sus amigos quisieron saber.", "Pedro", "Maestro, ¿qué se aprende en el desierto?", "Jesús", "Que no solo de pan vive el hombre.",
         "Jesus prays on a rock while the sun rises", "En el desierto se escucha mejor."),
        ("Lavar los pies", "the upper room lit by oil lamps", "Jesus kneels with a basin of water before his friends",
         "Era el Maestro. Y se arrodilló.", "Pedro", "Señor, ¿tú, lavarme los pies a mí?", "Jesús", "Como yo lo hice, háganlo también ustedes.",
         "Jesus washes the feet of Peter, who cries", "Los amó hasta el extremo."),
        ("El que ayudó a cargar", "a narrow stone street in Jerusalem under a grey sky", "Jesus falls carrying a wooden cross and a man looks at him from the crowd",
         "Simón solo pasaba por ahí.", "Simón", "No lo conocía. Pero no pude dejarlo solo.", "Jesús", "El que quiera seguirme, que cargue su cruz.",
         "Simon and Jesus carry the cross together, shoulder to shoulder", "Nadie debería cargar solo su cruz."),
        ("El paño de Verónica", "a crowded street of Jerusalem at noon", "a woman makes her way through the crowd towards Jesus",
         "Todos miraban. Ella se acercó.", "Verónica", "No puedo quitarte la cruz. Déjame secarte el rostro.", "Jesús", "Lo que hiciste por el más pequeño, lo hiciste por mí.",
         "Veronica gently holds the cloth before the face of Jesus", "Un gesto pequeño también es amor."),
    ],
    "pascua": [
        ("La llamó por su nombre", "a garden with an open tomb at sunrise", "Mary Magdalene cries beside the empty tomb",
         "Fue al sepulcro cuando todavía estaba oscuro.", "Jesús", "María.", "Magdalena", "¡Maestro! ¡Estás vivo!",
         "Mary Magdalene runs joyfully down the garden path at sunrise", "¡Ha resucitado! ¡Aleluya!"),
        ("Camino a Emaús", "a country road among wheat fields at sunset", "two sad travelers walk while Jesus joins them",
         "Volvían tristes. Pensaban que todo había terminado.", "Cleofás", "Quédate con nosotros. Ya es tarde.", "Jesús", "Tomen. Este es el pan partido para ustedes.",
         "Jesus breaks bread at a table and the travelers recognize him with joy", "¿No ardía nuestro corazón?"),
        ("Las manos de Tomás", "a closed room with soft light coming in", "Thomas sits apart from the other apostles, full of doubt",
         "Tomás no podía creerlo. Y lo dijo.", "Jesús", "Acerca tu mano. No seas incrédulo.", "Tomás", "¡Señor mío y Dios mío!",
         "Thomas kneels before the risen Jesus, who smiles at him", "Felices los que creen sin haber visto."),
        ("Desayuno en la orilla", "a lake shore at dawn with a small fire and a boat", "tired fishermen in a boat see a man on the shore",
         "Toda la noche trabajando, y las redes vacías.", "Pedro", "¡Es el Señor!", "Jesús", "Vengan a desayunar.",
         "Jesus shares bread and fish with his friends around the fire", "Él también te está esperando en la orilla."),
        ("¿Me amas?", "a lake shore in the morning light", "Jesus and Peter walk alone by the water",
         "Pedro lo había negado tres veces.", "Jesús", "Pedro, ¿me amas?", "Pedro", "Señor, tú lo sabes todo. Tú sabes que te amo.",
         "Jesus puts a hand on the shoulder of Peter, who smiles", "Su amor siempre da otra oportunidad."),
        ("El Buen Pastor", "green hills with a flock of sheep in the morning", "a small lost lamb is trapped among thorns",
         "Tenía cien ovejas. Le faltaba una.", "Pastor", "Señor, son muchas. ¿Vas a buscar solo a una?", "Jesús", "Conozco a cada una por su nombre.",
         "Jesus returns carrying the lamb on his shoulders", "Él siempre sale a buscarte."),
    ],
    "pentecostes": [
        ("Puertas cerradas", "the upper room with closed wooden doors at dawn", "Mary and the apostles pray together in fear",
         "Tenían miedo. Y habían cerrado las puertas.", "Pedro", "¿Y ahora, qué hacemos sin Él?", "María", "Recemos juntos. Él cumple lo que promete.",
         "small flames of light rest above each of them and the doors open wide", "El Espíritu abre lo que el miedo cierra."),
        ("Como fuego", "the upper room filled with warm wind and light", "a strong bright wind enters the room",
         "De repente, un viento fuerte llenó toda la casa.", "Andrés", "¡Siento el corazón encendido!", "Pedro", "¡Salgamos! ¡Todos tienen que saberlo!",
         "the apostles walk out joyfully to a crowded square", "Ven, Espíritu Santo, enciende nuestro corazón."),
        ("Un mismo Espíritu", "a sunny square in Jerusalem full of people from many lands", "Peter speaks to a large crowd",
         "Venían de lugares distintos. Y todos entendieron.", "Fiel", "Lo escucho hablar en mi propia lengua.", "Pedro", "La promesa es para ustedes y para sus hijos.",
         "people of many nations embrace each other", "Muchos dones, un mismo Espíritu."),
    ],
}
