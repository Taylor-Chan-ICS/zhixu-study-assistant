'use strict';

const exportPageSize = 40;
const exportLayouts = {
  exercise: ['练习卷', '预留作答空间'],
  'answer-key': ['练习卷＋答案解析', '答案与解析汇总在末尾'],
  'study-notes': ['复习讲义', '答案与解析紧跟每道题']
};
const defaultPdfOptions = {paper: 'a4', orientation: 'portrait', margins: 'normal', font_size: 11, page_numbers: true};
let questionExport = null;

function exportKey(question) {
  return question.source + ':' + question.id;
}

function exportHeading(context) {
  if (context.kind === 'bank') return context.title || '单个上传题库';
  if (context.kind === 'assessment') return context.title || '本次考察';
  return context.kind === 'library-filtered' ? '筛选结果' : '我的题库';
}

async function loadQuestionExportCandidates(context, scope) {
  if (context.kind === 'assessment') {
    const result = await api('/assessments/' + Number(context.id) + '/questions');
    if (!sameView(scope)) return [];
    if (result.task.status !== 'success') throw new Error('这次考察尚未完成，暂时不能导出');
    context.title = result.task.title || '课程考察';
    return result.items.map(question => ({
      source: 'system',
      id: question.id,
      task_id: Number(context.id),
      question_type: question.question_type,
      stem: question.stem,
      knowledge_points: question.knowledge_points || [],
      source_title: context.title
    }));
  }

  if (context.kind === 'bank') {
    const bank = await api('/question-banks/' + Number(context.id));
    if (!sameView(scope)) return [];
    context.title = bank.name;
    return loadPagedExportQuestions('/questions?bank_id=' + Number(context.id) + '&page_size=100', 'upload', scope);
  }

  let filters = '';
  if (context.kind === 'library-filtered' && state.myQuestionFilterCourse === state.course.id) {
    filters = state.myQuestionFilters || '';
  }
  const path = '/my-questions' + (filters ? '?' + filters : '');
  return loadPagedExportQuestions(path, null, scope);
}

async function loadPagedExportQuestions(path, source, scope) {
  const separator = path.includes('?') ? '&' : '?';
  let page = 1;
  let total = Infinity;
  let pageSize = 1;
  const questions = new Map();
  while ((page - 1) * pageSize < total) {
    const response = await api(path + separator + 'page=' + page);
    if (!sameView(scope)) return [];
    if (!response.items.length) break;
    total = response.total;
    pageSize = response.page_size || response.items.length;
    for (const item of response.items) {
      const question = {...item, source: source || item.source};
      questions.set(exportKey(question), question);
    }
    page += 1;
  }
  return [...questions.values()];
}

async function startQuestionExport(kind, id) {
  if (!state.course) {
    toast('请先选择一门课程');
    return;
  }
  const context = {kind, id: Number(id) || null, title: ''};
  const scope = viewScope();
  const session = {context, scope, candidates: [], selected: new Set(), page: 1, layout: 'exercise', format: 'pdf',
    preview: null, busy: true, loadingLabel: '正在整理可导出的题目…',
    destination: 'download', pdfOptions: {...defaultPdfOptions},
    paperPage: 1};
  questionExport = session;
  renderQuestionExport();
  try {
    const candidates = await loadQuestionExportCandidates(context, scope);
    if (!sameView(scope) || questionExport !== session) return;
    session.candidates = candidates;
    questionExport.selected = new Set(questionExport.candidates.map(exportKey));
    questionExport.busy = false;
    renderQuestionExport();
  } catch (error) {
    if (!sameView(scope) || questionExport !== session) return;
    questionExport.busy = false;
    questionExport.error = error.message;
    renderQuestionExport();
  }
}

function exportSelectionSummary() {
  const selectedCount = questionExport.selected.size;
  const totalCount = questionExport.candidates.length;
  const allSelected = totalCount > 0 && selectedCount === totalCount;
  return '<div class="question-export-selection-summary"><span>已选 <strong>' + selectedCount + '</strong> / ' + totalCount + ' 题</span>' +
    '<button type="button" class="btn quiet" data-export-action="toggle-all" ' + (totalCount ? '' : 'disabled') + '>' +
    (allSelected ? '取消全选' : '全选全部 ' + totalCount + ' 题') + '</button></div>';
}

