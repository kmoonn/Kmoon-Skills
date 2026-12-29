import copy
import unittest
from assess import score


class AssessmentTests(unittest.TestCase):
    def setUp(self):
        self.config={'year':2026,'cutoff':'2026-12-31','periods':[{'term':'S1','weeks':[1,2]},{'term':'S2','weeks':[1,2]}],
                     'units':[{'code':'A','name':'职能甲','type':'administrative'},
                              {'code':'B','name':'无任务乙','type':'administrative'},
                              {'code':'T','name':'新学院','type':'teaching','periods':[{'term':'S2','weeks':[1,2]}]}]}
        self.task={'id':'task1','assigned_at':'2026-03-01','due_at':'2026-12-31','responsibility_codes':['A','T'],'percent':100,'status':'进行中'}
        self.data={'meetings':[self.task,dict(self.task,id='nextyear',due_at='2027-01-01')],
                   'reports':[{'id':'a1','unit_code':'A','term':'S1','start_week':1,'end_week':1},
                              {'id':'a2','unit_code':'A','term':'S2','start_week':2,'end_week':2},
                              {'id':'t1','unit_code':'T','term':'S1','start_week':1,'end_week':2},
                              {'id':'t2','unit_code':'T','term':'S2','start_week':1,'end_week':1}],
                   'details':[{'report_id':'a1','plan':'','summary':'已提交'},
                              {'report_id':'a2','plan':'已提交','summary':''},
                              {'report_id':'t1','plan':'原上学期','summary':'有记录也不计'},
                              {'report_id':'t2','plan':'','summary':'已提交'}]}

    def result(self):
        r=score(self.config,self.data)
        return r,{u['code']:u for u in r['unit_results']}

    def test_single_column_content_and_new_unit_scope(self):
        r,u=self.result()
        self.assertFalse(r['provisional'])
        self.assertEqual((u['A']['submitted_weeks'],u['A']['weekly_score']),(2,.5))
        self.assertEqual((u['T']['submitted_weeks'],u['T']['applicable_weeks'],u['T']['total']),(1,2,.5))
        self.assertEqual(u['A']['tasks'],1)
        self.assertEqual(u['T']['tasks'],0)
        self.assertAlmostEqual(u['B']['meeting_score'],u['A']['meeting_score'])

    def test_duplicate_and_many_details_do_not_add_points(self):
        expected=self.result()[1]
        self.data['meetings'].append(copy.deepcopy(self.task))
        self.data['details']*=10
        self.assertEqual(expected,self.result()[1])

    def test_conflicting_ids_fail(self):
        self.data['meetings'].append(dict(self.task,percent=0))
        with self.assertRaises(ValueError): self.result()

    def test_supplement_is_idempotent(self):
        item={'unit_code':'T','term':'S2','week':2,'reason':'用户确认补充'}
        self.config['overrides']={'submitted':[item,item]}
        self.assertEqual(self.result()[1]['T']['total'],1)

    def test_completion_override(self):
        self.task['percent']=0
        self.assertEqual(self.result()[1]['A']['meeting_score'],0)
        self.config['overrides']={'completed':[{'id':'task1','unit_code':'A','reason':'确认已办结'}]}
        self.assertAlmostEqual(self.result()[1]['A']['meeting_score'],1.92)

    def test_no_peer_is_not_free_full_or_zero_score(self):
        self.data['meetings']=[]
        r,u=self.result()
        self.assertTrue(r['provisional'])
        self.assertIsNone(u['B']['total'])
        self.assertEqual(u['T']['total'],.5)

    def test_missing_date_and_outside_supplement_are_flagged(self):
        self.task['due_at']=''
        self.config['overrides']={'submitted':[{'unit_code':'T','term':'S1','week':1,'reason':'不在考核期'}]}
        self.assertTrue(self.result()[0]['provisional'])

    def test_invalid_week_ranges_fail_instead_of_scoring_as_missing(self):
        self.data['reports'][0]['start_week']=3
        with self.assertRaises(ValueError): self.result()
        self.data['reports'][0]['start_week']=1.5
        with self.assertRaises(ValueError): self.result()

    def test_invalid_percentage_is_provisional(self):
        self.task['percent']='bad export'
        self.assertTrue(self.result()[0]['provisional'])

    def test_float_ids_are_rejected(self):
        self.task['id']=1.2345678901234567e18
        with self.assertRaises(ValueError): self.result()


if __name__=='__main__':
    unittest.main()
