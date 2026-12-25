"""Offline regression tests for repository lookup."""
import unittest
from collections import Counter
from .reverse import match, combine

class ReverseTests(unittest.TestCase):
    def setUp(self):
        self.doi = '10.1038/paper'
        self.title = 'Firm-level data for Korean listed corporations'
        self.batch = {self.doi:self.title}
        self.papers = {self.doi:dict(title=self.title, authors='["Myung S."]',pub_date='2026-01-01')}
        self.record = dict(id='10.5281/zenodo.123',titles=['Data for: '+self.title],
                           names=['Myung'],links=[],year=2026,publisher='Zenodo')

    def matches(self,*records):
        return list(match(self.batch, records, self.papers))[0][1]

    def test_title(self):
        self.assertEqual(self.matches(self.record)[0]['source'],'title')

    def test_no_author(self):
        hits=self.matches(dict(self.record,names=[]))
        ds=[]
        candidates=combine(ds,dict(hits=hits),Counter())
        self.assertFalse(ds)
        self.assertEqual(len(candidates),1)

    def test_citing_is_not_supplement(self):
        record=dict(self.record,titles=['Unrelated dataset'],links=[['Cites',self.doi]])
        self.assertFalse(self.matches(record))
        record=dict(self.record,titles=['Supporting data'],links=[['IsSupplementTo',self.doi]])
        self.assertEqual(self.matches(record)[0]['source'],'related')

    def test_versions_and_existing(self):
        versions=[dict(self.record,id='10.5281/zenodo.'+n,links=[['IsVersionOf','10.5281/zenodo.100']]) for n in ['123','101']]
        hits=self.matches(*versions)
        self.assertEqual([x['ident'] for x in hits],['10.5281/zenodo.123'])
        ds=[dict(key='doi:10.5281/zenodo.123',ident='10.5281/zenodo.123')]
        combine(ds,dict(hits=hits),Counter())
        self.assertEqual(len(ds),1)
        self.assertEqual(ds[0]['match'],'title')
