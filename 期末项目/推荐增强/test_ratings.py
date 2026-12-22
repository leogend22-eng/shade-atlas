"""Synthetic, in-memory checks only. No reviewer exports are written."""
import unittest
from score_ratings import BASE,read,evaluate_file,agreement

class RatingTests(unittest.TestCase):
    def setUp(self):
        self.a=[dict(r,reviewer='TestA',grade='1') for r in read(BASE/'盲评清单.csv')]
        self.b=[dict(r,reviewer='TestB') for r in reversed(self.a)]

    def test_shape(self):
        raw,summary=evaluate_file(self.a)
        self.assertEqual((len(self.a),len(raw),len(summary)),(350,972,18))
        self.a[0]['grade']='NA'
        raw,summary=evaluate_file(self.a)
        self.assertEqual((len(raw),summary[0]['excluded']),(936,1))

    def test_invalid(self):
        for data in (self.a[:-1],self.a[1:]+self.a[1:2],self.a[:-1]+self.b[:1]):
            with self.assertRaises(ValueError):evaluate_file(data)

    def test_agreement(self):
        def result():return agreement([self.a,self.b])[0]
        self.assertEqual(result()['linear_kappa'],'NA')
        self.a[0]['grade']=self.b[-1]['grade']='0'
        self.a[1]['grade']=self.b[-2]['grade']='2'
        self.assertEqual(result()['linear_kappa'],1)
        self.b[-1]['grade']='2'
        self.b[-2]['grade']='0'
        self.a[2]['grade']='NA'
        r=result()
        self.assertEqual((r['extreme'],r['comparable'],r['excluded_na']),(2,349,1))
        self.assertLess(r['linear_kappa'],0)

if __name__=='__main__':unittest.main()
