import unittest
from credit import split_parts, AUTO_CAP, ABSOLUTE_CAP, FINE
from database import GALEAO, SICLE

class CreditTests(unittest.TestCase):
    def test_split_preserves_every_nuque(self):
        self.assertEqual(split_parts(1001,3),[334,334,333])
        self.assertEqual(sum(split_parts(1001,3)),1001)
    def test_parts_bounds(self):
        for n in (0,4):
            with self.assertRaises(ValueError): split_parts(100,n)
    def test_currency_and_limits(self):
        self.assertEqual((GALEAO,SICLE),(493,29))
        self.assertEqual(AUTO_CAP,50*GALEAO)
        self.assertEqual(ABSOLUTE_CAP,200*GALEAO)
        self.assertEqual(FINE,5)

if __name__=="__main__": unittest.main()
