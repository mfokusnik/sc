"""Bounded catalog identity extraction from free-text equipment descriptions."""
import re
import unicodedata

WORD = re.compile(r'[^\W_]+', re.UNICODE)
TYPE_PREFIX = re.compile(r'^(?:смартфон\w*|телефон\w*|ноутбук\w*|принтер\w*|мфу|картридж\w*|планшет\w*|компьютер\w*|smartphone|phone|laptop|printer|tablet)\s+', re.I)
# These are description words, not model suffixes. Unrecognized words or
# configuration numbers are deliberately not treated as harmless.
NEUTRAL = re.compile(r'^(?:смартфон\w*|телефон\w*|ноутбук\w*|принтер\w*|мфу|картридж\w*|планшет\w*|компьютер\w*|smartphone|phone|laptop|printer|tablet|черн\w*|чёрн\w*|бел\w*|син\w*|сер\w*|зелён\w*|зелен\w*|красн\w*|фиолетов\w*|розов\w*|золот\w*|black|white|blue|gray|grey|green|red|purple|pink|gold|без|с|в|и|не|коробк\w*|чехл\w*|заряд\w*|разбит\w*|треснут\w*|экран\w*|диспле\w*|стекл\w*|включа\w*|работа\w*|ремонт\w*|диагностик\w*|замен\w*|б|у)$', re.I)

def norm(value):
    return ''.join(c for c in unicodedata.normalize('NFKC',str(value or '')).casefold() if c.isalnum())

def query_keys(q):
    return {norm(q),norm(TYPE_PREFIX.sub('',q.strip()))}-{''}

def descriptive_matches(q, index, eligible):
    """Return (row, match_kind), never change the catalog's cached rows.

    Match whole keys first. For a description, only match complete token spans;
    keep the longest overlapping identity, and use disjoint identifiers to
    disambiguate when they agree. Unexplained modifiers are possible matches.
    """
    words=WORD.findall(unicodedata.normalize('NFKC',q[:240]))
    direct={r['id']:r for key in sorted(query_keys(q),key=lambda k:(-len(k),k))
            for r in index.get(key,()) if eligible(r)}
    if direct:
        return [(r,'exact') for r in direct.values()]
    if not words or len(words)>48:return []
    spans=[]
    for start in range(len(words)):
        key=''
        for end in range(start,min(len(words),start+16)):
            key+=norm(words[end])
            if len(key)>120:break
            if len(key)<4 or key.isdigit() or (end==start and not any(c.isdigit() for c in key)):continue
            found={r['id']:r for r in index.get(key,()) if eligible(r)}
            if found:spans.append((start,end+1,found))
    maximal=[]
    for a,b,rows in spans:
        if any(x<=a and y>=b and (x<a or y>b) for x,y,_ in spans):continue
        maximal.append((a,b,rows))
    if not maximal:return []
    common=set.intersection(*(set(rows) for _,_,rows in maximal))
    all_rows={k:r for _,_,rows in maximal for k,r in rows.items()}
    ids=common or set(all_rows)
    covered={i for a,b,_ in maximal for i in range(a,b)}
    unexplained=any(not NEUTRAL.fullmatch(w) for i,w in enumerate(words) if i not in covered)
    conflict=len(maximal)>1 and not common
    kind='possible' if unexplained or conflict else 'description'
    return [(r,kind) for k,r in all_rows.items() if k in ids]
