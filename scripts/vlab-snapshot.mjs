#!/usr/bin/env node
/*
 * Refreshes the pre-rendered SPHERE Virtual Lab feed in projects/sphere-virtual-lab/index.html
 * and assets/data/vlab.json from the public GitHub repository.
 *
 *   node scripts/vlab-snapshot.mjs                 fetch from GitHub (Node 18+)
 *   node scripts/vlab-snapshot.mjs --repo-dir DIR  read CHANGELOG.md, package.json and git log from a local clone
 *
 * Idempotent: running it twice with unchanged upstream data produces no diff.
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const core = require(path.join(root, 'assets/vlab-core.js'));
const PAGE = path.join(root, 'projects/sphere-virtual-lab/index.html');
const DATA = path.join(root, 'assets/data/vlab.json');
const argDir = process.argv.indexOf('--repo-dir');
const repoDir = argDir > -1 ? process.argv[argDir + 1] : null;
const RAW = `https://raw.githubusercontent.com/${core.REPO}/main/`;
const API = `https://api.github.com/repos/${core.REPO}`;

async function get(url, json) {
  const headers = { 'User-Agent': 'michaelpgoodman-site-vlab-snapshot', Accept: 'application/vnd.github+json' };
  if (process.env.GITHUB_TOKEN && url.startsWith('https://api.github.com')) headers.Authorization = `Bearer ${process.env.GITHUB_TOKEN}`;
  const res = await fetch(url, { headers });
  if (!res.ok) throw new Error(`${url} -> HTTP ${res.status}`);
  return json ? res.json() : res.text();
}

let changelog, pkg, commitsRaw, pushedAt = '', commitCount = '';
if (repoDir) {
  const git = (...a) => execFileSync('git', ['-C', repoDir, ...a], { encoding: 'utf8' });
  changelog = readFileSync(path.join(repoDir, 'CHANGELOG.md'), 'utf8');
  pkg = JSON.parse(readFileSync(path.join(repoDir, 'package.json'), 'utf8'));
  const rows = git('log', '-60', '--format=%H%x1f%aI%x1f%s').trim().split('\n').map((l) => l.split('\x1f'));
  commitsRaw = rows.map(([sha, date, msg]) => ({ sha, commit: { author: { date }, message: msg } }));
  pushedAt = rows[0][1].slice(0, 10);
  commitCount = git('rev-list', '--count', 'HEAD').trim();
} else {
  changelog = await get(RAW + 'CHANGELOG.md');
  pkg = JSON.parse(await get(RAW + 'package.json'));
  commitsRaw = await get(`${API}/commits?per_page=60`, true);
  const repo = await get(API, true);
  pushedAt = String(repo.pushed_at || '').slice(0, 10);
  const head = await fetch(`${API}/commits?per_page=1`, { headers: { 'User-Agent': 'michaelpgoodman-site-vlab-snapshot' } });
  const m = /[?&]page=(\d+)>; rel="last"/.exec(head.headers.get('link') || '');
  commitCount = m ? m[1] : '';
}

const prev = JSON.parse(readFileSync(DATA, 'utf8'));
const data = {
  version: pkg.version,
  pushed_at: pushedAt,
  commit_count: commitCount,
  releases: core.parseChangelog(changelog).slice(0, 8),
  commits: core.parseCommits(commitsRaw).slice(0, 12),
  generated: prev.generated,
};
const same = JSON.stringify({ ...data, generated: 0 }) === JSON.stringify({ ...prev, generated: 0 });
if (!same) data.generated = new Date().toISOString().slice(0, 10);

let html = readFileSync(PAGE, 'utf8');
const region = (name, body) => {
  const re = new RegExp(`(<!--VLAB:${name}:START-->)[\\s\\S]*?(<!--VLAB:${name}:END-->)`);
  if (!re.test(html)) throw new Error(`marker ${name} missing`);
  html = html.replace(re, (_, a, b) => `${a}${body}${b}`);
};
region('STATUS', core.renderStatus(data));
region('RELEASES', core.renderReleases(data));
region('COMMITS', core.renderCommits(data));
region('NOTE', core.renderNote(data, false));
region('DATA', JSON.stringify(data));
html = html.replace(/("softwareVersion": ")[^"]*(")/, `$1${data.version}$2`);
// Full ISO 8601 timestamp with Eastern offset (schema.org / Google reject date-only dateModified).
const nyStamp = (d = new Date()) => {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', timeZoneName: 'longOffset' }).formatToParts(d).map((x) => [x.type, x.value]));
  const off = (p.timeZoneName.replace('GMT', '') || '+00:00').replace(/^([+-])(\d):/, '$10$2:');
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}:${p.second}${off}`;
};
if (!same || !/"dateModified": "\d{4}-\d{2}-\d{2}T/.test(html)) {
  html = html.replace(/("dateModified": ")[^"]*(")/, `$1${nyStamp()}$2`);
}
writeFileSync(PAGE, html);
writeFileSync(DATA, JSON.stringify(data, null, 2) + '\n');
console.log(`vlab snapshot: v${data.version}, ${data.releases.length} releases, ${data.commits.length} commits, ${same ? 'unchanged' : 'updated'}`);
