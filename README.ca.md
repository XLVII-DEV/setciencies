<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/logo-dark.svg" />
  <img src="./docs/assets/logo-light.svg" alt="setciències" width="344" />
</picture>

[English](./README.md) · **Català** · [Español](./README.es.md)

**Dona els apunts al teu agent d'IA. Rep un sol fitxer HTML amb què estudiar de debò:**<br/>explicacions clares, exercicis, un test de tres nivells, un examen cronometrat i un resum per imprimir. Funciona sense connexió, a l'ordinador o al mòbil.

[![CI](https://img.shields.io/github/actions/workflow/status/XLVII-DEV/setciencies/ci.yml?branch=main&style=flat-square&label=CI&color=265c33)](https://github.com/XLVII-DEV/setciencies/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-7e2f5f?style=flat-square)](./LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B%20stdlib-244f94?style=flat-square)](#cli)

Prova una guia: [Bases de dades](https://xlvii-dev.github.io/setciencies/demos/acid.ca.html) · [Biologia](https://xlvii-dev.github.io/setciencies/demos/biology.ca.html) · [Full d'activitats](https://xlvii-dev.github.io/setciencies/demos/activities.ca.html) &nbsp;|&nbsp; [Instal·lació](#start)

<img src="./docs/assets/readme/tour.ca.gif" alt="Recorregut per una guia: portada, teoria, exercici resolt, pregunta de test contestada, resum final i mode fosc" width="880" />

<sub>Resultat real, generat a partir dels exemples d'aquest repositori.</sub>

</div>

<a id="start"></a>

## Comença en un minut

**1. Instal·la la skill**

```bash
npx skills add XLVII-DEV/setciencies
```

Funciona amb agents que carreguen skills: Claude Code, Codex, Cursor, Gemini CLI, Antigravity, Windsurf i d'altres.

<details>
<summary>Sense <code>npx</code></summary>

```bash
git clone https://github.com/XLVII-DEV/setciencies.git ~/.agents/skills/setciencies
```

Per a Claude Code, clona-la a <code>~/.claude/skills/setciencies</code>.

</details>

**2. Demana el que necessites**

> Fes servir setciencies per convertir aquestes diapositives de bases de dades i les pràctiques en una guia d'estudi. Nivell de CFGS.

**3. Obre el fitxer**

Reps `<Tema>.html`. Fes-hi doble clic. Sense compte, sense servidor, sense internet, i el progrés es queda al teu navegador.

## Què hi ha dins d'una guia

Una guia es llegeix com un llibre: pàgina a pàgina, amb `←` `→`, sobre paper càlid i amb una tinta per tema.

| | |
| :--- | :--- |
| **Entendre** | Cada tema comença pel problema que resol, mostra com funciona amb un diagrama o una traça pas a pas, desenvolupa un exemple i acaba amb l'error més habitual. |
| **Practicar** | Arrossega o toca fitxes, tria d'una llista o escriu la resposta. Cada exercici enllaça amb la teoria d'on surt. |
| **Posar-te a prova** | Tres nivells: fonaments, aplicació i domini. Cada resposta explica per què és correcta i per què l'altra enganya, i diu de quina font ve. |
| **Fer un simulacre** | Un minut per pregunta i cap correcció fins que entregues. Després refàs només les fallades. |
| **Recordar** | Targetes amb «La sé / Tornar-hi», exportació a Anki amb un clic i un resum final que s'imprimeix en un o dos fulls A4. |

<table>
<tr>
<td width="50%" valign="top"><img src="./docs/assets/readme/practice.ca.png" alt="Un exercici d'omplir resolt, amb tots els buits en verd" /></td>
<td width="50%" valign="top"><img src="./docs/assets/readme/quiz.ca.png" alt="Una pregunta de test encertada, amb l'explicació a sota" /></td>
</tr>
</table>

**Practicar.** Correcció a l'instant i camí de tornada a la teoria. **Posar-te a prova.** La resposta ve amb el motiu.

## Estudiar, fallar, repassar

La nota d'un test diu com t'ha anat, però no arregla res. Per això la guia tanca el cercle:

```mermaid
flowchart LR
    A["Fes el test"] --> B["Prem Progrés per a la IA"] --> C["Enganxa-ho al xat"] --> D["Rep un repàs curt dels teus errors"]
    D --> A
```

El que es copia té aquesta forma (els noms dels camps són en anglès perquè els llegeix l'agent):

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

L'agent dedueix la confusió que hi ha darrere de cada error, l'explica des d'un altre angle i escriu preguntes **noves**, perquè no puguis aprovar recordant les respostes.

## Fulls d'activitats, per a problemes més difícils

Demana activitats de pràctica i tindràs un full a part: problemes oberts amb pistes i solucions ordenades de millor a pitjor, amagades fins que les obres. Marca cada una com a resolta o per repassar.

<div align="center"><img src="./docs/assets/readme/activities.ca.png" alt="Una activitat oberta amb codi, una pista amagada i solucions amagades" width="800" /></div>

## Al mòbil, de nit

Les pàgines es reparteixen segons la pantalla: al mòbil n'hi ha més i més curtes. El mode fosc càlid és a un clic.

<div align="center">
<img src="./docs/assets/readme/phone.ca.png" alt="Una pàgina de teoria al mòbil" width="220" />&nbsp;&nbsp;
<img src="./docs/assets/readme/dark.ca.png" alt="La mateixa pàgina en mode fosc" width="610" />
</div>

## Com funciona

El model no escriu mai la pàgina web. Escriu **només el contingut**, en sis blocs senzills, i el compilador que porta la skill construeix la pàgina al voltant.

```mermaid
flowchart LR
    A["Els teus PDF, diapositives, apunts o codi"] --> B["L'agent escriu sis blocs de contingut"] --> C["build_guide.py comprova i compila"] --> D["Un fitxer HTML sense connexió"]
    C -. "✗" .-> B
```

| Els sis blocs | |
| :--- | :--- |
| `meta` | Idioma, títol i clau per desar el progrés |
| `hero` | La portada |
| `theory` | Una targeta per tema |
| `practice` | Exercicis d'omplir |
| `quiz` | Preguntes en JSON |
| `cheat-sheet` | El resum per imprimir |

A l'exemple de bases de dades, el contingut són uns **17 KB** de text i el fitxer final uns **210 KB**: el motor, els estils i la lletra no s'han de tornar a generar mai.

### Si una guia no passa les comprovacions, no es genera

- **Sense pistes involuntàries.** Les lletres correctes es reparteixen i l'opció bona no pot ser clarament la més llarga.
- **Tots els exercicis es poden resoldre.** Cap buit sense la seva fitxa o opció.
- **Les cites són reals.** Amb `--sources`, cada frase citada ha de ser al teu material.
- **Res no es connecta enlloc.** Sense enllaços externs ni scripts afegits, i una Content-Security-Policy estricta bloqueja la xarxa.
- **Llegible en mode fosc.** Els diagrames han de fer servir els colors del tema.

Aquestes comprovacions detecten problemes d'estructura. No poden saber si una explicació és correcta: tingues els teus apunts a mà.

## Coses que pots demanar

| Per a | Digues |
| :--- | :--- |
| Una guia nova | Fes-me una guia d'estudi de la respiració cel·lular amb aquests apunts. |
| Activitats | Escriu activitats de pràctica sobre transaccions, amb solucions amagades. |
| Un canvi | A SQL.html, afegeix sis preguntes més difícils de nivell III. |
| Un repàs | *(enganxa l'informe de progrés)* |

<a id="cli"></a>

## Fer servir el compilador directament

Python 3.11 o superior, només la biblioteca estàndard. A Windows, `py -3`.

**Compilar els exemples inclosos**

```bash
python3 scripts/build_guide.py examples/cs_acid_transactions.ca.slots.txt -o ACID.html
python3 scripts/build_guide.py examples/biology_cell_respiration.ca.slots.txt -o Biology.html
python3 scripts/build_guide.py examples/cs_acid_activities.ca.slots.txt -o "ACID - Activities.html"
```

**Canviar una guia sense obrir-ne l'HTML**

```bash
python3 scripts/build_guide.py --outline ACID.html                              # ids
python3 scripts/build_guide.py --extract ACID.html --card t-lifecycle -o card.html
python3 scripts/build_guide.py --guide ACID.html --patch-card t-lifecycle card.html
python3 scripts/build_guide.py --extract ACID.html -o acid.slots.txt            # all six blocks
```

**Passar els tests**

```bash
python3 -m unittest discover -s tests -v
```

## Preguntes

<details>
<summary><strong>Cal saber programar?</strong></summary>

No. Parles amb l'agent i obres el fitxer que et dona.

</details>

<details>
<summary><strong>Quins idiomes?</strong></summary>

La interfície ja ve en català, castellà, anglès, francès, alemany, portuguès i italià, i qualsevol etiqueta es pot canviar. El contingut s'escriu en l'idioma que demanis.

</details>

<details>
<summary><strong>On es desa el progrés?</strong></summary>

Al navegador del teu dispositiu. No es puja res. L'informe de progrés només surt de l'ordinador si l'enganxes en algun lloc.

</details>

<details>
<summary><strong>Puc compartir una guia?</strong></summary>

Sí, és un sol fitxer. Comprova que tens permís per compartir el material d'on surt.

</details>

<details>
<summary><strong>Quins navegadors?</strong></summary>

Els actuals. Els tests s'executen en Chrome i WebKit.

</details>

## Llicència

MIT, vegeu [LICENSE](./LICENSE). La lletra incrustada és Atkinson Hyperlegible Next, amb [SIL Open Font License](./assets/fonts/OFL.txt).
