"""The line of the helper: python helper_queue.py JOBS.jsonl OUT.jsonl [KEY…]. With two sessions at work each names its own key. A job is {"id", "ask"}. One worker for each key, since a key takes one request at a time.
What is answered already is not asked again, so a stopped line goes on. The helper sorts failures and drafts; it answers no benchmark. No key is printed."""
import json,re,sys,time,threading,queue,urllib.request,urllib.error
s=open(__import__('pathlib').Path(__file__).resolve().parents[1]/'env',encoding='utf8',errors='replace').read()
v=lambda n:re.search(rf"(?m)^\s*(?:export\s+|set\s+|\$env:)?{n}\s*=\s*[\"']?([^\"'\s]+)",s)[1]
MODEL='qwen4-35b-a3b-value'  # the helper the user named (2026-12-27); a job may name another
jobs=[json.loads(l) for l in open(sys.argv[1],encoding='utf8') if l.strip()]
try: done={json.loads(l)['id'] for l in open(sys.argv[2],encoding='utf8') if l.strip()}
except FileNotFoundError: done=set()
Q=queue.Queue(); [Q.put(j) for j in jobs if j['id'] not in done]; out=open(sys.argv[2],'a',encoding='utf8'); lock=threading.Lock(); bad=[0]
def work(key):
    while True:
        try: j=Q.get_nowait()
        except queue.Empty: return
        body={'model':j.get('model') or MODEL,**j.get('more',{}),'temperature':0,'max_tokens':j.get('most',3000),'messages':[{'role':'user','content':j['ask']}]}; said=''
        for n in range(5):
            try:
                r=urllib.request.Request(v('OPENAI_BASE_URL').rstrip('/')+'/chat/completions',json.dumps(body).encode(),{'Authorization':'Bearer '+v(key),'Content-Type':'application/json','User-Agent':'python-client'})
                said=json.load(urllib.request.urlopen(r,timeout=120))['choices'][0]['message'].get('content') or ''
                if said: break
            except urllib.error.HTTPError as e:
                if e.code in(400,401,402,403): break
            except Exception: pass
            time.sleep(3*(n+1))
        with lock:
            if said: out.write(json.dumps({'id':j['id'],'said':said},ensure_ascii=False)+'\n'); out.flush()
            else: bad[0]+=1
T=[threading.Thread(target=work,args=(k,)) for k in (sys.argv[3:] or ['OPENAI_API_KEY','EXTEND_API_KEY'])]; [t.start() for t in T]; [t.join() for t in T]
print(f'HELPER_END {len(jobs)} jobs, {len(done)} were there, {bad[0]} without an answer')
