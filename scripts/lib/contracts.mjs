import Ajv from 'ajv';
import { readJson } from './io.mjs';

export async function validator(schemaPath) {
  const ajv = new Ajv({ allErrors: true, strict: true, strictTypes: false });
  return ajv.compile(await readJson(schemaPath));
}

// Design-contract checks only. This validates references/offsets, not scientific truth.
export function integrityErrors(record) {
  const errors = [];
  const points = Array.from(record.passage.text);
  const checkSpan = span => {
    if (span && (span.end <= span.start || span.end > points.length || points.slice(span.start, span.end).join('') !== span.text)) errors.push('Span differs from original passage');
  };
  const sources = new Map([record.source, ...record.supporting_sources].map(x => [x.id, x]));
  const identifiers = [record.source.id, ...record.supporting_sources.map(x => x.id), record.passage.id, ...record.mentions.map(x => x.id), ...record.historical_claims.map(x => x.id), ...record.modern_hypotheses.map(x => x.id), ...record.evidence.map(x => x.id)];
  const taxa = new Set(record.resolutions.flatMap(x => x.candidates.map(c => c.taxon_id)));
  const ids = new Set([...identifiers, ...taxa]);
  if (new Set(identifiers).size !== identifiers.length) errors.push('Duplicate object ID');
  if (new Set(record.edges.map(x => x.id)).size !== record.edges.length) errors.push('Duplicate edge ID');
  if (record.passage.source_id !== record.source.id) errors.push('Passage references unknown source');
  const mentionIds = new Set(record.mentions.map(x => x.id));
  const hypotheses = new Map(record.modern_hypotheses.map(x => [x.id, x]));
  const checkProvenance = p => {
    const source = sources.get(p.source_id);
    if (!source || p.identifier !== source.identifier) errors.push('Unknown provenance source/identifier');
    if (source && p.licence !== source.licence) errors.push('Provenance licence mismatch');
    if (!Number.isFinite(Date.parse(p.retrieved_at))) errors.push('Invalid provenance timestamp');
  };
  for (const mention of record.mentions) {
    checkSpan(mention.span);
    if (mention.passage_id !== record.passage.id) errors.push('Mention references unknown passage');
  }
  for (const claim of record.historical_claims) {
    if (!mentionIds.has(claim.mention_id)) errors.push('Claim references unknown mention');
    checkSpan(claim.use_span); checkProvenance(claim.provenance);
  }
  for (const resolution of record.resolutions) {
    if (!mentionIds.has(resolution.mention_id)) errors.push('Resolution references unknown mention');
    if (resolution.status === 'UNRESOLVED' && resolution.candidates.length) errors.push('Unresolved record contains candidates');
    if (['RESOLVED', 'GENUS_ONLY', 'AMBIGUOUS'].includes(resolution.status) && !resolution.candidates.length) errors.push('Identity status requires candidates');
    if (resolution.status === 'GENUS_ONLY' && resolution.candidates.some(x => x.rank !== 'GENUS')) errors.push('Genus-only result contains other rank');
    if (resolution.confidence_mode === 'CALIBRATED_PROBABILITY') {
      const sum = resolution.unresolved_probability + resolution.candidates.reduce((a, c) => a + c.probability, 0);
      if (Math.abs(sum - 1) > 1e-8) errors.push('Identity probabilities do not sum to one');
    }
    if (new Set(resolution.candidates.map(c => c.taxon_id)).size !== resolution.candidates.length) errors.push('Duplicate candidate taxon');
    resolution.candidates.forEach(c => checkProvenance(c.provenance));
  }
  for (const hypothesis of record.modern_hypotheses) if (!taxa.has(hypothesis.taxon_id)) errors.push('Hypothesis has no candidate branch');
  for (const evidence of record.evidence) {
    const hypothesis = hypotheses.get(evidence.hypothesis_id);
    if (!hypothesis || hypothesis.taxon_id !== evidence.taxon_id) errors.push('Evidence has no matching hypothesis/taxon branch');
    if (evidence.citation_status === 'VERIFIED_CLAIM_SUPPORT' && !evidence.supporting_text) errors.push('Verified support requires a supporting passage');
    if (['HISTORICAL_ATTESTATION', 'ETHNOBOTANICAL_OBSERVATION'].some(x => evidence.evidence_types.includes(x)) && evidence.relation === 'SUPPORTS') errors.push('Historical use cannot support modern efficacy');
    checkProvenance(evidence.provenance);
  }
  for (const edge of record.edges) {
    if (!ids.has(edge.subject) || !ids.has(edge.object)) errors.push('Dangling graph edge');
    checkProvenance(edge.provenance);
  }
  if (record.source.source_type === 'SYNTHETIC_CONTRACT' && record.label_tier !== 'WEAK_SYNTHETIC') errors.push('Synthetic fixture cannot be promoted to gold/silver');
  return errors;
}
