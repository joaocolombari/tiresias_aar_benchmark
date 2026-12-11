import re, json, unicodedata, sys
from pathlib import Path
from collections import OrderedDict, Counter
D=Path("docs/jaes/review")
FILES=[("Q1","wos","wos/query.bib"),("Q1","scopus","scopus/query.bib"),("Q2","wos","wos/query-complementary.bib"),("Q2","scopus","scopus/query-complementary.bib")]
def parse(text):
    out=[]
    chunks=re.split(r'(?m)^(?=@)',text)
    for ch in chunks:
        m=re.match(r'@(\w+)\s*\{\s*([^,\n]*?)\s*,',ch)
        if not m: continue
        typ,key=m.group(1).lower(),m.group(2)
        body=ch[m.end():].rstrip(); body=body[:-1] if body.endswith('}') else body
        if typ in("comment","preamble","string"): continue
        f=OrderedDict(); p=0
        while True:
            fm=re.compile(r'\s*([\w\-]+)\s*=\s*').match(body,p)
            if not fm: break
            name=fm.group(1).lower(); q=fm.end()
            if body[q]=='{':
                d=1; r=q+1
                while d and r<len(body):
                    if body[r]=='{': d+=1
                    elif body[r]=='}': d-=1
                    r+=1
                val=body[q+1:r-1]
            elif body[q]=='"':
                r=body.index('"',q+1)+1; val=body[q+1:r-1]
            else:
                r=q
                while r<len(body) and body[r] not in ',\n': r+=1
                val=body[q:r].strip()
            f[name]=re.sub(r'\s+',' ',val).strip(); p=r
            cm=re.compile(r'\s*,').match(body,p)
            if cm: p=cm.end()
        out.append((typ,key,f))
    return out
def ndoi(s):
    s=(s or "").strip().lower(); s=re.sub(r'^(https?://(dx\.)?doi\.org/|doi:)','',s); return s.split()[0] if s else ""
def ntitle(s):
    s=re.sub(r'[{}\\]','',s or ""); s=unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower()
    return re.sub(r'[^a-z0-9]+','',s)
recs=[]; counts={}
for q,db,fn in FILES:
    es=parse((D/fn).read_text(encoding="utf-8")); counts[fn]=len(es)
    for typ,key,f in es: recs.append(dict(q=q,db=db,file=fn,typ=typ,f=f))
groups=[]; by_doi={}; by_title={}
for r in recs:
    d=ndoi(r["f"].get("doi")); t=ntitle(r["f"].get("title"))
    g=None
    if d and d in by_doi: g=by_doi[d]
    elif t and t in by_title: g=by_title[t]
    if g is None: g=len(groups); groups.append([])
    groups[g].append(r)
    if d: by_doi.setdefault(d,g)
    if t: by_title.setdefault(t,g)
# screening decisions
dec={}
s1=json.load(open(D/"screening.json"))["records"]; s2=json.load(open(D/"complementary_screening.json"))["records"]
for x in s1:
    v=f'Q1-{int(x["screen_id"]):03d}: {x.get("decision")}'+(f' (priority {x["priority"]})' if x.get("priority") else "")
    if x.get("doi"): dec.setdefault("d:"+ndoi(x["doi"]),v)
    dec.setdefault("t:"+ntitle(x["title"]),v)
for x in s2:
    v=f'Q2-{x["id"]}: {x.get("decision")}'+(f' (priority {x["priority"]})' if x.get("priority") else "")
    if x.get("doi"): dec.setdefault("d:"+ndoi(x["doi"]),v)
    dec.setdefault("t:"+ntitle(x["title"]),v)
PRI=["abstract","doi","pages","keywords","author-keywords","volume","number","journal","booktitle","publisher","url"]
keys=Counter(); out=[]; nodec=0
for g in groups:
    best=max(g,key=lambda r:(sum(1 for k in PRI if r["f"].get(k)),len(r["f"])))
    f=OrderedDict(best["f"])
    for r in g:
        for k,v in r["f"].items():
            if k not in f or not f[k]: f[k]=v
    for k in ("unique-id","web-of-science-index","times-cited","usage-count-last-180-days","usage-count-since-2013","cited-references","number-of-cited-references","research-areas","web-of-science-categories","source","art_number","note","affiliations","correspondence-address","funding-text","funding-details","references","coden","abbrev_source_title","eissn","esi-highly-cited-paper","esi-hot-paper","da","doc-delivery-number","journal-iso","oa","type","publication_stage","language","orcid-numbers","researcherid-numbers","affiliation","book-group-author","isbn","issn","pubmed_id","sponsors","organization","conference-title","early access date"): f.pop(k,None)
    a=f.get("author",""); first=a.split(" and ")[0]; last=first.split(",")[0] if "," in first else first.split()[-1] if first.split() else "Anon"
    last=re.sub(r'[^A-Za-z]','',unicodedata.normalize("NFKD",re.sub(r'[{}\\]','',last)).encode("ascii","ignore").decode()) or "Anon"
    words=[w for w in re.findall(r'[A-Za-z0-9]+',unicodedata.normalize("NFKD",re.sub(r'[{}\\]','',f.get("title",""))).encode("ascii","ignore").decode()) if w.lower() not in("a","an","the","on","of","for","in","and","to","with","towards","toward")]
    base=f"{last}{f.get('year','')}{(words[0].capitalize() if words else '')}"
    keys[base]+=1; key=base if keys[base]==1 else base+chr(96+keys[base])
    d=ndoi(f.get("doi")); sd=dec.get("d:"+d) if d else None
    sd=sd or dec.get("t:"+ntitle(f.get("title")))
    if not sd: nodec+=1
    f["x-search-sources"]="; ".join(sorted({f'{r["q"]}/{r["db"]}' for r in g}))
    if sd: f["x-screening"]=sd
    out.append((best["typ"],key,f))
# fix duplicated keys where first occurrence lacked suffix: fine
out.sort(key=lambda e:e[1].lower())
lines=[f"% Deduplicated union of the four literature-search exports (Q1 AAR, Q2 listener-steered devices; WoS + Scopus).",
       f"% Dedup: normalized DOI, then normalized title. Most complete record kept, missing fields merged.",
       f"% x-search-sources = query/database that returned it; x-screening = screening decision (SCREENING.md).",""]
for typ,key,f in out:
    lines.append(f"@{typ}{{{key},")
    lines+= [f"  {k} = {{{v}}}," for k,v in f.items() if v.strip()]
    lines[-1]=lines[-1].rstrip(",")
    lines.append("}\n")
Path(sys.argv[1]).write_text("\n".join(lines),encoding="utf-8")
both=sum(1 for g in groups if len({r["q"] for r in g})==2)
q1=sum(1 for g in groups if any(r["q"]=="Q1" for r in g)); q2only=sum(1 for g in groups if all(r["q"]=="Q2" for r in g))
print(json.dumps(dict(per_file=counts,raw=len(recs),unique=len(groups),dup_removed=len(recs)-len(groups),q1_unique=q1,q2_only=q2only,in_both_queries=both,without_screening_match=nodec),indent=1))
