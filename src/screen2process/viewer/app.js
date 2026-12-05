// screen2process viewer: draws a process.json written by the CLI. No network; DOM nodes built with textContent only.
(function () {
  'use strict';
  var SVGNS = 'http://www.w3.org/2000/svg';
  var $ = function (id) { return document.getElementById(id); };

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function sv(tag, attrs, text) {
    var n = document.createElementNS(SVGNS, tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); }
  function dur(s) {
    s = Math.round(s);
    if (s < 60) return s + 's';
    if (s < 3600) { var m = Math.floor(s / 60), r = s % 60; return r ? m + 'm ' + r + 's' : m + 'm'; }
    var h = Math.floor(s / 3600), mm = Math.round((s % 3600) / 60);
    return mm ? h + 'h ' + mm + 'm' : h + 'h';
  }
  function wrap(text, n, lines) {
    var out = [], cur = '';
    String(text).split(/\s+/).forEach(function (w) {
      var c = cur ? cur + ' ' + w : w;
      if (c.length <= n) { cur = c; return; }
      if (cur) out.push(cur);
      cur = w.length <= n ? w : w.slice(0, n - 1) + '…';
    });
    if (cur) out.push(cur);
    if (out.length > lines) { out = out.slice(0, lines); out[lines - 1] = out[lines - 1].slice(0, n - 1) + '…'; }
    return out;
  }

  function validate(d) {
    if (!d || typeof d !== 'object' || d.tool !== 'screen2process' || !Array.isArray(d.steps) ||
        !d.process || !Array.isArray(d.process.nodes)) {
      throw new Error('This is not a process.json from screen2process. Run screen2process with -f json first.');
    }
    return d;
  }

  function band(d) {
    $('title').textContent = d.finding;
    $('context').textContent = d.context;
    var s = d.summary, figs = $('figs');
    clear(figs);
    [[dur(s.duration), 'recording length'], [String(s.steps), 'steps across ' + s.systems + ' systems'],
     [String(s.handoffs), 'handoffs between apps'], [dur(s.waiting), 'waiting'],
     [Math.round(s.automatable_share * 100) + '%', 'a script could take over']].forEach(function (f) {
      var div = el('div'); div.appendChild(el('dt', '', f[1])); div.appendChild(el('dd', '', f[0])); figs.appendChild(div);
    });
  }

  function notes(d) {
    var out = {}, circled = {};
    d.candidates.filter(function (c) { return c.kind === 'bridge' || c.kind === 'rekey'; }).slice(0, 3)
      .forEach(function (c) { c.steps.forEach(function (i) { circled[i] = true; }); });
    d.transfers.forEach(function (t) {
      if (t.method === 'clipboard') {
        if (!out[t.from_step]) out[t.from_step] = 'to ' + t.to;
        out[t.to_step] = 'from ' + t.from;
      } else out[t.to_step] = 'retyped from ' + t.from;
    });
    return { text: out, circled: circled };
  }

  function sheet(d) {
    var box = $('strips'), nt = notes(d), groups = [], key = null;
    clear(box);
    d.steps.forEach(function (st) {
      var k = st.loop + ':' + st.iteration;
      if (k !== key) { groups.push({ cap: st.loop ? 'Pass ' + st.iteration + ' of ' + d.loops[st.loop - 1].iterations : (d.loops.length ? (d.loops.some(function (lp) { return lp.first_step > st.index; }) ? 'Before the loop' : 'After the loop') : ''), steps: [] }); key = k; }
      groups[groups.length - 1].steps.push(st);
    });
    var rows = [];
    groups.forEach(function (g) { for (var i = 0; i < g.steps.length; i += 10) rows.push({ cap: i ? '' : g.cap, steps: g.steps.slice(i, i + 10) }); });
    rows.forEach(function (r) {
      var reel = el('div', 'reel'); reel.style.setProperty('--n', r.steps.length);
      reel.appendChild(el('span', 'cap', r.cap || ' '));
      var strip = el('div', 'strip'), ol = el('ol', 'frames');
      r.steps.forEach(function (st) {
        var li = el('li', 'frame');
        li.appendChild(el('span', 'edge', String(st.index).padStart(2, '0') + '  ' + st.timecode));
        var pic = el('div', nt.circled[st.index] ? 'pic auto' : 'pic');
        pic.appendChild(el('b', '', st.app)); pic.appendChild(el('span', '', st.label));
        li.appendChild(pic);
        li.appendChild(el('span', 'note', nt.text[st.index] || (st.wait_after ? 'then ' + dur(st.wait_after) + ' wait' : '')));
        ol.appendChild(li);
      });
      strip.appendChild(ol); reel.appendChild(strip); box.appendChild(reel);
    });
  }

  function lanes(d) {
    var p = d.process, dx = p.label_width, w = p.width - dx, names = $('names'), box = $('lanes');
    clear(names); clear(box);
    p.lanes.forEach(function (l) { names.appendChild(el('li', '', l.name)); });
    var svg = sv('svg', { width: w, height: p.height, viewBox: '0 0 ' + w + ' ' + p.height, role: 'img', 'aria-label': 'Swimlane process' });
    var defs = sv('defs'), mk = sv('marker', { id: 'a', viewBox: '0 0 10 10', refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: 'auto' });
    mk.appendChild(sv('path', { d: 'M0 1 L10 5 L0 9 z', fill: 'currentColor' })); defs.appendChild(mk); svg.appendChild(defs);
    svg.style.color = 'var(--ink)';
    p.lanes.forEach(function (l, i) { svg.appendChild(sv('rect', { x: 0, y: l.y, width: w, height: l.h, fill: i % 2 ? 'var(--lane-alt)' : 'var(--paper)' })); });
    p.flows.forEach(function (f) {
      var d0 = 'M' + f.points.map(function (q) { return (q[0] - dx) + ' ' + q[1]; }).join(' L');
      svg.appendChild(sv('path', { d: d0, fill: 'none', stroke: f.back ? 'var(--grease)' : 'var(--ink)', 'stroke-width': f.back ? 2 : 1.4, 'stroke-dasharray': f.back ? '7 5' : 'none', 'marker-end': f.back ? '' : 'url(#a)' }));
    });
    p.nodes.forEach(function (n) {
      var x = n.x - dx, cx = x + n.w / 2, cy = n.y + n.h / 2;
      if (n.kind === 'task') {
        svg.appendChild(sv('rect', { x: x, y: n.y, width: n.w, height: n.h, rx: 8, fill: n.automatable ? 'var(--auto)' : 'var(--task)', stroke: n.automatable ? 'var(--grease)' : 'var(--ink)', 'stroke-width': n.automatable ? 2.5 : 1.4 }));
        var lines = wrap(n.label, 15, 3), t = sv('text', { 'font-size': 13, fill: 'var(--ink)' });
        lines.forEach(function (ln, i) { t.appendChild(sv('tspan', { x: x + 10, y: cy - (lines.length - 1) * 8 + 5 + i * 16 }, ln)); });
        svg.appendChild(t);
        svg.appendChild(sv('text', { x: x + 2, y: n.y + n.h + 16, 'font-size': 13, fill: 'var(--ink-2)' }, String(n.steps[0])));
      } else if (n.kind === 'gateway') {
        var h = n.w / 2;
        svg.appendChild(sv('path', { d: 'M' + cx + ' ' + (cy - h) + ' L' + (cx + h) + ' ' + cy + ' L' + cx + ' ' + (cy + h) + ' L' + (cx - h) + ' ' + cy + ' Z', fill: 'var(--task)', stroke: 'var(--ink)', 'stroke-width': 1.6 }));
        svg.appendChild(sv('text', { x: cx, y: cy + h + 18, 'font-size': 13, 'text-anchor': 'middle', fill: 'var(--ink-2)' }, n.label));
      } else {
        svg.appendChild(sv('circle', { cx: cx, cy: cy, r: n.w / 2 - (n.kind === 'end' ? 1.5 : 0), fill: 'var(--task)', stroke: 'var(--ink)', 'stroke-width': n.kind === 'end' ? 4 : 1.6 }));
        if (n.kind === 'timer') svg.appendChild(sv('text', { x: cx, y: cy + n.w / 2 + 18, 'font-size': 13, 'text-anchor': 'middle', fill: 'var(--ink-2)' }, dur(n.seconds) + ' wait'));
      }
    });
    box.appendChild(svg);
  }

  function cands(d) {
    var ol = $('cands'), top = Math.max.apply(null, d.candidates.map(function (c) { return c.saving; }).concat([1]));
    clear(ol);
    if (!d.candidates.length) { ol.appendChild(el('li', '', 'Nothing stood out in this recording.')); return; }
    d.candidates.forEach(function (c) {
      var li = el('li'), body = el('div'), save = el('div', 'save'), bar = el('div', 'bar'), i = el('i');
      li.appendChild(el('span', 'rank', String(c.rank)));
      body.appendChild(el('h3', '', c.title)); body.appendChild(el('p', '', c.detail + ' ' + c.fix));
      save.appendChild(el('b', '', dur(c.saving))); save.appendChild(el('span', '', 'saved per run, ' + c.hours_per_year + ' h a year'));
      i.style.width = Math.max(2, Math.round(c.saving / top * 100)) + '%'; bar.appendChild(i); save.appendChild(bar);
      li.appendChild(body); li.appendChild(save); ol.appendChild(li);
    });
  }

  function show(d, label) {
    validate(d);
    band(d); sheet(d); lanes(d); cands(d);
    $('status').textContent = label;
    $('error').textContent = '';
  }

  function openFile(file) {
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) { $('error').textContent = 'That file is larger than 10 MB.'; return; }
    var r = new FileReader();
    r.onload = function () {
      try { show(JSON.parse(r.result), 'Showing ' + file.name); }
      catch (err) { $('error').textContent = 'Could not open ' + file.name + ': ' + err.message; }
    };
    r.readAsText(file);
  }

  $('file').addEventListener('change', function (ev) { openFile(ev.target.files[0]); });
  var drop = $('drop');
  drop.addEventListener('dragover', function (ev) { ev.preventDefault(); drop.classList.add('over'); });
  drop.addEventListener('dragleave', function () { drop.classList.remove('over'); });
  drop.addEventListener('drop', function (ev) { ev.preventDefault(); drop.classList.remove('over'); openFile(ev.dataTransfer.files[0]); });
  $('example').addEventListener('click', function () { show(window.S2P_EXAMPLE, 'Example: a recorded vendor invoice entry (bundled)'); });
  $('theme').addEventListener('click', function () {
    var dark = document.documentElement.getAttribute('data-theme') !== 'dark';
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
    this.setAttribute('aria-pressed', String(dark)); this.textContent = dark ? 'Light' : 'Dark';
  });
  show(window.S2P_EXAMPLE, 'Example: a recorded vendor invoice entry (bundled)');
})();
