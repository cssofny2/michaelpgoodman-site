/* Live feed for /projects/sphere-virtual-lab/: reads the public GitHub repository in the visitor's browser. */
(function () {
  'use strict';
  var C = window.VLabCore;
  if (!C) { return; }
  var REPO = C.REPO;
  var RAW = 'https://raw.githubusercontent.com/' + REPO + '/main/';
  var API = 'https://api.github.com/repos/' + REPO;
  var KEY = 'vlab-feed-v1';
  var TTL = 15 * 60 * 1000;

  function el(id) { return document.getElementById(id); }
  function load() { try { var r = JSON.parse(sessionStorage.getItem(KEY) || 'null'); return r && Date.now() - r.t < TTL ? r.d : null; } catch (e) { return null; } }
  function save(d) { try { sessionStorage.setItem(KEY, JSON.stringify({ t: Date.now(), d: d })); } catch (e) { /* storage unavailable */ } }
  function json(url) { return fetch(url, { headers: { Accept: 'application/vnd.github+json' } }).then(function (r) { if (!r.ok) { throw new Error(r.status); } return r; }); }

  function paint(d, live) {
    var s = el('vlab-status'), r = el('vlab-releases'), c = el('vlab-commits'), n = el('vlab-note');
    if (s) { s.innerHTML = C.renderStatus(d); }
    if (r) { r.innerHTML = C.renderReleases(d); }
    if (c) { c.innerHTML = C.renderCommits(d); }
    if (n) { n.textContent = ''; n.innerHTML = C.renderNote(d, live); }
    document.querySelectorAll('[data-vlab-version]').forEach(function (x) { x.textContent = 'v' + d.version; });
    var dot = el('vlab-live'); if (dot) { dot.setAttribute('data-live', live ? 'true' : 'false'); }
  }

  var base = {};
  try { base = JSON.parse(el('vlab-data').textContent.replace(/<!--[\s\S]*?-->/g, '')); } catch (e) { return; }

  var cached = load();
  if (cached) { paint(cached, true); return; }

  Promise.all([
    fetch(RAW + 'CHANGELOG.md').then(function (r) { if (!r.ok) { throw new Error(r.status); } return r.text(); }),
    fetch(RAW + 'package.json').then(function (r) { if (!r.ok) { throw new Error(r.status); } return r.json(); }),
    json(API + '/commits?per_page=30').then(function (r) { return r.json(); }).catch(function () { return []; }),
    json(API).then(function (r) { return r.json(); }).catch(function () { return {}; }),
    json(API + '/commits?per_page=1').then(function (r) { var m = /[?&]page=(\d+)>; rel="last"/.exec(r.headers.get('link') || ''); return m ? m[1] : ''; }).catch(function () { return ''; })
  ]).then(function (v) {
    var d = {
      version: v[1].version || base.version,
      pushed_at: String(v[3].pushed_at || base.pushed_at || '').slice(0, 10),
      commit_count: v[4] || base.commit_count,
      releases: C.parseChangelog(v[0]).slice(0, 8),
      commits: C.parseCommits(v[2]).slice(0, 12),
      generated: new Date().toISOString().slice(0, 10)
    };
    if (!d.releases.length) { throw new Error('empty changelog'); }
    if (!d.commits.length) { d.commits = base.commits; }
    save(d); paint(d, true);
  }).catch(function (e) { if (window.console) { console.warn("[vlab] live feed unavailable, showing saved copy:", e && e.message); } });
})();
