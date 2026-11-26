/* Illustrative content only. These cards never use or change a learner's records. */
(() => {
  const scenes = [
    {
      course: '数据库系统概论', title: '学习问答', icon: 'chat',
      content: `<div class="demo-example">
        <p class="demo-prompt">学生和课程是什么关系？</p>
        <div class="demo-diagram" role="img" aria-label="学生通过选课与课程形成多对多联系">
          <span>学生</span><i>m</i><b><em>选课</em></b><i>n</i><span>课程</span>
        </div>
      </div>`,
      note: '一个学生能选多门课，一门课也能有多名学生。'
    },
    {
      course: '高等数学', title: '课件整理', icon: 'notebook',
      content: `<div class="demo-example">
        <p class="demo-file">${icon('file')}导数与微分.pdf</p>
        <ul class="demo-topics" aria-label="从课件整理的知识点"><li>导数的定义</li><li>导数的几何意义</li></ul>
      </div>`,
      note: '复习知识点时，还能回看对应的课件片段。'
    },
    {
      course: '大学英语', title: '学习记忆', icon: 'history',
      content: `<div class="demo-example">
        <div class="demo-search">${icon('search')}<span>虚拟语气</span></div>
        <p class="demo-result">${icon('chat')}<span>为什么在<mark>虚拟语气</mark>中说 <i lang="en">If I were you</i>？</span></p>
      </div>`,
      note: '用关键词找回以前的问答，接着上次的讨论追问。'
    },
    {
      course: '大学物理', title: '题库练习', icon: 'assessments',
      content: `<div class="demo-example">
        <p class="demo-prompt">判断：合外力为零时，系统的总动量守恒。</p>
        <div class="demo-answers" aria-label="示例作答：正确"><span class="demo-selected">${icon('check')}正确</span><span>错误</span></div>
      </div>`,
      note: '答对了。合外力为零，总动量的变化率也为零。'
    }
  ];
  const sceneDuration = 6400;
  const stackPositions = {0: 'front', 1: 'next', [scenes.length - 1]: 'back'};

  class StudyDemo extends HTMLElement {
    connectedCallback() {
      this.inView = false;
      this.timer = null;
      this.motion = matchMedia('(prefers-reduced-motion: reduce)');
      this.innerHTML = `<div class="demo-stage">${scenes.map(scene => `
        <div class="demo-layer">
          <article class="demo-sheet">
            <header>${icon(scene.icon)}<strong>${scene.title}</strong></header>
            ${scene.content}
          </article>
          <p class="demo-note">${scene.note}</p>
        </div>`).join('')}</div>
        <select class="demo-picker" aria-label="选择功能示例">${scenes.map((scene, i) => `<option value="${i}">${scene.title} · ${scene.course}</option>`).join('')}</select>`;
      this.layers = [...this.querySelectorAll('.demo-layer')];
      this.picker = this.querySelector('.demo-picker');
      this.picker.addEventListener('change', this.selectScene);
      this.motion.addEventListener('change', this.syncPlayback);
      document.addEventListener('visibilitychange', this.syncPlayback);
      this.observer = new IntersectionObserver(([entry]) => {
        this.inView = entry.isIntersecting;
        this.syncPlayback();
      });
      this.observer.observe(this);
      this.show(0);
    }

    disconnectedCallback() {
      clearTimeout(this.timer);
      this.timer = null;
      this.observer.disconnect();
      this.motion.removeEventListener('change', this.syncPlayback);
      document.removeEventListener('visibilitychange', this.syncPlayback);
      this.picker.removeEventListener('change', this.selectScene);
    }

    selectScene = () => this.show(this.picker.selectedIndex);

    show(index) {
      clearTimeout(this.timer);
      this.timer = null;
      this.remaining = sceneDuration;
      this.index = index;
      this.picker.selectedIndex = index;
      this.layers.forEach((layer, i) => {
        const position = (i - index + scenes.length) % scenes.length;
        layer.dataset.position = stackPositions[position] || 'stored';
        layer.setAttribute('aria-hidden', String(i !== index));
      });
      this.syncPlayback();
    }

    get shouldPlay() {
      return this.isConnected && this.inView && !document.hidden && !this.motion.matches;
    }

    syncPlayback = () => {
      const playing = this.shouldPlay;
      this.toggleAttribute('data-playing', playing);
      if (playing && this.timer === null) {
        this.startedAt = performance.now();
        this.timer = setTimeout(this.advance, this.remaining);
      } else if (!playing && this.timer !== null) {
        clearTimeout(this.timer);
        this.timer = null;
        this.remaining = Math.max(0, this.remaining - (performance.now() - this.startedAt));
      }
    };

    advance = () => {
      this.timer = null;
      this.remaining = 0;
      if (this.shouldPlay) this.show((this.index + 1) % scenes.length);
      else this.syncPlayback();
    };
  }

  customElements.define('study-demo', StudyDemo);
})();
