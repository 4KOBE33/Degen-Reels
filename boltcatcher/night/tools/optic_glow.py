from PIL import Image; import numpy as np
g=(np.asarray(Image.open('g_raw.webp').convert('L')).astype(float)/255)**2; h=np.histogram(g,60); print(np.percentile(g,[5,25,50,75,90,97]))
f=np.percentile(g[g>.004],50); g=np.clip(g-f*1.25,0,1); print(f,g.mean()); Image.fromarray((np.sqrt(g)*255).astype('uint8')).save('optic_g.webp',quality=86)
