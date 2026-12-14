# Informe extra · Modo de Actividades Complementarias (`setciencies`)

- **Fecha:** 2026-12-14 · **Base:** `d91f6e2` (`main`, cambios locales sin commit)
- **Alcance:** extensión de `setciencies` para generar documentos HTML independientes (`Activities_<Topic>.html`) con actividades de esfuerzo real, desplegable de planteamiento y soluciones ordenadas de mejor a peor.
- **Relación con [`informe/informe.md`](../informe/informe.md):** informe monográfico complementario para esta funcionalidad; `informe/informe.md` no se ha modificado.

---

## 1. Estado actual y comprobaciones

| Comprobación | Resultado |
| :--- | :--- |
| `python3 -m unittest discover -s tests -v` | **106/106 OK** (`11.218s`), incluye los 6 tests nuevos de actividades y el guardrail de paridad |
| Compilación ejemplo (`build_guide.py examples/cs_acid_activities.slots.txt -o /tmp/Activities_ACID.html`) | `[PASS] Activities_ACID.html (format=activities, activities=3)` |
| Verificador estricto (`verify_html_quiz.py /tmp/Activities_ACID.html --strict-activities`) | `[PASS] Activities_ACID.html (format=activities, activities=3)` |
| Guardrail de demos (`docs/demos/*.html` y `prova/Guia_Prova.html`) | **Sin cambios** (0 bytes alterados en las guías de 6 slots) |
| Symlink `~/.agents/skills/setciencies` | Apunta a `/Users/paumorenomarles/Documents/setciencies` (cambios activos al instante) |

Pendiente de comprobación manual: apertura visual de `Activities_ACID.html` en navegador local (modo claro/oscuro) e impresión (`Cmd/Ctrl + P`) para confirmar que las soluciones ocultas no aparecen en papel.

---

## 2. Enfoque y arquitectura implementada

### Objetivo pedagógico
Las actividades complementarias cubren el hueco cuando en clase no se han hecho suficientes ejercicios o los existentes se limitan a repetir la misma plantilla mecánica:
- **Regla Anti-Sustitución** (`references/activities-architecture.md`): prohíbe crear ejercicios cambiando solo cifras o nombres de variables.
- **5 arquetipos obligatorios**: diagnóstico y caza de fallos, transferencia a escenario nuevo, diseño bajo restricciones en conflicto, defensa de casos límite/trampas y síntesis cruzada entre bloques.
- **Sin spoilers por defecto**: cada tarjeta presenta el enunciado limpio (sin cajas grandes de texto en el navegador), un desplegable cerrado **`Cómo plantearlo`** (`details.approach-hint`) por si hay dudas de arranque y un botón **`Posibles soluciones`** que revela una lista ordenada de mejor a peor (`.sol-tier.best` → `.sol-tier.ok` → `.sol-tier.poor`) con el razonamiento de cada nivel.

### Flujo bidireccional opcional en `SKILL.md`
- **No es obligatorio** en cada guía para no encarecer el flujo normal.
- **Step 0 (Context Gate)**: permite elegir qué generar (Guía de estudio por defecto, Actividades complementarias o ambos) y preguntar **cuántas** actividades incluir si no se especificó.
- **Step 4 (Deliver)**:
  - Si se generó solo una **Guía de estudio**, pregunta si se quiere añadir el documento independiente `Activities_<Topic>.html` basado en la teoría y actividades fuente, y cuántas incluir.
  - A la inversa, si se pidieron solo **Actividades** directamente, ofrece generar también `Study_Guide_<Topic>.html`.

### Separación técnica respecto a las guías de estudio
- **Plantilla hermana** (`assets/activities_template.html`, 530 líneas): contrato de 3 slots (`meta`, `hero`, `activities` — con alias `actividades` / `activitats`) en lugar de tocar `assets/template.html` (6 slots). Reutiliza los 3 presets (`warm-serif`, `ink-editorial`, `slate-tech`), modo oscuro, sidebar buscable (`/`), botón de copiar en `<pre><code>`, `@media print` y CSP por `sha256` del `<script>` único.
- **Aislamiento de etiquetas UI**: las 14 claves específicas de actividades viven en `ACTIVITIES_UI_DEFAULTS` (7 idiomas: `en`, `es`, `ca`, `fr`, `de`, `pt`, `it`), combinadas con `SHARED_SHELL_UI_KEYS` solo en modo `activities`. De este modo `UI_DEFAULTS` y los `META_JSON` de las guías existentes permanecen idénticos byte a byte.
- **Corrección colateral en `build_guide.py` y `verify_html_quiz.py`**: `_ID_RE` y la búsqueda de IDs en `audit_guide_structure` usaban `\bid=`, que casaba también con `data-id="..."` (al existir `-` antes de `id`). Se corrigió con lookbehind `(?<![\w-])\bid\s*=`.

---

## 3. Inventario de archivos

