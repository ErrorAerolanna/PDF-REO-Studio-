import pytest
from precision_tools import endpoint

@pytest.mark.parametrize('tool',['rect','ellipse'])
def test_square_constraint(tool):
    assert endpoint(tool,(10,20),(40,30),True)==(40,50)
    assert endpoint(tool,(10,20),(0,0),True,(0,0,100,100))==(0,10)

def test_arrow_constraint():
    x,y=endpoint('arrow',(10,10),(40,30),True)
    assert x==pytest.approx(y)
    x,y=endpoint('arrow',(10,10),(100,70),True,(0,0,40,40))
    assert 0<=x<=40 and 0<=y<=40

def test_clamp_and_normal_drag():
    assert endpoint('pen',(10,10),(-3,999),False,(0,0,100,100))==(0,100)
    assert endpoint('ellipse',(10,10),(35,20))==(35,20)
