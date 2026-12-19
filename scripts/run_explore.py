import subprocess, sys
result = subprocess.run(['python', 'scripts/explore.py'], capture_output=True)
sys.stdout.buffer.write(result.stdout)
