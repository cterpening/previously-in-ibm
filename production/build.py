import re,json,subprocess,shutil
from pathlib import Path
from html import escape as esc
from urllib.parse import urlsplit, unquote
from datetime import date,timedelta

root=Path(__file__).resolve().parent
out=root/'dist'; src=root/'templates'
inputs=root/'episodes-source'
keys=sorted((x.stem for x in inputs.glob('????-??-??.json')),reverse=True)
assert keys, 'No episodes found'
d={k:json.loads((inputs/f'{k}.json').read_text()) for k in keys}
show='Previously in IBM'
origin='https://cterpening.github.io/previously-in-ibm/'
beacon="<script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{\"token\":\"29d39efc87344347ac1d59279a906d80\"}'></script>"
description='Short, independent briefings on IBM Cloud, watsonx, and the wider IBM ecosystem. What changed and what to check next.'
oldtg=['#a5b9ff','#0d1522','#1b283b','#3b4b64','#b9c8dc','#f3f7ff','#1a2a41']
newtg=['#83c8ff','#0c1625','#162944','#405777','#c0d5ec','#f0f8ff','#143453']
def label(k): return date.fromisoformat(k).strftime('%b %-d, %Y')
def ep(k): return f'episodes/{k}/'
def audio(k): return f'previously-in-ibm-{k}.mp3'
def time(s): return f'{int(s)//60}:{int(s)%60:02d}'
def sub(pattern, repl, s):
    ret,n=re.subn(pattern,lambda m:repl(m) if callable(repl) else repl,s,flags=re.S)
    assert n==1, (pattern,n)
    return ret
def shared(s):
    s=re.sub(r'<link rel="canonical" href="[^"]+">','',s)
    s=s.replace('Previously in <span>IaC</span>','Previously in <span>IBM</span>').replace('Previously in IaC',show)
    s=s.replace('Terraform, OpenTofu, Bicep and provider changes. What changed and what to check next.',description).replace('Terraform, OpenTofu, Bicep and provider changes',description)
    for a,b in zip(oldtg,newtg):s=s.replace(a,b)
    card='<li><a class="series-card" style="--series-card-accent:#a5b9ff" href="https://cterpening.github.io/previously-in-iac/"><strong>Previously in IaC</strong><small>Infrastructure as code, CI/CD, and GitOps</small></a></li>'
    card+='<li><a class="series-card" style="--series-card-accent:#f5a8db" href="https://cterpening.github.io/previously-in-data-platforms/"><strong>Previously in Data Platforms</strong><small>Databricks, Microsoft Fabric, and Snowflake</small></a></li>'
    card+='<li><a class="series-card" style="--series-card-accent:#6fe0b0" href="https://cterpening.github.io/previously-in-microsoft-security/"><strong>Previously in Microsoft Security</strong><small>Defender, Sentinel, Entra, and Purview</small></a></li>'
    card+='<li><a class="series-card" style="--series-card-accent:#ffc584" href="https://cterpening.github.io/previously-in-microsoft-365/"><strong>Previously in Microsoft 365</strong><small>Teams, Copilot, and Microsoft 365 administration</small></a></li>'
    s=s.replace('The same short format for other clouds, AI models and infrastructure as code.','More short briefings on cloud, AI, data platforms, and infrastructure as code.')
    return s.replace('</body>',beacon+'</body>').replace('</a></li></ul></section><section id="about"','</a></li>'+card+'</ul></section><section id="about"').replace('</a></li></ul></section></main>','</a></li>'+card+'</ul></section></main>')
def audio_source(k):
    candidate=inputs/f'{k}.mp3'
    return candidate if candidate.is_file() else out/audio(k)
def check_audio(k):
    path=audio_source(k); assert path.is_file() and path.stat().st_size<5_000_000
    subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(path),'-f','null','-'],check=True)
    j=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_chapters','-show_format','-of','json',str(path)]))
    dur=float(j['format']['duration'])
    assert 70<=dur<=320 and j['format']['tags']['title']==d[k]['title']
    assert [c['tags']['title'] for c in j['chapters']]==[s[0] for s in d[k]['chapters']]
    return dur,[float(c['start_time']) for c in j['chapters']]
