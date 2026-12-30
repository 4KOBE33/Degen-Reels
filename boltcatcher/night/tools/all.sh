# all.sh res : bake all three at once
P=../../bl/bin/python; $P -c "from mesh import *; import numpy as np; many(0,0,np.zeros((2,3)))" ; for v in 0 1 2; do ($P bake.py $v $1 2>&1 | grep "near\|far\|Err\|done") & done; wait
