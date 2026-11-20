// Syntax-check every inline <script> in static/*.html.
//
// The student page is one 4,000-line HTML file. A single typo in its <script>
// white-screens the whole app (crypto.randomUUID, session 3x), and nothing
// else in CI would notice because Python never parses it.
//
// Skips <script src=...> (vendor files) and non-JS types (admin2.html's
// text/babel block is JSX, which plain node cannot parse).
//
// Run: node ci/check_js.mjs

import { readFileSync, readdirSync, writeFileSync, mkdtempSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { spawnSync } from 'node:child_process';

const dir = 'static';
const tmp = mkdtempSync(join(tmpdir(), 'jscheck-'));
const scriptRe = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
let checked = 0, failed = 0;

for (const file of readdirSync(dir).filter(f => f.endsWith('.html'))) {
  const html = readFileSync(join(dir, file), 'utf8');
  let m, i = 0;
  while ((m = scriptRe.exec(html))) {
    const [, attrs, body] = m;
    if (/\bsrc\s*=/.test(attrs) || !body.trim()) continue;
    const type = (attrs.match(/\btype\s*=\s*["']?([^"'\s>]+)/i) || [])[1];
    if (type && !/^(text\/javascript|module)$/i.test(type)) continue;
    // Line number of the <script> tag, so an error points at the real file.
    const line = html.slice(0, m.index).split('\n').length;
    const out = join(tmp, `${file}.${i++}.${type === 'module' ? 'mjs' : 'js'}`);
    writeFileSync(out, body);
    const r = spawnSync(process.execPath, ['--check', out], { encoding: 'utf8' });
    checked++;
    if (r.status !== 0) {
      failed++;
      console.error(`FAIL ${file} (script starting at line ${line})\n${r.stderr}`);
    }
  }
}

console.log(`${checked} inline scripts checked, ${failed} failed`);
process.exit(failed ? 1 : 0);