dur={k:check_audio(k) for k in keys}
k=keys[0]
oldtitle='Field note: Make a Bicep snapshot fail on purpose'
homepage=shared((src/'index.html').read_text())
head,rest=homepage.split('<section id="highlights"',1)
head=head.replace(oldtitle,esc(d[k]['title'])).replace('previously-in-iac-2026-12-08.mp3',audio(k)).replace('1:44 · AI-generated narration',time(dur[k][0])+' · AI-generated narration').replace('Dec 8, 2026',label(k)).replace('episodes/2026-12-08/',ep(k))
homepage=head+'<section id="highlights"'+rest
homepage=sub(r'(<ul class="series-highlights">).*?(</ul>)',lambda m:m[1]+''.join(f'<li><a href="{ep(k)}#transcript">{esc(x)}</a></li>' for x in d[k]['highlights'])+m[2],homepage)
homepage=homepage.replace('A short briefing for the start of the day. The narration is AI-generated. Episode pages link directly to the original sources.','A short, independent briefing for the start of the day. The show follows IBM Cloud, watsonx, and notable changes across the IBM ecosystem using public sources. Government cloud changes are identified separately when verified. Narration is AI-generated. Coverage dates can precede publication dates.')
archive=shared((src/'archive.html').read_text())
def listing(keys):
    return '\n'+''.join(f'<li><time datetime="{k}">{label(k)}</time><a href="{ep(k)}">{esc(d[k]["title"])}</a></li>\n' for k in keys)
for name,page,keep in [('index.html',homepage,[j for j in keys if date.fromisoformat(k)-date.fromisoformat(j)<=timedelta(days=6)]),('archive.html',archive,keys)]:
    page=sub(r'(<ol class="series-episodes">).*?(</ol>)',lambda m:m[1]+listing(keep)+m[2],page)
    if name=='archive.html':
        page=page.replace('href="#more-shows"','href="./#more-shows"')
    canonical=origin+('archive.html' if name=='archive.html' else '')
    (out/name).write_text(page.replace('</head>',f'<link rel="canonical" href="{canonical}"></head>'))
for k in keys:
    item=d[k]; body=shared((src/'episodes_2026-12-08_index.html').read_text())
    body=body.replace(oldtitle,esc(item['title'])).replace('A practical offline regression check for Bicep refactors, and what to leave to Azure what-if.',esc(item['summary'],quote=True))
    body=body.replace('Dec 8, 2026 · 1:44',f'Coverage: {label(k)} · {time(dur[k][0])}').replace('previously-in-iac-2026-12-08.mp3',audio(k)).replace('../../#archive','../../archive.html')
    publication=item.get('published','2026-12-10')
    body=body.replace(' · '+time(dur[k][0])+'</p><h1>',' · '+time(dur[k][0])+'</p><p class="series-muted">Published '+label(publication)+'</p><h1>',1)
    tr='<h2>Transcript</h2>'
    for i,((h,spoken),t) in enumerate(zip(item['chapters'],dur[k][1])):
        tr+=f'<h3>{time(t)} · {esc(h)}</h3>'
        tr+=''.join(f'<p>{esc(p)}</p>' for p in spoken.split('\n\n'))
        if i==0:tr+='<p><em>[Short original 8-bit cue]</em></p>'
    refs='<h2>Sources</h2><ul>'+''.join(f'<li><a href="{esc(url,quote=True)}">{esc(name)}</a></li>' for name,url in item['sources'])+'</ul>'
    body=sub(r'(<section class="show-text" id="transcript">).*?(</section><section class="show-text" id="sources">).*?(</section></article>)',lambda m:m[1]+tr+m[2]+refs+m[3],body)
    # Use explicit index.html paths for compatibility with both hosts.
    path=out/ep(k); path.mkdir(parents=True,exist_ok=True)
    body=body.replace('</head>',f'<link rel="canonical" href="{origin+ep(k)}"></head>')
    (path/'index.html').write_text(body)
    if audio_source(k)!=(out/audio(k)):
        shutil.copyfile(audio_source(k),out/audio(k))
    assert re.findall(r'<section class="show-text" id="transcript">(.+?)</section>',body,re.S)==[tr]
    assert body.count(audio(k))==2
    assert len({tuple(x) for x in item['sources']})==len(item['sources'])
for p in out.rglob('*.html'):
    html=p.read_text()
    assert 'Bicep snapshot fail' not in html and 'AI-generated narration' in html
    more=re.search(r'<ul class="series-cards">(.+?)</ul>',html,re.S)
    if more:
        assert len(re.findall(r'class="series-card"',more[1]))==9 and 'previously-in-ibm' not in more[1],p
    for href in re.findall(r'(?:href|src)="([^"]+)"',html):
        if href.startswith('https://'):continue
        if href.startswith('#'):
            assert f'id="{href[1:]}"' in html, (p,href)
            continue
        url=urlsplit(href)
        local=p.parent/unquote(url.path)
        if local.is_dir():local=local/'index.html'
        assert local.is_file(),(p,href,local)
        if url.fragment and local.suffix=='.html':
            assert f'id="{unquote(url.fragment)}"' in local.read_text(),(p,href)
    assert re.findall(r'<html lang="en">',html) and html.count(beacon)==1
print(json.dumps({k:{'duration':round(dur[k][0],2),'audio_bytes':(out/audio(k)).stat().st_size,'sources':len(d[k]['sources'])} for k in keys},indent=2))
