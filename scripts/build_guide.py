#!/usr/bin/env python3
"""
Build or extract an offline interactive HTML study guide using assets/template.html.

Build mode:
    python3 build_guide.py content.slots.txt -o Study_Guide.html [--min-questions 12]

Round-trip extract mode (reconstruct editable slots from a compiled HTML guide):
    python3 build_guide.py --extract Study_Guide.html -o content.slots.txt
"""

from __future__ import annotations

import argparse
import base64
import copy
import difflib
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "assets" / "template.html"
ACTIVITIES_TEMPLATE = SKILL_DIR / "assets" / "activities_template.html"
GUIDE_FONT = SKILL_DIR / "assets" / "fonts" / "atkinson-hyperlegible-next-latin.woff2"
VERIFIER = SKILL_DIR / "scripts" / "verify_html_quiz.py"
REQUIRED_SLOTS = ("meta", "hero", "teoria", "practica", "quiz", "xuleta")
HTML_SLOTS = ("hero", "teoria", "practica", "xuleta")
ACTIVITIES_REQUIRED_SLOTS = ("meta", "hero", "activities")
ACTIVITIES_HTML_SLOTS = ("hero", "activities")
SLOT_ALIASES = {
    "theory": "teoria",
    "practice": "practica",
    "cheat-sheet": "xuleta",
    "cheatsheet": "xuleta",
    "sheet": "xuleta",
    "actividades": "activities",
    "activitats": "activities",
}
VALID_PRESETS = ("warm-serif", "ink-editorial", "slate-tech")

_TEMPLATE_TOKEN_RE = re.compile(
    r"\{\{(ui\.\w+|LANG|PRESET|TITLE|TOPBAR_META|SIDEBAR_FOOT|NAV|META_JSON|QUIZ_JSON|FONT_WOFF2|slot\.(?:hero|teoria|practica|xuleta|activities))\}\}"
)

