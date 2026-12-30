import pickle,json,base64,shutil
S='/tmp/claude-0/s/629628539723/scratchpad/w/'; W=S+'night/web/'; parts=[];blob=b''
for v in range(3):
    for e,b in pickle.load(open(S+f'zed2/dead{v}f.pkl','rb')):
        blob+=b'\0'*(-len(blob)%4); e=dict(e)
        for k in 'punbwi': e[k]+=len(blob)
        parts.append(e); blob+=b
    for c in 'cnr': shutil.copy(S+f'zed2/dead{v}_{c}.webp',W)
json.dump({'parts':parts,'data':base64.b64encode(blob).decode()},open(W+'dead.json','w'))
