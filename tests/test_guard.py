"""Layout invariants for the pen board."""
import unittest
from copy import deepcopy
from guard import layout
from formula import page
from hand import bounds

class LayoutTests(unittest.TestCase):
    def test_stacked_fraction_moves_as_a_unit(self):
        s=page()
        s.line(60,110,430,110)
        s.label(85,123,axis='y').frac('T_s','2')
        old=deepcopy(s.b.traces)
        state=layout(s)
        self.assertFalse(state['unresolved'])
        self.assertEqual(len(state['moves']),1)
        delta=state['moves'][0]
        self.assertGreater(delta['dy'],0)
        self.assertEqual(delta['dx'],0)
        self.assertEqual(old[0],s.b.traces[0])
        for a,b in zip(s.b.traces[1:],old[1:]):
            for (x,y,p),(u,v,w) in zip(a.points,b.points):
                self.assertEqual((x,p),(u,w))
                self.assertAlmostEqual(y-v,delta['dy'])
        self.assertFalse(layout(s)['moves'])

    def test_pinned_or_blocked_needs_review(self):
        for axis in ('x','fixed'):
            s=page()
            s.line(60,161,790,161)
            s.label(340,150,axis=axis).t('1')
            old=deepcopy(s.b.traces)
            state=layout(s)
            self.assertTrue(state['unresolved'])
            self.assertEqual(s.b.traces,old)

    def test_equal_signs_and_offsets(self):
        s=page()
        s.define('z','1 17 26 14 0 43 26 39')
        a=s.row(80,80).expr('x=0=y=z')
        b=s.row(80,142).expr('x=0=y')
        first=b.items[0]['start']
        before=deepcopy(s.b.traces[first:])
        report=layout(s)
        self.assertGreater(report['swapped_equals'],0)
        self.assertEqual(before,s.b.traces[b.items[0]['start']:])
        self.assertTrue(all(q['stop']-q['start']==2 for q in a.items if q['c']=='='))
        for c,i,n in s.log:
            self.assertEqual(len(s.b.traces[i:i+n]),n)

    def test_row_collision_surfaces(self):
        s=page()
        s.row(100,220).t('1')
        s.row(100,229).t('1')
        self.assertEqual(len(layout(s)['unresolved']),2)

    def test_nested_roots(self):
        for phase in range(24):
            s=page(phase)
            s.row(60,90).frac('1','√2').frac('√{10}','2')
            bars=[i for i,t in enumerate(s.b.traces) if t.group=='bar']
            rads=[i for i,t in enumerate(s.b.traces) if t.group=='sqrt']
            self.assertEqual(len(rads),2)
            for idx,n in zip(rads,(1,2)):
                body=bounds(s.b.traces[idx-n:idx])
                roof=s.b.traces[idx].points[3:]
                self.assertLess(roof[0][0],body[0])
                self.assertGreater(roof[-1][0],body[2])
                self.assertLess(max(p[1] for p in roof),body[1]-2)
            self.assertGreater(bounds(s.b.traces[rads[0]:rads[0]+1])[1],bounds(s.b.traces[bars[0]:bars[0]+1])[3])
            self.assertLess(bounds(s.b.traces[rads[1]:rads[1]+1])[3],bounds(s.b.traces[bars[1]:bars[1]+1])[1])
            s.check()

    def test_root_clearance(self):
        for phase in range(24):
            s=page(phase)
            s.row(80,80).root('2','N_0')
            rad=s.b.traces[-1]
            self.assertEqual(rad.group,'sqrt')
            left,top,right,bot=bounds(s.b.traces[:-1])
            self.assertLess(max(y for x,y,p in rad.points[3:]),top-3)
            self.assertLess(rad.points[3][0],left)
            self.assertGreater(rad.points[-1][0],right)
            s.check()

if __name__=='__main__':
    unittest.main()
