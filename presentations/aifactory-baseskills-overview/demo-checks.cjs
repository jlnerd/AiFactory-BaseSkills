// Runs the two checks for real and types them into a terminal page. From the repository root:
//   node plugins/aifactory-base/skills/html-presentation/scripts/record_demo.cjs \
//     presentations/aifactory-baseskills-overview/demo-checks.cjs \
//     presentations/aifactory-baseskills-overview/media/checks.mp4 --size 880x495
const { execSync } = require('child_process');
const fs = require('fs'), path = require('path');
const root = path.resolve(__dirname, '../..');
const commands = [
  "claude plugin validate --strict plugins/aifactory-base | grep -E 'ICON_MISSING|passed'",
  `cd plugins/aifactory-base/skills; for f in */scripts/test_*.py; do
  echo "\${f%%/*}: $(python3 -B $f 2>&1 | grep -E '^(Ran|OK|FAIL)' | tr '\\n' ' ')"; done`,
];
const runs = commands.map(cmd => ({ cmd, out: execSync(cmd, { cwd: root, shell: '/bin/bash', encoding: 'utf8' }).trimEnd() }));
fs.writeFileSync(path.join(__dirname, 'demo-checks.out.txt'), runs.map(r => `$ ${r.cmd}\n${r.out}\n`).join('\n'));

module.exports = async page => {
  await page.setContent('<body style="margin:0;background:#0b0b0d;color:#f5f5f7"><pre id="t" style="margin:0;padding:24px;font:19px/1.55 \'DejaVu Sans Mono\',monospace;white-space:pre-wrap;overflow-wrap:anywhere"></pre>');
  const add = (text, color) => page.evaluate(([text, color]) => {
    const s = document.createElement('span'); s.textContent = text; s.style.color = color;
    document.getElementById('t').append(s);
  }, [text, color]);
  for (const { cmd, out } of runs) {
    await add('$ ', '#7cb7ea');
    for (let i = 0; i < cmd.length; i += 3) { await add(cmd.slice(i, i + 3), '#f5f5f7'); await page.waitForTimeout(45); }
    await page.waitForTimeout(500);
    await add('\n', '');
    for (const line of out.split('\n')) { await add(line + '\n', '#a1a1a6'); await page.waitForTimeout(300); }
    await add('\n', '');
  }
  await page.waitForTimeout(3000);
};