function exportQuestionRows() {
  if (questionExport.busy) return '<div class="question-export-loading"><span class="loading-mark"></span><p>' +
    esc(questionExport.loadingLabel || '正在整理可导出的题目…') + '</p></div>';
  if (questionExport.error) return '<div class="question-export-empty" role="alert"><p>' + esc(questionExport.error) +
    '</p><button type="button" class="btn secondary" data-export-action="retry">重试</button></div>';
  if (!questionExport.candidates.length) return '<div class="question-export-empty">这个范围内还没有可导出的题目。</div>';
  const start = (questionExport.page - 1) * exportPageSize;
  const visible = questionExport.candidates.slice(start, start + exportPageSize);
  const rows = visible.map(question => {
    const key = exportKey(question);
    const selected = questionExport.selected.has(key);
    const points = (question.knowledge_points || []).map(point => typeof point === 'string' ? point : point.name).filter(Boolean);
    const source = question.source_title ? '<span>' + esc(question.source_title) + '</span>' : '';
    return '<label class="question-export-row"><input type="checkbox" data-export-action="toggle-question" data-export-key="' + esc(key) + '"' +
      (selected ? ' checked' : '') + '><span class="question-export-row-copy"><span class="question-export-row-meta">' +
      '<span class="pill">' + esc(types[question.question_type] || question.question_type) + '</span>' + source +
      '</span><span class="question-export-row-stem">' + esc(question.stem) + '</span>' +
      (points.length ? '<span class="question-export-row-points">' + esc(points.join(' · ')) + '</span>' : '') +
      '</span></label>';
  }).join('');
  const pageCount = Math.ceil(questionExport.candidates.length / exportPageSize);
  const pagination = pageCount > 1 ? '<div class="question-export-pagination"><button class="btn quiet" data-export-action="page" data-page="' +
    (questionExport.page - 1) + '"' + (questionExport.page === 1 ? ' disabled' : '') + '>上一组</button><span>第 ' +
    questionExport.page + ' / ' + pageCount + ' 组</span><button class="btn quiet" data-export-action="page" data-page="' +
    (questionExport.page + 1) + '"' + (questionExport.page === pageCount ? ' disabled' : '') + '>下一组</button></div>' : '';
  return '<div class="question-export-list">' + rows + '</div>' + pagination;
}

function exportLayoutCards() {
  return Object.entries(exportLayouts).map(([value, [title, description]]) => '<button type="button" class="question-export-layout' +
    (questionExport.layout === value ? ' is-selected' : '') + '" data-export-action="layout" data-layout="' + value +
    '" aria-pressed="' + (questionExport.layout === value) + '"><span class="question-export-layout-mark">' +
    (questionExport.layout === value ? '✓' : '') + '</span><strong>' + title + '</strong><span>' + description +
    '</span></button>').join('');
}

function renderQuestionExport() {
  if (!questionExport) return;
  const dialog = $('#modal');
  dialog.classList.add('question-export-dialog');
  const contextTitle = exportHeading(questionExport.context);
  const content = questionExport.preview ? renderQuestionExportPreview() : renderQuestionExportSetup();
  $('#modal-content').innerHTML = '<div class="modal-header question-export-header"><div><span class="question-export-eyebrow">题目导出</span><h2 id="question-export-title">' +
    esc(contextTitle) + '</h2></div><button type="button" data-export-action="close" aria-label="关闭导出">×</button></div>' + content;
  if (!dialog.open) {
    dialog.setAttribute?.('aria-labelledby', 'question-export-title');
    dialog.showModal();
  }
  if (questionExport.preview && questionExport.format === 'pdf' && questionExport.pdfOptions) renderPdfPage();
}

function renderQuestionExportSetup() {
  if (questionExport.busy || questionExport.error) return exportQuestionRows();
  return '<div class="question-export-steps"><span class="is-current">选择题目</span><span>预览与导出</span></div>' +
    '<div class="question-export-workspace"><section class="question-export-choose"><div class="question-export-section-head">' +
    exportSelectionSummary() + '</div>' + exportQuestionRows() + '</section><aside class="question-export-options"><section><h3>排版方案</h3><div class="question-export-layouts">' +
    exportLayoutCards() + '</div></section><section><h3>导出格式</h3><div class="question-export-formats">' +
    '<button type="button" data-export-action="format" data-format="pdf" aria-pressed="' + (questionExport.format !== 'markdown') + '"' +
    (questionExport.format !== 'markdown' ? ' class="is-selected"' : '') + '>PDF <small>打印与分享</small></button>' +
    '<button type="button" data-export-action="format" data-format="markdown" aria-pressed="' + (questionExport.format === 'markdown') + '"' +
    (questionExport.format === 'markdown' ? ' class="is-selected"' : '') + '>Markdown <small>编辑与归档</small></button></div></section></aside></div>' +
    '<div class="question-export-footer"><button type="button" class="btn" data-export-action="preview" ' +
    (questionExport.selected.size ? '' : 'disabled') + '>预览导出内容 ↗</button></div>';
}