UI_DEFAULTS: Dict[str, Dict[str, str]] = {
    "en": {
        "index": "Contents", "closeIndex": "Close contents", "skipToContent": "Skip to content",
        "filterPlaceholder": "Filter sections (/)...", "noMatches": "No matches.",
        "dark": "Dark mode", "light": "Light mode",
        "zoomIn": "Enlarge diagram", "zoomOut": "Fit to screen",
        "copy": "Copy", "copied": "Copied ✓", "resetEx": "Reset", "goTheory": "Review theory", "backToActivity": "Back to activity",
        "resetPractice": "Reset activities", "resetAll": "Reset all progress", "resetAsk": "Reset? This cannot be undone.", "confirmReset": "Confirm reset", "cancel": "Cancel", "resetDone": "Progress reset.", "nothingToReset": "Nothing to reset.",
        "start": "Start", "theory": "Teacher's explanation", "practice": "Fill-in practice",
        "quiz": "Self-assessment I · II · III", "sheet": "Final summary",
        "practiceEyebrow": "Block 2 · Practice", "practiceTitle": "Fill-in activities",
        "quizEyebrow": "Block 3 · Progressive self-assessment", "quizTitle": "3-level quiz",
        "sheetEyebrow": "Block 4 · A4 print", "sheetTitle": "Final summary",
        "level1": "Level I · Foundations", "level2": "Level II · Application", "level3": "Level III · Mastery",
        "onlyWrong": "Review mistakes only", "reset": "Reset level",
        "exportProgress": "Progress for AI", "exportProgressHint": "Copy a summary of your mistakes and paste it in the chat to get a targeted review", "progressCopied": "Copied: paste it in the chat ✓", "progressSaved": "Saved as .txt: paste it in the chat ✓",
        "examMode": "Exam mode", "submitExam": "Submit exam", "timeLeft": "Time left", "mockExam": "Full mock exam", "breakdown": "Results by level and topic", "exportAnki": "Anki (.tsv)",
        "score": "Level", "grade": "Score", "globalScore": "Total", "toReview": "To review",
        "noWrong": "No pending mistakes in this level.", "empty": "No questions in this level.",
        "allCorrect": "All correct.", "correctCount": "correct", "hint": "Hint",
        "flashcards": "Flashcards", "showAnswer": "Show answer", "flashReview": "Review again", "flashKnown": "I know it", "flashDone": "You know every card.", "flashRestart": "Start again", "shortcuts": "Keyboard shortcuts", "keyPick": "Answer the highlighted question", "keyFlash": "Flashcards: review again / I know it, once the answer is shown", "keyFilter": "Filter sections", "keyHelp": "Show or hide this help",
        "theoryTab": "Theory", "exercisesTab": "Exercises", "selfTest": "Self-assessment", "sheetTab": "Final summary", "review": "More practice",
        "topics": "Topics", "topicsLegend": "Each mark is an exercise or a question. It fills in when you get it right.", "begin": "Start", "continueWith": "Continue",
        "takeTest": "Take the self-assessment", "printSheet": "Print the final summary", "of": "of", "doneRight": "done right", "topicDone": "Topic complete", "question": "Question",
        "page": "Page", "prevPage": "Previous page", "nextPage": "Next page", "prevCard": "Previous card", "nextCard": "Next card", "cardsLeft": "cards left",
        "closeCards": "Close the flashcards", "keyPage": "Previous / next page", "keyTab": "Change level, with a level selected",
        "companion": "Complementary activities",
    },
    "es": {
        "index": "Índice", "closeIndex": "Cerrar índice", "skipToContent": "Ir al contenido",
        "filterPlaceholder": "Filtrar secciones (/)...", "noMatches": "Sin coincidencias.",
        "dark": "Modo oscuro", "light": "Modo claro",
        "zoomIn": "Ampliar esquema", "zoomOut": "Ajustar a la pantalla",
        "copy": "Copiar", "copied": "Copiado ✓", "resetEx": "Reiniciar", "goTheory": "Ver teoría", "backToActivity": "Volver a la actividad",
        "resetPractice": "Reiniciar actividades", "resetAll": "Reiniciar todo el progreso", "resetAsk": "¿Reiniciar? No se puede deshacer.", "confirmReset": "Confirmar reinicio", "cancel": "Cancelar", "resetDone": "Progreso reiniciado.", "nothingToReset": "No hay nada que reiniciar.",
        "start": "Inicio", "theory": "Explicación del profesor", "practice": "Práctica autocompletable",
        "quiz": "Autoevaluación I · II · III", "sheet": "Resumen final",
        "practiceEyebrow": "Bloque 2 · Práctica", "practiceTitle": "Actividades autocompletables",
        "quizEyebrow": "Bloque 3 · Autoevaluación progresiva", "quizTitle": "Test en 3 niveles",
        "sheetEyebrow": "Bloque 4 · Impresión A4", "sheetTitle": "Resumen final",
        "level1": "Nivel I · Fundamentos", "level2": "Nivel II · Aplicación", "level3": "Nivel III · Maestría",
        "onlyWrong": "Repasar solo errores", "reset": "Reiniciar nivel",
        "exportProgress": "Progreso para la IA", "exportProgressHint": "Copia un resumen de tus fallos y pégalo en el chat para recibir un repaso dirigido", "progressCopied": "Copiado: pégalo en el chat ✓", "progressSaved": "Guardado .txt: pégalo en el chat ✓",
        "examMode": "Modo examen", "submitExam": "Corregir examen", "timeLeft": "Tiempo", "mockExam": "Simulacro completo", "breakdown": "Resultados por nivel y tema", "exportAnki": "Anki (.tsv)",
        "score": "Nivel", "grade": "Nota", "globalScore": "Global", "toReview": "Por repasar",
        "noWrong": "Ningún error pendiente en este nivel.", "empty": "No hay preguntas en este nivel.",
        "allCorrect": "Todo correcto.", "correctCount": "correctas", "hint": "Pista",
        "flashcards": "Tarjetas", "showAnswer": "Ver respuesta", "flashReview": "Repasar", "flashKnown": "La sé", "flashDone": "Te sabes todas las tarjetas.", "flashRestart": "Empezar de nuevo", "shortcuts": "Atajos de teclado", "keyPick": "Responder la pregunta resaltada", "keyFlash": "Tarjetas: repasar / la sé, con la respuesta a la vista", "keyFilter": "Filtrar secciones", "keyHelp": "Mostrar u ocultar esta ayuda",
        "theoryTab": "Teoría", "exercisesTab": "Ejercicios", "selfTest": "Autoevaluación", "sheetTab": "Resumen final", "review": "Más práctica",
        "topics": "Temario", "topicsLegend": "Cada marca es un ejercicio o una pregunta. Se rellena cuando aciertas.", "begin": "Empieza", "continueWith": "Continúa",
        "takeTest": "Haz la autoevaluación", "printSheet": "Imprime el resumen final", "of": "de", "doneRight": "bien hechos", "topicDone": "Tema completo", "question": "Pregunta",
        "page": "Página", "prevPage": "Página anterior", "nextPage": "Página siguiente", "prevCard": "Tarjeta anterior", "nextCard": "Tarjeta siguiente", "cardsLeft": "tarjetas pendientes",
        "closeCards": "Cierra las tarjetas", "keyPage": "Página anterior / siguiente", "keyTab": "Cambiar de nivel, con un nivel seleccionado",
        "companion": "Actividades complementarias",
    },
    "ca": {
        "index": "Índex", "closeIndex": "Tancar índex", "skipToContent": "Ves al contingut",
        "filterPlaceholder": "Filtrar seccions (/)...", "noMatches": "Cap coincidència.",
        "dark": "Mode fosc", "light": "Mode clar",
        "zoomIn": "Ampliar l’esquema", "zoomOut": "Ajustar a la pantalla",
        "copy": "Copiar", "copied": "Copiat ✓", "resetEx": "Reiniciar", "goTheory": "Veure teoria", "backToActivity": "Tornar a l'activitat",
        "resetPractice": "Reiniciar activitats", "resetAll": "Reiniciar tot el progrés", "resetAsk": "Reiniciar? No es pot desfer.", "confirmReset": "Confirmar el reinici", "cancel": "Cancel·lar", "resetDone": "Progrés reiniciat.", "nothingToReset": "No hi ha res a reiniciar.",
        "start": "Inici", "theory": "Explicació del professor", "practice": "Pràctica autocompletable",
        "quiz": "Autoavaluació I · II · III", "sheet": "Resum final",
        "practiceEyebrow": "Bloc 2 · Pràctica", "practiceTitle": "Activitats autocompletables",
        "quizEyebrow": "Bloc 3 · Autoavaluació progressiva", "quizTitle": "Test en 3 nivells",
        "sheetEyebrow": "Bloc 4 · Impressió A4", "sheetTitle": "Resum final",
        "level1": "Nivell I · Fonaments", "level2": "Nivell II · Aplicació", "level3": "Nivell III · Mestria",
        "onlyWrong": "Repassar només errors", "reset": "Reiniciar nivell",
        "exportProgress": "Progrés per a la IA", "exportProgressHint": "Copia un resum dels teus errors i enganxa'l al xat per rebre un repàs dirigit", "progressCopied": "Copiat: enganxa'l al xat ✓", "progressSaved": "Desat .txt: enganxa'l al xat ✓",
        "examMode": "Mode examen", "submitExam": "Corregir examen", "timeLeft": "Temps", "mockExam": "Simulacre complet", "breakdown": "Resultats per nivell i tema", "exportAnki": "Anki (.tsv)",
        "score": "Nivell", "grade": "Nota", "globalScore": "Global", "toReview": "Per repassar",
        "noWrong": "Cap error pendent en aquest nivell.", "empty": "No hi ha preguntes en aquest nivell.",
        "allCorrect": "Tot correcte.", "correctCount": "correctes", "hint": "Pista",
        "flashcards": "Targetes", "showAnswer": "Veure la resposta", "flashReview": "Repassar", "flashKnown": "La sé", "flashDone": "Et saps totes les targetes.", "flashRestart": "Tornar a començar", "shortcuts": "Dreceres de teclat", "keyPick": "Respondre la pregunta ressaltada", "keyFlash": "Targetes: repassar / la sé, amb la resposta a la vista", "keyFilter": "Filtrar seccions", "keyHelp": "Mostrar o amagar aquesta ajuda",
        "theoryTab": "Teoria", "exercisesTab": "Exercicis", "selfTest": "Autoavaluació", "sheetTab": "Resum final", "review": "Més pràctica",
        "topics": "Temari", "topicsLegend": "Cada marca és un exercici o una pregunta. S’omple quan l’encertes.", "begin": "Comença", "continueWith": "Continua",
        "takeTest": "Fes l’autoavaluació", "printSheet": "Imprimeix el resum final", "of": "de", "doneRight": "fets bé", "topicDone": "Tema complet", "question": "Pregunta",
        "page": "Pàgina", "prevPage": "Pàgina anterior", "nextPage": "Pàgina següent", "prevCard": "Targeta anterior", "nextCard": "Targeta següent", "cardsLeft": "targetes pendents",
        "closeCards": "Tanca les targetes", "keyPage": "Pàgina anterior / següent", "keyTab": "Canviar de nivell, amb un nivell seleccionat",
        "companion": "Activitats complementàries",
    },
    "fr": {
        "index": "Sommaire", "closeIndex": "Fermer le sommaire", "skipToContent": "Aller au contenu",
        "filterPlaceholder": "Filtrer les sections (/)...", "noMatches": "Aucun résultat.",
        "dark": "Mode sombre", "light": "Mode clair",
        "zoomIn": "Agrandir le schéma", "zoomOut": "Ajuster à l’écran",
        "copy": "Copier", "copied": "Copié ✓", "resetEx": "Réinitialiser", "goTheory": "Voir la théorie", "backToActivity": "Retour à l’activité",
        "resetPractice": "Réinitialiser les activités", "resetAll": "Tout réinitialiser", "resetAsk": "Réinitialiser ? Action irréversible.", "confirmReset": "Confirmer", "cancel": "Annuler", "resetDone": "Progression réinitialisée.", "nothingToReset": "Rien à réinitialiser.",
        "start": "Accueil", "theory": "Explication du professeur", "practice": "Exercices à compléter",
        "quiz": "Auto-évaluation I · II · III", "sheet": "Résumé final",
        "practiceEyebrow": "Bloc 2 · Pratique", "practiceTitle": "Activités interactives",
        "quizEyebrow": "Bloc 3 · Auto-évaluation progressive", "quizTitle": "Quiz en 3 niveaux",
        "sheetEyebrow": "Bloc 4 · Impression A4", "sheetTitle": "Résumé final",
        "level1": "Niveau I · Bases", "level2": "Niveau II · Application", "level3": "Niveau III · Maîtrise",
        "onlyWrong": "Revoir les erreurs", "reset": "Réinitialiser",
        "exportProgress": "Progrès pour l'IA", "exportProgressHint": "Copie un résumé de tes erreurs et colle-le dans le chat pour une révision ciblée", "progressCopied": "Copié : colle-le dans le chat ✓", "progressSaved": "Enregistré en .txt : colle-le dans le chat ✓",
        "examMode": "Mode examen", "submitExam": "Valider l'examen", "timeLeft": "Temps", "mockExam": "Examen blanc complet", "breakdown": "Résultats par niveau et thème", "exportAnki": "Anki (.tsv)",
        "score": "Niveau", "grade": "Note", "globalScore": "Total", "toReview": "À revoir",
        "noWrong": "Aucune erreur en attente dans ce niveau.", "empty": "Aucune question dans ce niveau.",
        "allCorrect": "Tout est correct.", "correctCount": "correctes", "hint": "Indice",
        "flashcards": "Cartes mémoire", "showAnswer": "Voir la réponse", "flashReview": "À revoir", "flashKnown": "Je la connais", "flashDone": "Vous connaissez toutes les cartes.", "flashRestart": "Recommencer", "shortcuts": "Raccourcis clavier", "keyPick": "Répondre à la question surlignée", "keyFlash": "Cartes : à revoir / je la connais, une fois la réponse affichée", "keyFilter": "Filtrer les sections", "keyHelp": "Afficher ou masquer cette aide",
        "theoryTab": "Théorie", "exercisesTab": "Exercices", "selfTest": "Auto-évaluation", "sheetTab": "Résumé final", "review": "Plus de pratique",
        "topics": "Thèmes", "topicsLegend": "Chaque marque est un exercice ou une question. Elle se remplit quand la réponse est juste.", "begin": "Commencer", "continueWith": "Continuer",
        "takeTest": "Faire l’auto-évaluation", "printSheet": "Imprimer le résumé final", "of": "sur", "doneRight": "réussis", "topicDone": "Thème terminé", "question": "Question",
        "page": "Page", "prevPage": "Page précédente", "nextPage": "Page suivante", "prevCard": "Carte précédente", "nextCard": "Carte suivante", "cardsLeft": "cartes restantes",
        "closeCards": "Fermer les cartes", "keyPage": "Page précédente / suivante", "keyTab": "Changer de niveau, avec un niveau sélectionné",
        "companion": "Activités complémentaires",
    },
    "de": {
        "index": "Inhalt", "closeIndex": "Inhalt schließen", "skipToContent": "Zum Inhalt",
        "filterPlaceholder": "Abschnitte filtern (/)...", "noMatches": "Keine Treffer.",
        "dark": "Dunkelmodus", "light": "Hellmodus",
        "zoomIn": "Schema vergrößern", "zoomOut": "An Bildschirm anpassen",
        "copy": "Kopieren", "copied": "Kopiert ✓", "resetEx": "Zurücksetzen", "goTheory": "Zur Theorie", "backToActivity": "Zurück zur Übung",
        "resetPractice": "Übungen zurücksetzen", "resetAll": "Gesamten Fortschritt zurücksetzen", "resetAsk": "Zurücksetzen? Das lässt sich nicht rückgängig machen.", "confirmReset": "Zurücksetzen bestätigen", "cancel": "Abbrechen", "resetDone": "Fortschritt zurückgesetzt.", "nothingToReset": "Nichts zurückzusetzen.",
        "start": "Start", "theory": "Erklärung", "practice": "Lückentext-Übungen",
        "quiz": "Selbsttest I · II · III", "sheet": "Zusammenfassung",
        "practiceEyebrow": "Block 2 · Übung", "practiceTitle": "Interaktive Übungen",
        "quizEyebrow": "Block 3 · Stufentest", "quizTitle": "3-Stufen-Quiz",
        "sheetEyebrow": "Block 4 · A4-Druck", "sheetTitle": "Zusammenfassung",
        "level1": "Stufe I · Grundlagen", "level2": "Stufe II · Anwendung", "level3": "Stufe III · Meisterschaft",
        "onlyWrong": "Nur Fehler wiederholen", "reset": "Stufe zurücksetzen",
        "exportProgress": "Fortschritt für die KI", "exportProgressHint": "Kopiert eine Fehlerübersicht; im Chat eingefügt, folgt eine gezielte Wiederholung", "progressCopied": "Kopiert: im Chat einfügen ✓", "progressSaved": "Als .txt gespeichert: im Chat einfügen ✓",
        "examMode": "Prüfungsmodus", "submitExam": "Abgeben", "timeLeft": "Restzeit", "mockExam": "Probeprüfung (alle)", "breakdown": "Ergebnis nach Stufe und Thema", "exportAnki": "Anki (.tsv)",
        "score": "Stufe", "grade": "Note", "globalScore": "Gesamt", "toReview": "Zu wiederholen",
        "noWrong": "Keine offenen Fehler in dieser Stufe.", "empty": "Keine Fragen in dieser Stufe.",
        "allCorrect": "Alles richtig.", "correctCount": "richtig", "hint": "Hinweis",
        "flashcards": "Lernkarten", "showAnswer": "Antwort zeigen", "flashReview": "Wiederholen", "flashKnown": "Kann ich", "flashDone": "Du kannst alle Karten.", "flashRestart": "Neu beginnen", "shortcuts": "Tastenkürzel", "keyPick": "Hervorgehobene Frage beantworten", "keyFlash": "Lernkarten: wiederholen / kann ich, sobald die Antwort sichtbar ist", "keyFilter": "Abschnitte filtern", "keyHelp": "Diese Hilfe ein- oder ausblenden",
        "theoryTab": "Theorie", "exercisesTab": "Übungen", "selfTest": "Selbsttest", "sheetTab": "Zusammenfassung", "review": "Weitere Übungen",
        "topics": "Themen", "topicsLegend": "Jede Markierung ist eine Übung oder eine Frage. Sie füllt sich, wenn die Antwort stimmt.", "begin": "Beginnen", "continueWith": "Weiter",
        "takeTest": "Zum Selbsttest", "printSheet": "Zusammenfassung drucken", "of": "von", "doneRight": "richtig gelöst", "topicDone": "Thema abgeschlossen", "question": "Frage",
        "page": "Seite", "prevPage": "Vorherige Seite", "nextPage": "Nächste Seite", "prevCard": "Vorherige Karte", "nextCard": "Nächste Karte", "cardsLeft": "Karten übrig",
        "closeCards": "Lernkarten schließen", "keyPage": "Vorherige / nächste Seite", "keyTab": "Stufe wechseln, wenn eine Stufe ausgewählt ist",
        "companion": "Ergänzende Aufgaben",
    },
    "pt": {
        "index": "Índice", "closeIndex": "Fechar índice", "skipToContent": "Ir para o conteúdo",
        "filterPlaceholder": "Filtrar seções (/)...", "noMatches": "Sem correspondências.",
        "dark": "Modo escuro", "light": "Modo claro",
        "zoomIn": "Ampliar esquema", "zoomOut": "Ajustar ao ecrã",
        "copy": "Copiar", "copied": "Copiado ✓", "resetEx": "Reiniciar", "goTheory": "Ver teoria", "backToActivity": "Voltar à atividade",
        "resetPractice": "Reiniciar atividades", "resetAll": "Reiniciar todo o progresso", "resetAsk": "Reiniciar? Não é possível desfazer.", "confirmReset": "Confirmar reinício", "cancel": "Cancelar", "resetDone": "Progresso reiniciado.", "nothingToReset": "Nada para reiniciar.",
        "start": "Início", "theory": "Explicação do professor", "practice": "Prática interativa",
        "quiz": "Autoavaliação I · II · III", "sheet": "Resumo final",
        "practiceEyebrow": "Bloco 2 · Prática", "practiceTitle": "Atividades para completar",
        "quizEyebrow": "Bloco 3 · Autoavaliação progressiva", "quizTitle": "Quiz em 3 níveis",
        "sheetEyebrow": "Bloco 4 · Impressão A4", "sheetTitle": "Resumo final",
        "level1": "Nível I · Fundamentos", "level2": "Nível II · Aplicação", "level3": "Nível III · Domínio",
        "onlyWrong": "Rever apenas erros", "reset": "Reiniciar nível",
        "exportProgress": "Progresso para a IA", "exportProgressHint": "Copia um resumo dos teus erros e cola-o no chat para receberes uma revisão dirigida", "progressCopied": "Copiado: cola no chat ✓", "progressSaved": "Guardado .txt: cola no chat ✓",
        "examMode": "Modo exame", "submitExam": "Corrigir exame", "timeLeft": "Tempo", "mockExam": "Simulado completo", "breakdown": "Resultados por nível e tema", "exportAnki": "Anki (.tsv)",
        "score": "Nível", "grade": "Nota", "globalScore": "Global", "toReview": "Para rever",
        "noWrong": "Nenhum erro pendente neste nível.", "empty": "Sem perguntas neste nível.",
        "allCorrect": "Tudo correto.", "correctCount": "corretas", "hint": "Dica",
        "flashcards": "Cartões", "showAnswer": "Ver resposta", "flashReview": "Rever", "flashKnown": "Já sei", "flashDone": "Já sabe todos os cartões.", "flashRestart": "Recomeçar", "shortcuts": "Atalhos de teclado", "keyPick": "Responder à pergunta destacada", "keyFlash": "Cartões: rever / já sei, com a resposta à vista", "keyFilter": "Filtrar secções", "keyHelp": "Mostrar ou ocultar esta ajuda",
        "theoryTab": "Teoria", "exercisesTab": "Exercícios", "selfTest": "Autoavaliação", "sheetTab": "Resumo final", "review": "Mais prática",
        "topics": "Temas", "topicsLegend": "Cada marca é um exercício ou uma pergunta. Fica preenchida quando acerta.", "begin": "Começar", "continueWith": "Continuar",
        "takeTest": "Fazer a autoavaliação", "printSheet": "Imprimir o resumo final", "of": "de", "doneRight": "certos", "topicDone": "Tema completo", "question": "Pergunta",
        "page": "Página", "prevPage": "Página anterior", "nextPage": "Página seguinte", "prevCard": "Cartão anterior", "nextCard": "Cartão seguinte", "cardsLeft": "cartões restantes",
        "closeCards": "Fechar os cartões", "keyPage": "Página anterior / seguinte", "keyTab": "Mudar de nível, com um nível selecionado",
        "companion": "Atividades complementares",
    },
    "it": {
        "index": "Indice", "closeIndex": "Chiudi indice", "skipToContent": "Vai al contenuto",
        "filterPlaceholder": "Filtra sezioni (/)...", "noMatches": "Nessun risultato.",
        "dark": "Modalità scura", "light": "Modalità chiara",
        "zoomIn": "Ingrandisci schema", "zoomOut": "Adatta allo schermo",
        "copy": "Copia", "copied": "Copiato ✓", "resetEx": "Ripristina", "goTheory": "Vedi teoria", "backToActivity": "Torna all’attività",
        "resetPractice": "Ripristina attività", "resetAll": "Ripristina tutti i progressi", "resetAsk": "Ripristinare? L’azione è irreversibile.", "confirmReset": "Conferma ripristino", "cancel": "Annulla", "resetDone": "Progressi ripristinati.", "nothingToReset": "Niente da ripristinare.",
        "start": "Inizio", "theory": "Spiegazione del docente", "practice": "Esercizi a completamento",
        "quiz": "Autovalutazione I · II · III", "sheet": "Riepilogo finale",
        "practiceEyebrow": "Blocco 2 · Pratica", "practiceTitle": "Attività interattive",
        "quizEyebrow": "Blocco 3 · Autovalutazione progressiva", "quizTitle": "Quiz in 3 livelli",
        "sheetEyebrow": "Blocco 4 · Stampa A4", "sheetTitle": "Riepilogo finale",
        "level1": "Livello I · Fondamenti", "level2": "Livello II · Applicazione", "level3": "Livello III · Padronanza",
        "onlyWrong": "Ripassa solo errori", "reset": "Ripristina livello",
        "exportProgress": "Progressi per l'IA", "exportProgressHint": "Copia un riepilogo dei tuoi errori e incollalo in chat per un ripasso mirato", "progressCopied": "Copiato: incollalo in chat ✓", "progressSaved": "Salvato .txt: incollalo in chat ✓",
        "examMode": "Modalità esame", "submitExam": "Consegna esame", "timeLeft": "Tempo", "mockExam": "Simulazione completa", "breakdown": "Risultati per livello e tema", "exportAnki": "Anki (.tsv)",
        "score": "Livello", "grade": "Voto", "globalScore": "Totale", "toReview": "Da ripassare",
        "noWrong": "Nessun errore in sospeso in questo livello.", "empty": "Nessuna domanda in questo livello.",
        "allCorrect": "Tutto corretto.", "correctCount": "corrette", "hint": "Suggerimento",
        "flashcards": "Schede", "showAnswer": "Mostra risposta", "flashReview": "Da ripassare", "flashKnown": "La so", "flashDone": "Conosci tutte le schede.", "flashRestart": "Ricomincia", "shortcuts": "Scorciatoie da tastiera", "keyPick": "Rispondere alla domanda evidenziata", "keyFlash": "Schede: da ripassare / la so, con la risposta visibile", "keyFilter": "Filtrare le sezioni", "keyHelp": "Mostrare o nascondere questo aiuto",
        "theoryTab": "Teoria", "exercisesTab": "Esercizi", "selfTest": "Autovalutazione", "sheetTab": "Riepilogo finale", "review": "Altri esercizi",
        "topics": "Argomenti", "topicsLegend": "Ogni segno è un esercizio o una domanda. Si riempie quando rispondi bene.", "begin": "Inizia", "continueWith": "Continua",
        "takeTest": "Fai l’autovalutazione", "printSheet": "Stampa il riepilogo finale", "of": "di", "doneRight": "corretti", "topicDone": "Argomento completato", "question": "Domanda",
        "page": "Pagina", "prevPage": "Pagina precedente", "nextPage": "Pagina successiva", "prevCard": "Scheda precedente", "nextCard": "Scheda successiva", "cardsLeft": "schede rimaste",
        "closeCards": "Chiudi le schede", "keyPage": "Pagina precedente / successiva", "keyTab": "Cambiare livello, con un livello selezionato",
        "companion": "Attività complementari",
    },
}

