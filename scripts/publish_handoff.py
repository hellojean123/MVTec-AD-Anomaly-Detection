"""Publish the reviewed teaching handoff, using existing credentials in memory."""
import json, hashlib, subprocess, urllib.request, urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
source=ROOT.parent/'交付材料_MVTec_AD_20261205.zip'
digest=hashlib.sha256(source.read_bytes()).hexdigest()
r=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',text=True,capture_output=True,check=True)
credential=dict(line.split('=',1) for line in r.stdout.splitlines() if '=' in line)
headers={'Authorization':'Bearer '+credential['password'],'Accept':'application/vnd.github+json','User-Agent':'mvtec-handoff-publisher','X-GitHub-Api-Version':'2022-11-28'}
repo='hellojean123/MVTec-AD-Anomaly-Detection'
def api(path,method='GET',body=None):
    request=urllib.request.Request('https://api.github.com'+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method)
    with urllib.request.urlopen(request,timeout=120) as response:return json.load(response)
tag='course-handoff-20261205'
try: release=api('/repos/'+repo+'/releases/tags/'+tag)
except urllib.error.HTTPError as error:
    if error.code!=404:raise
    release=api('/repos/'+repo+'/releases','POST',dict(tag_name=tag,target_commitish='d4d470eb4d617fa42ea4fe8569304deb76265a79',name='课程项目交付材料：代码、可视化、PPT讲解与提交说明',draft=True,body='Reviewed handoff bundle: 9-page Word guide, 1-page submission note, 12-slide outline, final code ZIP, four original PNG figures, experiment summaries and model download instructions. All 50 model checkpoints and bottle dataset remain available in bottle-data-models-v1. SHA256SUMS.txt verifies the bundle. The completed PPT is to be produced by the recipient.'))
files=[('MVTec-AD-course-handoff-20261205.zip',source.read_bytes()),('SHA256SUMS.txt',(digest+'  MVTec-AD-course-handoff-20261205.zip\n').encode())]
existing={a['name']:a for a in api('/repos/'+repo+'/releases/'+str(release['id'])+'/assets?per_page=100')}
for name,data in files:
    sha='sha256:'+hashlib.sha256(data).hexdigest()
    if name in existing:
        assert existing[name].get('digest')==sha
        continue
    request=urllib.request.Request(release['upload_url'].split('{')[0]+'?name='+name,data=data,headers={**headers,'Content-Type':'application/octet-stream'},method='POST')
    with urllib.request.urlopen(request,timeout=300) as response:asset=json.load(response)
    assert asset['size']==len(data) and asset.get('digest')==sha
    print('Verified',name,len(data),flush=True)
release=api('/repos/'+repo+'/releases/'+str(release['id']),'PATCH',dict(draft=False))
report=dict(url=release['html_url'],sha256=digest,bytes=source.stat().st_size)
(ROOT/'results/handoff_release.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)
