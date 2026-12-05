'use strict';

globalThis.studyMath = {
  render(source, displayMode = false) {
    if (!globalThis.katex || !source.trim() || source.length > 2000) return '';
    try {
      const formula = katex.renderToString(source, {
        output: 'mathml',
        displayMode,
        trust: false,
        throwOnError: true,
        maxSize: 16,
        maxExpand: 200,
        strict: 'ignore',
      });
      return displayMode ? '<div class="math-block">' + formula + '</div>' :
        '<span class="math-inline">' + formula + '</span>';
    } catch {
      return '';
    }
  },
};
