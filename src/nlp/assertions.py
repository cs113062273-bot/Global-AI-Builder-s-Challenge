"""Source-local assertion screening. It never rewrites or deletes source wording."""
import re

BOUNDARY = re.compile(r'\b(?:but|however|whereas|although|yet)\b|[,;]\s*(?:and|while)\b', re.I)
USE_VERB = r'(?:us(?:e[sd]?|ing)|employ(?:s|ed|ing)?|g(?:ive[sn]?|ave)|tak(?:e[sn]?|ing)|took|appl(?:y|ies|ied|ying)|administer\w*|recommend\w*|prescrib\w*)'
MODIFIERS = r'(?:(?:was|were|is|are|be|been|being|traditionally|commonly|normally|usually|generally|ever|widely|actually|at all)\s+){0,3}'
PREDICATE = USE_VERB + r'|known to|reported to|found to|for|against|to treat|to relieve|help\w*|reliev\w*|treat\w*|cur\w*|improv\w*|benefit\w*'
DENIAL = re.compile(r'\b(?:not|never|no longer|no one|nobody)\s+(?!(?:only|just|merely)\b)' + MODIFIERS + '(?:' + PREDICATE + r')\b|\b(?:no use|not of (?:any )?use)\b', re.I)
UNCERTAIN = re.compile(r'\b(?:no evidence|not established|not known|not (?:record|mention|document|report|observe|confirm|claim)\w*|unknown whether|unclear whether|uncertain whether|whether|if it (?:is|was)|not without|not ineffectual)\b', re.I)
CONTRACTED = re.compile(r"\b(?:is|are|was|were|do|does|did|has|have|had|ca|could|would|should)n['’]t\s+" + MODIFIERS + '(?:' + PREDICATE + r')\b', re.I)
USE_WORDING = re.compile(r'\b'+USE_VERB+r'\b', re.I)
EFFECT_DENIAL = re.compile(r'\b(?:no (?:real )?(?:benefit|effect|virtue|quality|qualities)|of no avail|ineffectual|useless|not effective|does not seem\b[^.;]{0,100}\b(?:qualit\w*|medicinal|virtue))\b', re.I)
COORDINATED_PREDICATE = re.compile(
    r'\b(?:and|or)\s+(?=(?:(?:it|they|we|he|she|this|that)\s+)?'
    r'(?:(?:was|were|is|are|do|does|did|has|have|had|can|could|should|would|may|might|be|been)\s+)*'
    r'(?:not\b(?!\s+(?:only|just|merely)\b)|never\b|no longer\b|' + USE_VERB + r'\b))', re.I)
DISPUTED_ASSERTION = re.compile(
    r'\b(?:not true that|(?:false|untrue|incorrect) that|no (?:record|mention|documentation) (?:of|that))\b|'
    r'\b(?:claim|statement|assertion|report)\b[^.;!?]{0,200}\b(?:is|was|are|were)\s+'
    r'(?:false|untrue|incorrect|unsupported|unsubstantiated)\b', re.I)


def source_assertions(clause, conditions, language='en'):
    """Per-topic lexical scope, not general semantic entailment or efficacy appraisal."""
    if language != 'en':
        return [dict(c) for c in conditions]
    text = clause['text']
    question = '?' in text
    effect = EFFECT_DENIAL.search(text)
    boundaries = sorted([*BOUNDARY.finditer(text), *COORDINATED_PREDICATE.finditer(text)], key=lambda match: match.start())
    rows = []
    for condition in conditions:
        position = condition['start'] - clause['start']
        start = max([0] + [b.end() for b in boundaries if b.end() <= position])
        end = min([len(text)] + [b.start() for b in boundaries if b.start() > position])
        segment = text[start:end]
        local = position - start
        cue = None
        if question:
            state = 'QUESTION_NOT_ATTESTATION'
        elif (cue := UNCERTAIN.search(segment) or DISPUTED_ASSERTION.search(segment)):
            state = 'NOT_ESTABLISHED'
        elif (cue := DENIAL.search(segment) or CONTRACTED.search(segment)):
            state = 'NEGATED_USE'
        elif re.search(r'\bneither\b', segment, re.I) and USE_WORDING.search(segment):
            cue = re.search(r'\bneither\b', segment, re.I)
            state = 'NEGATED_USE'
        elif (cue := EFFECT_DENIAL.search(segment)) and not USE_WORDING.search(segment):
            state = 'NO_BENEFIT_WORDING_NOT_USE_ATTESTATION'
        else:
            # Elliptical contrast: "used for digestion, not headache".
            cues = list(re.finditer(r'\b(?:not|nor|neither)\b(?!\s+(?:only|just|merely)\b)', segment[:local], re.I))
            cue = cues[-1] if cues and len(segment[cues[-1].end():local].split()) <= 3 else None
            state = 'NEGATED_USE' if cue else 'AFFIRMED_USE_WORDING'
            if cue and re.match(r'\s+(?:cause|induce|produce)', segment[cue.end():], re.I):
                state = 'NEGATED_ADVERSE_EFFECT_NOT_USE'
        row = {**condition, 'source_assertion': state,
               'assertion_method': 'ENGLISH_LOCAL_CLAUSE_SCREEN_NOT_ENTAILMENT'}
        if cue:
            begin = clause['start'] + start + cue.start()
            row['assertion_cue'] = {'text': cue.group(), 'start': begin, 'end': begin + len(cue.group())}
        if effect:
            row['source_effect_wording'] = {'text': effect.group(), 'start': clause['start'] + effect.start(), 'end': clause['start'] + effect.end(), 'scope': 'WORDING_IN_SAME_SOURCE_SENTENCE_NOT_AN_EFFICACY_ASSESSMENT'}
        rows.append(row)
    return rows


def eligible_conditions(claim):
    """Only affirmed source-use topics may motivate a literature/priority question."""
    if claim.get('statement_role') != 'THERAPEUTIC_USE_RECORDED' or claim.get('negated'):
        return []
    return [c for c in claim.get('conditions', [])
            if c.get('source_assertion', 'AFFIRMED_USE_WORDING') == 'AFFIRMED_USE_WORDING']
