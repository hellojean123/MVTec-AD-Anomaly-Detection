"""Use Git Credential Manager in memory; never write or print credentials."""
import hashlib
import json
import subprocess
import time
import urllib.request
import urllib.error
from pathlib import Path
import http.client
import sys
from urllib.parse import urlsplit, quote

REPO='hellojean123/MVTec-AD-Anomaly-Detection'
TAG='bottle-data-models-v1'
root=Path('release_assets')
manifest=json.loads((root/'manifest.json').read_text())
assert manifest['checkpoint_count']==50
for item in manifest['assets']:
    file=root/item['file']
    assert file.parent==root and file.stat().st_size==item['bytes']
    assert hashlib.file_digest(file.open('rb'),'sha256').hexdigest()==item['sha256']
if '--stdin-token' in sys.argv:
    token=sys.stdin.readline().strip()
else:
    result=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',text=True,capture_output=True,check=True)
    credential=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line)
    token=credential['password']
headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'mvtec-course-artifact-uploader'}
def api(path, method='GET', body=None):
    data=json.dumps(body).encode() if body is not None else None
    request=urllib.request.Request('https://api.github.com'+path,data=data,headers=headers,method=method)
    with urllib.request.urlopen(request,timeout=90) as response:
        raw=response.read()
        return json.loads(raw) if raw else None
if '--check-auth' in sys.argv:
    print('Authenticated as', api('/user')['login'])
    sys.exit(0)
try:
    release=api('/repos/'+REPO+'/releases/tags/'+TAG)
except urllib.error.HTTPError as error:
    if error.code!=404: raise
    release=api('/repos/'+REPO+'/releases','POST',dict(tag_name=TAG,target_commitish='main',name='MVTec AD bottle: dataset and all 50 model checkpoints',draft=True,body='Original bottle category dataset and all 48 formal + 2 smoke fitted model checkpoints. Archives preserve run paths, configuration, subsets, predictions and ImageNet weight provenance. See manifest.json for SHA256 and DATA_LICENSE_AND_SOURCES.txt for CC BY-NC-SA 4.0 attribution. Extract model archives at the project root. Large heatmap arrays are not included.'))
assets=api('/repos/'+REPO+'/releases/'+str(release['id'])+'/assets?per_page=100')
existing={a['name']:a for a in assets}
files=sorted([root/a['file'] for a in manifest['assets']]+[root/'manifest.json',root/'DATA_LICENSE_AND_SOURCES.txt'])
for file in files:
    sha=hashlib.file_digest(file.open('rb'),'sha256').hexdigest()
    if file.name in existing:
        a=existing[file.name]
        assert a['size']==file.stat().st_size and a.get('digest')=='sha256:'+sha, 'Existing asset differs: '+file.name
        print('VERIFIED existing',file.name,flush=True)
        continue
    parts=urlsplit(release['upload_url'].split('{')[0]+'?name='+quote(file.name))
    for attempt in range(3):
        if attempt:
            matches=[a for a in api('/repos/'+REPO+'/releases/'+str(release['id'])+'/assets?per_page=100') if a['name']==file.name]
            if matches:
                old=matches[0]
                if old['size']==file.stat().st_size and old.get('digest')=='sha256:'+sha:
                    print('VERIFIED after retry',file.name,flush=True)
                    break
                api('/repos/'+REPO+'/releases/assets/'+str(old['id']),'DELETE')
        connection=http.client.HTTPSConnection(parts.hostname,timeout=300)
        try:
            connection.putrequest('POST',parts.path+'?'+parts.query)
            for key,value in headers.items(): connection.putheader(key,value)
            connection.putheader('Content-Type','application/octet-stream')
            connection.putheader('Content-Length',str(file.stat().st_size))
            connection.endheaders()
            with file.open('rb') as stream:
                sent=0
                while chunk:=stream.read(4*1024*1024):
                    connection.send(chunk)
                    sent+=len(chunk)
                    if sent%(64*1024*1024)==0: print('PROGRESS',file.name,sent,flush=True)
            response=connection.getresponse()
            payload=json.loads(response.read())
            if response.status not in [200,201]: raise RuntimeError('Upload status '+str(response.status))
            assert payload['size']==file.stat().st_size
            assert payload.get('digest')=='sha256:'+sha, 'Server digest mismatch'
            print('UPLOADED verified',file.name,payload['size'],flush=True)
            break
        except Exception as error:
            print('RETRY',file.name,type(error).__name__,flush=True)
            if attempt==2: raise
            time.sleep(3)
        finally:
            connection.close()
expected={p.name for p in files}
assets=api('/repos/'+REPO+'/releases/'+str(release['id'])+'/assets?per_page=100')
assert expected.issubset({a['name'] for a in assets})
release=api('/repos/'+REPO+'/releases/'+str(release['id']),'PATCH',dict(draft=False))
Path('results/release_upload.json').write_text(json.dumps(dict(url=release['html_url'],assets=[dict(name=a['name'],size=a['size'],digest=a.get('digest')) for a in assets]),indent=2))
print('PUBLISHED',release['html_url'],len(assets),'assets',flush=True)
