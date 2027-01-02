import os, shutil
from synth import record
record(['We put it off.','Where should I put this?'])
os.mkdir('output')
for i in range(2):shutil.move(f'answer-{i}.wav','output/')