function exportDisplayTitle() {
  const courseName = state.course?.name || '课程题目';
  return courseName + ' · ' + exportHeading(questionExport.context);
}

function exportOptions(question) {
  if (question.question_type === 'true_false') return [['', '正确'], ['', '错误']];
  if (!question.options || typeof question.options !== 'object') return [];
  return Object.entries(question.options);
}

function exportKnowledgePoints(question) {
  return (question.knowledge_points || []).map(point => typeof point === 'string' ? point : point.name).filter(Boolean);
}

function exportAnswerHtml(question) {
  const answer = question.question_type === 'code' && question.answer ?
    '<pre><code>' + esc(question.answer) + '</code></pre>' : '<p>' + esc(question.answer || '未提供') + '</p>';
  return '<div class="question-export-answer"><strong>参考答案</strong>' + answer +
    '<strong class="question-explanation">解析</strong><p class="question-explanation">' +
    esc(question.explanation || '未提供') + '</p></div>';
}

function exportQuestionHtml(question, index, layout) {
  const options = exportOptions(question);
  const points = exportKnowledgePoints(question);
  const metadata = [];
  if (layout !== 'exercise' && points.length) metadata.push('<span>知识点 · ' + esc(points.join('、')) + '</span>');
  if (layout !== 'exercise' && question.source_title) metadata.push('<span>来源 · ' + esc(question.source_title) + '</span>');
  const optionList = options.length ? '<ul class="question-export-options-list">' +
    options.map(([key, value]) => '<li>' + (key ? '<strong>' + esc(key) + '.</strong> ' : '') +
      esc(value) + '</li>').join('') + '</ul>' : '';
  const answer = layout === 'study-notes' ? exportAnswerHtml(question) : '';
  const writingSpace = layout === 'exercise' && !options.length ?
    '<div class="question-export-writing" aria-label="作答区域"></div>' : '';
  return '<article class="question-export-item"><div class="question-export-item-title"><span>' +
    String(index).padStart(2, '0') + '</span><span class="pill">' + esc(types[question.question_type] || question.question_type) +
    '</span></div><div class="question-export-stem">' + esc(question.stem) + '</div>' + optionList +
    (metadata.length ? '<div class="question-export-item-meta">' + metadata.join('') + '</div>' : '') +
    writingSpace + answer + '</article>';
}

function exportQuestionMarkdown(question, index, layout) {
  const points = exportKnowledgePoints(question);
  const options = exportOptions(question);
  let result = '### ' + index + '. ' + (types[question.question_type] || question.question_type) + '\n\n' +
    question.stem + '\n\n';
  if (options.length) result += options.map(([key, value]) => '- ' + (key ? '**' + key + '.** ' : '') + value).join('\n') + '\n\n';
  if (layout !== 'exercise' && points.length) result += '**知识点** ' + points.join('、') + '\n\n';
  if (layout !== 'exercise' && question.source_title) result += '**来源** ' + question.source_title + '\n\n';
  if (layout === 'study-notes') result += exportAnswerMarkdown(question);
  return result;
}

