import { execFileSync } from 'node:child_process';
import os from 'node:os';
import { writeJson } from './lib/io.mjs';

function command(file, args) {
  try { return execFileSync(file, args, { encoding: 'utf8', timeout: 10000, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] }).trim(); }
  catch { return null; }
}
await writeJson('reports/environment.json', {
  observed_at: new Date().toISOString(), node: process.version, platform: process.platform,
  architecture: process.arch, os_release: os.release(), ram_total_gib: Math.round(os.totalmem() / 2 ** 30 * 10) / 10,
  gpu: command('nvidia-smi', ['--query-gpu=name,memory.total,driver_version', '--format=csv,noheader']),
  python_version: command('python', ['--version']),
  git_version: command('git', ['--version']),
  note: 'Hardware inventory, not model/pipeline performance. No hostname or personal paths recorded.'
});
console.log('Environment inventory written.');
