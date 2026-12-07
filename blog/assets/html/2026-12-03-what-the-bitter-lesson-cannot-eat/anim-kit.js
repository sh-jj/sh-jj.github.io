/* Step engine shared by the Section 3 animations.

   StepAnim({
     durations:   [ms per step],
     titles:      [step titles, used for the segment labels],
     pill:        [[text, 'ok' | 'err' | ''] per step]   (optional, drives #pill)
     apply:       function (step, api) {}   final state of a step, always called
     choreograph: function (step, api) {}   extra timed effects when a step plays forward
   })

   The root element gets cumulative classes ge0..geN ("reached step N") plus atN for the
   current step, so every step is a declarative CSS state and can be jumped to directly. */
window.StepAnim = function (cfg) {
  var root = document.getElementById('w');
  var DUR = cfg.durations, TITLES = cfg.titles, N = DUR.length;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var cur = -1;           // -1 = blank stage before the first step
  var wantPlay = !reduce; // the reader's intent
  var inView = false;
  var timer = null;
  var fx = [];

  var $ = function (id) { return document.getElementById(id); };
  var heads = [].slice.call($('heads').children);
  var segs = [];
  for (var i = 0; i < N; i++) {
    var li = document.createElement('li');
    var b = document.createElement('button');
    b.type = 'button'; b.className = 'seg';
    b.setAttribute('aria-label', 'Step ' + (i + 1) + ': ' + TITLES[i]);
    b.style.setProperty('--d', DUR[i] + 'ms');
    b.appendChild(document.createElement('i'));
    (function (n) { b.addEventListener('click', function () { manual(n); }); })(i);
    li.appendChild(b); $('segs').appendChild(li); segs.push(b);
  }

  function active() { return wantPlay && inView && !document.hidden; }

  function later(fn, ms) { fx.push(setTimeout(fn, ms)); }
  function clearFx() {
    fx.forEach(clearTimeout); fx = [];
    [].slice.call(root.querySelectorAll('.fly')).forEach(function (n) { n.remove(); });
  }

  function setPill(text, cls) {
    var p = $('pill'); if (!p) return;
    p.textContent = text; p.className = 'pill' + (cls ? ' ' + cls : '');
  }

  // A small record travelling from one element to another.
  // aim: undefined = top-left area of the target, 'center' = its centre.
  function fly(from, to, color, aim) {
    if (reduce || !from || !to || !from.animate) return;
    var R = root.getBoundingClientRect(), a = from.getBoundingClientRect(), t = to.getBoundingClientRect();
    if (!a.width || !t.width) return;
    var x0 = a.left + a.width / 2 - R.left, y0 = a.top + a.height / 2 - R.top;
    var x1, y1;
    if (aim === 'center') { x1 = t.left + t.width / 2 - R.left; y1 = t.top + t.height / 2 - R.top; }
    else { x1 = t.left + Math.min(t.width / 2, 44) - R.left; y1 = t.top + 14 - R.top; }
    var o = document.createElement('div'); o.className = 'fly'; o.style.setProperty('--c', color);
    var d = document.createElement('i'); o.appendChild(d); root.appendChild(o);
    var D = 720;
    o.animate([{ transform: 'translateX(' + x0 + 'px)' }, { transform: 'translateX(' + x1 + 'px)' }],
              { duration: D, easing: 'cubic-bezier(.3,.1,.3,1)', fill: 'both' });
    d.animate([{ transform: 'translateY(' + y0 + 'px)', opacity: 0 }, { opacity: 1, offset: 0.15 },
               { opacity: 1, offset: 0.85 }, { transform: 'translateY(' + y1 + 'px)', opacity: 0 }],
              { duration: D, easing: 'cubic-bezier(.6,0,.85,.5)', fill: 'both' })
      .onfinish = function () { o.remove(); };
  }

  var api = { root: root, $: $, later: later, fly: fly, setPill: setPill, reduce: reduce };

  function render(n, smooth) {
    clearFx();
    cur = n;
    var cls = ['w'];
    for (var k = 0; k <= n; k++) cls.push('ge' + k);
    if (n >= 0) cls.push('at' + n);
    if (!smooth) cls.push('jump');
    if (reduce) cls.push('reduce');
    if (wantPlay) cls.push('want-play');
    if (active()) cls.push('playing');
    root.className = cls.join(' ');
    if (!smooth) {
      void root.offsetWidth;
      requestAnimationFrame(function () { requestAnimationFrame(function () { root.classList.remove('jump'); }); });
    }
    var shown = Math.max(n, 0);
    heads.forEach(function (h, k) {
      h.classList.toggle('on', k === shown);
      h.setAttribute('aria-hidden', k === shown ? 'false' : 'true');
    });
    segs.forEach(function (s, k) {
      s.classList.toggle('done', k < n);
      s.classList.toggle('cur', k === n);
      if (k === n) s.setAttribute('aria-current', 'step'); else s.removeAttribute('aria-current');
    });
    $('num').textContent = '0' + (shown + 1);
    $('count').textContent = (shown + 1) + ' / ' + N;
    if (cfg.pill) setPill(cfg.pill[shown][0], cfg.pill[shown][1]);
    if (cfg.apply) cfg.apply(shown, api);
    if (smooth && cfg.choreograph) cfg.choreograph(n, api);
  }

  function schedule() {
    clearTimeout(timer);
    if (!active() || cur < 0) return;
    timer = setTimeout(advance, DUR[cur]);
  }
  function advance() {
    if (cur >= N - 1) {
      render(-1, false);
      timer = setTimeout(function () { render(0, true); schedule(); }, 500);
    } else {
      render(cur + 1, true); schedule();
    }
  }
  function sync() {
    root.classList.toggle('want-play', wantPlay);
    root.classList.toggle('playing', active());
    $('play').setAttribute('aria-label', wantPlay ? 'Pause animation' : 'Play animation');
    $('heads').setAttribute('aria-live', wantPlay ? 'off' : 'polite');
    clearTimeout(timer);
    if (!active()) return;
    if (cur < 0) { render(0, true); }
    schedule();
  }
  function manual(n) {
    wantPlay = false;
    clearTimeout(timer);
    n = Math.max(0, Math.min(N - 1, n));
    if (n !== cur) render(n, n === cur + 1);
    sync();
  }

  $('play').addEventListener('click', function () {
    wantPlay = !wantPlay;
    if (wantPlay && cur >= 0) { sync(); clearTimeout(timer); advance(); }
    else sync();
  });
  $('prev').addEventListener('click', function () { manual(cur - 1); });
  $('next').addEventListener('click', function () { manual(cur + 1); });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowRight') { manual(cur + 1); e.preventDefault(); }
    else if (e.key === 'ArrowLeft') { manual(cur - 1); e.preventDefault(); }
  });
  document.addEventListener('visibilitychange', sync);

  // Size the host iframe to the content (same-origin embed), so nothing is clipped on narrow screens.
  function fit() {
    try {
      var f = window.frameElement;
      if (f) f.style.height = Math.ceil(root.getBoundingClientRect().height) + 'px';
    } catch (e) { /* cross-origin embed: keep the fixed height */ }
  }
  if (window.ResizeObserver) new ResizeObserver(fit).observe(root);
  window.addEventListener('load', fit);
  fit();

  if (reduce) {
    render(0, false); sync();
  } else if (window.IntersectionObserver) {
    render(-1, false);
    new IntersectionObserver(function (entries) {
      inView = entries[0].isIntersecting;
      sync();
    }, { threshold: 0.35 }).observe(root);
  } else {
    inView = true; render(-1, false); sync();
  }
};
