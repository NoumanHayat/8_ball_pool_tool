import math

try:  # inside the package (tests/ folder)
    from pool_aim import geometry as g
except ImportError:  # next to geometry.py
    import geometry as g
R=(0.0,0.0,1000.0,500.0)
S=(200.0,250.0)
D=(math.cos(math.radians(-35)), math.sin(math.radians(-35)))

def close(a,b,t=1e-6): return abs(a-b)<t

def test_ideal_matches_plain():
    a=g.bank_segments(S,D,R,4)
    b,stop=g.bank_segments_force(S,D,R,g.ForceProfile(),4,1000)
    assert stop is None and len(a)==len(b)
    for (p,q),(r,s) in zip(a,b):
        assert math.dist(p,r)<1e-6 and math.dist(q,s)<1e-6

def test_lower_restitution_flattens_angle():
    ideal,_=g.bank_segments_force(S,D,R,g.ForceProfile(),2,1000)
    soft,_=g.bank_segments_force(S,D,R,g.ForceProfile(restitution=0.8),2,1000)
    assert ideal[0]==soft[0]
    (p,q),(r,s)=soft[0],soft[1]
    (p2,q2),(r2,s2)=ideal[0],ideal[1]
    # second leg rises less steeply (smaller |dy/dx|)
    assert abs((s[1]-r[1])/(s[0]-r[0])) < abs((s2[1]-r2[1])/(s2[0]-r2[0]))

def test_range_stops_ball():
    segs,stop=g.bank_segments_force(S,D,R,g.ForceProfile(range_tables=1.0),4,1000)
    assert stop is not None and close(g.path_length(segs)<=1000+1e-6 and 1,1)
    assert g.path_length(segs)<=1000+1e-6

def test_range_shrinks_after_bounce():
    # with e<1 the same range stops sooner than with e=1
    a,_=g.bank_segments_force(S,D,R,g.ForceProfile(1.0,1.0,2.0),4,1000)
    b,_=g.bank_segments_force(S,D,R,g.ForceProfile(0.8,1.0,2.0),4,1000)
    assert g.path_length(b)<g.path_length(a)

def test_solve_restitution_roundtrip():
    prof=g.ForceProfile(restitution=0.86)
    segs,_=g.bank_segments_force(S,D,R,prof,2,1000)
    mid=((segs[1][0][0]+segs[1][1][0])/2,(segs[1][0][1]+segs[1][1][1])/2)
    e=g.solve_restitution(S,D,R,mid)
    assert e is not None and close(e,0.86,1e-6)

def test_solve_restitution_vertical_rail():
    d=(math.cos(math.radians(20)), math.sin(math.radians(20)))
    prof=g.ForceProfile(restitution=0.9)
    segs,_=g.bank_segments_force(S,d,R,prof,2,1000)
    mid=((segs[1][0][0]+segs[1][1][0])/2,(segs[1][0][1]+segs[1][1][1])/2)
    assert close(g.solve_restitution(S,d,R,mid),0.9,1e-6)

def test_solve_range_roundtrip():
    prof=g.ForceProfile(0.9,1.0,1.7)
    segs,_=g.bank_segments_force(S,D,R,prof,4,1000)
    target=g.path_length(segs)
    r=g.solve_range(S,D,R,g.ForceProfile(0.9),target,1000)
    assert r is not None and close(r,1.7,1e-3)

def test_bounce_point_reaches_pocket():
    pocket=(1000.0,0.0)
    for ratio in (1.0,0.9,0.8):
        for rail in ("top","bottom"):
            pk=(1000.0,0.0) if rail=="bottom" else (1000.0,500.0)
            h=g.bounce_point_for_pocket(S,pk,rail,R,ratio)
            d=(h[0]-S[0],h[1]-S[1])
            segs,_=g.bank_segments_force(S,d,R,g.ForceProfile(restitution=ratio),2,1000)
            # second leg, extended, passes through the pocket
            (a,b)=segs[1]
            dx,dy=b[0]-a[0],b[1]-a[1]
            miss=abs(dx*(pk[1]-a[1])-dy*(pk[0]-a[0]))/math.hypot(dx,dy)
            assert miss<1e-6,(ratio,rail,miss)

def test_bounce_point_wrong_side():
    assert g.bounce_point_for_pocket((200,250),(1000,0),"bottom",R,1.0) is not None
    assert g.bounce_point_for_pocket((200,500),(1000,0),"bottom",R,1.0) is None