function exportAnswerMarkdown(question) {
  let answer = question.answer || '未提供';
  if (question.question_type === 'code' && question.answer) {
    const fence = String.fromCharCode(96).repeat(Math.max(2, ...(answer.match(/`+/g) || []).map(run => run.length)) + 1);
    answer = fence + 'sql\n' + answer + '\n' + fence;
  }
  return '**参考答案**\n\n' + answer + '\n\n**解析**\n\n' + (question.explanation || '未提供') + '\n\n';
}

function exportMarkdownDocument() {
  const title = exportDisplayTitle();
  const layout = questionExport.layout;
  const questions = questionExport.details;
  let document = '# ' + title + '\n\n';
  document += '> ' + questions.length + ' 道题 · ' + new Date().toLocaleDateString('zh-CN', {timeZone:'Asia/Shanghai'}) + '\n\n';
  const questionLayout = layout === 'answer-key' ? 'exercise' : layout;
  document += questions.map((question, index) => exportQuestionMarkdown(question, index + 1, questionLayout)).join('---\n\n');
  if (layout === 'answer-key') {
    document += '\n## 答案与解析\n\n' + questions.map((question, index) =>
      '### ' + (index + 1) + '. ' + (types[question.question_type] || question.question_type) + '\n\n' +
      exportAnswerMarkdown(question)).join('');
  }
  return document;
}

function exportPaper() {
  const questions = questionExport.details;
  let body = '<div class="question-export-preview-paper"><header class="paper-cover">' +
    '<div class="paper-brand">知无不言 · 个人学习助手</div><h1>' + esc(exportDisplayTitle()) + '</h1><div class="paper-meta">' +
    questions.length + ' 道题 · ' + esc(new Date().toLocaleDateString('zh-CN', {timeZone:'Asia/Shanghai'})) + '</div>';
  if (questionExport.layout !== 'study-notes') body += '<div class="paper-fill"><span>姓名</span><i></i><span>日期</span><i></i></div>';
  body += '</header><div class="question-export-preview-items">';
  if (questionExport.layout === 'answer-key') {
    body += questions.map((question, index) => exportQuestionHtml(question, index + 1, 'exercise')).join('');
    body += '<section class="question-export-key"><h2>答案与解析</h2>' +
      questions.map((question, index) => '<article><h3>' + (index + 1) + '. ' +
        esc(types[question.question_type] || question.question_type) + '</h3>' +
        exportAnswerHtml(question) + (exportKnowledgePoints(question).length ? '<p class="question-export-key-meta">知识点 · ' +
          esc(exportKnowledgePoints(question).join('、')) + '</p>' : '') + '</article>').join('') + '</section>';
  } else {
    body += questions.map((question, index) => exportQuestionHtml(question, index + 1, questionExport.layout)).join('');
  }
  return body + '</div></div>';
}

function exportDownloadName(extension) {
  return (exportDisplayTitle().replace(/[<>:"/\\|?*\u0000-\u001f]/g, '-').replace(/\s+/g, ' ').trim() || '题目导出') + '.' + extension;
}

function saveQuestionExport(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function pdfRequest(session, preview) {
  return JSON.stringify({
    course_id: session.scope.course,
    questions: session.details.map(({source, id}) => ({source, id})),
    title: exportDisplayTitle(),
    layout: session.layout,
    ...session.pdfOptions,
    preview
  });
}

async function refreshPdfPreview() {
  const session = questionExport;
  if (!session?.preview || session.format !== 'pdf') return;
  session.pdfRequest?.abort();
  const request = new AbortController();
  session.pdfRequest = request;
  session.pdfDocument = null;
  session.pdfError = '';
  renderPdfPage();
  try {
    const result = await api('/question-export/pdf', {
      method: 'POST', body: pdfRequest(session, true), signal: request.signal
    });
    if (questionExport !== session || session.pdfRequest !== request || !sameView(session.scope)) return;
    session.pdfDocument = result;
  } catch (error) {
    if (questionExport !== session || session.pdfRequest !== request || !sameView(session.scope)) return;
    session.pdfError = error.message;
  }
  if (session.preview && session.format === 'pdf') renderPdfPage();
}

function renderPdfWorkspace() {
  const printing = questionExport.destination === 'print';
  const select = (name, label, options) => '<label>' + label + '<select data-pdf-option="' + name + '">' +
    options.map(([value, title]) => '<option value="' + value + '"' +
      (String(questionExport.pdfOptions[name]) === String(value) ? ' selected' : '') + '>' + title + '</option>').join('') +
    '</select></label>';
  return '<div class="question-export-steps"><span>选择题目</span><span class="is-current">预览与导出</span></div>' +
    '<div class="question-export-pdf"><section class="question-export-sheet-pane" aria-label="纸张预览">' +
    '<div id="question-export-sheet"></div><div class="question-export-pdf-paging" id="question-export-pdf-paging"></div></section>' +
    '<aside class="question-export-settings"><div class="question-export-formats" role="group" aria-label="输出方式">' +
    '<button type="button" data-export-action="pdf-destination" data-destination="download" aria-pressed="' + !printing + '">保存 PDF</button>' +
    '<button type="button" data-export-action="pdf-destination" data-destination="print" aria-pressed="' + printing + '">打印</button></div>' +
    '<h3>页面设置</h3><div class="question-export-fields">' +
    select('paper', '纸张', [['a3','A3'],['a4','A4'],['a5','A5'],['b4','B4（ISO）'],['b5','B5（ISO）'],['letter','Letter']]) +
    select('orientation', '方向', [['portrait','纵向'],['landscape','横向']]) +
    select('margins', '页边距', [['normal','普通 · 18 mm'],['narrow','窄 · 12 mm'],['wide','宽 · 25 mm']]) +
    select('font_size', '正文字号', [9,10,11,12,13,14,15,16,17,18].map(size => [size,size + ' pt'])) + '</div>' +
    '<label class="question-export-check"><input type="checkbox" data-pdf-option="page_numbers"' +
    (questionExport.pdfOptions.page_numbers ? ' checked' : '') + '>显示页码</label>' +
    '</aside></div>' +
    '<div class="question-export-footer"><button type="button" class="btn quiet" data-export-action="back">← 返回选题</button>' +
    '<button type="button" class="btn quiet" data-export-action="format" data-format="markdown">切换到 Markdown</button>' +
    '<button type="button" class="btn" data-pdf-output data-export-action="' +
    (printing ? 'print">打开打印窗口' : 'download-pdf">下载 PDF') + '</button></div>';
}

function pdfSheet(documentData, index) {
  const sheet = document.createElement('div');
  sheet.className = 'question-export-sheet';
  sheet.style.setProperty('--sheet-width', documentData.width + 'pt');
  sheet.style.setProperty('--sheet-height', documentData.height + 'pt');
  for (const line of documentData.pages[index]) {
    const row = document.createElement('span');
    row.className = 'paper-line ' + line.kind;
    row.style.left = line.x + 'pt';
    row.style.top = (line.y - (line.size || 0) * .89) + 'pt';
    if (line.kind === 'rule') row.style.width = (line.end - line.x) + 'pt';
    else {
      row.style.fontSize = line.size + 'pt';
      row.textContent = line.text;
    }
    sheet.append(row);
  }
  return sheet;
}

function renderPdfPage() {
  const panel = $('#question-export-sheet');
  const paging = $('#question-export-pdf-paging');
  const output = $('[data-pdf-output]');
  if (!panel || !paging || !output) return;
  const session = questionExport;
  const preview = session.pdfDocument;
  output.disabled = !preview || session.savingPdf;
  if (!preview) {
    panel.innerHTML = session.pdfError ?
      '<p role="alert">' + esc(session.pdfError) + '</p><button class="btn secondary" data-export-action="refresh-pdf">重新生成预览</button>' :
      '<p role="status">正在排版…</p>';
    paging.replaceChildren();
    return;
  }
  const count = preview.pages.length;
  session.paperPage = Math.min(count, Math.max(1, session.paperPage));
  const sheet = pdfSheet(preview, session.paperPage - 1);
  panel.replaceChildren(sheet);
  const resize = () => {
    const available = panel.clientWidth - 32;
    sheet.style.zoom = Math.min(.85, Math.max(.1, available / (preview.width * 4 / 3)));
  };
  resize();
  const observer = new ResizeObserver(() => {
    if (!sheet.isConnected) observer.disconnect();
    else resize();
  });
  session.paperObserver?.disconnect();
  session.paperObserver = observer;
  observer.observe(panel);
  paging.innerHTML = '<button class="btn quiet" data-export-action="paper-page" data-offset="-1"' +
    (session.paperPage === 1 ? ' disabled' : '') + '>上一页</button><span>' + session.paperPage + ' / ' + count +
    '</span><button class="btn quiet" data-export-action="paper-page" data-offset="1"' +
    (session.paperPage === count ? ' disabled' : '') + '>下一页</button>';
}

async function downloadQuestionPdf() {
  const session = questionExport;
  if (!session.pdfDocument || session.savingPdf) return;
  session.savingPdf = true;
  const filename = exportDownloadName('pdf');
  $('[data-pdf-output]').disabled = true;
  try {
    const blob = await api('/question-export/pdf', {
      method: 'POST', body: pdfRequest(session, false), responseType: 'blob'
    });
    if (questionExport === session && sameView(session.scope)) saveQuestionExport(blob, filename);
  } catch (error) {
    if (questionExport === session) toast(error.message);
  } finally {
    session.savingPdf = false;
    if (questionExport === session && session.preview && session.format === 'pdf') {
      $('[data-pdf-output]').disabled = !session.pdfDocument;
    }
  }
}

function printQuestionExport() {
  const session = questionExport;
  const documentData = session.pdfDocument;
  if (!documentData) return;
  $('.question-export-print')?.remove();
  const print = document.createElement('div');
  const {paper, orientation} = session.pdfOptions;
  print.className = 'question-export-print print-' + paper + '-' + orientation;
  documentData.pages.forEach((_, index) => print.append(pdfSheet(documentData, index)));
  document.body.append(print);
  const restore = () => print.remove();
  window.addEventListener('afterprint', restore, {once:true});
  try {
    window.print();
  } catch (error) {
    window.removeEventListener('afterprint', restore);
    restore();
    toast(error.message);
  }
}

async function prepareQuestionExport() {
  if (!questionExport || !questionExport.selected.size || questionExport.busy) return;
  const includeAnswers = questionExport.layout !== 'exercise';
  const questions = questionExport.candidates.filter(question => questionExport.selected.has(exportKey(question)))
    .map(question => ({source: question.source, id: question.id}));
  const scope = questionExport.scope;
  const session = questionExport;
  questionExport.busy = true;
  questionExport.error = '';
  renderQuestionExport();
  try {
    const items = [];
    const batchSize = 250;
    const batchCount = Math.ceil(questions.length / batchSize);
    for (let start = 0; start < questions.length; start += batchSize) {
      questionExport.loadingLabel = '正在准备题目内容 ' + (Math.floor(start / batchSize) + 1) + ' / ' + batchCount;
      renderQuestionExport();
      const response = await api('/question-export', {
        method: 'POST',
        body: JSON.stringify({
          course_id: state.course.id,
          questions: questions.slice(start, start + batchSize),
          include_answers: includeAnswers
        })
      });
      if (!sameView(scope) || questionExport !== session) return;
      items.push(...response.items);
    }
    const byKey = new Map(questionExport.candidates.map(question => [exportKey(question), question]));
    questionExport.details = items.map(question => ({...byKey.get(exportKey(question)), ...question}));
    questionExport.preview = true;
    questionExport.pdfDocument = null;
    questionExport.busy = false;
    questionExport.loadingLabel = '';
    renderQuestionExport();
    if (questionExport.pdfOptions && questionExport.format === 'pdf') void refreshPdfPreview();
  } catch (error) {
    if (!sameView(scope) || questionExport !== session) return;
    questionExport.busy = false;
    questionExport.loadingLabel = '';
    renderQuestionExport();
    toast(error.message);
  }
}

function renderQuestionExportPreview() {
  if (questionExport.format !== 'markdown') return renderPdfWorkspace();
  const showSource = questionExport.showSource;
  const content = showSource ? '<pre class="question-export-markdown">' + esc(exportMarkdownDocument()) + '</pre>' : exportPaper();
  return '<div class="question-export-steps"><span>选择题目</span><span class="is-current">预览与导出</span></div>' +
    '<div class="question-export-preview-toolbar"><div><strong>' + questionExport.details.length + ' 道题</strong><span>' +
    esc(questionExport.layout === 'exercise' ? '练习卷' : questionExport.layout === 'answer-key' ? '练习卷＋答案解析' : '复习讲义') +
    ' · Markdown</span></div><button type="button" class="btn secondary" data-export-action="format" data-format="pdf">切换到 PDF</button>' +
    '<button type="button" class="btn quiet" data-export-action="markdown-view">' +
    (showSource ? '查看排版' : '查看原文') + '</button></div>' +
    '<div class="question-export-preview-content">' + content + '</div><div class="question-export-footer">' +
    '<button type="button" class="btn quiet" data-export-action="back">← 返回修改</button><span></span>' +
    '<button type="button" class="btn" data-export-action="download-markdown">下载 Markdown ↓</button></div>';
}

function closeQuestionExport() {
  $('.question-export-print')?.remove();
  questionExport?.pdfRequest?.abort();
  questionExport?.paperObserver?.disconnect();
  questionExport = null;
  const dialog = $('#modal');
  dialog.removeAttribute('aria-labelledby');
  dialog.close();
  dialog.classList.remove('question-export-dialog');
}

function updateExportSelectionSummary() {
  const summary = $('.question-export-selection-summary');
  const list = $('.question-export-list');
  if (!summary || !list || !questionExport) return;
  const total = questionExport.candidates.length;
  const selected = questionExport.selected.size;
  summary.innerHTML = '<span>已选 <strong>' + selected + '</strong> / ' + total + ' 题</span>' +
    '<button type="button" class="btn quiet" data-export-action="toggle-all">' +
    (total && selected === total ? '取消全选' : '全选全部 ' + total + ' 题') + '</button>';
  const preview = $('[data-export-action="preview"]');
  if (preview) preview.disabled = selected === 0;
}

document.addEventListener('close', event => {
  if (event.target?.id === 'modal' && questionExport) {
    $('.question-export-print')?.remove();
    questionExport.pdfRequest?.abort();
    questionExport.paperObserver?.disconnect();
    questionExport = null;
    event.target.removeAttribute('aria-labelledby');
    event.target.classList.remove('question-export-dialog');
  }
}, true);

document.addEventListener('click', event => {
  const button = event.target.closest('[data-export-context], [data-export-action]');
  if (!button) return;
  if (button.dataset.exportContext) {
    void startQuestionExport(button.dataset.exportContext, button.dataset.exportId);
    return;
  }
  const action = button.dataset.exportAction;
  if (action === 'close') closeQuestionExport();
  if (!questionExport) return;
  if (action === 'toggle-all') {
    if (questionExport.selected.size === questionExport.candidates.length) questionExport.selected.clear();
    else questionExport.selected = new Set(questionExport.candidates.map(exportKey));
    for (const checkbox of document.querySelectorAll('[data-export-action="toggle-question"]')) {
      checkbox.checked = questionExport.selected.has(checkbox.dataset.exportKey);
    }
    updateExportSelectionSummary();
    $('[data-export-action="toggle-all"]')?.focus();
  }
  if (action === 'page') {
    questionExport.page = Number(button.dataset.page);
    renderQuestionExport();
  }
  if (action === 'layout') {
    questionExport.layout = button.dataset.layout;
    renderQuestionExport();
  }
  if (action === 'format') {
    questionExport.format = button.dataset.format;
    renderQuestionExport();
    if (questionExport.preview && questionExport.format === 'pdf' && !questionExport.pdfDocument) void refreshPdfPreview();
  }
  if (action === 'markdown-view') {
    questionExport.showSource = !questionExport.showSource;
    renderQuestionExport();
  }
  if (action === 'preview') void prepareQuestionExport();
  if (action === 'retry') {
    questionExport.error = '';
    if (questionExport.candidates.length) void prepareQuestionExport();
    else void startQuestionExport(questionExport.context.kind, questionExport.context.id);
  }
  if (action === 'back') {
    questionExport.preview = false;
    renderQuestionExport();
  }
  if (action === 'pdf-destination') {
    questionExport.destination = button.dataset.destination;
    renderQuestionExport();
  }
  if (action === 'paper-page') {
    questionExport.paperPage += Number(button.dataset.offset);
    renderPdfPage();
  }
  if (action === 'refresh-pdf') void refreshPdfPreview();
  if (action === 'download-pdf') void downloadQuestionPdf();
  if (action === 'print') printQuestionExport();
  if (action === 'download-markdown') {
    saveQuestionExport(new Blob([exportMarkdownDocument()], {type: 'text/markdown;charset=utf-8'}), exportDownloadName('md'));
    toast('Markdown 文件已生成');
  }
});

document.addEventListener('change', event => {
  const option = event.target?.dataset?.pdfOption;
  if (option && questionExport?.preview) {
    const input = event.target;
    questionExport.pdfOptions[option] = input.type === 'checkbox' ? input.checked :
      option === 'font_size' ? Number(input.value) : input.value;
    questionExport.paperPage = 1;
    void refreshPdfPreview();
    return;
  }
  const checkbox = event.target?.closest?.('[data-export-action="toggle-question"]');
  if (!checkbox || !questionExport) return;
  if (checkbox.checked) questionExport.selected.add(checkbox.dataset.exportKey);
  else questionExport.selected.delete(checkbox.dataset.exportKey);
  updateExportSelectionSummary();
});
