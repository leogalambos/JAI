/* SPDX-License-Identifier: BSD-4-Clause
Copyright (c) 2026 Leo Galambos and the Egothor team
https://www.egothor.org */
(() => {
  function initHomeDemonstrations() {
    const section = document.querySelector('.jai-home-demo');
    if (!section || section.dataset.demoReady) return;
    section.dataset.demoReady = '1';
    const topics = section.querySelector('.jai-demo-topics');
    const buttons = [...topics.querySelectorAll('button')];
    const panels = [...section.querySelectorAll('.jai-demo-runs')];
    topics.addEventListener('click', event => {
      const button = event.target.closest('button');
      if (!button || button.getAttribute('aria-pressed') === 'true') return;
      const panelId = button.getAttribute('aria-controls');
      buttons.forEach(item => item.setAttribute('aria-pressed', String(item === button)));
      panels.forEach(panel => {
        panel.hidden = panel.id !== panelId;
      });
      const panel = section.querySelector('#' + panelId);
      panel.scrollLeft = 0;
    });
    topics.hidden = false;
  }

  if (typeof document$ !== 'undefined' && document$.subscribe) {
    document$.subscribe(initHomeDemonstrations);
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initHomeDemonstrations, { once: true });
  } else {
    initHomeDemonstrations();
  }
})();
