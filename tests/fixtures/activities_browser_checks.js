// Runtime checks for assets/activities_template.html injected by tests/test_browser.py.
(async () => {
  const out = {};
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const META = JSON.parse($('#guide-meta').textContent);
  const UI = META.ui;
  const KEY = META.storageKey;
  const tick = ms => new Promise(r => setTimeout(r, ms));
  try {
    out.engineRan = $$('.copy-btn').length > 0 && $$('.act-status-bar').length === $$('.activity').length;
    out.unhashedScriptBlocked = document.documentElement.dataset.rogue !== '1';

    const act1 = $('#act-1');
    const act2 = $('#act-2');
    const toggle1 = $('.sol-toggle', act1);
    const panel1 = $('.solutions-panel', act1);
    const hint1 = $('details.approach-hint', act1);

    out.solutionsHiddenInitially = panel1.hidden === true
      && toggle1.getAttribute('aria-expanded') === 'false'
      && toggle1.textContent === UI.showSolutions;

    toggle1.click();
    out.solutionsOpenOnClick = panel1.hidden === false
      && toggle1.getAttribute('aria-expanded') === 'true'
      && toggle1.textContent === UI.hideSolutions;

    toggle1.click();
    out.solutionsCloseOnSecondClick = panel1.hidden === true
      && toggle1.getAttribute('aria-expanded') === 'false'
      && toggle1.textContent === UI.showSolutions;

    const act3 = $('#act-3');
    out.solutionsClosedWithoutHiddenAttr = $('.solutions-panel', act3).hidden === true
      && $('.sol-toggle', act3).getAttribute('aria-expanded') === 'false';

    out.approachStartsClosed = hint1.open === false;
    $('summary', hint1).click();
    out.approachOpensOnClick = hint1.open === true;

    $('.status-done', act1).click();
    $('.status-review', act2).click();
    const saved = JSON.parse(localStorage.getItem(KEY) || '{}').activities || {};
    out.statusPersisted = saved['act-1'] === 'done' && saved['act-2'] === 'review';
    out.badgeUpdated = $('.nav-link[href="#activitats"] .nav-badge')?.textContent === '1/3';

    $('#btnFilterPending').click();
    out.filterPendingHidesDone = act1.hidden === true && act2.hidden === false;
    $('#btnFilterAll').click();
    out.filterAllShowsAll = act1.hidden === false && act2.hidden === false;

    $('#btnTheme').click();
    const themeBefore = JSON.parse(localStorage.getItem(KEY) || '{}').theme;
    $('#btnResetAll').click();
    $('[data-confirm]', $('#resetAllConfirm')).click();
    const afterReset = JSON.parse(localStorage.getItem(KEY) || '{}');
    out.resetClearsActivitiesKeepsTheme = Object.keys(afterReset.activities || {}).length === 0
      && afterReset.theme === themeBefore
      && $('.nav-link[href="#activitats"] .nav-badge')?.textContent === '0/3';
  } catch (e) {
    out.error = `${e} @ ${e && e.stack}`;
  }
  const pre = document.createElement('pre');
  pre.id = '__checks';
  pre.textContent = JSON.stringify(out);
  document.body.append(pre);
})();
