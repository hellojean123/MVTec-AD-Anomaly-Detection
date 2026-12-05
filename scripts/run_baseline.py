import subprocess
import sys
subprocess.run([sys.executable, '-m', 'src.runner', '--baseline'], check=True)
