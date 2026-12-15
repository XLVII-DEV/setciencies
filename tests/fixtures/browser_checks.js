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

    // F4 · Block 2 keys: data-id when set, else a hash; old by-position saves migrate once
    const exs = $$('.exercise');
    const KEY0 = JSON.parse($('#guide-meta').textContent).storageKey;
    const savedKeys = Object.keys(JSON.parse(localStorage.getItem(KEY0) || '{}').practice || {});
    out.savedByDataIdRestored = $('#exA').dataset.saveKey === 'id:ex-a' && $('.slot', $('#exA')).textContent === 'alpha';
    out.legacyPositionMigrated = $('.slot', exs[0]).textContent === 'x' && $('input.field', exs[0]).value === 'typed'
      && savedKeys.includes(exs[0].dataset.saveKey) && !savedKeys.some(k => /^\d+$/.test(k));
    const keys = exs.map(e => e.dataset.saveKey);
    out.practiceKeysUnique = new Set(keys).size === keys.length
      && exs.every(e => e.dataset.id ? e.dataset.saveKey === 'id:' + e.dataset.id : /^h:[0-9a-z]+(~\d+)?$/.test(e.dataset.saveKey));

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
    const stored = () => (JSON.parse(localStorage.getItem(KEY) || '{}').practice || {})[exB.dataset.saveKey];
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

    // C10 · typing is saved without leaving the field
    const data = () => JSON.parse(localStorage.getItem(KEY) || '{}');
    const practice = () => data().practice || {};
    const inA = $('input.field', exA);
    inA.value = 'omega';
    inA.dispatchEvent(new Event('input', { bubbles: true }));
    out.typingSavedWithoutBlur = (practice()[exA.dataset.saveKey]?.inputs || [])[0] === 'omega';

    // F2 · Block 2 reset: inline confirmation, Escape/Cancel keep everything, Confirm clears Block 2 only
    $('.chip', exA).click();
    $('.slot', exA).click();
    $('.check', exA).click();
    const selB = $('select', exB);
    selB.value = 'y';
    selB.dispatchEvent(new Event('change', { bubbles: true }));
    $('.chip[data-val="gamma"]', exB).click();  // leave a picked chip
    $('#btnTheme').click();  // store a theme: resets must keep it
    const before = data();
    const trig = $('#btnResetPractice'), box = $('#resetPracticeConfirm');
    trig.click();
    out.resetPracticeAsksFirst = !box.hidden && trig.hidden && document.activeElement === $('[data-cancel]', box)
      && Object.keys(practice()).length > 0;
    document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    out.resetPracticeEscapeKeeps = box.hidden && !trig.hidden && document.activeElement === trig
      && Object.keys(practice()).length > 0 && $('.slot', exA).textContent !== '';
    trig.click();
    $('[data-cancel]', box).click();
    out.resetPracticeCancelKeeps = box.hidden && Object.keys(practice()).length > 0 && inA.value === 'omega';
    trig.click();
    $('[data-confirm]', box).click();
    const after = data();
    out.resetPracticeClearsAll = $$('.exercise .slot').every(s => s.textContent === '')
      && $$('.exercise input[data-ans], .exercise select[data-ans]').every(i => i.value === '')
      && $$('.exercise .feedback').every(f => f.textContent === '')
      && $$('.chip.selected, .chip.used').length === 0 && Object.keys(after.practice || {}).length === 0;
    out.resetPracticeKeepsQuizAndTheme = Object.keys(before.answered || {}).length > 0
      && JSON.stringify(after.answered) === JSON.stringify(before.answered) && after.theme === before.theme;
    out.resetPracticeBadgeAndFocus = /^0\/\d+$/.test($('.nav-link[href="#practica"] .nav-badge')?.textContent || '')
      && document.activeElement === trig;
    trig.click();  // nothing left: no confirmation, just an announcement
    await tick(120);
    out.resetNothingAnnounced = box.hidden && $('#srLive').textContent === UI.nothingToReset;

    // F2 · global reset clears Blocks 2 and 3, keeps the theme
    if (document.body.classList.contains('sidebar-collapsed')) $('#btnToggleIndex').click();  // narrow viewport
    inA.value = 'omega';
    inA.dispatchEvent(new Event('input', { bubbles: true }));
    const trigAll = $('#btnResetAll');
    trigAll.click();
    $('[data-confirm]', $('#resetAllConfirm')).click();
    const all = data();
    out.resetAllClearsBlocks2And3 = Object.keys(all.practice || {}).length === 0
      && Object.keys(all.answered || {}).length === 0 && (all.wrongIds || []).length === 0
      && all.theme === before.theme && inA.value === ''
      && $$('#quizHost .quiz-opt.ok, #quizHost .quiz-opt.err').length === 0 && document.activeElement === trigAll;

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

    // F8 · shortcuts: arrows highlight, digits answer only the highlighted question, text fields are left alone
    const press = (key, target = document.activeElement || document.body, extra = {}) =>
      target.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...extra }));
    const cur = () => $('#quizHost .quiz-card.current');
    const nAnswered = () => Object.keys(data().answered || {}).length;
    document.documentElement.style.scrollBehavior = 'auto';
    tabs[0].click();
    document.activeElement.blur();
    $('#teoria').scrollIntoView();
    press('ArrowRight', document.body);
    out.keysIgnoredOffScreen = !cur();
    $('#quizHost').scrollIntoView();
    press('1', document.body);
    out.digitNeedsHighlight = nAnswered() === 0;
    inA.focus({ preventScroll: true });
    press('ArrowRight', inA);
    press('1', inA);
    out.keysIgnoredInFields = !cur() && nAnswered() === 0;
    inA.blur();
    press('ArrowRight', document.body);
    const firstCard = cur();
    out.arrowHighlightsAndFocuses = !!firstCard && document.activeElement === firstCard;
    press('2', firstCard, { ctrlKey: true });
    out.browserShortcutsKept = nAnswered() === 0;
    press('2', firstCard);
    out.digitAnswers = nAnswered() === 1 && $$('.quiz-opt', firstCard).every(b => b.disabled)
      && document.activeElement === firstCard;
    press('3', firstCard);
    out.digitAnswersOnce = nAnswered() === 1;
    press('ArrowRight', firstCard);
    out.arrowMovesOn = cur() === firstCard.nextElementSibling;
    press('ArrowLeft', cur());
    out.arrowMovesBack = cur() === firstCard;
    press('?', document.body);
    const helpShown = $('#kbdHelp').open;
    press('?', document.body);
    out.helpToggles = helpShown && !$('#kbdHelp').open;

    // F8 · flashcards: deck = oral checks + questions; known cards are saved, reviewed ones come back
    const total = $$('details.oral-check').length + QUIZ.length;
    const front = () => $('.flash-front')?.textContent;
    const flashSaved = () => (data().flashKnown || []).length;
    $('#btnFlash').click();
    $('#quizHost').scrollIntoView();
    const f1 = front();
    out.flashDeckComplete = $('#quizScore').textContent.endsWith(`0 / ${total}`) && !$('.flash-back');
    press('2', document.body);
    out.flashNoGradeBeforeAnswer = flashSaved() === 0 && front() === f1;
    $('.flash-actions .btn').click();
    out.flashAnswerShownAndFocused = document.activeElement === $('.flash-back') && $('.flash-back').textContent.trim() !== '';
    press('2');
    out.flashKnownSaved = flashSaved() === 1 && front() !== f1;
    const f2 = front();  // the fixture's oral check with a code block
    $('.flash-actions .btn').click();
    out.flashCardsAreClean = !!$('.flash-card pre') && !$('.flash-card .copy-btn') && $$('#oralPre').length === 1;
    press('1');
    const seen = [];
    for (let i = 0; i < total - 2; i++) {
      seen.push(front());
      $('.flash-actions .btn').click();
      press('2');
    }
    out.flashReviewedComesBack = !seen.includes(f2) && front() === f2 && flashSaved() === total - 1;
    $('.flash-actions .btn').click();
    press('2');
    out.flashDone = front() === UI.flashDone && flashSaved() === total;
    $('.flash-actions .btn').click();
    out.flashRestarts = flashSaved() === 0 && front() === f1;
    tabs[0].click();
    out.flashLeavesOnTab = !$('.flash-card') && $('#btnFlash').getAttribute('aria-pressed') === 'false'
      && $$('#quizHost .quiz-card').length > 0;

    // F7 · Anki export writes a formula's alttext, not its glued digits ("12" for 1/2)
    const realCreate = URL.createObjectURL, realClick = HTMLAnchorElement.prototype.click;
    let blob = null;
    URL.createObjectURL = b => { blob = b; return 'blob:test'; };
    HTMLAnchorElement.prototype.click = () => {};  // no real download in the test
    $('#btnExportAnki').click();
    URL.createObjectURL = realCreate;
    HTMLAnchorElement.prototype.click = realClick;
    const tsv = await new Response(blob).text();
    out.ankiFormulaAlttext = tsv.includes('Half?\tIt is 1/2.\t');

    // C9 · the 10 s warning is announced even if the clock jumps past exactly 10 (throttled background tab)
    const realNow = Date.now;
    $('#btnExamMode').click();  // examSecs = questions × 60
    const examMs = $$('#quizHost .quiz-card').length * 60000;
    Date.now = () => realNow.call(Date) + examMs - 8500;  // ~8.5 s left: ceil -> 9, never exactly 10
    await tick(1300);
    Date.now = realNow;
    out.examWarningNotMissed = $('#srLive').textContent.startsWith(UI.timeLeft);
    $('#btnExamMode').click();  // stop the exam
  } catch (e) {
    out.error = `${e} @ ${e && e.stack}`;
  }
  const pre = document.createElement('pre');
  pre.id = '__checks';
  pre.textContent = JSON.stringify(out);
  document.body.append(pre);
})();
