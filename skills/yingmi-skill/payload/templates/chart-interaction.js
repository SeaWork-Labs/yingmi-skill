/* 报告图表的渐进增强层：只读 build_report.py 写入的 data-chart，不重绘图表。
   静态 SVG 始终是唯一的版式真相源；这里只叠加浮层，并沿时间轴拉伸数据层
   （纵轴刻度与网格线不参与变换，始终留在原处当参照系），
   因此禁用脚本、打印和 PDF 导出得到的仍然是构建期那张图。
   所有颜色来自 data-chart 里的 token 色值或 CSS 变量，脚本内不出现色值字面量。 */
(function () {
  'use strict';

  var SVG_NS = 'http://www.w3.org/2000/svg';
  var BUTTON_STEP = 1.6;
  var WHEEL_STEP = 1.15;
  var MAX_SCALE = 16;
  var TICK_TARGET = 8;
  var MIN_TICK_GAP = 78;

  function round2(value) {
    return Math.round(value * 100) / 100;
  }
  var ICONS = {
    'zoom-in': {label: '放大', shapes: [['circle', {cx: 7, cy: 7, r: 4.6}], ['path', {d: 'M10.5 10.5 14 14'}], ['path', {d: 'M7 4.8v4.4M4.8 7h4.4'}]]},
    'zoom-out': {label: '缩小', shapes: [['circle', {cx: 7, cy: 7, r: 4.6}], ['path', {d: 'M10.5 10.5 14 14'}], ['path', {d: 'M4.8 7h4.4'}]]},
    'reset': {label: '还原', shapes: [['path', {d: 'M13.2 8A5.2 5.2 0 1 1 11.5 4.1'}], ['path', {d: 'M13.4 2.2v3.1h-3.1'}]]}
  };

  function parseChart(node) {
    try {
      return JSON.parse(node.getAttribute('data-chart') || 'null');
    } catch (err) {
      return null;
    }
  }

  function box(tag, className, parent) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (parent) parent.appendChild(node);
    return node;
  }

  function iconFor(action) {
    var svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('viewBox', '0 0 16 16');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    var shapes = ICONS[action].shapes;
    for (var i = 0; i < shapes.length; i++) {
      var shape = document.createElementNS(SVG_NS, shapes[i][0]);
      var attrs = shapes[i][1];
      for (var key in attrs) {
        if (Object.prototype.hasOwnProperty.call(attrs, key)) shape.setAttribute(key, attrs[key]);
      }
      svg.appendChild(shape);
    }
    return svg;
  }

  function readViewBox(svg) {
    var parts = (svg.getAttribute('viewBox') || '').split(/[\s,]+/).map(Number);
    if (parts.length !== 4 || parts.some(function (value) {return !isFinite(value);})) return null;
    return {x: parts[0], y: parts[1], w: parts[2], h: parts[3]};
  }

  function toUserSpace(svg, clientX, clientY) {
    var ctm = typeof svg.getScreenCTM === 'function' ? svg.getScreenCTM() : null;
    if (!ctm) return null;
    var point = svg.createSVGPoint();
    point.x = clientX;
    point.y = clientY;
    return point.matrixTransform(ctm.inverse());
  }

  function toClientSpace(svg, userX, userY) {
    var ctm = typeof svg.getScreenCTM === 'function' ? svg.getScreenCTM() : null;
    if (!ctm) return null;
    var point = svg.createSVGPoint();
    point.x = userX;
    point.y = userY;
    return point.matrixTransform(ctm);
  }

  /** One tooltip per chart block; rows carry the same colours the SVG already uses. */
  function makeTooltip(block) {
    var tip = box('div', 'chart-tooltip', block);
    tip.setAttribute('data-visible', 'false');
    tip.setAttribute('role', 'status');
    tip.setAttribute('aria-live', 'polite');
    return {
      node: tip,
      render: function (heading, rows) {
        tip.textContent = '';
        var head = box('div', 'chart-tip-head', tip);
        head.textContent = heading;
        for (var i = 0; i < rows.length; i++) {
          var row = box('div', 'chart-tip-row', tip);
          if (rows[i].color) box('span', 'chart-tip-dot', row).style.background = rows[i].color;
          box('span', 'chart-tip-name', row).textContent = rows[i].name;
          box('span', 'chart-tip-value num', row).textContent = rows[i].text;
        }
      },
      place: function (clientX, clientY) {
        var host = block.getBoundingClientRect();
        var width = tip.offsetWidth;
        var left = clientX - host.left + 14;
        if (left + width > host.width) left = clientX - host.left - width - 14;
        tip.style.left = Math.max(0, Math.min(left, Math.max(0, host.width - width))) + 'px';
        tip.style.top = Math.max(0, clientY - host.top - tip.offsetHeight - 12) + 'px';
      },
      show: function () {tip.setAttribute('data-visible', 'true');},
      hide: function () {tip.setAttribute('data-visible', 'false');}
    };
  }

  function setupAxisChart(block, host, svg, chart, tooltip) {
    var geo = chart.geometry;
    var base = readViewBox(svg);
    var plot = svg.querySelector('.chart-plot');
    if (!geo || !base || !plot) return null;
    var original = svg.getAttribute('viewBox');
    var count = chart.labels.length;
    var plotWidth = geo.width - geo.left - geo.right;
    var plotHeight = geo.height - geo.top - geo.bottom;
    var span = geo.hi - geo.lo;
    var ticks = svg.querySelectorAll('.chart-xaxis text');
    var tickHome = [];
    for (var t = 0; t < ticks.length; t++) tickHome.push(ticks[t].getAttribute('x'));
    var yTicks = svg.querySelectorAll('.chart-grid text');
    var yTickHome = [];
    for (var y = 0; y < yTicks.length; y++) yTickHome.push(yTicks[y].textContent);
    // Expanding time alone leaves a flat line: a full-range y scale dwarfs a few weeks of movement.
    // Bars and charts that asked for a zero baseline keep the built scale — rescaling those misleads.
    var adaptiveY = chart.type === 'line' && !geo.zeroBased && !geo.upperZero;
    var yShift = {scale: 1, shift: 0};
    // Zoom stretches the series along the time axis instead of magnifying the picture, so the y
    // scale and the dates stay on screen and a denser stretch of the curve becomes readable.
    var scale = 1;
    var offset = 0;
    var maxScale = Math.max(2, Math.min(MAX_SCALE, count / 6));
    var drag = null;
    var tap = null;
    var active = -1;

    svg.setAttribute('data-view-box', original);
    svg.setAttribute('tabindex', '0');
    svg.setAttribute('focusable', 'true');
    svg.setAttribute('role', 'group');
    svg.setAttribute('aria-label', (chart.title || '轴图') + '，使用左右方向键浏览，使用加减键缩放，Escape 还原');

    var crosshair = box('div', 'chart-crosshair', block);
    var markers = [];
    for (var s = 0; s < chart.series.length; s++) {
      var marker = box('div', 'chart-marker', block);
      marker.style.borderColor = chart.series[s].color;
      markers.push(marker);
    }

    function xOf(index) {
      return chart.type === 'bar'
        ? geo.left + (index + 0.5) * plotWidth / Math.max(count, 1)
        : geo.left + index * plotWidth / Math.max(count - 1, 1);
    }

    function yOf(value) {
      return span ? geo.top + (geo.hi - value) * plotHeight / span : geo.top;
    }

    function viewY(y) {
      return y * yShift.scale + yShift.shift;
    }

    /** Extremes of the stretch currently on screen, padded the way the renderer pads a full series. */
    function visibleRange() {
      var from = geo.left + offset;
      var to = from + plotWidth / scale;
      var lo = Infinity;
      var hi = -Infinity;
      for (var i = 0; i < count; i++) {
        var x = xOf(i);
        if (x < from - 0.5 || x > to + 0.5) continue;
        for (var s = 0; s < chart.series.length; s++) {
          var value = chart.series[s].values[i];
          if (value === null || value === undefined) continue;
          if (value < lo) lo = value;
          if (value > hi) hi = value;
        }
      }
      if (lo > hi) return {lo: geo.lo, hi: geo.hi};
      if (hi - lo < 1e-12) {
        var flat = Math.max(Math.abs(hi) * 0.1, 1);
        return {lo: lo - flat, hi: hi + flat};
      }
      var pad = (hi - lo) * 0.1;
      return {lo: lo - pad, hi: hi + pad};
    }

    /** Map the built y scale onto the visible one, so the same polyline fills the plot height. */
    function fitY() {
      if (!adaptiveY || scale <= 1.001) return {scale: 1, shift: 0, lo: geo.lo, hi: geo.hi};
      var range = visibleRange();
      var visible = range.hi - range.lo;
      if (!span || !visible) return {scale: 1, shift: 0, lo: geo.lo, hi: geo.hi};
      var factor = span / visible;
      return {
        scale: factor,
        shift: geo.top - factor * (geo.top + (geo.hi - range.hi) * plotHeight / span),
        lo: range.lo, hi: range.hi
      };
    }

    function paintYTicks(lo, hi) {
      var steps = Math.max(yTicks.length - 1, 1);
      for (var i = 0; i < yTicks.length; i++) {
        var fraction = (Number(yTicks[i].getAttribute('y')) - 4 - geo.top) / plotHeight;
        var value = hi - (hi - lo) * fraction;
        yTicks[i].textContent = chart.unit === 'percent' ? value.toFixed(1) + '%' : value.toFixed(2);
      }
    }

    /** Plot coordinate -> on-screen coordinate under the current expansion, and back. */
    function viewX(x) {
      return geo.left + (x - geo.left - offset) * scale;
    }

    function dataX(x) {
      return geo.left + (x - geo.left) / scale + offset;
    }

    function indexAt(userX) {
      var x = dataX(userX);
      var raw = chart.type === 'bar'
        ? Math.floor((x - geo.left) / (plotWidth / Math.max(count, 1)))
        : Math.round((x - geo.left) / (plotWidth / Math.max(count - 1, 1)));
      return Math.max(0, Math.min(count - 1, raw));
    }

    function hideOverlay() {
      active = -1;
      tooltip.hide();
      crosshair.removeAttribute('data-visible');
      for (var i = 0; i < markers.length; i++) markers[i].removeAttribute('data-visible');
    }

    function paintOverlay(index) {
      var host = block.getBoundingClientRect();
      var frame = svg.getBoundingClientRect();
      var at = viewX(xOf(index));
      if (at < geo.left - 1 || at > geo.width - geo.right + 1) {
        hideOverlay();
        return;
      }
      var anchor = toClientSpace(svg, at, geo.top);
      if (!anchor) return;
      crosshair.style.left = (anchor.x - host.left) + 'px';
      crosshair.style.top = (frame.top - host.top) + 'px';
      crosshair.style.height = frame.height + 'px';
      crosshair.setAttribute('data-visible', 'true');
      for (var i = 0; i < chart.series.length; i++) {
        var value = chart.series[i].values[index];
        var marker = markers[i];
        if (value === null || value === undefined) {
          marker.removeAttribute('data-visible');
          continue;
        }
        var point = toClientSpace(svg, at, viewY(yOf(value)));
        if (!point) continue;
        marker.style.left = (point.x - host.left) + 'px';
        marker.style.top = (point.y - host.top) + 'px';
        marker.setAttribute('data-visible', 'true');
      }
    }

    function showAt(index, clientX, clientY) {
      active = index;
      var rows = [];
      for (var i = 0; i < chart.series.length; i++) {
        rows.push({name: chart.series[i].name, color: chart.series[i].color, text: chart.series[i].text[index]});
      }
      tooltip.render(chart.labels[index], rows);
      tooltip.show();
      paintOverlay(index);
      var anchor = toClientSpace(svg, viewX(xOf(index)), geo.top + plotHeight / 2);
      tooltip.place(typeof clientX === 'number' ? clientX : (anchor ? anchor.x : 0),
        typeof clientY === 'number' ? clientY : (anchor ? anchor.y : 0));
    }

    /** Expanded axis, denser dates: keep roughly TICK_TARGET labels across the visible stretch.
     *  Labels are not part of the plot layer, so each one has to be moved to where its point now is. */
    function layoutTicks() {
      var step = Math.max(1, Math.ceil(count / scale / TICK_TARGET));
      var previous = -Infinity;
      for (var i = 0; i < ticks.length; i++) {
        var index = Number(ticks[i].getAttribute('data-i'));
        var at = viewX(xOf(index));
        var show = index % step === 0 && at >= geo.left && at <= geo.width - geo.right && at - previous >= MIN_TICK_GAP;
        ticks[i].style.visibility = show ? 'visible' : 'hidden';
        if (show) {
          ticks[i].setAttribute('x', round2(at));
          previous = at;
        }
      }
    }

    function restoreTicks() {
      for (var i = 0; i < ticks.length; i++) {
        ticks[i].setAttribute('x', tickHome[i]);
        // Dropping the inline value falls back to the attribute the renderer wrote: the built density.
        ticks[i].style.removeProperty('visibility');
      }
    }

    function reset() {
      scale = 1;
      offset = 0;
      yShift = {scale: 1, shift: 0};
      plot.removeAttribute('transform');
      block.removeAttribute('data-zoomed');
      restoreTicks();
      for (var i = 0; i < yTicks.length; i++) yTicks[i].textContent = yTickHome[i];
      if (active !== -1) paintOverlay(active);
    }

    function apply(nextScale, nextOffset) {
      scale = Math.max(1, Math.min(nextScale, maxScale));
      if (scale <= 1.001) {
        reset();
        return;
      }
      offset = Math.max(0, Math.min(nextOffset, plotWidth * (1 - 1 / scale)));
      var fit = fitY();
      yShift = {scale: fit.scale, shift: fit.shift};
      var shift = geo.left * (1 - scale) - scale * offset;
      plot.setAttribute('transform', 'translate(' + round2(shift) + ' ' + round2(fit.shift) + ') scale('
        + round2(scale) + ' ' + round2(fit.scale) + ')');
      block.setAttribute('data-zoomed', 'true');
      layoutTicks();
      if (adaptiveY) paintYTicks(fit.lo, fit.hi);
      if (active !== -1) paintOverlay(active);
    }

    function zoomBy(factor, focus) {
      var next = Math.max(1, Math.min(scale * factor, maxScale));
      // Anchor the point under the cursor (or the middle of the view) so zooming feels positional.
      var anchor = focus ? Math.max(geo.left, Math.min(focus.x, geo.width - geo.right)) : geo.left + plotWidth / 2;
      apply(next, dataX(anchor) - geo.left - (anchor - geo.left) / next);
    }

    var toolbar = box('div', 'chart-toolbar', block);
    toolbar.setAttribute('aria-label', chart.title || '图表缩放');
    ['zoom-in', 'zoom-out', 'reset'].forEach(function (action) {
      var button = box('button', 'chart-tool', toolbar);
      button.type = 'button';
      button.setAttribute('data-action', action);
      button.setAttribute('aria-label', ICONS[action].label);
      button.title = ICONS[action].label;
      button.appendChild(iconFor(action));
      button.addEventListener('click', function () {
        if (action === 'reset') reset();
        else zoomBy(action === 'zoom-in' ? BUTTON_STEP : 1 / BUTTON_STEP, null);
      });
    });

    // Pointer capture keeps mouse, pen and touch drag on one path even after leaving the SVG.
    host.addEventListener('pointermove', function (event) {
      if (tap && event.pointerId === tap.pointerId
          && (Math.abs(event.clientX - tap.x) > 8 || Math.abs(event.clientY - tap.y) > 8)) {
        tap = null;
      }
      if (drag) {
        if (event.pointerId !== drag.pointerId) return;
        var frame = svg.getBoundingClientRect();
        if (!frame.width) return;
        var moved = (event.clientX - drag.x) * geo.width / frame.width;
        apply(scale, drag.offset - moved / scale);
        return;
      }
      if (event.pointerType && event.pointerType !== 'mouse' && event.pointerType !== 'pen') return;
      var user = toUserSpace(svg, event.clientX, event.clientY);
      if (!user) return;
      showAt(indexAt(user.x), event.clientX, event.clientY);
    });
    host.addEventListener('mouseleave', hideOverlay);
    // Plain wheel keeps scrolling a long report; Ctrl/⌘ + wheel is the usual zoom gesture.
    host.addEventListener('wheel', function (event) {
      if (!event.ctrlKey && !event.metaKey) return;
      event.preventDefault();
      zoomBy(event.deltaY < 0 ? WHEEL_STEP : 1 / WHEEL_STEP, toUserSpace(svg, event.clientX, event.clientY));
    }, {passive: false});
    host.addEventListener('dblclick', reset);
    host.addEventListener('pointerdown', function (event) {
      if (event.pointerType === 'touch' && scale <= 1.001 && event.button === 0 && !drag) {
        tap = {pointerId: event.pointerId, x: event.clientX, y: event.clientY};
        return;
      }
      if (scale <= 1.001 || event.button !== 0 || drag) return;
      event.preventDefault();
      hideOverlay();
      drag = {pointerId: event.pointerId, x: event.clientX, offset: offset};
      if (host.setPointerCapture) host.setPointerCapture(event.pointerId);
      block.setAttribute('data-panning', 'true');
    });

    function finishPointer(event) {
      if (tap && event && event.pointerId === tap.pointerId) {
        var completedTap = tap;
        tap = null;
        if (event.type === 'pointerup') {
          var user = toUserSpace(svg, completedTap.x, completedTap.y);
          if (user) showAt(indexAt(user.x), completedTap.x, completedTap.y);
        }
      }
      if (!drag || (event && event.pointerId !== drag.pointerId)) return;
      var pointerId = drag.pointerId;
      drag = null;
      block.removeAttribute('data-panning');
      if (host.releasePointerCapture && host.hasPointerCapture && host.hasPointerCapture(pointerId)) {
        host.releasePointerCapture(pointerId);
      }
    }
    host.addEventListener('pointerup', finishPointer);
    host.addEventListener('pointercancel', finishPointer);
    host.addEventListener('lostpointercapture', function () {
      tap = null;
      drag = null;
      block.removeAttribute('data-panning');
    });

    svg.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        event.preventDefault();
        reset();
        hideOverlay();
        return;
      }
      if (event.key === '+' || event.key === '=') {
        event.preventDefault();
        zoomBy(BUTTON_STEP, null);
        return;
      }
      if (event.key === '-' || event.key === '_') {
        event.preventDefault();
        zoomBy(1 / BUTTON_STEP, null);
        return;
      }
      if (event.key === 'ArrowLeft' || event.key === 'ArrowRight' || event.key === 'Home' || event.key === 'End') {
        event.preventDefault();
        if (event.key === 'Home') active = 0;
        else if (event.key === 'End') active = count - 1;
        else if (active < 0) active = event.key === 'ArrowLeft' ? count - 1 : 0;
        else active = Math.max(0, Math.min(count - 1, active + (event.key === 'ArrowLeft' ? -1 : 1)));
        showAt(active);
      }
    });

    return reset;
  }

  /** Donut slices and heatmap cells are already separate SVG nodes, so they only need a tooltip. */
  function setupSegments(block, svg, chart, tooltip) {
    var nodes = svg.querySelectorAll('[data-slice], [data-cell]');
    if (!nodes.length) return;
    for (var i = 0; i < nodes.length; i++) {
      bindSegment(nodes[i]);
    }

    function describe(node) {
      var slice = node.getAttribute('data-slice');
      if (slice !== null) {
        var index = Number(slice);
        return {
          heading: chart.labels[index],
          rows: [{name: chart.series[0].name, color: (chart.colors || [])[index], text: chart.series[0].text[index]}]
        };
      }
      var pair = (node.getAttribute('data-cell') || '').split(',').map(Number);
      var row = chart.series[pair[1]];
      if (!row) return null;
      return {
        heading: chart.labels[pair[1]] + ' × ' + chart.labels[pair[0]],
        rows: [{name: chart.valueLabel || chart.series[0].name, color: null, text: row.text[pair[0]]}]
      };
    }

    function bindSegment(node) {
      var content = describe(node);
      if (!content) return;
      node.setAttribute('tabindex', '0');
      node.setAttribute('focusable', 'true');
      node.setAttribute('role', 'button');
      node.setAttribute('aria-label', content.heading + '，' + content.rows.map(function (row) {
        return row.name + ' ' + row.text;
      }).join('，'));

      function show(event) {
        var content = describe(node);
        if (!content) return;
        tooltip.render(content.heading, content.rows);
        tooltip.show();
        var rect = node.getBoundingClientRect();
        var clientX = event && typeof event.clientX === 'number' && event.clientX
          ? event.clientX : rect.left + rect.width / 2;
        var clientY = event && typeof event.clientY === 'number' && event.clientY
          ? event.clientY : rect.top + rect.height / 2;
        tooltip.place(clientX, clientY);
      }

      node.addEventListener('pointermove', show);
      node.addEventListener('mouseleave', function () {tooltip.hide();});
      node.addEventListener('focus', show);
      node.addEventListener('blur', function () {tooltip.hide();});
      node.addEventListener('click', show);
      node.addEventListener('keydown', function (event) {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          show(event);
        } else if (event.key === 'Escape') {
          event.preventDefault();
          tooltip.hide();
          node.blur();
        }
      });
    }
  }

  function init() {
    var blocks = document.querySelectorAll('.chart-block');
    var resets = [];
    for (var i = 0; i < blocks.length; i++) {
      var block = blocks[i];
      var host = block.querySelector('.chart');
      var svg = block.querySelector('.chart-svg');
      var chart = host ? parseChart(host) : null;
      if (!host || !svg || !chart || !chart.series || !chart.labels) continue;
      block.setAttribute('data-interactive', 'true');
      var tooltip = makeTooltip(block);
      if (chart.geometry) {
        var reset = setupAxisChart(block, host, svg, chart, tooltip);
        if (reset) resets.push(reset);
      } else {
        setupSegments(block, svg, chart, tooltip);
      }
    }
    if (!resets.length) return;
    // Printing and PDF export must always get the built layout, whatever the reader zoomed to.
    var restore = function () {
      for (var j = 0; j < resets.length; j++) resets[j]();
    };
    window.addEventListener('beforeprint', restore);
    var printQuery = window.matchMedia ? window.matchMedia('print') : null;
    if (printQuery && printQuery.addEventListener) {
      printQuery.addEventListener('change', function (event) {
        if (event.matches) restore();
      });
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
