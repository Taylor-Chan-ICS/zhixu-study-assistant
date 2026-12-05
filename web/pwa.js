'use strict';

(() => {
  const standalone = matchMedia('(display-mode: standalone)');
  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const android = /Android/.test(navigator.userAgent);
  let installPrompt;
  let installed = false;
  let registration;
  let applying = false;

  function installationMethod() {
    if (!isSecureContext || installed || standalone.matches || navigator.standalone) return '';
    if (installPrompt) return 'prompt';
    if (ios) return 'ios';
    if (android) return 'android';
    return '';
  }

  function syncInstallButton() {
    const button = document.querySelector('[data-pwa-install]');
    if (button) button.hidden = !installationMethod();
  }

  addEventListener('beforeinstallprompt', event => {
    // Keep desktop browser installation available in its normal UI.
    if (!globalThis.mobileStudy?.enabled()) return;
    event.preventDefault();
    installPrompt = event;
    syncInstallButton();
  });
  addEventListener('appinstalled', () => {
    installPrompt = null;
    installed = true;
    syncInstallButton();
  });
  standalone.addEventListener?.('change', syncInstallButton);

  document.addEventListener('click', async event => {
    if (!event.target.closest('[data-pwa-install]')) return;
    const method = installationMethod();
    if (method === 'prompt') {
      const prompt = installPrompt;
      installPrompt = null;
      try {
        await prompt.prompt();
        installed = (await prompt.userChoice).outcome === 'accepted';
      } catch {
        modal('安装到桌面', '<p>打开浏览器菜单，选择「安装应用」或「添加到主屏幕」。</p>');
      }
      syncInstallButton();
    } else if (method === 'ios') {
      modal('安装到桌面', '<ol class="install-steps"><li>在 Safari 中打开本站。</li><li>点按「分享」，选择「添加到主屏幕」。</li><li>如有「作为网页 App 打开」选项，将其打开，再点按「添加」。</li></ol>');
    } else if (method === 'android') {
      modal('安装到桌面', '<ol class="install-steps"><li>在 Chrome 中打开本站。</li><li>打开右上角菜单，选择「安装应用」或「添加到主屏幕」。</li><li>确认后，从手机桌面打开「知无不言」。</li></ol>');
    }
  });

  function syncConnection() {
    document.documentElement.toggleAttribute('data-pwa-offline', !navigator.onLine);
  }
  syncConnection();
  addEventListener('online', syncConnection);
  addEventListener('offline', syncConnection);

  if (!isSecureContext || !('serviceWorker' in navigator)) return;
  const update = document.querySelector('#pwa-update');
  let dismissedWorker;
  function showUpdate() {
    const waiting = registration?.waiting;
    update.hidden = !waiting || waiting === dismissedWorker || !navigator.serviceWorker.controller;
  }
  document.querySelector('#pwa-later').addEventListener('click', () => {
    dismissedWorker = registration.waiting;
    showUpdate();
  });
  document.querySelector('#pwa-apply').addEventListener('click', () => {
    if (!registration.waiting || applying) return;
    if (state.busy || state.authPending || state.preferencePending) {
      toast('请在当前操作完成后再更新。');
      return;
    }
    saveChatDraft();
    applying = true;
    registration.waiting.postMessage('activate-update');
  });
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (applying) location.reload();
    else showUpdate();
  });
  navigator.serviceWorker.register('/sw.js', {scope: '/', updateViaCache: 'none'}).then(result => {
    registration = result;
    showUpdate();
    registration.addEventListener('updatefound', () => {
      registration.installing?.addEventListener('statechange', showUpdate);
    });
  }).catch(error => console.warn('Service Worker 注册失败', error));
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && navigator.onLine) {
      registration?.update().catch(() => {});
    }
  });

  globalThis.studyPwa = {
    installationMethod,
    mountUpdate(host) { host?.append(update); },
  };
})();