SHARED_SHELL_UI_KEYS = (
    "index", "closeIndex", "skipToContent", "filterPlaceholder", "noMatches",
    "dark", "light", "copy", "copied", "resetAll", "resetAsk", "confirmReset",
    "cancel", "resetDone", "nothingToReset", "start",
    "page", "of", "prevPage", "nextPage", "zoomIn", "zoomOut",
)

ACTIVITIES_UI_DEFAULTS: Dict[str, Dict[str, str]] = {
    "en": {
        "activities": "Activities", "activitiesEyebrow": "Complementary practice · High effort",
        "activitiesTitle": "Challenge activities", "approachHint": "How to approach it",
        "showSolutions": "Possible solutions", "hideSolutions": "Hide solutions",
        "markDone": "Mark as solved", "markReview": "Needs review",
        "statusPending": "Pending", "statusDone": "Solved", "statusReview": "To review",
        "filterAll": "All", "filterPending": "Pending / Review",
        "noPendingActivities": "No pending or review activities.",
        "companion": "Study guide",
    },
    "es": {
        "activities": "Actividades", "activitiesEyebrow": "Práctica complementaria · Esfuerzo real",
        "activitiesTitle": "Actividades de profundización", "approachHint": "Cómo plantearlo",
        "showSolutions": "Posibles soluciones", "hideSolutions": "Ocultar soluciones",
        "markDone": "Marcar como hecho", "markReview": "Para repasar",
        "statusPending": "Pendientes", "statusDone": "Hechas", "statusReview": "Para repasar",
        "filterAll": "Todas", "filterPending": "Pendientes / Repasar",
        "noPendingActivities": "No hay actividades pendientes ni marcadas para repasar.",
        "companion": "Guía de estudio",
    },
    "ca": {
        "activities": "Activitats", "activitiesEyebrow": "Pràctica complementària · Esforç real",
        "activitiesTitle": "Activitats d'aprofundiment", "approachHint": "Com plantejar-ho",
        "showSolutions": "Possibles solucions", "hideSolutions": "Amagar solucions",
        "markDone": "Marcar com a fet", "markReview": "Per repassar",
        "statusPending": "Pendents", "statusDone": "Fetes", "statusReview": "Per repassar",
        "filterAll": "Totes", "filterPending": "Pendents / Repassar",
        "noPendingActivities": "No hi ha activitats pendents ni marcades per repassar.",
        "companion": "Guia d'estudi",
    },
    "fr": {
        "activities": "Activités", "activitiesEyebrow": "Pratique complémentaire · Effort réel",
        "activitiesTitle": "Activités d'approfondissement", "approachHint": "Comment l'aborder",
        "showSolutions": "Solutions possibles", "hideSolutions": "Masquer les solutions",
        "markDone": "Marquer comme fait", "markReview": "À revoir",
        "statusPending": "En attente", "statusDone": "Faites", "statusReview": "À revoir",
        "filterAll": "Toutes", "filterPending": "En attente / À revoir",
        "noPendingActivities": "Aucune activité en attente ou à revoir.",
        "companion": "Guide d'étude",
    },
    "de": {
        "activities": "Aufgaben", "activitiesEyebrow": "Ergänzende Praxis · Echter Transfer",
        "activitiesTitle": "Vertiefungsaufgaben", "approachHint": "Herangehensweise",
        "showSolutions": "Mögliche Lösungen", "hideSolutions": "Lösungen ausblenden",
        "markDone": "Als gelöst markieren", "markReview": "Wiederholen",
        "statusPending": "Offen", "statusDone": "Gelöst", "statusReview": "Wiederholen",
        "filterAll": "Alle", "filterPending": "Offen / Wiederholen",
        "noPendingActivities": "Keine offenen oder zu wiederholenden Aufgaben.",
        "companion": "Lernleitfaden",
    },
    "pt": {
        "activities": "Atividades", "activitiesEyebrow": "Prática complementar · Esforço real",
        "activitiesTitle": "Atividades de aprofundamento", "approachHint": "Como abordar",
        "showSolutions": "Possíveis soluções", "hideSolutions": "Ocultar soluções",
        "markDone": "Marcar como feito", "markReview": "Para rever",
        "statusPending": "Pendentes", "statusDone": "Feitas", "statusReview": "Para rever",
        "filterAll": "Todas", "filterPending": "Pendentes / Rever",
        "noPendingActivities": "Nenhuma atividade pendente ou para rever.",
        "companion": "Guia de estudo",
    },
    "it": {
        "activities": "Attività", "activitiesEyebrow": "Pratica complementare · Sforzo reale",
        "activitiesTitle": "Attività di approfondimento", "approachHint": "Come impostarlo",
        "showSolutions": "Possibili soluzioni", "hideSolutions": "Nascondi soluzioni",
        "markDone": "Segna come risolto", "markReview": "Da ripassare",
        "statusPending": "In sospeso", "statusDone": "Risolte", "statusReview": "Da ripassare",
        "filterAll": "Tutte", "filterPending": "In sospeso / Ripassare",
        "noPendingActivities": "Nessuna attività in sospeso o da ripassare.",
        "companion": "Guida di studio",
    },
}


def ui_defaults_for(lang: str, mode: str = "guide") -> Dict[str, str]:
    """BCP-47 aware: 'es-ES', 'ca_ES' or 'PT-br' fall back to their base language before English."""
    base = re.split(r"[-_]", lang.strip().lower(), maxsplit=1)[0]
    guide_ui = UI_DEFAULTS.get(lang, UI_DEFAULTS.get(base, UI_DEFAULTS["en"]))
    if mode != "activities":
        return guide_ui
    act_ui = ACTIVITIES_UI_DEFAULTS.get(lang, ACTIVITIES_UI_DEFAULTS.get(base, ACTIVITIES_UI_DEFAULTS["en"]))
    return {**{k: guide_ui[k] for k in SHARED_SHELL_UI_KEYS}, **act_ui}


