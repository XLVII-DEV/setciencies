// Runtime checks injected by tests/test_browser.py after the engine script (allowed by its own CSP hash).
// Results are written as JSON into a pre#__checks element for the DOM dump.
(async () => {
  const out = {};
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const UI = JSON.parse($('#guide-meta').textContent).ui;
  const tick = ms => new Promise(r => setTimeout(r, ms));
  // The guide is a book: only the open sheet is on show, so each check first opens the sheet it needs.
  // Waits for the event, not for a timer: WebKit slows timers down more and more in a page without a window.
  const next = () => new Promise(r => { const c = new MessageChannel(); c.port1.onmessage = () => r(); c.port2.postMessage(0); });
  const open = async hash => {
    if (location.hash === '#' + hash) return;
    const moved = new Promise(r => window.addEventListener('hashchange', r, { once: true }));
    location.hash = hash;
    await moved;
    await next();
  };
  const shown = n => !!n && n.offsetParent !== null;
  const turnCount = () => $('.turn-count').textContent;
  try {
    if (document.body.classList.contains('sidebar-collapsed')) $('#btnToggleIndex').click();  // narrow viewport

    // Pages · one sheet at a time, turned with the button and the keys; every text of the guide is on some sheet
    const stage = $('.stage');
    const arrow = key => (document.activeElement || document.body).dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
    const first = turnCount();
    $('.turn-next').click();
    const second = turnCount();
    arrow('ArrowLeft');
    out.pagesTurn = first !== second && turnCount() === first && $('.turn-prev').disabled;
    const words = ['LOOSE-BEFORE', 'LOOSE-TEXT', 'LOOSE-BETWEEN', 'LOOSE-PRACTICE', 'LOOSE-TAIL', 'NO-REF'];
    const found = new Set();
    let tall = 0;
    let turns = 0;
    for (; turns < 80; turns++) {
      words.filter(w => stage.innerText.includes(w)).forEach(w => found.add(w));
      if ($$('.page').filter(shown).length !== 1) tall = 999;
      if ($('.turn-next').disabled) break;
      arrow('ArrowRight');
    }
    out.pagesLoseNothing = words.every(w => found.has(w)) && turns > 5 && tall === 0;
    await open('looseTail');
    out.linkOpensItsSheet = shown($('#looseTail'));
    await open('t-lifecycle/ex');
    // progress report: copied as plain text, with the chosen and the right option of every miss
    let copied = '';
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async t => { copied = t; } } });
    const quiz = JSON.parse($('#quiz-data').textContent);
    $('#btnExportProgress').click();
    await next();
    const missedCount = Number(copied.match(/^missed \((\d+)\):$/m)?.[1]);
    out.progressReportComplete = copied.startsWith('=== SETCIENCIES PROGRESS v1 ===') && copied.trimEnd().endsWith('=== END PROGRESS ===')
      && [1, 2, 3].every(l => new RegExp(`^level ${l}: \\d+/\\d+ correct, \\d+/\\d+ answered$`, 'm').test(copied))
      && missedCount === (copied.match(/^ {4}chose: .+ \| correct: .+$/gm) || []).length
      && /^unanswered: .+$/m.test(copied) && /^practice exercises solved: \d+\/\d+$/m.test(copied)
      && $('#exportProgressLabel').textContent === UI.progressCopied;
    delete navigator.clipboard;

    // P1 · the engine runs under script-src 'sha256-…'; an unhashed inline script does not
    out.engineRan = $$('.copy-btn').length > 0 && $$('.ex-actions').length > 0;
    out.unhashedScriptBlocked = document.documentElement.dataset.rogue !== '1';

    // C1 · a saved correct answer never marks another option wrong (seeded before the engine:
    // ok=true but pickedIdx points elsewhere, as when the author reorders options later)
    const seeded = $('#quizHost .quiz-card');
    out.savedCorrectShowsNoCross = !!seeded && $$('.quiz-opt.err', seeded).length === 0
      && $$('.quiz-opt.ok', seeded).length === 1;
    // both seeded questions count as right: the second only if its stale ok=false was re-graded
    out.correctedKeyRegradesSaved = / 2 \/ 2 /.test($('#quizScore').textContent);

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
    await tick(20);
    out.practiceProgressShown = /^\d+ \S+ \d+/.test($('#page-t-lifecycle .topic-count').textContent);

    // Solved with Enter, then focus leaves the field: the late `change` must not mark it unsolved
    await open('practica');
    const solo = $$('.exercise').find(e => e.textContent.includes('NO-REF'));
    const soloIn = $('input', solo);
    soloIn.value = 'yes';
    soloIn.dispatchEvent(new Event('input', { bubbles: true }));
    soloIn.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
    soloIn.dispatchEvent(new Event('change', { bubbles: true }));
    out.solvedSurvivesBlur = JSON.parse(localStorage.getItem(KEY)).practice[solo.dataset.saveKey]?.done === true;

    // Exercise → theory → back
    await open('t-lifecycle/ex');
    $$('.ex-ref-btn').find(shown).click();
    const theoryShown = shown($('#h-lifecycle'));
    $('.turn-middle .ref-back').click();
    out.theoryAndBack = theoryShown && location.hash === '#t-lifecycle/ex' && !shown($('#h-lifecycle')) && !$('.ref-back');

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
    await open('autoavaluacio');
    tabs[0].focus();
    tabs[0].dispatchEvent(new KeyboardEvent('keydown', { key: 'End', bubbles: true }));
    const mockTab = tabs.find(t => t.dataset.lvl === '0');
    out.tabsArrowKeys = document.activeElement === mockTab && mockTab.getAttribute('aria-selected') === 'true';
    out.mockShowsAllLevels = $$('#quizHost .quiz-card').length === QUIZ.length;
    $('#btnExamMode').click();
    $('#btnSubmitExam').click();
    await next();
    const report = $('#examReport');
    out.mockReportShown = !report.hidden && $$('#examReport tr').length >= 3 && shown(report) && report.contains(document.activeElement);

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
    await tick(20);
    out.resetPracticeProgressAndFocus = $$('.pip-ex.on').length === 0 && document.activeElement === trig;
    trig.click();  // nothing left: no confirmation, just an announcement
    await tick(120);
    out.resetNothingAnnounced = box.hidden && $('#srLive').textContent === UI.nothingToReset;

    // F2 · global reset clears Blocks 2 and 3, keeps the theme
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
    await open('t-lifecycle');
    while (!$$('.copy-btn').some(shown) && !$('.turn-next').disabled) $('.turn-next').click();
    const btns = $$('.copy-btn').filter(shown);
    document.execCommand = cmd => cmd === 'copy';
    btns[0].click();
    await tick(60);
    out.copyFallbackExecCommand = btns[0].textContent === UI.copied;
    document.execCommand = () => false;
    window.getSelection().removeAllRanges();
    btns[0].click();
    await tick(60);
    out.copyFallbackSelectsCode = window.getSelection().toString().trim().length > 0;

    // F8 · shortcuts: arrows turn the page, digits answer only the question on show, text fields are left alone
    const press = (key, target = document.activeElement || document.body, extra = {}) =>
      target.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...extra }));
    const cur = () => $$('#quizHost .quiz-card').find(shown);
    const nAnswered = () => Object.keys(data().answered || {}).length;
    tabs[0].click();
    await open('t-lifecycle');
    press('1', document.body);
    await open('autoavaluacio');
    press('1', document.body);
    out.digitNeedsQuestion = nAnswered() === 0;
    await open('t-lifecycle/ex');
    const at0 = turnCount();
    const field = $$('.exercise input.field').find(shown);
    if (field) { field.focus(); press('ArrowRight', field); press('1', field); field.blur(); }
    out.keysIgnoredInFields = !!field && turnCount() === at0 && nAnswered() === 0;
    await open('autoavaluacio');
    press('ArrowRight', document.body);
    const firstCard = cur();
    out.arrowOpensQuestionAndFocuses = !!firstCard && document.activeElement === firstCard;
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
    await next();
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
    let figures = 0, zoomButtons = 0;  // the engine's zoom button stays on the page, never in a card cloned from it
    const lookAtCard = () => { figures += $$('.flash-card figure.diagram').length; zoomButtons += $$('.flash-card .zoom-btn').length; };
    for (let i = 0; i < total - 2; i++) {
      seen.push(front());
      $('.flash-actions .btn').click();
      lookAtCard();
      press('2');
    }
    out.flashcardsHaveNoZoomButton = $$('figure.diagram .zoom-btn').length > 0 && figures > 0 && zoomButtons === 0;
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
    out.ankiHasNoButtonText = !!UI.zoomIn && !tsv.includes(UI.zoomIn);

    const labels = $$('#phoneTable tbody td, #phoneTable tfoot td').map(td => td.getAttribute('data-label'));
    out.tableLabelsReadFormulas = labels.join() === 'Case,1/2,,Case,1/2,';
    out.tableNoEmptyLabels = !$$('#phoneTable td').some(td => td.getAttribute('data-label') === '');
    const deep = rules => [...rules].flatMap(r => [r, ...(r.cssRules ? deep(r.cssRules) : [])]);  // media rules nest
    const stacking = deep([...document.styleSheets].flatMap(s => [...s.cssRules])).filter(r => r.media
      && [...r.cssRules].some(c => c.selectorText?.startsWith('.stacks.labels')));
    out.tablesStackOnlyOnPhones = stacking.length === 1 && stacking[0].media.mediaText.includes('600px');

    // C9 · the 10 s warning is announced even if the clock jumps past exactly 10 (throttled background tab)
    const realNow = Date.now;
    $('#btnExamMode').click();  // examSecs = questions × 60
    const examMs = $$('#quizHost .quiz-card').length * 60000;
    Date.now = () => realNow.call(Date) + examMs - 8500;  // ~8.5 s left: ceil -> 9, never exactly 10
    await tick(1300);
    Date.now = realNow;
    out.examWarningNotMissed = $('#srLive').textContent.startsWith(UI.timeLeft);
    $('#btnExamMode').click();  // stop the exam
    // a sheet too short for its exercise: the result of "check" is scrolled into view
    await open('t-lifecycle/ex');
    const sheet = $('.stage'), feedback = $('#exA .feedback');
    sheet.style.cssText = 'height:160px;align-self:start;overflow:auto';
    $('#exA .check').click();
    out.checkShowsItsResult = feedback.textContent !== ''
      && feedback.getBoundingClientRect().bottom <= sheet.getBoundingClientRect().bottom + 1;
    sheet.style.cssText = '';
    $('#exA .reset-ex').click();
    const rules = rs => [...rs].flatMap(r => [r, ...(r.cssRules ? rules(r.cssRules) : [])]);
    out.exerciseButtonsStickOnPhones = rules([...document.styleSheets].flatMap(s => [...s.cssRules])).some(r =>
      r.media?.mediaText.includes('min-height: 500px') && [...r.cssRules].some(c => c.selectorText === '.exercise .ex-actions' && c.style.position === 'sticky'));
    const under = i => $(`#cap${i}`).textContent.replace('Idea:', '').trim();
    out.capitalsUnderLabels = [0, 1, 2, 3, 4].map(under).join('|') === 'Cómodo primero|start crea|pH bajo|¿Por qué?|Apretar las baquetas.'
      && under(5) === 'Un  dentro de la frase.' && under(6) === 'Frase.  Tras un punto.';

    out.titlesHaveNoBlockPrefix = !$$('h1, h2, h3, .eyebrow').some(n => /^\s*blo(ck|c|que|co|cco)\s*\d/i.test(n.textContent));
    out.indexEndsWithTestAndSummary = $$('.bands > li a').slice(-2).map(a => a.getAttribute('href')).join() === '#autoavaluacio,#xuleta';
    out.indexHasNoBlockPrefix = $$('.band-title, .nav-link.sub').length > 0
      && !$$('.band-title, .nav-link.sub').some(n => /^\s*blo(ck|c|que|co|cco)\s*\d/i.test(n.textContent));
  } catch (e) {
    out.error = `${e} @ ${e && e.stack}`;
  }
  const pre = document.createElement('pre');
  pre.id = '__checks';
  pre.textContent = JSON.stringify(out);
  document.body.append(pre);
})();
