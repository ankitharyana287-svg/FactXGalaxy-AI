#!/usr/bin/env python3
"""Create source-grounded draft briefs; never auto-add them to production queue."""
import hashlib, json, re, sys, urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_team import call_openai, call_gemini
INBOX=Path('research-inbox'); OUT=Path('research-drafts'); ALLOWED={'nasa.gov','noaa.gov','esa.int','technologyreview.com','nature.com','sciencedaily.com','reuters.com','apnews.com','bbc.com','bbc.co.uk','theguardian.com','science.org','sciencemag.org','arstechnica.com','phys.org','livescience.com','space.com','scientificamerican.com','newscientist.com'}
class Extractor(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag.lower() in {'script','style','nav','footer','header','noscript','svg'}: self.skip+=1
    def handle_endtag(self,tag):
        if tag.lower() in {'script','style','nav','footer','header','noscript','svg'} and self.skip: self.skip-=1
    def handle_data(self,data):
        if not self.skip and data.strip(): self.parts.append(data.strip())
def fetch(url):
    host=(urlparse(url).hostname or '').lower()
    if not any(host==d or host.endswith('.'+d) for d in ALLOWED): raise ValueError('Unapproved source domain')
    req=urllib.request.Request(url,headers={'User-Agent':'FactXGalaxyResearchDraftBot/1.0'})
    with urllib.request.urlopen(req,timeout=25) as r:
        if not any((urlparse(r.geturl()).hostname or "").lower() == d or (urlparse(r.geturl()).hostname or "").lower().endswith("." + d) for d in ALLOWED): raise ValueError("Redirected to an unapproved source domain")
        raw=r.read(2000000)
    p=Extractor(); p.feed(raw.decode('utf-8',errors='replace')); text=re.sub(r'\s+',' ',' '.join(p.parts)).strip()
    if len(text)<700: raise ValueError('Not enough article text extracted')
    return text[:14000]
def model(prompt):
    for name,fn in [('Gemini',call_gemini),('OpenAI',call_openai)]:
        try:
            value=fn(prompt)
            if value: return name,value
        except Exception as e: print(name+' unavailable: '+str(e)[:300])
    return None,None
def load_lead_records(path):
    """Read one JSON object or safely recover concatenated JSON objects."""
    raw = path.read_text(encoding='utf-8').strip()
    decoder = json.JSONDecoder()
    records = []
    pos = 0
    while pos < len(raw):
        while pos < len(raw) and (raw[pos].isspace() or raw[pos] == ','):
            pos += 1
        if pos >= len(raw):
            break
        try:
            item, end = decoder.raw_decode(raw, pos)
        except json.JSONDecodeError as exc:
            print('Skipping malformed research data in', path.name, ':', str(exc))
            break
        if isinstance(item, dict):
            records.append(item)
        pos = end
    return records

def main():
    OUT.mkdir(exist_ok=True); leads=sorted(INBOX.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True); made=0
    for path in leads:
        if made>=2: break
        records = load_lead_records(path)
        if not records:
            continue
        for lead in records:
            if made>=2: break
            if not isinstance(lead, dict) or not lead.get('source_url') or not lead.get('title'):
                print('Skipping incomplete lead in', path.name)
                continue
            lead_id = str(lead.get('id') or path.stem)
            target=OUT/(lead_id+'.json')
            if target.exists(): continue
            try:
                source=fetch(lead['source_url'])
                source_hash=hashlib.sha256(source.encode('utf-8')).hexdigest()
                source_fetched_at=datetime.now(timezone.utc).isoformat()
                prompt=('Use ONLY this source text; do not invent facts. Create an UNVERIFIED Hindi/Hinglish Shorts draft. Return JSON only with keys title, hook, voiceover (80-115 words), key_points, caveat, scenes (4-7 items each duration_seconds 5-12, caption, visual_type science, visual), description, hashtags, claims_to_check. If unsuitable return {"skip":true,"reason":"..."}.\nTITLE: '+lead['title']+'\nURL: '+lead['source_url']+'\nSOURCE TEXT:\n'+source)
                used,answer=model(prompt)
                if not answer: print('No configured working OpenAI/Gemini key.'); break
                a=answer.find('{'); b=answer.rfind('}')
                draft=json.loads(answer[a:b+1])
                if draft.get('skip'): continue
                required=['title','hook','voiceover','key_points','caveat','scenes','description','hashtags','claims_to_check']
                if any(not draft.get(k) for k in required) or not 4<=len(draft['scenes'])<=7: raise ValueError('Incomplete draft schema')
                draft.update({'sources':[lead['source_url']],'source_name':lead['source_name'],'source_title':lead['title'],'research_model':used,'source_text_sha256':source_hash,'source_fetched_at':source_fetched_at,'source_domain':(urlparse(lead['source_url']).hostname or '').lower(),'source_published':lead.get('published',''),'source_excerpt':source[:1200],'fact_status':'UNVERIFIED — human review required','queue_status':'draft_only','research_lead_id':lead['id'],'draft_id':hashlib.sha256((lead['id']+used).encode()).hexdigest()[:12]})
                target.write_text(json.dumps(draft,ensure_ascii=False,indent=2)+'\n',encoding='utf-8'); lead['research_status']='draft_created_needs_human_review'; path.write_text(json.dumps(lead,ensure_ascii=False,indent=2)+'\n',encoding='utf-8'); made+=1
                print('Draft saved:',target,'via',used,'(not production queued)')
            except Exception as e: print('Draft failed for',path.name,':',str(e)[:500])
    print('Created',made,'research draft(s). Human source review required.')
if __name__=='__main__': main()
