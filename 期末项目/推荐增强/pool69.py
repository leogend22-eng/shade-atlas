"""Empirical rank evidence with a smoothed training-fold prior."""
import numpy as np

def evidence(q,y,fold):
    # For each class estimate P(rank | true label) / P(rank | other labels).
    # rank = first / second / third / absent. Shrink sparse counts toward a fixed reference.
    out=np.zeros_like(q)
    ranks=(q[:,:,None]==np.array([.6,.3,.1,0])).argmax(2)
    for k in np.unique(fold):
        train=(fold!=k)&(q.sum(1)>0)
        test=(fold==k)&(q.sum(1)>0)
        for c in range(9):
            pos=train&(y==c)
            neg=train&(y!=c)
            counts=lambda m:np.bincount(ranks[m,c],minlength=4)
            pp=(counts(pos)+np.array([2.,1.,1.,2.]))/(pos.sum()+6)
            pn=(counts(neg)+np.array([1.,1.,1.,6.]))/(neg.sum()+9)
            out[test,c]=(pos.sum()+1)*(pp/pn)[ranks[test,c]]
    return out/np.maximum(out.sum(1,keepdims=True),1e-12)
