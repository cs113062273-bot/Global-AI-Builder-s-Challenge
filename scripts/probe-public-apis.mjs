import { setTimeout as wait } from 'node:timers/promises';
import { getJson } from './lib/http.mjs';
import { sha256, writeJson } from './lib/io.mjs';

const probes = [
  { id: 'gbif_v2', url: 'https://api.gbif.org/v2/species/match?scientificName=Salvia%20officinalis&kingdom=Plantae', summarize: d => ({ usage_key_present: Boolean(d.usage?.key), accepted_usage_present: Boolean(d.acceptedUsage), response_fields: Object.keys(d) }) },
  { id: 'europe_pmc', url: 'https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=PMCID:PMC5977595&format=json&pageSize=1&resultType=core', summarize: d => ({ hit_count: d.hitCount, result_count: d.resultList?.result?.length ?? null }) },
  { id: 'pubchem', url: 'https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/caffeine/cids/JSON', summarize: d => ({ cid_count: d.IdentifierList?.CID?.length ?? null }) },
  { id: 'github_brand', url: 'https://api.github.com/search/repositories?q=FoliaTrace+in:name', summarize: d => ({ total_count: d.total_count, incomplete_results: d.incomplete_results }) },
  { id: 'npm_brand', url: 'https://registry.npmjs.org/-/v1/search?text=foliatrace&size=5', summarize: d => ({ total: d.total }) },
  ...['Qwen/Qwen3-4B', 'Qwen/Qwen3-Embedding-0.6B', 'microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext'].map(model => ({ id: model.replaceAll('/', '_'), url: `https://huggingface.co/api/models/${model}`, summarize: d => ({ model: d.id, revision: d.sha ?? null, licence: d.cardData?.license ?? null, gated: d.gated ?? null }) }))
];
const records = [];
for (const probe of probes) {
  const retrievedAt = new Date().toISOString();
  const start = performance.now();
  try {
    const response = await getJson(probe.url);
    const checksum = sha256(response.body);
    await writeJson(`.cache/probes/${probe.id}.json`, { url: probe.url, retrieved_at: retrievedAt, sha256: checksum, data: response.data });
    records.push({ id: probe.id, url: probe.url, retrieved_at: retrievedAt, status: 'OK', http_status: response.status, attempts: response.attempts, bytes: response.bytes, sha256: checksum, elapsed_ms: Math.round(performance.now() - start), observation: probe.summarize(response.data) });
  } catch (error) {
    records.push({ id: probe.id, url: probe.url, retrieved_at: retrievedAt, status: 'FAILED', error: error.message, elapsed_ms: Math.round(performance.now() - start) });
  }
  console.log(`${probe.id}: ${records.at(-1).status}`);
  await wait(1200);
}
await writeJson('reports/api_exploration.json', {
  generated_at: new Date().toISOString(), purpose: 'Small pre-event API/schema/name exploration; not scientific ingestion or validation',
  rights_note: 'Raw content private/ignored. Response success does not approve redistribution, historical identity, citations or medical claims.', records
});
if (records.some(x => x.status === 'FAILED')) process.exitCode = 1;
