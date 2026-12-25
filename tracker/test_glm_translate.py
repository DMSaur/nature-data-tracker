import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from . import glm_translate as g

class TranslationTests(unittest.TestCase):
    def test_accept_both_json_shapes(self):
        batch={'a':'Tax panel'}
        self.assertEqual(g.validate(batch,{'a':'税收面板'}),g.validate(batch,{'translations':{'a':'税收面板'}}))

    def test_reject_missing_id(self):
        with self.assertRaises(ValueError):g.validate({'a':'A panel'}, {'translations':{'b':'面板'}})

    def test_checkpoint_resume_and_preserve_old_on_quota(self):
        rows=[{'doi':'a','title':'A panel'},{'doi':'b','title':'Tax data'}]
        cache={'a':'旧译文','b':'另一旧译文'}
        cfg={'enabled':True,'model':'glm-4.7','weekly_limit':128}
        with tempfile.TemporaryDirectory() as tmp, patch.object(g,'ROOT',Path(tmp)), patch.object(g,'config',return_value=cfg),patch.object(g,'key_for',return_value='test'):
            with patch.object(g,'request',side_effect=RuntimeError('标准 GLM API 余额不足')):
                self.assertEqual(g.fill(rows,cache,lambda _:None),0)
                self.assertEqual(cache['a'],'旧译文')
            with patch.object(g,'request',return_value=({'a':'面板数据'},{'total_tokens':10})):
                self.assertEqual(g.fill(rows,cache,lambda _:None,limit=1),1)
            self.assertEqual(json.loads((Path(tmp)/'data/titles_zh.json').read_text())['b'],'另一旧译文')
            def response(batch,*args):
                self.assertEqual(list(batch),['b'])
                return {'b':'税收数据'},{}
            with patch.object(g,'request',side_effect=response):
                self.assertEqual(g.fill(rows,cache,lambda _:None),1)

    def test_force_retranslates_previously_reviewed_title(self):
        doi='10.1038/s41597-025-06146-7'
        rows=[{'doi':doi,'title':'Digital supply, use, and input-output tables for China from 2000 to 2020'}]
        cfg={'enabled':True,'model':'glm-4.7','weekly_limit':0}
        with tempfile.TemporaryDirectory() as tmp, patch.object(g,'ROOT',Path(tmp)), patch.object(g,'config',return_value=cfg),patch.object(g,'key_for',return_value='test'):
            with patch.object(g,'request',return_value=({doi:'中国投入产出表'},{})):
                cache={doi:'之前的手工译文'}
                self.assertEqual(g.fill(rows,cache,lambda _:None,force=True),1)
                self.assertEqual(cache[doi],'中国投入产出表')

    def test_preserve_year_range(self):
        with self.assertRaises(ValueError):
            g.validate({'a':'Nighttime lights 1992–2018'},{'a':'1992–201年夜间灯光'})
        self.assertEqual(g.validate({'a':'Data from the 1950s'},{'a':'20世纪50年代的数据'})['a'],'20世纪50年代的数据')
