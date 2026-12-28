/* ==========================================================================
   JBF HPPT 运行时
   能力：翻页 / 主题切换 / 卡片聚焦 / 表格行高亮 / 图片灯箱 / 折叠 /
        目录跳转 / 全屏 / 触摸滑动 / 进度与页码
   ========================================================================== */
(function () {
  'use strict';

  var deck = document.querySelector('.deck');
  if (!deck) return;

  var slides = Array.prototype.slice.call(deck.querySelectorAll('.slide'));
  if (!slides.length) return;

  var root = document.documentElement;
  var idx = 0;

  /* ---------------------------------------------------- 元素引用（可能缺省） */
  var progress = document.querySelector('.progress');
  var counter = document.querySelector('.counter');
  var dotsBox = document.querySelector('.dots');
  var prevBtn = document.querySelector('[data-nav="prev"]');
  var nextBtn = document.querySelector('[data-nav="next"]');
  var themeBtn = document.querySelector('.theme-btn');
  var outlineBtn = document.querySelector('.outline-btn');
  var outline = document.querySelector('.outline');
  var outlineList = outline ? outline.querySelector('ol') : null;
  var lightbox = document.querySelector('.lightbox');
  var lightboxImg = lightbox ? lightbox.querySelector('img') : null;
  var hint = document.querySelector('.hint');

  /* ------------------------------------------------------------ 翻页 */
  function clamp(n) { return Math.max(0, Math.min(slides.length - 1, n)); }

  function show(n, dir) {
    n = clamp(n);
    if (n === idx && slides[idx].classList.contains('on')) { updateChrome(); return; }
    var forward = dir === undefined ? n > idx : dir > 0;

    slides.forEach(function (s, i) {
      s.classList.toggle('on', i === n);
      s.classList.toggle('from-top', i === n && !forward);
      // 离开的页回到初始态，避免下次进入时残留位移动画
      if (i !== n) s.classList.remove('spotlight');
      s.scrollTop = 0;
    });

    // 清理上一页的聚焦态
    slides.forEach(function (s) {
      s.querySelectorAll('.active').forEach(function (el) { el.classList.remove('active'); });
    });

    idx = n;
    updateChrome();
    if (history.replaceState) history.replaceState(null, '', '#' + (idx + 1));

    // 播放中翻页 → 新页继续演播
    if (apRunning) playSlide(n);
  }

  function updateChrome() {
    if (progress) progress.style.width = ((idx + 1) / slides.length * 100) + '%';
    if (counter) counter.textContent = (idx + 1) + ' / ' + slides.length;
    if (dotsBox) {
      Array.prototype.forEach.call(dotsBox.children, function (d, i) {
        d.classList.toggle('on', i === idx);
        d.classList.toggle('done', i < idx);
      });
    }
    if (prevBtn) prevBtn.disabled = idx === 0;
    if (nextBtn) nextBtn.disabled = idx === slides.length - 1;
    if (outlineList) {
      Array.prototype.forEach.call(outlineList.children, function (li, i) {
        li.classList.toggle('on', i === idx);
      });
    }
  }

  /* ------------------------------------------------------ 导航 UI 生成 */
  if (dotsBox) {
    slides.forEach(function (s, i) {
      var d = document.createElement('i');
      d.setAttribute('role', 'button');
      d.setAttribute('aria-label', '第 ' + (i + 1) + ' 页');
      d.addEventListener('click', function (e) { e.stopPropagation(); show(i); });
      dotsBox.appendChild(d);
    });
  }

  if (outlineList) {
    slides.forEach(function (s, i) {
      var li = document.createElement('li');
      var t = s.getAttribute('data-title') || ('第 ' + (i + 1) + ' 页');
      li.innerHTML = '<b>' + String(i + 1).padStart(2, '0') + '</b><span></span>';
      li.querySelector('span').textContent = t;
      li.addEventListener('click', function () { show(i); closeOutline(); });
      outlineList.appendChild(li);
    });
  }

  if (prevBtn) prevBtn.addEventListener('click', function () { show(idx - 1); });
  if (nextBtn) nextBtn.addEventListener('click', function () { show(idx + 1); });

  /* ------------------------------------------------------------ 主题 */
  var THEME_KEY = 'jbf-hppt-theme';

  function setTheme(t) {
    root.dataset.theme = t;
    if (themeBtn) themeBtn.textContent = t === 'dark' ? '☀' : '☾';
    if (themeBtn) themeBtn.setAttribute('aria-label', t === 'dark' ? '切换到明亮主题' : '切换到黑暗主题');
    try { localStorage.setItem(THEME_KEY, t); } catch (e) {}
  }

  function toggleTheme() {
    setTheme(root.dataset.theme === 'dark' ? 'light' : 'dark');
  }

  if (themeBtn) {
    setTheme(root.dataset.theme || 'dark');
    themeBtn.addEventListener('click', function (e) { e.stopPropagation(); toggleTheme(); });
  }

  /* --------------------------------------------------- 目录面板 */
  function openOutline() {
    if (!outline) return;
    outline.classList.add('open');
  }
  function closeOutline() {
    if (outline) outline.classList.remove('open');
  }
  if (outlineBtn) outlineBtn.addEventListener('click', function (e) {
    e.stopPropagation();
    outline && outline.classList.contains('open') ? closeOutline() : openOutline();
  });
  if (outline) outline.addEventListener('click', function (e) {
    if (e.target === outline) closeOutline();
  });

  /* ------------------------------------------------------------ 灯箱 */
  function openLightbox(src) {
    if (!lightbox) return;
    lightboxImg.src = src;
    lightbox.classList.add('open');
  }
  function closeLightbox() {
    if (!lightbox) return;
    lightbox.classList.remove('open');
    lightboxImg.removeAttribute('src');
  }
  if (lightbox) lightbox.addEventListener('click', closeLightbox);

  /* ------------------------------------------- 点击交互（事件委托） */
  deck.addEventListener('click', function (e) {
    var t = e.target;

    // 图片 → 灯箱
    if (t.tagName === 'IMG' && t.closest('figure')) {
      openLightbox(t.src);
      return;
    }

    // 可聚焦卡片（条目 / 指标）
    var focusable = t.closest('.item, .metric');
    if (focusable) {
      var slide = focusable.closest('.slide');
      var was = focusable.classList.contains('active');
      slide.querySelectorAll('.active').forEach(function (el) { el.classList.remove('active'); });
      slide.classList.remove('spotlight');
      if (!was) {
        focusable.classList.add('active');
        slide.classList.add('spotlight');
      }
      return;
    }

    // 目录条目跳转
    var tocEntry = t.closest('.toc-entry');
    if (tocEntry) {
      var goto = tocEntry.getAttribute('data-goto');
      if (goto !== null) show(parseInt(goto, 10));
      return;
    }

    // 表格行高亮
    var row = t.closest('tbody tr');
    if (row) {
      var tb = row.closest('tbody');
      var on = row.classList.contains('active');
      tb.querySelectorAll('tr').forEach(function (r) { r.classList.remove('active'); });
      if (!on) row.classList.add('active');
      return;
    }

    // 折叠展开
    var fold = t.closest('.fold-more');
    if (fold) {
      var target = fold.parentElement;
      var opened = target.classList.toggle('fold-open');
      fold.textContent = opened ? '收起 ▲' : fold.getAttribute('data-label') || '展开更多 ▼';
      return;
    }

    // 其余交互控件不触发翻页
    if (t.closest('button, a, .nav, .outline, .lightbox, .theme-btn, .outline-btn')) return;

    // 空白区翻页：左 32% 上一页，其余下一页
    if (e.clientX < window.innerWidth * 0.32) show(idx - 1, -1);
    else show(idx + 1, 1);
  });

  /* ------------------------------------------------------------ 键盘 */
  document.addEventListener('keydown', function (e) {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    var k = e.key;

    if (k === 'ArrowRight' || k === 'ArrowDown' || k === ' ' || k === 'PageDown') {
      show(idx + 1, 1); e.preventDefault();
    } else if (k === 'ArrowLeft' || k === 'ArrowUp' || k === 'PageUp') {
      show(idx - 1, -1); e.preventDefault();
    } else if (k === 'Home') { show(0, -1); }
    else if (k === 'End') { show(slides.length - 1, 1); }
    else if (k === 'Escape') { closeOutline(); closeLightbox(); }
    else if (k === 't' || k === 'T') { toggleTheme(); }
    else if (k === 'o' || k === 'O') {
      outline && outline.classList.contains('open') ? closeOutline() : openOutline();
    } else if (k === 'f' || k === 'F') {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (root.requestFullscreen) root.requestFullscreen();
    } else if (k === 'p' || k === 'P') {
      toggleAutoplay();
    }
  });

  /* ---------------------------------------------------------- 触摸滑动 */
  var tx = 0, ty = 0;
  document.addEventListener('touchstart', function (e) {
    if (e.touches.length !== 1) return;
    tx = e.touches[0].clientX; ty = e.touches[0].clientY;
  }, { passive: true });

  document.addEventListener('touchend', function (e) {
    if (e.changedTouches.length !== 1) return;
    var dx = e.changedTouches[0].clientX - tx;
    var dy = e.changedTouches[0].clientY - ty;
    if (Math.abs(dx) < 56 || Math.abs(dx) < Math.abs(dy)) return;
    dx < 0 ? show(idx + 1, 1) : show(idx - 1, -1);
  }, { passive: true });

  /* ------------------------------------------------------------ 自动播放 */
  var AP = window.__AUTOPLAY__ || null;
  var playBtn = document.querySelector('[data-nav="play"]');
  var apRunning = false;
  var apToken = 0;
  var apTimer = null;

  /** 收集一页里需要逐个出场的元素（与 render.describe_steps 规则保持一致） */
  function collectSteps(slide) {
    var out = [];
    Array.prototype.forEach.call(slide.children, function (ch) {
      if (ch.matches('.grid, .foldable, .steps, .toc-list')) {
        Array.prototype.forEach.call(ch.children, function (sub) {
          if (!sub.classList.contains('extra')) out.push(sub);
        });
      } else {
        out.push(ch);
      }
    });
    return out;
  }

  function apWait(ms, token) {
    return new Promise(function (resolve) {
      apTimer = setTimeout(function () { resolve(token === apToken); }, ms);
    });
  }

  /** 播放某一页：按配置顺序逐个显示；focus 模式下改为轮流聚焦 */
  function playSlide(n) {
    var token = ++apToken;
    var slide = slides[n];
    if (!slide) return;

    var steps = collectSteps(slide);
    slide.classList.add('steps-mode');
    steps.forEach(function (el) {
      el.setAttribute('data-step', '');
      el.classList.remove('shown', 'step-current', 'active');
    });

    var cfg = (AP && AP.slides && AP.slides[String(n + 1)]) || {};
    if (Array.isArray(cfg)) cfg = { durations: cfg };

    var order = (cfg.order && cfg.order.length)
      ? cfg.order
      : steps.map(function (_, i) { return i; });
    var durations = cfg.durations || [];
    var dflt = (AP && AP.defaultDuration) || 2;
    var slideDelay = (AP && AP.slideDelay != null) ? AP.slideDelay : 1.5;

    // focus: true → 自动取本页所有卡片；也可用数组显式指定步骤序号
    var focus = null;
    if (cfg.focus === true) {
      focus = [];
      steps.forEach(function (el, i) {
        if (el.matches('.item, .metric')) focus.push(i);
      });
    } else if (Array.isArray(cfg.focus)) {
      focus = cfg.focus.slice();
    }

    function wait(d) {
      return apWait(((d == null ? dflt : d)) * 1000, token);
    }

    function finish() {
      wait(slideDelay).then(function (ok) {
        if (!ok) return;
        if (n + 1 < slides.length) show(n + 1, 1);
        else stopAutoplay();
      });
    }

    // 逐个出现：seq 是要出现的步骤序号；durFn(k) 给出第 k 步的时长
    function runPlain(seq, k, durFn, done) {
      if (token !== apToken) return;
      if (k >= seq.length) { done(); return; }
      var el = steps[seq[k]];
      steps.forEach(function (e) { e.classList.remove('step-current'); });
      if (el) {
        el.classList.add('shown');
        // 只有卡片类元素才有"当前步"描边；页头/表格/图片只淡入，避免大框突兀
        if (el.matches('.item, .metric, .step, .toc-entry')) {
          el.classList.add('step-current');
        }
      }
      wait(durFn(k)).then(function (ok) {
        if (ok) runPlain(seq, k + 1, durFn, done);
      });
    }

    // 轮流聚焦：卡片一开始就全部在场，再依次高亮当前项
    function runFocus(seq, k) {
      if (token !== apToken) return;
      if (k >= seq.length) {
        steps.forEach(function (e) { e.classList.remove('active'); });
        slide.classList.remove('spotlight');
        finish();
        return;
      }
      steps.forEach(function (e) { e.classList.remove('step-current', 'active'); });
      var el = steps[seq[k]];
      if (el) {
        el.classList.add('step-current', 'active');
        slide.classList.add('spotlight');
      }
      wait(durations[k] != null ? durations[k] : dflt).then(function (ok) {
        if (ok) runFocus(seq, k + 1);
      });
    }

    if (focus && focus.length) {
      var focusSet = {};
      focus.forEach(function (i) { focusSet[i] = true; });
      var regular = order.filter(function (i) { return !focusSet[i]; });
      runPlain(regular, 0, function () { return dflt; }, function () {
        // 卡片一次性全部到场，然后进入轮流聚焦
        focus.forEach(function (i) { if (steps[i]) steps[i].classList.add('shown'); });
        runFocus(focus, 0);
      });
    } else {
      runPlain(order, 0, function (k) {
        return durations[k] != null ? durations[k] : dflt;
      }, finish);
    }
  }

  function startAutoplay() {
    if (!AP || !AP.enabled) return;
    apRunning = true;
    if (playBtn) {
      playBtn.textContent = '⏸';
      playBtn.classList.add('playing');
      playBtn.setAttribute('aria-label', '暂停播放');
    }
    playSlide(idx);
  }

  function stopAutoplay() {
    apRunning = false;
    apToken++;
    clearTimeout(apTimer);
    Array.prototype.forEach.call(
      document.querySelectorAll('.slide.steps-mode'),
      function (s) { s.classList.remove('steps-mode'); });
    if (playBtn) {
      playBtn.textContent = '▶';
      playBtn.classList.remove('playing');
      playBtn.setAttribute('aria-label', '自动播放');
    }
  }

  function toggleAutoplay() {
    apRunning ? stopAutoplay() : startAutoplay();
  }

  if (playBtn) {
    if (!AP || !AP.enabled) {
      playBtn.style.display = 'none';
    } else {
      playBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        toggleAutoplay();
      });
    }
  }

  /* ------------------------------------------------------ 初始态与提示 */
  var initial = parseInt(String(location.hash).replace('#', ''), 10);
  show(isNaN(initial) ? 0 : initial - 1);

  // 自动开始：打开页面就自动轮播，无需点播放
  if (AP && AP.enabled && AP.autoStart) {
    setTimeout(function () {
      if (!apRunning) startAutoplay();
    }, ((AP.autoStartDelay != null) ? AP.autoStartDelay : 0.8) * 1000);
  }

  window.addEventListener('hashchange', function () {
    var n = parseInt(String(location.hash).replace('#', ''), 10);
    if (!isNaN(n) && n - 1 !== idx) show(n - 1);
  });

  if (hint) {
    setTimeout(function () { hint.classList.add('show'); }, 500);
    setTimeout(function () { hint.classList.remove('show'); }, 5200);
  }

  window.addEventListener('resize', updateChrome);
})();
