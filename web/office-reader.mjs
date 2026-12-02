const $ = selector => document.querySelector(selector);
const pages = $('#pages');
const status = $('[role=status]');
const source = document.body.dataset;
let pdf, scale = 1, current = 1, timer, observer, frame, active = false;
const slots = [];
const drawing = new Map();

function fail(message) {
  status.hidden = false;
  status.textContent = message;
  $('#retry').hidden = false;
}
function controls() {
  $('#counter').textContent = `${current} / ${pdf.numPages}`;
  $('#prev').disabled = current === 1;
  $('#next').disabled = current === pdf.numPages;
  $('#zoom').textContent = Math.round(scale * 100) + '%';
  $('#smaller').disabled = scale <= 0.5;
  $('#larger').disabled = scale >= 2;
}
function layout(slot) {
  const width = Math.max(120, pages.clientWidth - 20) * scale;
  slot.style.width = width + 'px';
  slot.style.height = width * Number(slot.dataset.ratio) + 'px';
}
function clear(slot) {
  const task = drawing.get(slot);
  drawing.delete(slot);
  task?.render?.cancel();
  slot.replaceChildren();
}
async function draw(slot) {
  if (drawing.has(slot)) return;
  const work = {};
  drawing.set(slot, work);
  try {
    const page = await pdf.getPage(Number(slot.dataset.page));
    if (drawing.get(slot) !== work) return;
    const base = page.getViewport({scale:1});
    slot.dataset.ratio = base.height / base.width;
    layout(slot);
    const density = Math.min(devicePixelRatio || 1, 2, Math.sqrt(2500000 / (slot.clientWidth * slot.clientHeight)));
    const viewport = page.getViewport({scale:slot.clientWidth * density / base.width});
    const canvas = document.createElement('canvas');
    canvas.width = Math.ceil(viewport.width);
    canvas.height = Math.ceil(viewport.height);
    slot.replaceChildren(canvas);
    work.render = page.render({canvas, viewport});
    await work.render.promise;
    page.cleanup();
  } catch (error) {
    if (drawing.get(slot) === work) { $('#native').hidden = false; fail('页面绘制失败。可重试或使用浏览器打开 PDF。'); }
  }
}
function scrollPage(n) {
  slots[n - 1]?.scrollIntoView({block:'start'});
}
function endPadding() {
  const last = slots[slots.length - 1];
  pages.style.paddingBottom = Math.max(8, pages.clientHeight - last.clientHeight) + 'px';
}
function resize() {
  const position = current;
  observer?.disconnect();
  for (const slot of slots) {
    clear(slot); layout(slot); observer.observe(slot);
  }
  endPadding();
  scrollPage(position);
  controls();
}
function fullscreen() {
  $('#full').hidden = !document.fullscreenEnabled;
  $('#full').onclick = () => (document.fullscreenElement ? document.exitFullscreen() :
    document.documentElement.requestFullscreen()).catch(() => fail('当前浏览器未允许全屏。'));
}

async function openReady() {
  if (source.slides !== '1') { location.replace(source.pdf); return; }
  fullscreen();
  if (navigator.pdfViewerEnabled && matchMedia('(min-width: 800px) and (pointer: fine)').matches) {
    const embedded = $('#embedded');
    embedded.src = source.pdf;
    embedded.hidden = false;
    pages.hidden = true;
    status.hidden = true;
    $('#custom').hidden = false;
    $('#custom').onclick = async () => {
      embedded.removeAttribute('src');
      embedded.hidden = true;
      pages.hidden = false;
      $('#custom').hidden = true;
      try { await openSlides(); } catch { fail('逐页阅读加载失败。可使用浏览器打开 PDF。'); }
    };
  } else {
    await openSlides();
  }
}
async function openSlides() {
  $('#native').hidden = false;
  const lib = await import('./pdfjs/pdf.min.mjs');
  lib.GlobalWorkerOptions.workerSrc = '/static/pdfjs/pdf.worker.min.mjs';
  pdf = await lib.getDocument({url:source.pdf, isEvalSupported:false, useWasm:false,
    disableAutoFetch:true, disableStream:true}).promise;
  const first = (await pdf.getPage(1)).getViewport({scale:1});
  observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) draw(entry.target); else clear(entry.target);
    }
  }, {root:pages,rootMargin:'120px'});
  for (let n = 1; n <= pdf.numPages; n++) {
    const slot = document.createElement('article');
    slot.setAttribute('aria-label', `第 ${n} 页`);
    slot.dataset.page = n; slot.dataset.ratio = first.height / first.width;
    pages.append(slot); slots.push(slot); layout(slot); observer.observe(slot);
  }
  pages.onscroll = () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      const y = pages.scrollTop + Math.min(60, pages.clientHeight / 3);
      let low = 0, high = slots.length - 1;
      while (low < high) {
        const middle = Math.floor((low + high + 1) / 2);
        if (slots[middle].offsetTop - pages.offsetTop <= y) low = middle; else high = middle - 1;
      }
      current = low + 1; controls();
    });
  };
  $('#controls').hidden = false;
  status.hidden = true;
  endPadding();
  $('#native').hidden = true;
  $('#prev').onclick = () => scrollPage(current - 1);
  $('#next').onclick = () => scrollPage(current + 1);
  $('#smaller').onclick = () => {scale = Math.max(.5, scale - .25); resize();};
  $('#larger').onclick = () => {scale = Math.min(2, scale + .25); resize();};
  let resizeTimer;
  window.addEventListener('resize', () => {clearTimeout(resizeTimer); resizeTimer = setTimeout(resize, 120);});
  controls();
}
async function poll(retry = false) {
  if (active) return;
  active = true;
  $('#retry').hidden = true;
  try {
    const response = await fetch(source.status + (retry ? '?retry=true' : ''), {
      method:'POST', headers:{'X-Requested-With':'StudyAssistant'}, cache:'no-store'
    });
    const job = await response.json();
    if (!response.ok || job.state === 'failed') {
      fail(job.message || job.detail || job.error?.message || '预览服务暂不可用，请重试。'); return;
    }
    if (job.state === 'ready') {
      await openReady();
      return;
    }
    status.textContent = job.state === 'running' ? '正在将课件转换为 PDF…' : '课件已排队，正在等待转换…';
    timer = setTimeout(poll, 2000);
  } catch {
    fail('预览加载失败，请检查连接后重试，或下载原文件。');
  } finally { active = false; }
}
$('#retry').onclick = () => { if (pdf || !$('#native').hidden) location.reload(); else poll(true); };
window.addEventListener('pagehide', () => clearTimeout(timer));
window.addEventListener('pageshow', event => {if (event.persisted && !pdf) poll();});
poll();