def _strip_llm_wrappers(raw: str) -> str:
    txt = raw.strip()
    txt = re.sub(r"^```(?:json|html)?\s*", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\s*```$", "", txt)
    txt = re.sub(r"^<script\b[^>]*>\s*", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\s*</script>$", "", txt, flags=re.IGNORECASE)
    return txt.strip()


def _parse_json_slot(raw: str, slot_name: str) -> Any:
    cleaned = _strip_llm_wrappers(raw)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        lines = cleaned.splitlines()
        bad_line = lines[exc.lineno - 1] if 1 <= exc.lineno <= len(lines) else ""
        raise SystemExit(
            f"JSON error in <!-- @slot {slot_name} --> (line {exc.lineno}, col {exc.colno}): {exc.msg}\n"
            f"  Line: {bad_line}\n"
            f"  → AI Fix: provide valid pure JSON inside '@slot {slot_name}' (no <script> tags or trailing commas)."
        )


def detect_slots_mode(slots: Dict[str, str]) -> str:
    """Return 'activities' for 3-slot activity sheets, 'guide' for 6-slot study guides."""
    return "activities" if "activities" in slots else "guide"


def parse_slots(raw: str) -> Dict[str, str]:
    parts = re.split(r"<!--\s*@slot\s+([\w-]+)\s*-->", raw)
    slots: Dict[str, str] = {}
    duplicates: List[str] = []
    for i in range(1, len(parts) - 1, 2):
        raw_key = parts[i].lower()
        key = SLOT_ALIASES.get(raw_key, raw_key)
        if key in slots:
            duplicates.append(key)
        slots[key] = parts[i + 1].strip()
    ENGLISH_SLOT_NAMES = ("meta", "hero", "theory", "practice", "quiz", "cheat-sheet")
    ACTIVITIES_SLOT_NAMES = ("meta", "hero", "activities")
    if duplicates:
        raise SystemExit(
            f"Duplicate slots found: {', '.join(sorted(set(duplicates)))}. "
            f"→ AI Fix: each <!-- @slot NAME --> marker may appear only once."
        )
    guide_only = {"teoria", "practica", "quiz", "xuleta"}
    if "activities" in slots and (set(slots) & guide_only):
        mixed = sorted(set(slots) & guide_only)
        raise SystemExit(
            f"Cannot mix 'activities' slot with study-guide slots ({', '.join(mixed)}). "
            "→ AI Fix: use (meta, hero, activities) for an Activities HTML or (meta, hero, theory, practice, quiz, cheat-sheet) for a Study Guide."
        )
    if "activities" in slots:
        unknown = sorted(set(slots) - set(ACTIVITIES_REQUIRED_SLOTS))
        if unknown:
            raise SystemExit(
                f"Unknown slots found: {', '.join(unknown)}. "
                f"→ AI Fix: for Activities mode use only {', '.join(ACTIVITIES_SLOT_NAMES)}."
            )
        missing = [s for s in ACTIVITIES_REQUIRED_SLOTS if s not in slots]
        if missing:
            raise SystemExit(
                f"Missing required slots: {', '.join(missing)}. "
                f"→ AI Fix: include all <!-- @slot NAME --> markers ({', '.join(ACTIVITIES_SLOT_NAMES)})."
            )
        return slots

    unknown = sorted(set(slots) - set(REQUIRED_SLOTS))
    if unknown:
        raise SystemExit(
            f"Unknown slots found: {', '.join(unknown)}. "
            f"→ AI Fix: use only {', '.join(ENGLISH_SLOT_NAMES)} (or meta, hero, activities)."
        )
    missing = [s for s in REQUIRED_SLOTS if s not in slots]
    if missing:
        raise SystemExit(
            f"Missing required slots: {', '.join(missing)}. "
            f"→ AI Fix: include all <!-- @slot NAME --> markers ({', '.join(ENGLISH_SLOT_NAMES)})."
        )
    return slots


# "Bloc 1 · 05 Title": in an index the number "05" is enough, so the block prefix is left out there
_BLOCK_PREFIX_RE = re.compile(r"^(?:block|bloc|bloque|bloco|blocco)\s*\d+\s*[·:.–—-]\s*", re.IGNORECASE)


def _section_entries(html_body: str) -> List[Tuple[str, str]]:
    entries: List[Tuple[str, str]] = []
    for sec_m in re.finditer(r'<section\b[^>]*\bid=["\']([^"\']+)["\'][^>]*>(.*?)</section>', html_body, flags=re.DOTALL | re.IGNORECASE):
        sec_id, sec_body = sec_m.group(1), sec_m.group(2)
        h2_m = re.search(r"<h2\b[^>]*>(.*?)</h2>", sec_body, flags=re.DOTALL | re.IGNORECASE)
        if h2_m:
            raw_title = re.sub(r"<[^>]+>", "", h2_m.group(1))
            entries.append((sec_id, _BLOCK_PREFIX_RE.sub("", html.unescape(raw_title).strip())))
    if not entries:
        for h2_id, h2_label in re.findall(r'<h2[^>]*\bid=["\']([^"\']+)["\'][^>]*>(.*?)</h2>', html_body, flags=re.DOTALL):
            raw_title = re.sub(r"<[^>]+>", "", h2_label)
            entries.append((h2_id, _BLOCK_PREFIX_RE.sub("", html.unescape(raw_title).strip())))
    return entries


# Readable names ("Fils en Java - Activitats.html"), but never a path, a URL scheme or anything that ends the attribute
_COMPANION_RE = re.compile(r"\w[\w .,()'’·-]*\.html")


def companion_item(meta: Dict[str, Any], label: str) -> List[str]:
    """Index entry for the sister document (guide <-> activities) named in meta.companion, if any.
    It opens in a new tab, so the student keeps the place in the current one."""
    name = meta.get("companion")
    if name is None:
        return []
    if not isinstance(name, str) or not _COMPANION_RE.fullmatch(name):
        raise SystemExit(f"Error in @slot meta: companion '{name}' is not a plain file name. → AI Fix: use the name of an "
                         ".html file in the same folder, e.g. \"SQL - Activities.html\" (letters, digits, spaces and _ - . , ( ) ' ·).")
    return [f'        <li><a class="nav-link" href="{urllib.parse.quote(name)}" target="_blank" rel="noopener">{html.escape(label)} ↗</a></li>']


def build_nav(teoria: str, ui: Dict[str, str], meta: Dict[str, Any]) -> str:
    items: List[str] = [f'        <li><a class="nav-link" href="#inici">{html.escape(ui["start"])}</a></li>']
    items.append(f'        <li><a class="nav-link" href="#teoria">{html.escape(ui["theory"])}</a></li>')
    for anchor, label in _section_entries(teoria):
        items.append(f'        <li><a class="nav-link sub" href="#{html.escape(anchor)}">{html.escape(label)}</a></li>')
    for anchor, key in (("practica", "practice"), ("autoavaluacio", "quiz"), ("xuleta", "sheet")):
        items.append(f'        <li><a class="nav-link" href="#{anchor}">{html.escape(ui[key])}</a></li>')
    items += companion_item(meta, ui["companion"])
    return "\n".join(items)


def build_activities_nav(activities_html: str, ui: Dict[str, str], meta: Dict[str, Any]) -> str:
    items: List[str] = [f'        <li><a class="nav-link" href="#inici">{html.escape(ui["start"])}</a></li>']
    items.append(f'        <li><a class="nav-link" href="#activitats">{html.escape(ui["activities"])}</a></li>')
    for anchor, label in _section_entries(activities_html):
        items.append(f'        <li><a class="nav-link sub" href="#{html.escape(anchor)}">{html.escape(label)}</a></li>')
    items += companion_item(meta, ui["companion"])
    return "\n".join(items)


def validate_quiz(quiz: Any) -> None:
    if not isinstance(quiz, list) or not quiz:
        raise SystemExit("Error in @slot quiz: must be a non-empty JSON array of questions.")
    errs: List[str] = []
    ids = set()
    for i, q in enumerate(quiz, start=1):
        if not isinstance(q, dict):
            errs.append(f"Question {i}: each item must be a JSON object.")
            continue
        missing_fields = [f for f in ("id", "level", "q", "options", "correct", "why") if f not in q]
        if missing_fields:
            errs.append(f"Question {i}: missing required fields {missing_fields}.")
            continue
        qid = q["id"]
        if not isinstance(qid, str) or not qid.strip():
            errs.append(f"Question {i}: 'id' must be a non-empty string.")
        elif qid in ids:
            errs.append(f"Question {i}: duplicate id '{qid}'.")
        else:
            ids.add(qid)
        if not isinstance(q["q"], str) or not q["q"].strip():
            errs.append(f"Question {i} ({qid}): 'q' must be a non-empty string.")
        if type(q["level"]) is not int or q["level"] not in (1, 2, 3):
            errs.append(f"Question {i} ({qid}): 'level' must be integer 1, 2, or 3 (never boolean).")
        opts = q["options"]
        if not isinstance(opts, list) or len(opts) < 2:
            errs.append(f"Question {i} ({qid}): 'options' must contain at least 2 options.")
            continue
        if any(not isinstance(o, str) for o in opts):
            errs.append(f"Question {i} ({qid}): every option must be a string.")
            continue
        for field in ("src", "ref", "quote"):
            if q.get(field) is not None and not isinstance(q[field], str):
                errs.append(f"Question {i} ({qid}): '{field}' must be a string.")
        norm_opts = [o.strip().lower() for o in opts]
        if any(not o for o in norm_opts) or len(set(norm_opts)) != len(norm_opts):
            errs.append(f"Question {i} ({qid}): contains empty or duplicate options.")
        if type(q["correct"]) is not int or not 0 <= q["correct"] < len(opts):
            errs.append(f"Question {i} ({qid}): 'correct' must be an integer within 0..{len(opts) - 1}.")
        if not isinstance(q["why"], str) or not q["why"].strip():
            errs.append(f"Question {i} ({qid}): 'why' cannot be empty.")
    if errs:
        raise SystemExit("\n".join(errs))


_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
# HTML lets these close implicitly (</li>, </p>, </td>...), so leaving them open is not an error.
_OPTIONAL_END_TAGS = {"li", "p", "td", "th", "tr", "thead", "tbody", "tfoot", "option", "optgroup", "dt", "dd", "colgroup"}
_STORAGE_KEY_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_ID_RE = re.compile(r"""(?<![\w-])\bid\s*=\s*["']([^"']+)["']""", re.IGNORECASE)


def template_ids(template_path: Path = TEMPLATE) -> set:
    """Ids the template already uses (read from the template, so the list never drifts)."""
    return {i for i in _ID_RE.findall(_read_text_or_exit(template_path)) if "{{" not in i}


class _TagBalance(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: List[Tuple[str, int]] = []
        self.problems: List[str] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag not in _VOID_TAGS:
            self.stack.append((tag, self.getpos()[0]))

    def handle_endtag(self, tag: str) -> None:
        if tag in _VOID_TAGS:
            return
        names = [t for t, _ in self.stack]
        if tag not in names:
            self.problems.append(f"line {self.getpos()[0]}: </{tag}> closes nothing")
            return
        while self.stack:
            t, line = self.stack.pop()
            if t == tag:
                return
            if t not in _OPTIONAL_END_TAGS:
                self.problems.append(f"line {line}: <{t}> is never closed (found </{tag}> first)")

    def finish(self) -> List[str]:
        self.close()
        self.problems += [f"line {line}: <{t}> is never closed" for t, line in self.stack if t not in _OPTIONAL_END_TAGS]
        return self.problems


def _audit_html_slots_common(
    slots: Dict[str, str],
    html_slots: Tuple[str, ...],
    meta: Dict[str, Any],
    reserved: set,
) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    key = meta.get("storageKey")
    if key is not None and not _STORAGE_KEY_RE.match(str(key)):
        errors.append(f"meta.storageKey '{key}' is unsafe. → AI Fix: use 1–64 chars of [A-Za-z0-9_.-].")

    seen: Dict[str, str] = {}
    for name in html_slots:
        body = slots[name]
        # Only HTML comments are parsed as markers; '@slot' in prose or <code> (Vue, Web Components) is fine
        if re.search(r"<!--\s*@slot(?:\s|-(?:begin|end):)", body, flags=re.IGNORECASE):
            errors.append(f"@slot {name}: contains an '<!-- @slot' marker comment, which breaks --extract. → AI Fix: remove that comment.")
        parser = _TagBalance()
        parser.feed(body)
        for prob in parser.finish()[:5]:
            errors.append(f"@slot {name}: unbalanced HTML ({prob}). → AI Fix: close every tag inside the slot.")
        for el_id in _ID_RE.findall(body):
            if el_id in reserved:
                errors.append(f"@slot {name}: id '{el_id}' is reserved by the template. → AI Fix: rename it (e.g. 't-{el_id}').")
            elif el_id in seen:
                errors.append(f"@slot {name}: duplicate id '{el_id}' (also in @slot {seen[el_id]}). → AI Fix: make ids unique.")
            else:
                seen[el_id] = name
    return errors, warnings


def _has_nested_section(html_body: str) -> bool:
    depth = 0
    for m in re.finditer(r"<(/?)section\b", html_body, flags=re.IGNORECASE):
        depth += -1 if m.group(1) else 1
        if depth > 1:
            return True
    return False


def audit_slots(slots: Dict[str, str], meta: Dict[str, Any], quiz: List[Dict[str, Any]]) -> Tuple[List[str], List[str]]:
    """Checks the compiled HTML cannot catch reliably: per-slot tag balance, id collisions,
    round-trip marker injection, storageKey safety, source traceability and near-duplicate questions."""
    errors, warnings = _audit_html_slots_common(slots, HTML_SLOTS, meta, template_ids())

    # Block 2 progress is saved under data-id when set: it must be unique and safe as a storage key
    ex_ids: Dict[str, int] = {}
    for tag in re.findall(r"<div\b[^>]*\bclass\s*=\s*[\"'][^\"']*\bexercise\b[^>]*>", slots["practica"], flags=re.IGNORECASE):
        m = re.search(r"(?<![\w-])data-id\s*=\s*[\"']([^\"']*)[\"']", tag, flags=re.IGNORECASE)
        if m:
            ex_ids[m.group(1)] = ex_ids.get(m.group(1), 0) + 1
    for ex_id, n in ex_ids.items():
        if not _STORAGE_KEY_RE.match(ex_id):
            errors.append(f"@slot practice: exercise data-id '{ex_id}' is unsafe. → AI Fix: use 1–64 chars of [A-Za-z0-9_.-].")
        elif n > 1:
            errors.append(f"@slot practice: exercise data-id '{ex_id}' is used {n} times. → AI Fix: give each exercise its own data-id.")

    # Cards are matched non-greedily up to </section>: a nested <section> would silently cut the card short
    if _has_nested_section(slots["teoria"]):
        errors.append("@slot theory: a <section> is nested inside another one, which cuts the card short in the "
                      "index and the audits. → AI Fix: use <div> for parts inside a card.")
    for m in re.finditer(r"<section\b[^>]*\bclass=[\"'][^\"']*\bcard\b[^>]*>(.*?)</section>", slots["teoria"], flags=re.DOTALL | re.IGNORECASE):
        if "src-tag" not in m.group(1):
            sid = _ID_RE.search(m.group(0))
            warnings.append(f"Traceability: theory card '{sid.group(1) if sid else '?'}' has no <span class=\"src-tag\">.")
    no_src = [str(q.get("id")) for q in quiz if not str(q.get("src") or "").strip()]
    if no_src:
        warnings.append(f"Traceability: {len(no_src)} question(s) without 'src': {', '.join(no_src[:6])}{'…' if len(no_src) > 6 else ''}.")

    # Quiz → theory links: 'ref' must name a Block 1 card id (shown as "Review theory" after answering)
    cards = set(re.findall(r"""<section\b[^>]*\bid\s*=\s*["']([^"']+)["']""", slots["teoria"], flags=re.IGNORECASE))
    for q in quiz:
        ref = q.get("ref")
        if ref is not None and ref not in cards:
            errors.append(f"Quiz '{q.get('id')}': ref '{ref}' is not a theory card id ({', '.join(sorted(cards)) or 'none'}). "
                          f"→ AI Fix: point 'ref' to the <section class=\"card\" id=\"t-...\"> that teaches it.")
    no_ref = [str(q.get("id")) for q in quiz if q.get("ref") is None]
    if cards and no_ref:
        warnings.append(f"Traceability: {len(no_ref)} question(s) without 'ref' to a theory card: {', '.join(no_ref[:6])}{'…' if len(no_ref) > 6 else ''}.")

    norm = [re.sub(r"\W+", " ", str(q.get("q", "")).lower()).strip() for q in quiz]
    for i in range(len(quiz)):
        for j in range(i + 1, len(quiz)):
            if norm[i] and difflib.SequenceMatcher(None, norm[i], norm[j]).ratio() >= 0.9:
                warnings.append(f"Quiz: questions '{quiz[i].get('id')}' and '{quiz[j].get('id')}' are near-duplicates.")
    return errors, warnings


def audit_activity_slots(slots: Dict[str, str], meta: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Checks for 3-slot Activities HTML: balance, collisions, unique data-id, and required card structure."""
    errors, warnings = _audit_html_slots_common(
        slots, ACTIVITIES_HTML_SLOTS, meta, template_ids(ACTIVITIES_TEMPLATE)
    )
    body = slots["activities"]
    if _has_nested_section(body):
        errors.append(
            "@slot activities: a <section> is nested inside another one. "
            "→ AI Fix: use <div> inside each <section class=\"card activity\">."
        )

    act_ids: Dict[str, int] = {}
    cards = list(re.finditer(
        r"""<section\b[^>]*\bclass\s*=\s*["'][^"']*\bactivity\b[^"']*["'][^>]*>(.*?)</section>""",
        body,
        flags=re.DOTALL | re.IGNORECASE,
    ))
    if not cards:
        errors.append(
            '@slot activities: no <section class="card activity" id="act-..."> found. '
            "→ AI Fix: wrap each activity in <section class=\"card activity\" id=\"act-1\">."
        )
        return errors, warnings

    for idx, m in enumerate(cards, start=1):
        open_tag = m.group(0).split(">", 1)[0] + ">"
        card_body = m.group(1)
        sid = _ID_RE.search(open_tag)
        if not sid:
            errors.append(f"@slot activities: Activity #{idx} has no id attribute. → AI Fix: add id=\"act-{idx}\".")
        did = re.search(r"(?<![\w-])data-id\s*=\s*[\"']([^\"']*)[\"']", open_tag, flags=re.IGNORECASE)
        if did:
            act_ids[did.group(1)] = act_ids.get(did.group(1), 0) + 1
        if not re.search(r"<h2\b", card_body, flags=re.IGNORECASE):
            errors.append(f"@slot activities: Activity #{idx} is missing an <h2> heading.")
        # Match class tokens on real tags only: the words in prose or <code> must not satisfy the checks
        tags = [(m2.group(1).lower(), m2.group(0)) for m2 in re.finditer(r"<([a-zA-Z][\w-]*)\b[^>]*>", card_body)]
        def with_class(token: str) -> List[Tuple[str, str]]:
            out = []
            for name, tag in tags:
                cm = re.search(r"""(?<![\w-])class\s*=\s*(["'])(.*?)\1""", tag, flags=re.DOTALL | re.IGNORECASE)
                if cm and token in cm.group(2).split():
                    out.append((name, tag))
            return out
        if not any(name == "details" for name, _ in with_class("approach-hint")):
            errors.append(
                f"@slot activities: Activity #{idx} is missing <details class=\"approach-hint\">. "
                "→ AI Fix: add a collapsible 'Cómo plantearlo' framing guide."
            )
        if not with_class("sol-toggle"):
            errors.append(
                f"@slot activities: Activity #{idx} is missing a .sol-toggle button. "
                "→ AI Fix: add <button class=\"btn primary sol-toggle\" type=\"button\">."
            )
        panels = with_class("solutions-panel")
        if not panels:
            errors.append(
                f"@slot activities: Activity #{idx} is missing .solutions-panel. "
                "→ AI Fix: wrap solutions in <div class=\"solutions-panel\" hidden>."
            )
        else:
            if not with_class("sol-item"):
                errors.append(
                    f"@slot activities: Activity #{idx} has .solutions-panel without any .sol-item. "
                    "→ AI Fix: add ranked <li class=\"sol-item\"> entries inside <ol class=\"sol-rank\">."
                )
            if any(not re.search(r"(?<![\w-])hidden(?![\w-])", tag, flags=re.IGNORECASE) for _, tag in panels):
                errors.append(
                    f"@slot activities: Activity #{idx} shows its solutions before the student asks (and on paper). "
                    "→ AI Fix: write <div class=\"solutions-panel\" hidden>."
                )
        if "src-tag" not in card_body:
            warnings.append(f"Traceability: Activity #{idx} has no <span class=\"src-tag\">.")

    for aid, n in act_ids.items():
        if not _STORAGE_KEY_RE.match(aid):
            errors.append(f"@slot activities: data-id '{aid}' is unsafe. → AI Fix: use 1–64 chars of [A-Za-z0-9_.-].")
        elif n > 1:
            errors.append(f"@slot activities: data-id '{aid}' is used {n} times. → AI Fix: keep data-id unique.")
    return errors, warnings


MIN_QUOTE_CHARS = 20
SOURCE_SUFFIXES = (".md", ".txt", ".markdown")
_QUOTE_ATTR_RE = re.compile(r"""<span\b[^>]*\bclass=["'][^"']*\bsrc-tag\b[^"']*["'][^>]*>""", re.IGNORECASE)


def normalize_for_match(text: str) -> str:
    """Lowercase, accent-insensitive, punctuation/markdown/whitespace-insensitive form, robust to
    OCR line breaks and hyphenation, so a literal quote matches its source despite formatting."""
    t = unicodedata.normalize("NFKD", text.replace("­", ""))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)  # "transac-\nción" -> "transacción"
    t = re.sub(r"[^\w]+|_", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def load_sources(paths: List[Path]) -> str:
    texts: List[str] = []
    for p in paths:
        if ".slots." in p.name:
            raise SystemExit(f"--sources: {p} is a slots file, not a source. → AI Fix: pass the converted course material.")
        # Skip slot files: a guide sitting next to its sources would otherwise "ground" its own quotes.
        files = sorted(f for f in p.rglob("*") if f.suffix.lower() in SOURCE_SUFFIXES
                       and ".slots." not in f.name) if p.is_dir() else [p]
        if not files:
            raise SystemExit(f"--sources: no .md/.txt files found in {p}.")
        texts += [_read_text_or_exit(f) for f in files]
    return " \n ".join(normalize_for_match(t) for t in texts)


def _quote_found(quote: str, corpus: str) -> bool:
    """Every fragment of the quote ('…' or '...' mark omissions) must appear in the sources, in order."""
    pos = 0
    for frag in (normalize_for_match(f) for f in re.split(r"…|\.\.\.|\[\.\.\.\]", quote)):
        if not frag:
            continue
        pos = corpus.find(frag, pos)
        if pos < 0:
            return False
        pos += len(frag)
    return True


def audit_quotes(slots: Dict[str, str], quiz: List[Dict[str, Any]], corpus: str | None) -> Tuple[List[str], List[str]]:
    """Grounding check: quiz 'quote' fields and card <span class="src-tag" data-quote="..."> must be
    literal excerpts of the source files passed with --sources."""
    errors: List[str] = []
    warnings: List[str] = []
    items: List[Tuple[str, str]] = []
    for q in quiz:
        if q.get("quote") is not None:
            items.append((f"question '{q.get('id')}'", str(q["quote"])))
    for slot_key, label in (("teoria", "theory src-tag"), ("activities", "activity src-tag")):
        for tag in _QUOTE_ATTR_RE.findall(slots.get(slot_key, "")):
            m = re.search(r"""\bdata-quote\s*=\s*(["'])(.*?)\1""", tag, flags=re.DOTALL)
            if m:
                items.append((label, html.unescape(m.group(2))))

    if corpus is None:
        if items:
            warnings.append(f"Grounding: {len(items)} quote(s) not checked. → AI Fix: pass --sources <converted .md files or folder>.")
        return errors, warnings

    for where, quote in items:
        if len(normalize_for_match(quote)) < MIN_QUOTE_CHARS:
            errors.append(f"Grounding: {where} quote is too short to prove anything (< {MIN_QUOTE_CHARS} chars). → AI Fix: quote a full sentence.")
        elif not _quote_found(quote, corpus):
            errors.append(f"Grounding: {where} quote not found in sources: \"{quote[:80]}\". → AI Fix: copy the exact sentence from the source or fix the content.")
    unquoted = [str(q.get("id")) for q in quiz if q.get("quote") is None]
    if unquoted:
        warnings.append(f"Grounding: {len(unquoted)} question(s) without 'quote': {', '.join(unquoted[:6])}{'…' if len(unquoted) > 6 else ''}.")
    return errors, warnings


_BALANCE_CYCLE = (0, 2, 1, 3)


def balance_correct_positions(quiz: List[Dict[str, Any]]) -> int:
    """Move each correct option into a deterministic, evenly spread position.

    The runtime already shuffles options, so letter positions carry no meaning for the
    student; this only stops the anti-bias audit from forcing an extra LLM authoring
    round. Each level draws positions from its own blocks of 4 (A,C,B,D rotated by a
    per-level offset), so every level is balanced whatever the order of the quiz slot.
    From its block, each question takes the least-used letter of its level (ties: block
    order) that does not make 3 equal answers in a row, globally or inside the level;
    questions with 2-3 options only use the first n positions. If no such letter is left
    in the block, it borrows the level's least-used safe one. Targets depend only on order,
    levels and option counts, so re-running is idempotent (build -> --extract -> build
    gives identical output). Returns how many questions moved.
    """
    moved = 0
    pools: Dict[Any, List[int]] = {}
    offsets: Dict[Any, int] = {}
    level_hist: Dict[Any, List[int]] = {}
    global_hist: List[int] = []

    def streak(hist: List[int], pos: int) -> bool:
        return len(hist) >= 2 and hist[-1] == hist[-2] == pos

    for q in quiz:
        lvl = q.get("level")
        opts = q["options"]
        n = len(opts)
        hist = level_hist.setdefault(lvl, [])
        if not pools.get(lvl):
            off = offsets.get(lvl, (lvl - 1) if isinstance(lvl, int) else 0)
            offsets[lvl] = off + 1
            pools[lvl] = [_BALANCE_CYCLE[(off + i) % 4] for i in range(4)]
        pool = pools[lvl]
        ok = lambda p: not streak(global_hist, p) and not streak(hist, p)
        # Questions with 2-3 options can only take the first n positions of the block
        cands = [p for p in pool if p < n and ok(p)]
        pick = min(cands, key=lambda p: (hist.count(p), pool.index(p))) if cands else None
        if pick is None:  # only streak-forming (or out-of-range) letters left: borrow the least-used safe one
            safe = [p for p in range(n) if ok(p)] or list(range(n))
            pick = min(safe, key=lambda p: (hist.count(p), _BALANCE_CYCLE.index(p)))
        if pick in pool:
            pool.remove(pick)
        target = pick
        hist.append(target)
        global_hist.append(target)
        cur = q["correct"]
        if cur != target:
            opts[cur], opts[target] = opts[target], opts[cur]
            q["correct"] = target
            moved += 1
    return moved


_ENGINE_SCRIPT_RE = re.compile(r"<script>(.*?)</script>", re.DOTALL)
_CSP_INLINE = "script-src 'unsafe-inline'"


def pin_engine_script(template_text: str) -> str:
    """Swap script-src 'unsafe-inline' for the engine's sha256 so no other inline script can run.

    The engine is the template's only attribute-less <script>; it holds no {{tokens}}, so the hash
    is fixed per template version and slot content can never change it.
    """
    engines = _ENGINE_SCRIPT_RE.findall(template_text)
    if len(engines) != 1 or "{{" in engines[0] or _CSP_INLINE not in template_text:
        raise SystemExit("Template contract: expected one token-free engine <script> and script-src 'unsafe-inline' in the CSP.")
    digest = hashlib.sha256(engines[0].encode("utf-8")).digest()
    return template_text.replace(_CSP_INLINE, f"script-src 'sha256-{base64.b64encode(digest).decode('ascii')}'", 1)


def json_for_script(data: object, *, multiline: bool = False) -> str:
    indent = 2 if multiline else None
    return json.dumps(data, ensure_ascii=False, indent=indent).replace("<", "\\u003c")


def _read_text_or_exit(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise SystemExit(f"Error: file does not exist: {path}")
    except UnicodeDecodeError as exc:
        raise SystemExit(f"Error: {path} is not valid UTF-8 (byte {exc.start}). "
                         f"→ AI Fix: convert it to UTF-8 first, e.g. iconv -f WINDOWS-1252 -t UTF-8 IN > OUT.")
    except OSError as exc:
        raise SystemExit(f"Error reading {path}: {exc}")


def _force_utf8_stdio() -> None:
    """Windows pipes default to cp1252; force UTF-8 so arrows/accents never crash output."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def build(content_path: Path, out_path: Path, quiet: bool = False, balance: bool = True,
          sources: List[Path] | None = None) -> str:
    slots = parse_slots(_read_text_or_exit(content_path))
    mode = detect_slots_mode(slots)
    meta = _parse_json_slot(slots["meta"], "meta")
    if not isinstance(meta, dict):
        raise SystemExit("Error in @slot meta: must be a JSON object.")

    lang = str(meta.get("lang", "en")).strip() or "en"
    meta["lang"] = lang
    preset = str(meta.get("themePreset", "warm-serif")).strip() or "warm-serif"
    if preset not in VALID_PRESETS:
        raise SystemExit(
            f"Unknown themePreset '{preset}' in @slot meta. "
            f"→ AI Fix: use one of {', '.join(VALID_PRESETS)}."
        )

    defaults = ui_defaults_for(lang, mode=mode)
    raw_ui = meta.get("ui")
    if raw_ui is not None:
        if not isinstance(raw_ui, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in raw_ui.items()):
            raise SystemExit("Error in @slot meta.ui: all keys and values must be strings.")
    custom_ui = raw_ui if isinstance(raw_ui, dict) else {}
    ui = {**defaults, **custom_ui}
    full_meta = {**meta, "ui": ui}
    if not full_meta.get("storageKey"):
        ascii_title = unicodedata.normalize("NFKD", str(meta.get("title", "guide"))).encode("ascii", "ignore").decode()
        slug = re.sub(r"[^a-z0-9]+", "_", ascii_title.lower()).strip("_")[:36] or "guide"
        prefix = "act" if mode == "activities" else "study"
        full_meta["storageKey"] = f"{prefix}_{slug}_v1"
        print(
            f"[WARN] meta.storageKey not set: using '{full_meta['storageKey']}' derived from the title. "
            "Editing the title later would reset the student's saved progress. "
            f"→ AI Fix: add \"storageKey\": \"{full_meta['storageKey']}\" to @slot meta.",
            file=sys.stderr,
        )

    corpus = load_sources(sources) if sources else None
    if mode == "activities":
        slot_errors, slot_warnings = audit_activity_slots(slots, full_meta)
        q_err, q_warn = audit_quotes(slots, [], corpus)
        slot_errors += q_err
        slot_warnings += q_warn
        if slot_errors:
            raise SystemExit("\n".join(f"[FAIL] {e}" for e in slot_errors))
        for w in slot_warnings:
            print(f"[WARN] {w}", file=sys.stderr)

        template_text = pin_engine_script(_read_text_or_exit(ACTIVITIES_TEMPLATE))
        token_values: Dict[str, str] = {
            "LANG": html.escape(lang),
            "PRESET": html.escape(preset),
            "TITLE": html.escape(str(meta.get("title", ""))),
            "TOPBAR_META": html.escape(str(meta.get("topbarMeta", ""))),
            "SIDEBAR_FOOT": html.escape(str(meta.get("sidebarFoot", "Activities"))),
            "NAV": build_activities_nav(slots["activities"], ui, meta),
            "META_JSON": json_for_script(full_meta),
            "FONT_WOFF2": base64.b64encode(GUIDE_FONT.read_bytes()).decode("ascii"),
        }
        for k, v in ui.items():
            token_values[f"ui.{k}"] = html.escape(v)
        for key in ACTIVITIES_HTML_SLOTS:
            token_values[f"slot.{key}"] = slots[key]

        missing_keys = sorted(
            {m.group(1) for m in _TEMPLATE_TOKEN_RE.finditer(template_text) if m.group(1) not in token_values}
        )
        if missing_keys:
            raise SystemExit(f"Template tokens without mapped value: {missing_keys}")

        out = _TEMPLATE_TOKEN_RE.sub(lambda m: token_values[m.group(1)], template_text)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(out, encoding="utf-8", newline="\n")
        if not quiet:
            n_acts = len(re.findall(r'<section\b[^>]*\bclass=["\'][^"\']*\bactivity\b', slots["activities"], re.IGNORECASE))
            print(f"Built activities: {out_path} ({len(out.encode('utf-8'))} bytes, {n_acts} activities, preset={preset})")
        return mode

    quiz = _parse_json_slot(slots["quiz"], "quiz")
    validate_quiz(quiz)
    slot_errors, slot_warnings = audit_slots(slots, full_meta, quiz)
    q_err, q_warn = audit_quotes(slots, quiz, corpus)
    slot_errors += q_err
    slot_warnings += q_warn
    if slot_errors:
        raise SystemExit("\n".join(f"[FAIL] {e}" for e in slot_errors))
    for w in slot_warnings:
        print(f"[WARN] {w}", file=sys.stderr)
    if balance:
        balance_correct_positions(quiz)

    template_text = pin_engine_script(_read_text_or_exit(TEMPLATE))
    token_values = {
        "LANG": html.escape(lang),
        "PRESET": html.escape(preset),
        "TITLE": html.escape(str(meta.get("title", ""))),
        "TOPBAR_META": html.escape(str(meta.get("topbarMeta", ""))),
        "SIDEBAR_FOOT": html.escape(str(meta.get("sidebarFoot", "Study Guide"))),
        "NAV": build_nav(slots["teoria"], ui, meta),
        "META_JSON": json_for_script(full_meta),
        "QUIZ_JSON": json_for_script(quiz, multiline=True),
        "FONT_WOFF2": base64.b64encode(GUIDE_FONT.read_bytes()).decode("ascii"),
    }
    for k, v in ui.items():
        token_values[f"ui.{k}"] = html.escape(v)
    for key in HTML_SLOTS:
        token_values[f"slot.{key}"] = slots[key]

    missing_keys = sorted(
        {m.group(1) for m in _TEMPLATE_TOKEN_RE.finditer(template_text) if m.group(1) not in token_values}
    )
    if missing_keys:
        raise SystemExit(f"Template tokens without mapped value: {missing_keys}")

    # Single-pass substitution prevents user code snippets or meta fields from colliding with template tokens
    out = _TEMPLATE_TOKEN_RE.sub(lambda m: token_values[m.group(1)], template_text)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(out, encoding="utf-8", newline="\n")  # LF on every OS: stable bytes and CSP hash
    if not quiet:
        print(f"Built guide: {out_path} ({len(out.encode('utf-8'))} bytes, {len(quiz)} questions, preset={preset})")
    return mode


def extract_slots_from_html(html_path: Path, out_path: Path, quiet: bool = False) -> None:
    raw = _read_text_or_exit(html_path)
    meta_m = re.search(r'<script[^>]+id=["\']guide-meta["\'][^>]*>(.*?)</script>', raw, flags=re.DOTALL | re.IGNORECASE)
    is_activities = bool(re.search(r"<!--\s*@slot-begin:activities\s*-->", raw))
    quiz_m = re.search(r'<script[^>]+id=["\']quiz-data["\'][^>]*>(.*?)</script>', raw, flags=re.DOTALL | re.IGNORECASE)
    if not meta_m or (not is_activities and not quiz_m):
        raise SystemExit(f"Missing #guide-meta or #quiz-data in {html_path}. Only files built with setciencies templates can be extracted.")

    try:
        meta = json.loads(meta_m.group(1))
        quiz = json.loads(quiz_m.group(1)) if quiz_m else None
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Malformed JSON inside {html_path}: {exc}")

    lang = meta.get("lang", "en")
    defaults = ui_defaults_for(str(lang), mode="activities" if is_activities else "guide")
    if isinstance(meta.get("ui"), dict):
        overrides = {k: v for k, v in meta["ui"].items() if defaults.get(k) != v}
        if overrides:
            meta["ui"] = overrides
        else:
            meta.pop("ui", None)

    slot_keys = ACTIVITIES_HTML_SLOTS if is_activities else HTML_SLOTS
    html_parts: Dict[str, str] = {}
    for key in slot_keys:
        m = re.search(rf"<!--\s*@slot-begin:{key}\s*-->\n?(.*?)\n?<!--\s*@slot-end:{key}\s*-->", raw, flags=re.DOTALL)
        if not m:
            raise SystemExit(f"Missing round-trip marker <!-- @slot-begin:{key} --> in {html_path}.")
        html_parts[key] = m.group(1).strip()

    if is_activities:
        blocks = [
            f"<!-- @slot meta -->\n{json.dumps(meta, ensure_ascii=False)}",
            f"<!-- @slot hero -->\n{html_parts['hero']}",
            f"<!-- @slot activities -->\n{html_parts['activities']}\n",
        ]
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text("\n\n".join(blocks), encoding="utf-8", newline="\n")
        if not quiet:
            n_acts = len(re.findall(r'<section\b[^>]*\bclass=["\'][^"\']*\bactivity\b', html_parts["activities"], re.IGNORECASE))
            print(f"Extracted activity slots to: {out_path} ({n_acts} activities)")
        return

    blocks = [
        f"<!-- @slot meta -->\n{json.dumps(meta, ensure_ascii=False)}",
        f"<!-- @slot hero -->\n{html_parts['hero']}",
        f"<!-- @slot theory -->\n{html_parts['teoria']}",
        f"<!-- @slot practice -->\n{html_parts['practica']}",
        f"<!-- @slot quiz -->\n{json.dumps(quiz, ensure_ascii=False, indent=2)}",
        f"<!-- @slot cheat-sheet -->\n{html_parts['xuleta']}\n",
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n\n".join(blocks), encoding="utf-8", newline="\n")
    if not quiet:
        print(f"Extracted slots to: {out_path} ({len(quiz)} questions)")


class _SectionSpans(HTMLParser):
    """Character span of every <section id=...>. A real parser, so comments and '>' or 'id=' inside
    attribute values never confuse it. Cards are never nested (the build rejects it)."""

    def __init__(self, body: str) -> None:
        super().__init__(convert_charrefs=True)
        self.body = body
        self.line_starts = [0] + [m.end() for m in re.finditer("\n", body)]
        self.spans: Dict[str, Tuple[int, int]] = {}
        self._open: List[Tuple[Optional[str], int]] = []
        self.feed(body)
        self.close()

    def _offset(self) -> int:
        line, col = self.getpos()
        return self.line_starts[line - 1] + col

    def handle_startendtag(self, tag: str, attrs: Any) -> None:
        self.handle_starttag(tag, attrs)  # browsers ignore the "/": <section/> stays open

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag == "section":
            self._open.append((dict(attrs).get("id"), self._offset()))

    def handle_endtag(self, tag: str) -> None:
        if tag == "section" and self._open:
            sec_id, start = self._open.pop()
            if sec_id:
                self.spans[sec_id] = (start, self.body.index(">", self._offset()) + 1)


def _card_slot(slots: Dict[str, str]) -> str:
    return "activities" if detect_slots_mode(slots) == "activities" else "teoria"


def _find_card(slots: Dict[str, str], card_id: str) -> Tuple[str, int, int]:
    key = _card_slot(slots)
    spans = _SectionSpans(slots[key]).spans
    if card_id not in spans:
        raise SystemExit(f"No card with id '{card_id}'. → AI Fix: use one of: {', '.join(spans) or '(none)'}.")
    return (key, *spans[card_id])


def _quiz_of(slots: Dict[str, str]) -> List[Dict[str, Any]]:
    quiz = _parse_json_slot(slots["quiz"], "quiz")
    validate_quiz(quiz)
    return quiz


def _find_question(quiz: List[Dict[str, Any]], qid: str) -> int:
    for i, q in enumerate(quiz):
        if q.get("id") == qid:
            return i
    raise SystemExit(f"No question with id '{qid}'. → AI Fix: run --outline to list the ids.")


def _slots_of(html_path: Path) -> Dict[str, str]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "content.slots.txt"
        extract_slots_from_html(html_path, path, quiet=True)
        return parse_slots(_read_text_or_exit(path))


def outline(html_path: Path) -> str:
    """One line per card and question, so an edit can target an id without reading the whole file."""
    slots = _slots_of(html_path)
    body = slots[_card_slot(slots)]
    titles = dict(_section_entries(body))
    lines = [f"card {i}  ({end - start} chars)  {titles.get(i, '')}" for i, (start, end) in
             sorted(_SectionSpans(body).spans.items(), key=lambda item: item[1])]
    if detect_slots_mode(slots) == "guide":
        for q in _parse_json_slot(slots["quiz"], "quiz"):
            text = str(q.get("q", ""))
            lines.append(f"question {q.get('id')}  L{q.get('level')}  {text[:70]}{'…' if len(text) > 70 else ''}")
    return "\n".join(lines)


def extract_part(html_path: Path, card_id: Optional[str], question_id: Optional[str]) -> str:
    slots = _slots_of(html_path)
    if card_id is not None:
        key, start, end = _find_card(slots, card_id)
        return slots[key][start:end]
    if detect_slots_mode(slots) == "activities":
        raise SystemExit("--question cannot be used on an Activities HTML file.")
    quiz = _quiz_of(slots)
    return json.dumps(quiz[_find_question(quiz, question_id)], ensure_ascii=False, indent=2)


def _replace_card(slots: Dict[str, str], card_id: str, file: Path) -> None:
    key, start, end = _find_card(slots, card_id)
    new = _read_text_or_exit(file).strip()
    if re.search(r"<!--\s*@slot\b", new):
        raise SystemExit(f"--patch-card: {file} contains an @slot marker. → AI Fix: give only the <section>.")
    if _SectionSpans(new).spans != {card_id: (0, len(new))}:
        raise SystemExit(f"--patch-card: {file} must hold exactly one <section id=\"{card_id}\">…</section>. "
                         "→ AI Fix: keep the same id and nothing outside the section.")
    slots[key] = slots[key][:start] + new + slots[key][end:]


def _replace_question(quiz: List[Dict[str, Any]], qid: str, file: Path) -> None:
    """Swap one question in place. Saved answers store (question id, option index):
    same id = same question, so its options never move; a new id is a new question, whose correct
    option takes the old one's position to keep the letter spread."""
    index = _find_question(quiz, qid)
    old = quiz[index]
    new = _parse_json_slot(_read_text_or_exit(file), f"--patch-quiz {file.name}")
    if isinstance(new, list) and len(new) == 1:
        new = new[0]
    if not isinstance(new, dict):
        raise SystemExit(f"--patch-quiz: {file} must hold one question object. → AI Fix: give a single {{…}}.")
    new.setdefault("id", qid)
    validate_quiz([new])
    if any(q.get("id") == new["id"] for i, q in enumerate(quiz) if i != index):
        raise SystemExit(f"--patch-quiz: id '{new['id']}' is already used by another question. → AI Fix: use a unique id.")
    opts, cur = new["options"], new["correct"]
    if new["id"] == qid:
        was = {text: i for i, text in enumerate(old["options"])}
        if any(was.get(text, i) != i for i, text in enumerate(opts)):
            raise SystemExit(f"--patch-quiz: options of '{qid}' changed position, so saved answers would point at other "
                             "options. → AI Fix: keep their order (edit 'correct' instead), or give the question a new id.")
    else:
        target = min(old["correct"], len(opts) - 1)
        opts[cur], opts[target] = opts[target], opts[cur]
        new["correct"] = target
    quiz[index] = new


def _balance_new_questions(quiz: List[Dict[str, Any]], before: List[Dict[str, Any]], patched: set) -> None:
    """Rebalance only questions this edit wrote. A question that was already there (same id, same option
    texts) keeps its option order, because students' saved answers store the option index."""
    old = {q["id"]: q for q in before}
    balanced = copy.deepcopy(quiz)
    balance_correct_positions(balanced)
    for i, q in enumerate(quiz):
        prev = old.get(q["id"])
        if q["id"] in patched:
            continue
        if prev is None or sorted(prev["options"]) != sorted(q["options"]):
            quiz[i] = balanced[i]
        elif prev["options"] != q["options"]:  # a rewritten quiz slot listed them in another order
            correct = q["options"][q["correct"]]
            q["options"] = list(prev["options"])
            q["correct"] = q["options"].index(correct)


def patch_guide_slots(guide: Path, patches: List[List[str]], append_quiz: List[Path], out_slots: Path,
                      cards: Optional[List[List[str]]] = None, questions: Optional[List[List[str]]] = None,
                      balance: bool = True) -> str:
    """Edit a compiled guide or activities HTML without rewriting all slots."""
    extract_slots_from_html(guide, out_slots, quiet=True)
    slots = parse_slots(_read_text_or_exit(out_slots))
    mode = detect_slots_mode(slots)
    before = [] if mode == "activities" else _quiz_of(slots)
    # B4: two edits of one target would silently drop the first
    for flag, targets in (("--patch-card", cards), ("--patch-quiz", questions)):
        ids = [ident for ident, _ in targets or []]
        twice = sorted({i for i in ids if ids.count(i) > 1})
        if twice:
            raise SystemExit(f"{flag}: id given more than once: {', '.join(twice)}. → AI Fix: one file per id.")
    allowed = ACTIVITIES_REQUIRED_SLOTS if mode == "activities" else REQUIRED_SLOTS
    done: List[str] = []
    placed: set = set()
    for name, file in patches or []:
        key = SLOT_ALIASES.get(name.lower(), name.lower())
        if key not in allowed:
            valid_names = "meta, hero, activities" if mode == "activities" else "meta, hero, theory, practice, quiz or cheat-sheet"
            raise SystemExit(f"--patch-slot: unknown slot '{name}' for {mode} mode. → AI Fix: use {valid_names}.")
        new = _read_text_or_exit(Path(file)).strip()
        if re.search(r"<!--\s*@slot\b", new):
            raise SystemExit(f"--patch-slot: {file} contains an @slot marker. → AI Fix: give only the slot body.")
        slots[key] = new
        done.append(f"{name} replaced")
    for card_id, file in cards or []:
        _replace_card(slots, card_id, Path(file))
        done.append(f"card {card_id} replaced")
    if questions:
        if mode == "activities":
            raise SystemExit("--patch-quiz cannot be used on an Activities HTML file.")
        quiz = _quiz_of(slots)
        for qid, file in questions:
            index = _find_question(quiz, qid)
            _replace_question(quiz, qid, Path(file))
            placed.add(quiz[index]["id"])
            done.append(f"question {qid} replaced")
        slots["quiz"] = json.dumps(quiz, ensure_ascii=False, indent=2)
    if append_quiz:
        if mode == "activities":
            raise SystemExit("--append-quiz cannot be used on an Activities HTML file.")
        quiz = _quiz_of(slots)
        ids = {q.get("id") for q in quiz if isinstance(q, dict)}
        added = 0
        for file in append_quiz:
            extra = _parse_json_slot(_read_text_or_exit(file), f"--append-quiz {file.name}")
            extra = extra if isinstance(extra, list) else [extra]
            clash = sorted({q.get("id") for q in extra if isinstance(q, dict)} & ids)
            if clash:
                raise SystemExit(f"--append-quiz: ids already in the guide: {', '.join(map(str, clash))}. → AI Fix: use new unique ids.")
            ids |= {q.get("id") for q in extra if isinstance(q, dict)}
            quiz += extra
            added += len(extra)
        slots["quiz"] = json.dumps(quiz, ensure_ascii=False, indent=2)
        done.append(f"{added} questions appended ({len(quiz)} total)")
    if mode == "activities":
        order = ["meta", "hero", "activities"]
        out_slots.write_text("\n\n".join(f"<!-- @slot {k} -->\n{slots[k]}" for k in order) + "\n",
                             encoding="utf-8", newline="\n")
        return "; ".join(done) or "no changes"
    quiz = _quiz_of(slots)
    if balance:
        _balance_new_questions(quiz, before, placed)  # --patch-quiz already placed its questions
        slots["quiz"] = json.dumps(quiz, ensure_ascii=False, indent=2)
    names = {"teoria": "theory", "practica": "practice", "xuleta": "cheat-sheet"}
    order = ["meta", "hero", "teoria", "practica", "quiz", "xuleta"]
    out_slots.write_text("\n\n".join(f"<!-- @slot {names.get(k, k)} -->\n{slots[k]}" for k in order) + "\n",
                         encoding="utf-8", newline="\n")
    return "; ".join(done) or "no changes"


def main() -> None:
    _force_utf8_stdio()
    parser = argparse.ArgumentParser(description="Compile or extract offline interactive HTML study guides")
    parser.add_argument("content", nargs="?", type=Path, help="Slots content file (compile mode)")
    parser.add_argument("--extract", type=Path, metavar="HTML_FILE", help="Extract editable 6 slots from a compiled HTML guide")
    parser.add_argument("-o", "--out", type=Path, help="Output file path (.html or .slots.txt); with --guide defaults to the guide itself")
    parser.add_argument("--guide", type=Path, metavar="HTML_FILE",
                        help="Edit a compiled guide in place with --patch-slot / --append-quiz (re-verified before saving)")
    parser.add_argument("--patch-slot", nargs=2, action="append", metavar=("SLOT", "FILE"),
                        help="With --guide: replace one whole slot with FILE's content (repeatable)")
    parser.add_argument("--append-quiz", type=Path, action="append", metavar="JSON_FILE",
                        help="With --guide: append the questions in JSON_FILE (array or single object) to the quiz (repeatable)")
    parser.add_argument("--patch-card", nargs=2, action="append", metavar=("ID", "FILE"),
                        help="With --guide: replace one theory card or activity <section> (repeatable)")
    parser.add_argument("--patch-quiz", nargs=2, action="append", metavar=("ID", "FILE"),
                        help="With --guide: replace one question with the JSON object in FILE (repeatable)")
    parser.add_argument("--outline", type=Path, metavar="HTML_FILE", help="List card and question ids of a compiled file")
    part = parser.add_mutually_exclusive_group()
    part.add_argument("--card", metavar="ID", help="With --extract: only that card (stdout unless -o)")
    part.add_argument("--question", metavar="ID", help="With --extract: only that question (stdout unless -o)")
    parser.add_argument("--min-questions", type=int, default=None,
                        help="Minimum global question count (default: 12; with --guide, never more than the guide has)")
    parser.add_argument("--min-per-level", type=int, default=None, help="Minimum per level 1/2/3 (default: max(1, min_questions // 3))")
    parser.add_argument("--sources", type=Path, nargs="+", metavar="PATH",
                        help="Converted source .md/.txt files or folders; every 'quote' must appear in them literally")
    parser.add_argument("--no-verify", action="store_true", help="Skip verify_html_quiz.py")
    parser.add_argument("--no-balance", action="store_true",
                        help="Keep authored correct-option positions (default: auto-balance A/B/C/D)")
    args = parser.parse_args()

    # B3: one mode per run, so an edit is never dropped silently
    modes = [n for n, v in (("a slots file", args.content), ("--extract", args.extract),
                            ("--outline", args.outline), ("--guide", args.guide)) if v]
    if len(modes) > 1:
        parser.error(f"Use only one of {' and '.join(modes)}.")
    edits = (args.patch_slot, args.patch_card, args.patch_quiz, args.append_quiz)
    if any(edits) and not args.guide:
        parser.error("--patch-slot, --patch-card, --patch-quiz and --append-quiz need --guide <compiled guide.html>.")
    if (args.card is not None or args.question is not None) and not args.extract:
        parser.error("--card and --question need --extract <compiled file.html>.")
    if args.outline and args.out:
        parser.error("--outline prints to stdout; drop -o.")

    if args.outline:
        print(outline(args.outline))
        return

    if args.card is not None or args.question is not None:
        text = extract_part(args.extract, args.card, args.question)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text + "\n", encoding="utf-8", newline="\n")
            print(f"Extracted to: {args.out}")
        else:
            print(text)
        return

    if args.extract:
        if not args.out:
            parser.error("--extract needs -o <file.slots.txt>.")
        extract_slots_from_html(args.extract, args.out)
        return

    patch_dir = None
    if args.guide:
        if not any(edits):
            parser.error("--guide needs at least one --patch-slot, --patch-card, --patch-quiz or --append-quiz.")
        if args.min_questions is None:
            args.min_questions, level_floor = _current_minimums(args.guide)
            if args.min_per_level is None:
                args.min_per_level = level_floor
        balance, args.no_balance = not args.no_balance, True  # balanced in the patch step, never by build()
        args.out = args.out or args.guide
        patch_dir = tempfile.TemporaryDirectory()
        args.content = Path(patch_dir.name) / "patched.slots.txt"
        print(f"Patching {args.guide.name}: {patch_guide_slots(args.guide, args.patch_slot, args.append_quiz, args.content, args.patch_card, args.patch_quiz, balance)}", flush=True)

    if args.min_questions is None:
        args.min_questions = 12
    if not args.content:
        parser.error("Provide either a content slots file, --extract <file.html> or --guide <file.html>.")
    if not args.out:
        parser.error("-o/--out is required.")

    try:
        _build_and_save(args)
    finally:
        if patch_dir:
            patch_dir.cleanup()


def _current_minimums(guide: Path) -> Tuple[int, Optional[int]]:
    """An edit must not be rejected for the size the guide already had (short guides)."""
    slots = _slots_of(guide)
    if detect_slots_mode(slots) == "activities":
        return 12, None
    quiz = _quiz_of(slots)
    total = min(12, len(quiz))
    smallest = min(sum(q["level"] == level for q in quiz) for level in (1, 2, 3))
    return total, max(1, min(total // 3, smallest))


def _build_and_save(args: argparse.Namespace) -> None:
    """Build into a temp file next to the output, verify it (unless --no-verify) and only then
    replace the output, so a failed or interrupted build never leaves a half-written guide."""
    min_lvl: int = args.min_per_level if args.min_per_level is not None else max(1, args.min_questions // 3)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=args.out.parent, prefix=".tmp_guide_", suffix=".html")
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        doc_mode = build(args.content, tmp_path, quiet=True, balance=not args.no_balance, sources=args.sources)
        if not args.no_verify:
            if doc_mode == "activities":
                cmd = [
                    sys.executable,
                    str(VERIFIER),
                    str(tmp_path),
                    "--strict-activities",
                    "--display-name",
                    args.out.name,
                ]
            else:
                cmd = [
                    sys.executable,
                    str(VERIFIER),
                    str(tmp_path),
                    "--min-questions",
                    str(args.min_questions),
                    "--min-per-level",
                    str(min_lvl),
                    "--strict-guide",
                    "--display-name",
                    args.out.name,
                ]
            res = subprocess.run(cmd)
            if res.returncode != 0:
                tmp_path.unlink(missing_ok=True)
                print(f"[NOT SAVED] Verification failed; {args.out} was not written. Fix the slots and re-run.")
                if args.patch_quiz:
                    print("→ AI Fix: if the error is about letter balance, give the question a new id so it is re-placed.")
                sys.exit(res.returncode)
        # mkstemp creates 0600 files: keep the old guide's mode, or use the normal umask-based one
        if args.out.exists():
            mode = args.out.stat().st_mode & 0o777
        else:
            umask = os.umask(0)
            os.umask(umask)
            mode = 0o666 & ~umask
        os.chmod(tmp_path, mode)
        companion = re.search(r'<a class="nav-link" href="([^"#]+)" target="_blank"', tmp_path.read_text(encoding="utf-8"))
        tmp_path.replace(args.out)
        sister = urllib.parse.unquote(companion.group(1)) if companion else None
        if sister and not (args.out.parent / sister).exists():
            print(f"[WARN] meta.companion: {sister} is not in {args.out.parent} yet, so its link will not open.",
                  file=sys.stderr)
        kind = "activities" if doc_mode == "activities" else "guide"
        print(f"{f'Saved {kind} (not verified)' if args.no_verify else f'Verified and saved {kind}'}: {args.out}")
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    main()
