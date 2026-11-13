import { readdir, readFile } from 'node:fs/promises';
import { join, relative } from 'node:path';
import { sha256, writeJson } from './lib/io.mjs';

const ignoredDirectories = new Set(['.git', 'node_modules', '.cache', '.venv', '__pycache__', 'models', 'dist', 'coverage', '.runtime', 'sites']);
const ignoredFiles = new Set(['reports/baseline_inventory.json']);
const entries = [];
async function walk(dir) {
  for (const item of await readdir(dir, { withFileTypes: true })) {
    const path = join(dir, item.name);
    const rel = relative('.', path).replaceAll('\\', '/');
    if (item.isSymbolicLink()) continue;
    if (item.isDirectory()) {
      if (!ignoredDirectories.has(item.name) && !['data/raw', 'data/private', 'reports/local'].includes(rel)) await walk(path);
    } else if (item.isFile() && !ignoredFiles.has(rel) && (!item.name.startsWith('.env') || item.name === '.env.example')) {
      const content = await readFile(path);
      entries.push({ path: rel, bytes: content.length, sha256: sha256(content) });
    }
  }
}
await walk('.');
entries.sort((a, b) => a.path.localeCompare(b.path, 'en'));
await writeJson('reports/baseline_inventory.json', {
  generated_at: new Date().toISOString(), stage: 'PRE_HACKATHON', trusted_timestamp: false,
  description: 'Current baseline content inventory, excluding runtime/private/cache/site trees. Not an independently authenticated timestamp.', files: entries
});
console.log(`Inventoried ${entries.length} baseline files.`);
