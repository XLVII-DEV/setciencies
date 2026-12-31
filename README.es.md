<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/logo-dark.svg" />
  <img src="./docs/assets/logo-light.svg" alt="setciències" width="344" />
</picture>

[English](./README.md) · [Català](./README.ca.md) · **Español**

**Dale tus apuntes a tu agente de IA. Recibe un solo archivo HTML con el que estudiar de verdad:**<br/>explicaciones claras, ejercicios, un test de tres niveles, un examen cronometrado y un resumen para imprimir. Funciona sin conexión, en el ordenador o en el móvil.

[![CI](https://img.shields.io/github/actions/workflow/status/XLVII-DEV/setciencies/ci.yml?branch=main&style=flat-square&label=CI&color=265c33)](https://github.com/XLVII-DEV/setciencies/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-7e2f5f?style=flat-square)](./LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B%20stdlib-244f94?style=flat-square)](#cli)

Prueba una guía: [Bases de datos](https://xlvii-dev.github.io/setciencies/demos/acid.es.html) · [Biología](https://xlvii-dev.github.io/setciencies/demos/biology.es.html) · [Hoja de actividades](https://xlvii-dev.github.io/setciencies/demos/activities.es.html) &nbsp;|&nbsp; [Instalación](#start)

<img src="./docs/assets/readme/tour.es.gif" alt="Recorrido por una guía: portada, teoría, ejercicio resuelto, pregunta de test contestada, resumen final y modo oscuro" width="880" />

<sub>Resultado real, generado a partir de los ejemplos de este repositorio.</sub>

</div>

<a id="start"></a>

## Empieza en un minuto

**1. Instala la skill**

```bash
npx skills add XLVII-DEV/setciencies
```

Funciona con agentes que cargan skills: Claude Code, Codex, Cursor, Gemini CLI, Antigravity, Windsurf y otros.

<details>
<summary>Sin <code>npx</code></summary>

```bash
git clone https://github.com/XLVII-DEV/setciencies.git ~/.agents/skills/setciencies
```

Para Claude Code, clónala en <code>~/.claude/skills/setciencies</code>.

</details>

**2. Pide lo que necesitas**

> Usa setciencies para convertir estas diapositivas de bases de datos y las prácticas en una guía de estudio. Nivel de ciclo superior.

**3. Abre el archivo**

Recibes `<Tema>.html`. Haz doble clic. Sin cuenta, sin servidor, sin internet, y tu progreso se queda en tu navegador.

## Qué hay dentro de una guía

Una guía se lee como un libro: página a página, con `←` `→`, sobre papel cálido y con una tinta por tema.

| | |
| :--- | :--- |
| **Entender** | Cada tema empieza por el problema que resuelve, muestra cómo funciona con un diagrama o una traza paso a paso, desarrolla un ejemplo y termina con el error más habitual. |
| **Practicar** | Arrastra o toca fichas, elige de una lista o escribe la respuesta. Cada ejercicio enlaza con la teoría de la que sale. |
| **Ponerte a prueba** | Tres niveles: fundamentos, aplicación y dominio. Cada respuesta explica por qué es correcta y por qué la otra engaña, y dice de qué fuente sale. |
| **Hacer un simulacro** | Un minuto por pregunta y ninguna corrección hasta que entregas. Después repites solo las falladas. |
| **Recordar** | Tarjetas con «La sé / Repasar», exportación a Anki con un clic y un resumen final que se imprime en una o dos hojas A4. |

<table>
<tr>
<td width="50%" valign="top"><img src="./docs/assets/readme/practice.es.png" alt="Un ejercicio de rellenar resuelto, con todos los huecos en verde" /></td>
<td width="50%" valign="top"><img src="./docs/assets/readme/quiz.es.png" alt="Una pregunta de test acertada, con la explicación debajo" /></td>
</tr>
</table>

**Practicar.** Corrección al instante y camino de vuelta a la teoría. **Ponerte a prueba.** La respuesta viene con el motivo.

## Estudiar, fallar, repasar

La nota de un test dice cómo te ha ido, pero no arregla nada. Por eso la guía cierra el círculo:

```mermaid
flowchart LR
    A["Haz el test"] --> B["Pulsa Progreso para la IA"] --> C["Pégalo en el chat"] --> D["Recibe un repaso corto de tus fallos"]
    D --> A
```

Lo que se copia tiene esta forma (los nombres de los campos van en inglés porque los lee el agente):

```text
=== SETCIENCIES PROGRESS v1 ===
guide: Study Guide · Database Transactions & ACID Guarantees
storageKey: study_cs_acid_v1
lang: en
date: 2026-12-31
level 1: 3/4 correct, 4/4 answered
level 2: 0/4 correct, 0/4 answered
level 3: 0/4 correct, 0/4 answered

missed (1):
- [n1_q3 · L1 · t-lifecycle · Lecture 3 p.4] Which ACID property ensures committed updates survive a sudden power failure?
    chose: Statement Atomicity guarantees | correct: Durability
...
=== END PROGRESS ===
```

El agente deduce la confusión que hay detrás de cada fallo, la explica desde otro ángulo y escribe preguntas **nuevas**, para que no puedas aprobar recordando las respuestas.

## Hojas de actividades, para problemas más difíciles

Pide actividades de práctica y tendrás una hoja aparte: problemas abiertos con pistas y soluciones ordenadas de mejor a peor, ocultas hasta que las abres. Marca cada una como resuelta o por repasar.

<div align="center"><img src="./docs/assets/readme/activities.es.png" alt="Una actividad abierta con código, una pista oculta y soluciones ocultas" width="800" /></div>

## En el móvil, de noche

Las páginas se reparten según la pantalla: en el móvil hay más y más cortas. El modo oscuro cálido está a un clic.

<div align="center">
<img src="./docs/assets/readme/phone.es.png" alt="Una página de teoría en el móvil" width="220" />&nbsp;&nbsp;
<img src="./docs/assets/readme/dark.es.png" alt="La misma página en modo oscuro" width="610" />
</div>

## Cómo funciona

El modelo nunca escribe la página web. Escribe **solo el contenido**, en seis bloques sencillos, y el compilador que trae la skill construye la página alrededor.

```mermaid
flowchart LR
    A["Tus PDF, diapositivas, apuntes o código"] --> B["El agente escribe seis bloques de contenido"] --> C["build_guide.py comprueba y compila"] --> D["Un archivo HTML sin conexión"]
    C -. "✗" .-> B
```

| Los seis bloques | |
| :--- | :--- |
| `meta` | Idioma, título y clave para guardar el progreso |
| `hero` | La portada |
| `theory` | Una tarjeta por tema |
| `practice` | Ejercicios de rellenar |
| `quiz` | Preguntas en JSON |
| `cheat-sheet` | El resumen para imprimir |

En el ejemplo de bases de datos, el contenido son unos **17 KB** de texto y el archivo final unos **210 KB**: el motor, los estilos y la tipografía no hay que volver a generarlos.

### Si una guía no pasa las comprobaciones, no se genera

- **Sin pistas involuntarias.** Las letras correctas se reparten y la opción buena no puede ser claramente la más larga.
- **Todos los ejercicios se pueden resolver.** Ningún hueco sin su ficha u opción.
- **Las citas son reales.** Con `--sources`, cada frase citada debe estar en tu material.
- **Nada se conecta a ningún sitio.** Sin enlaces externos ni scripts añadidos, y una Content-Security-Policy estricta bloquea la red.
- **Legible en modo oscuro.** Los diagramas deben usar los colores del tema.

Estas comprobaciones detectan problemas de estructura. No pueden saber si una explicación es correcta: ten tus apuntes a mano.

## Cosas que puedes pedir

| Para | Di |
| :--- | :--- |
| Una guía nueva | Hazme una guía de estudio de la respiración celular con estos apuntes. |
| Actividades | Escribe actividades de práctica sobre transacciones, con soluciones ocultas. |
| Un cambio | En SQL.html, añade seis preguntas más difíciles de nivel III. |
| Un repaso | *(pega el informe de progreso)* |

<a id="cli"></a>

## Usar el compilador directamente

Python 3.11 o superior, solo la biblioteca estándar. En Windows, `py -3`.

**Compilar los ejemplos incluidos**

```bash
python3 scripts/build_guide.py examples/cs_acid_transactions.es.slots.txt -o ACID.html
python3 scripts/build_guide.py examples/biology_cell_respiration.es.slots.txt -o Biology.html
python3 scripts/build_guide.py examples/cs_acid_activities.es.slots.txt -o "ACID - Activities.html"
```

**Cambiar una guía sin abrir su HTML**

```bash
python3 scripts/build_guide.py --outline ACID.html                              # ids
python3 scripts/build_guide.py --extract ACID.html --card t-lifecycle -o card.html
python3 scripts/build_guide.py --guide ACID.html --patch-card t-lifecycle card.html
python3 scripts/build_guide.py --extract ACID.html -o acid.slots.txt            # all six blocks
```

**Pasar los tests**

```bash
python3 -m unittest discover -s tests -v
```

## Preguntas

<details>
<summary><strong>¿Hace falta saber programar?</strong></summary>

No. Hablas con el agente y abres el archivo que te da.

</details>

<details>
<summary><strong>¿Qué idiomas?</strong></summary>

La interfaz ya viene en español, catalán, inglés, francés, alemán, portugués e italiano, y cualquier etiqueta se puede cambiar. El contenido se escribe en el idioma que pidas.

</details>

<details>
<summary><strong>¿Dónde se guarda el progreso?</strong></summary>

En el navegador de tu dispositivo. No se sube nada. El informe de progreso solo sale del ordenador si lo pegas en algún sitio.

</details>

<details>
<summary><strong>¿Puedo compartir una guía?</strong></summary>

Sí, es un solo archivo. Comprueba que tienes permiso para compartir el material del que sale.

</details>

<details>
<summary><strong>¿Qué navegadores?</strong></summary>

Los actuales. Los tests se ejecutan en Chrome y WebKit.

</details>

## Licencia

MIT, ver [LICENSE](./LICENSE). La tipografía incrustada es Atkinson Hyperlegible Next, con [SIL Open Font License](./assets/fonts/OFL.txt).
