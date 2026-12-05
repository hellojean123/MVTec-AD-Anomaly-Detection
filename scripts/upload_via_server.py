"""Send existing credential through encrypted SSH stdin only, never disk or argv."""
import subprocess
import sys
r=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',text=True,capture_output=True,check=True)
credential=dict(line.split('=',1) for line in r.stdout.splitlines() if '=' in line)
command='cd /ptpool/home/houjianan/mvtec_ad_anomaly_detection && ~/miniconda3/envs/mvtec-ad/bin/python scripts/upload_release.py --stdin-token'
if '--check-auth' in sys.argv:
    command+=' --check-auth'
p=subprocess.Popen(['ssh','H200hjnvpn',command],stdin=subprocess.PIPE,text=True)
p.communicate(credential['password']+'\n')
sys.exit(p.returncode)
