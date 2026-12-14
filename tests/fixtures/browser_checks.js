// Runtime checks injected by tests/test_browser.py after the engine script (allowed by its own CSP hash).
// Results are written as JSON into a pre#__checks element for the DOM dump.
(async () => {
  const out = {};
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const UI = JSON.parse($('#guide-meta').textContent).ui;
  const tick = ms => new Promise(r => setTimeout(r, ms));
  try {
    // P1 · the engine runs under script-src 'sha256-…'; an unhashed inline script does not
    out.engineRan = $$('.copy-btn').length > 0 && $$('.ex-actions').length > 0;
    out.unhashedScriptBlocked = document.documentElement.dataset.rogue !== '1';

    // C1 · a saved correct answer never marks another option wrong (seeded before the engine:
    // ok=true but pickedIdx points elsewhere, as when the author reorders options later)
    const seeded = $('#quizHost .quiz-card');
    out.savedCorrectShowsNoCross = !!seeded && $$('.quiz-opt.err', seeded).length === 0
      && $$('.quiz-opt.ok', seeded).length === 1;

    // R6.2 · selects never start on an answer (placeholder added when the author left none)
    const sels = $$('.exercise select');
    out.selectsStartEmpty = sels.length > 0 && sels.every(s => s.value === '');

    // R6.1 · drops only accept chips dragged from the same exercise
    const exA = $('#exA'), exB = $('#exB');
    const slotB = $('.slot', exB), chipA = $('.chip', exA), chipB = $('.chip[data-val="gamma"]', exB);
    const drag = (chip, slot, text) => {
      let dt = null;
      try { dt = new DataTransfer(); if (text) dt.setData('text/plain', text); } catch (e) {}
      if (chip) chip.dispatchEvent(new DragEvent('dragstart', { bubbles: true, dataTransfer: dt }));
      slot.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: dt }));
      if (chip) chip.dispatchEvent(new DragEvent('dragend', { bubbles: true, dataTransfer: dt }));
    };
    drag(chipA, slotB);
    out.crossExerciseDropRejected = slotB.textContent === '';
    drag(null, slotB, 'free text');
    out.freeTextDropRejected = slotB.textContent === '';
    drag(chipB, slotB);
    out.sameExerciseDropAccepted = slotB.textContent === 'gamma';

    // A7 · Block 2 answers persist in localStorage; the sidebar shows practice progress
    const KEY = JSON.parse($('#guide-meta').textContent).storageKey;
    const idxB = $$('.exercise').indexOf(exB);
    const stored = () => (JSON.parse(localStorage.getItem(KEY) || '{}').practice || {})[idxB];
    out.practiceAnswerPersisted = Array.isArray(stored()?.slots) && stored().slots[0] === 'gamma';
    out.practiceBadgeShown = /^0\/\d+$/.test($('.nav-link[href="#practica"] .nav-badge')?.textContent || '');

    // R6.3 · Reset clears slots, selects and the picked chip
    const chipD = $('.chip[data-val="delta"]', exB);
    chipD.click();
    $('select', exB).value = 'y';
    $('.ex-actions .reset-ex', exB).click();
    out.resetClearsPickedChip = !chipD.classList.contains('selected') && chipD.getAttribute('aria-pressed') === 'false';
    slotB.click();  // with no picked chip this must not fill the slot
    out.resetClearsFields = slotB.textContent === '' && $('select', exB).value === '';
    out.resetForgetsSavedAnswers = stored() === undefined;

    // A10 · full mock exam: every level, timed, then a per-level/per-topic breakdown that takes focus
    const QUIZ = JSON.parse($('#quiz-data').textContent);
    const tabs = $$('.level-tab');
    tabs[0].focus();
    tabs[0].dispatchEvent(new KeyboardEvent('keydown', { key: 'End', bubbles: true }));
    const mockTab = tabs.find(t => t.dataset.lvl === '0');
    out.tabsArrowKeys = document.activeElement === mockTab && mockTab.getAttribute('aria-selected') === 'true';
    out.mockShowsAllLevels = $$('#quizHost .quiz-card').length === QUIZ.length;
    $('#btnExamMode').click();
    $('#btnSubmitExam').click();
    const report = $('#examReport');
    out.mockReportShown = !report.hidden && $$('#examReport tr').length >= 3 && document.activeElement === report;

    // R4 · Copy works without the async Clipboard API (file://), else selects the code
    try {
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true, value: { writeText: () => Promise.reject(new Error('denied')) },
      });
    } catch (e) {}
    const btns = $$('.copy-btn');
    document.execCommand = cmd => cmd === 'copy';
    btns[0].click();
    await tick(60);
    out.copyFallbackExecCommand = btns[0].textContent === UI.copied;
    document.execCommand = () => false;
    window.getSelection().removeAllRanges();
    btns[0].click();
    await tick(60);
    out.copyFallbackSelectsCode = window.getSelection().toString().trim().length > 0;
  } catch (e) {
    out.error = `${e} @ ${e && e.stack}`;
  }
  const pre = document.createElement('pre');
  pre.id = '__checks';
  pre.textContent = JSON.stringify(out);
  document.body.append(pre);
})();
