import unittest
from collections import defaultdict
from app.device_matching import norm, descriptive_matches

class MatchTest(unittest.TestCase):
    def setUp(self):
        self.index=defaultdict(list)
        for id,name,aliases in [('4g','Infinix ZERO 40',['Infinix X6860','X6860']),('5g','Infinix ZERO 40 5G',['X6861']),('s24','Samsung Galaxy S24',['SM-S921B']),('ultra','Samsung Galaxy S24 Ultra',['SM-S928B']),('hp','HP LaserJet M1132',['M1132']),('hp2','HP LaserJet M1132 Pro',[]),('a','Test Model',['ABC123']),('b','Test Model',['ABC124'])]:
            row={'id':id,'name':name}
            for key in {norm(x) for x in [name,*aliases]}:self.index[key].append(row)
    def find(self,q):return [(r['id'],kind) for r,kind in descriptive_matches(q,self.index,lambda r:True)]
    def test_cases(self):
        cases=[('Infinix ZERO 40',[('4g','exact')]),('телефонг Infinix ZERO 40',[('4g','exact')]),('Смартфон Infinix ZERO 40 черный',[('4g','description')]),('Infinix ZERO 40 (без коробки)',[('4g','description')]),('Infinix ZERO 40 разбит экран',[('4g','description')]),('Infinix ZERO 40 5G черный',[('5g','description')]),('Infinix ZERO 40 Pro',[('4g','possible')]),('Samsung Galaxy S24 Ultra 256GB',[('ultra','possible')]),('HP LaserJet M11320',[]),('HP LaserJet M1132 Pro',[('hp2','exact')]),('X6860 в чехле',[('4g','description')]),('Test Model ABC124',[('b','description')]),('Infinix ZERO 40 X6861',[('4g','possible'),('5g','possible')]),('Infinix ZERO 40 какая-то надпись',[('4g','possible')]),('Смартфон Infinix ZERO 40 8/256',[('4g','possible')]),('телефон неизвестный',[])]
        for q,expected in cases:
            with self.subTest(q=q):self.assertEqual(self.find(q),expected)
if __name__=='__main__':unittest.main()
