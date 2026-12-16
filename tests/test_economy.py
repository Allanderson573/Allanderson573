import unittest
from datetime import timedelta
from economy import JOBS, DAILY_MIN, DAILY_MAX, DAILY_COOLDOWN, WORK_COOLDOWN
from database import GALEAO

class EconomyRulesTests(unittest.TestCase):
    def test_professions_have_valid_salaries(self):
        self.assertEqual(set(JOBS), {"wandmaker","healer","auror","herbologist","magizoologist","shopkeeper"})
        self.assertEqual({v["salary"] for v in JOBS.values()}, {2*GALEAO,3*GALEAO,4*GALEAO,5*GALEAO})
    def test_reward_and_cooldowns(self):
        self.assertEqual((DAILY_MIN,DAILY_MAX),(GALEAO,3*GALEAO))
        self.assertEqual(DAILY_COOLDOWN,timedelta(hours=24))
        self.assertEqual(WORK_COOLDOWN,timedelta(hours=20))

if __name__ == "__main__":
    unittest.main()
