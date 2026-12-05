'use strict';

(() => {
  const mobile = matchMedia('(max-width: 800px), (max-width: 1024px) and (hover: none) and (pointer: coarse)');
  const tabs = [
    ['room', '书房', 'home', ['room']],
    ['chat', '问答', 'chat', ['chat', 'history']],
    ['practice-center', '练习', 'assessments', ['assessments', 'assessment', 'banks', 'uploaded-banks', 'questions', 'practice']],
    ['materials', '资料', 'materials', ['materials', 'notebook']],
    ['growth', '成长', 'growth', ['growth']],
  ];

  function navigation(view) {
    return `<nav class="mobile-nav" aria-label="学习导航">${tabs.map(([target, name, symbol, views]) =>
      `<button type="button" data-action="navigate" data-view="${target}"${views.includes(view) ? ' aria-current="page"' : ''}>
        ${icon(symbol)}<span>${name}</span>
      </button>`).join('')}</nav>`;
  }

  function room() {
    const links = [
      ['materials', '课程资料', 'materials'], ['notebook', '知识整理', 'notebook'],
      ['history', '学习记忆', 'history'], ['growth', '成长中心', 'growth'],
    ];
    return `<section class="mobile-room" aria-labelledby="mobile-room-title">
      <header class="mobile-room-hero"><h1 id="mobile-room-title">学习书房</h1></header>
      <div class="mobile-room-primary">
        <button type="button" data-action="navigate" data-view="chat">
          ${icon('chat')}<strong>学习问答</strong><small>提问与回看会话</small>
        </button>
        <button type="button" data-action="navigate" data-view="practice-center">
          ${icon('assessments')}<strong>题库练习</strong><small>生成题目与作答</small>
        </button>
      </div>
      <div class="mobile-room-links">${links.map(([view, name, symbol]) =>
        `<button type="button" data-action="navigate" data-view="${view}">${icon(symbol)}<span>${name}</span>${icon('chevron')}</button>`).join('')}</div>
    </section>`;
  }

  function settings() {
    modal('账号与设置', `<div class="mobile-settings">
      <div class="mobile-account">${icon('account')}<div><small>当前账号</small><strong>${esc(state.user.login_name)}</strong></div></div>
      <label for="mobile-style-select">回答方式<select id="mobile-style-select">${answerStyleOptions()}</select></label>
      <button class="btn secondary" type="button" data-action="ai-info">AI 设置 ${icon('chevron')}</button>
      <button class="btn secondary" type="button" data-pwa-install${globalThis.studyPwa?.installationMethod() ? '' : ' hidden'}>安装到桌面 ${icon('chevron')}</button>
      <button class="btn quiet" type="button" data-action="logout">退出登录 ${icon('logout')}</button>
    </div>`);
    syncPreferenceControls();
  }

  const viewport = window.visualViewport;
  let resizeFrame;
  let lastUnobscuredHeight = 0;
  let lastWidth = 0;

  function alignViewport() {
    const root = document.documentElement;
    const field = document.activeElement;
    const editing = field?.matches('textarea, input:not([type=checkbox],[type=radio],[type=file],[type=button],[type=submit],[readonly])');
    const useViewport = mobile.matches && viewport?.scale === 1;
    if (!useViewport) {
      root.style.removeProperty('--mobile-viewport-height');
      root.style.removeProperty('--mobile-viewport-top');
      root.removeAttribute('data-keyboard-open');
      return;
    }
    if (viewport.width !== lastWidth || !editing && Math.abs(window.innerHeight - viewport.height) < 100) {
      lastUnobscuredHeight = window.innerHeight;
      lastWidth = viewport.width;
    }
    const keyboard = editing && Math.max(window.innerHeight, lastUnobscuredHeight) - viewport.height > 100;
    root.toggleAttribute('data-keyboard-open', Boolean(keyboard));
    root.style.setProperty('--mobile-viewport-height', `${viewport.height}px`);
    root.style.setProperty('--mobile-viewport-top', `${Math.max(0, viewport.offsetTop)}px`);
  }

  function scheduleAlignment() {
    cancelAnimationFrame(resizeFrame);
    resizeFrame = requestAnimationFrame(alignViewport);
  }

  viewport?.addEventListener('resize', scheduleAlignment);
  viewport?.addEventListener('scroll', scheduleAlignment);
  mobile.addEventListener?.('change', scheduleAlignment);
  document.addEventListener('focusin', scheduleAlignment);
  document.addEventListener('focusout', scheduleAlignment);
  addEventListener('pageshow', scheduleAlignment);
  scheduleAlignment();

  globalThis.mobileStudy = {enabled: () => mobile.matches, navigation, room, settings};
})();
