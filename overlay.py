"""Build a private asset copy. Leave Steam's own shaders untouched."""
from pathlib import Path
import sys, subprocess

def build(assets, target):
    assets, target = Path(assets).resolve(), Path(target).absolute()
    target.mkdir(parents=True, exist_ok=False)
    subprocess.run(['cp','-a','--reflink=auto',str(assets)+'/.',str(target)], check=True)
    header=target/'shaders/common_softblending.h'
    header.write_text('#if SOFTBLENDING\n'+header.read_text()+'\n#endif\n')

    # The Linux player tries to bind even inactive sampler defaults.
    for name in ['genericparticle','genericropeparticle','generic4','billboard4']:
        shader=target/'shaders'/(name+'.frag')
        if shader.is_file():
            shader.write_text(''.join(line.partition('//')[0].rstrip()+'\n' if '_rt_FullDepthBuffer' in line else line for line in shader.read_text().splitlines(True)))

if __name__ == '__main__':
    build(*sys.argv[1:])
