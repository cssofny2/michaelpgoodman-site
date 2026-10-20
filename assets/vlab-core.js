/*
 * SPHERE Virtual Lab feed: pure functions shared by the browser (assets/vlab.js)
 * and the Node snapshot script (scripts/vlab-snapshot.mjs). One renderer, so the
 * pre-rendered HTML and the live HTML are always identical in structure.
 */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) { module.exports = api; }
  else { root.VLabCore = api; }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var REPO = 'cssofny2/sphere-control-room-v2';
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function fmtDate(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || '');
    if (!m) { return ''; }
    return MONTHS[parseInt(m[2], 10) - 1] + ' ' + parseInt(m[3], 10) + ', ' + m[1];
  }

  /* Inline markdown subset: `code` and **bold** (bold is flattened to plain text). */
  function inline(text) {
    var out = esc(text).replace(/\*\*([^*]+)\*\*/g, '$1').replace(/`([^`]+)`/g, '<code class="rounded bg-ink px-1.5 py-0.5 font-mono text-[0.85em] text-accent">$1</code>');
    return out;
  }

  /* First sentence of a changelog bullet (keeps "Dr. Wire" and decimals intact). */
  function firstSentence(text) {
    var t = String(text).replace(/\s+/g, ' ').trim();
    var re = /(?<!\bDr)(?<!\bMr)(?<!\bMs)(?<!\be\.g)(?<!\bi\.e)(?<!\bvs)\.\s+(?=[A-Z"(])/g;
    var m = re.exec(t);
    var s = m ? t.slice(0, m.index + 1) : t;
    return s;
  }

  function parseChangelog(md) {
    var releases = [];
    var cur = null, grp = null, item = null;
    String(md).split(/\r?\n/).forEach(function (line) {
      var h2 = /^##\s+\[?([^\]\s]+)\]?(?:\s+-\s+(\d{4}-\d{2}-\d{2}))?\s*$/.exec(line);
      if (h2) { cur = { version: h2[1], date: h2[2] || '', groups: [] }; releases.push(cur); grp = null; item = null; return; }
      if (!cur) { return; }
      var h3 = /^###\s+(.+?)\s*$/.exec(line);
      if (h3) { grp = { title: h3[1], items: [] }; cur.groups.push(grp); item = null; return; }
      var b = /^[-*]\s+(.*)$/.exec(line);
      if (b) {
        if (!grp) { grp = { title: 'Notes', items: [] }; cur.groups.push(grp); }
        item = { text: b[1] }; grp.items.push(item); return;
      }
      if (item && /^\s+\S/.test(line)) { item.text += ' ' + line.trim(); return; }
      if (!line.trim()) { item = null; }
    });
    releases.forEach(function (r) {
      r.groups.forEach(function (g) { g.items = g.items.map(function (i) { return firstSentence(i.text); }); });
    });
    return releases.filter(function (r) { return /^\d/.test(r.version); });
  }

  function parseCommits(list) {
    return (list || [])
      .map(function (c) {
        var msg = String((c.commit && c.commit.message) || '').split('\n')[0];
        return { sha: String(c.sha || '').slice(0, 7), date: String((c.commit && c.commit.author && c.commit.author.date) || '').slice(0, 10), msg: msg };
      })
      .filter(function (c) { return !/^Merge (pull request|branch|remote-tracking|main)/i.test(c.msg); });
  }

  function groupBadge(title) {
    var t = title.toLowerCase();
    var c = t === 'added' ? 'text-emerald-300 border-emerald-400/30' : t === 'fixed' ? 'text-sky-300 border-sky-400/30' : t === 'changed' ? 'text-amber-300 border-amber-400/30' : 'text-slate-300 border-line';
    return '<span class="inline-block rounded-full border px-2.5 py-0.5 font-mono text-xs uppercase tracking-wide ' + c + '">' + esc(title) + '</span>';
  }

  function renderStatus(d) {
    var rel = d.releases && d.releases[0];
    var ver = d.version || (rel && rel.version) || '';
    var cells = [];
    cells.push(['Current version', ver ? 'v' + esc(ver) : 'See GitHub']);
    cells.push(['Last release', rel && rel.date ? esc(fmtDate(rel.date)) : 'See GitHub']);
    if (d.pushed_at) { cells.push(['Last code push', esc(fmtDate(d.pushed_at))]); }
    if (d.commit_count) { cells.push(['Commits on main', esc(d.commit_count)]); }
    cells.push(['Releases logged', esc((d.releases || []).length)]);
    return cells.map(function (c) {
      return '<div class="rounded-xl border border-line bg-panel p-4"><dt class="font-mono text-xs uppercase tracking-wider text-muted">' + c[0] + '</dt><dd class="mt-1 font-display text-2xl font-bold text-white">' + c[1] + '</dd></div>';
    }).join('');
  }

  function renderReleases(d, max) {
    max = max || 6;
    return (d.releases || []).slice(0, max).map(function (r, idx) {
      var groups = r.groups.map(function (g) {
        return '<div class="mt-4"><p>' + groupBadge(g.title) + '</p><ul class="mt-2 space-y-2 text-slate-300">' +
          g.items.map(function (i) { return '<li class="flex gap-3"><span aria-hidden="true" class="mt-2 h-1.5 w-1.5 flex-none rounded-full bg-accent"></span><span>' + inline(i) + '</span></li>'; }).join('') + '</ul></div>';
      }).join('');
      var latest = idx === 0 ? ' <span class="ml-2 rounded-full bg-accent px-2.5 py-0.5 align-middle font-mono text-xs font-bold uppercase text-ink">Latest</span>' : '';
      return '<article class="rounded-2xl border border-line bg-panel p-6"><h3 class="font-display text-xl font-bold text-white">Version ' + esc(r.version) + latest + '</h3>' +
        (r.date ? '<p class="mt-1 text-sm text-muted"><time datetime="' + esc(r.date) + '">' + esc(fmtDate(r.date)) + '</time></p>' : '') + groups + '</article>';
    }).join('');
  }

  function renderCommits(d, max) {
    max = max || 8;
    return (d.commits || []).slice(0, max).map(function (c) {
      return '<li class="flex flex-wrap items-baseline gap-x-3 gap-y-1 py-3"><a class="font-mono text-sm text-accent hover:underline" href="https://github.com/' + REPO + '/commit/' + esc(c.sha) + '" rel="nofollow noopener">' + esc(c.sha) + '</a>' +
        '<span class="flex-1 text-slate-200">' + esc(c.msg) + '</span><time class="text-sm text-muted" datetime="' + esc(c.date) + '">' + esc(fmtDate(c.date)) + '</time></li>';
    }).join('');
  }

  function renderNote(d, live) {
    var when = d.generated ? fmtDate(d.generated) : '';
    return live
      ? 'Live from GitHub just now: version, release notes and commits are read from the project repository each time this page loads.'
      : 'Showing the most recent saved copy' + (when ? ' (' + esc(when) + ')' : '') + '. The live feed refreshes this section when GitHub is reachable.';
  }

  return { REPO: REPO, esc: esc, fmtDate: fmtDate, inline: inline, firstSentence: firstSentence, parseChangelog: parseChangelog, parseCommits: parseCommits, renderStatus: renderStatus, renderReleases: renderReleases, renderCommits: renderCommits, renderNote: renderNote };
});