| Archivo | Estado | Líneas | Qué aporta |
| :--- | :---: | :---: | :--- |
| `assets/activities_template.html` | Nuevo | 530 | Plantilla HTML offline de actividades, toggle `Posibles soluciones`, estado `Hecho / Para repasar` en `localStorage`, filtro y `@media print` |
| `scripts/build_guide.py` | Modificado | 1.123 | Autodetección de modo `activities`, `ACTIVITIES_UI_DEFAULTS`, `audit_activity_slots()`, `build_activities_nav()`, `--extract`, `--patch-slot activities`, `--sources` y fix `_ID_RE` |
| `scripts/verify_html_quiz.py` | Modificado | 1.069 | Helper compartido `_audit_document_baseline()`, `audit_activities_structure()` y flag `--strict-activities` |
| `SKILL.md` | Modificado | 113 | Selector de entregable en Step 0, modo 3-slots en Step 1/3 y pregunta bidireccional en Step 4 |
| `references/activities-architecture.md` | Nuevo | 103 | Regla Anti-Sustitución, 5 arquetipos, jerarquía de soluciones y contrato de 3 slots (cargado solo al generar actividades) |
| `examples/cs_acid_activities.slots.txt` | Nuevo | 145 | Ejemplo de 3 actividades exigentes sobre transacciones ACID |
| `tests/fixtures/activities_browser_checks.js` | Nuevo | 64 | Comprobaciones DOM/CSP/localStorage ejecutadas en navegador real |
| `tests/test_master_study_guides.py` | Modificado | — | Compilación, round-trip lossless, `node --check`, 3 presets, 7 idiomas, validación estructural y grounding `--sources` |
| `tests/test_regressions.py` | Modificado | — | Guardrail `ACTIVITIES_UI_DEFAULTS` ↔ `activities-architecture.md`, seguridad CSP/SVG y `--patch-slot activities` |
| `tests/test_browser.py` | Modificado | — | Clase `ActivitiesBrowserRuntime` (`test_activities_engine_csp_and_toggles`, `test_activities_status_filter_and_reset`) |

---

## 4. Valoración técnica

**Ventajas**
- **Cero regresiones en guías**: separar la plantilla y `ACTIVITIES_UI_DEFAULTS` evita tocar `template.html` y mantiene inalterados todos los HTML generados hasta ahora.
- **Coste bajo por documento**: el autor/agente solo genera 3 slots (`meta`, `hero`, `activities`) y carga `references/activities-architecture.md` únicamente cuando va a crear actividades.
- **Garantías automáticas iguales que en guías**: pureza offline, CSP con hash SHA-256, SVGs aptos para modo oscuro, citas literales contra `--sources` y verificación de que ninguna tarjeta sale sin planteamiento o soluciones.

**Desventajas / deuda asumida**
- **Shell CSS/JS duplicado entre dos plantillas**: `template.html` y `activities_template.html` comparten estilos base, sidebar, topbar y botón de copia. A cambio de ~250 líneas repetidas, se mantiene cada archivo autocontenido sin paso de ensamblaje de plantillas ni riesgo de romper las guías.
- **Sin casos en `evals/trigger_evals.json`**: los 14 prompts actuales evalúan activación de guías; todavía no hay casos específicos que midan activación cuando se piden solo actividades.
- **Sin demostración publicada en `docs/`**: existe el ejemplo `examples/cs_acid_activities.slots.txt`, pero no un HTML precompilado ni enlace en la landing `docs/index.html`.

**Mejoras futuras recomendadas (si hacen falta)**

| # | Mejora | Por qué | Esfuerzo |
| :---: | :--- | :--- | :---: |
| 1 | Añadir 3–4 casos de actividades a `evals/trigger_evals.json` | Verificar que la skill se dispara también al pedir solo práctica exigente | Muy bajo |
| 2 | Demo compilada en `docs/demos/` + entrada en `docs/index.html` | Mostrar un ejemplo real en la landing pública | Bajo |
| 3 | Enlace opcional entre `Study_Guide_<Topic>.html` y `Activities_<Topic>.html` si ambos están en la misma carpeta | Navegación rápida entre repaso y retos sin romper el funcionamiento aislado | Bajo |

---

## 5. Checklist

### Hecho
- [x] Plantilla `assets/activities_template.html` con desplegable `Cómo plantearlo`, botón `Posibles soluciones`, ranking de soluciones, estado `Hecho / Para repasar` y filtro de pendientes
- [x] Soporte completo en `build_guide.py` (compilación, `--extract`, `--patch-slot`, `--sources`, 7 idiomas, 3 presets)
- [x] Verificador `--strict-activities` en `verify_html_quiz.py`
- [x] Documentación en `SKILL.md` y `references/activities-architecture.md` (Regla Anti-Sustitución + 5 arquetipos)
- [x] Ejemplo `examples/cs_acid_activities.slots.txt` y tests unitarios, de regresión y navegador (`106/106 OK`)

### Pendiente
- [ ] Prueba manual en navegador local e impresión (`Cmd/Ctrl + P`) sobre `/tmp/Activities_ACID.html`
- [ ] Commit en `main` con los cambios de actividades y este informe
- [ ] Decidir si añadir casos de actividades a `evals/trigger_evals.json` o enlazar este informe desde `informe/informe.md`
