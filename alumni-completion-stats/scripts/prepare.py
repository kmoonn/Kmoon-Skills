import json,collections,datetime,re,openpyxl
import argparse
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--snapshot',required=True);p.add_argument('--template',required=True);p.add_argument('--output',required=True);p.add_argument('--profile',default=str(Path(__file__).resolve().parents[1]/'profile.json'));args=p.parse_args()
cfg=json.load(open(args.profile,encoding='utf-8'));x=json.load(open(args.snapshot,encoding='utf-8'))
users={r['id']:r for r in x['users']}
x['alumni']=[r for r in x['alumni'] if r['created_at']>cfg['start_exclusive']]
staff_ids=collections.defaultdict(set)
for u in users.values():staff_ids[str(u['username'])].add(u['id'])
if any(len(ids)>1 for ids in staff_ids.values()):raise ValueError('Duplicate usernames: cannot safely join Excel statistics')
notes=collections.defaultdict(list)
for n in x['apply']:notes[n['alum_id']].append(n)
codes={}
for r in x['invitations']:
 if r['invite_code'] in codes and codes[r['invite_code']]!=r['user_id']:raise ValueError('Conflicting invite code')
 codes[r['invite_code']]=r['user_id']
test_ids=set(cfg['test_alumni_ids'])
keys=['category','name','region','company','position','entry_year','graduation_year','education','department','major','phone','deeds','invite_code']
groups=collections.defaultdict(list)
for r in x['alumni']:
 if r['id'] not in test_ids and not notes[r['id']] and r['invite_code'] not in (None,'','null'):groups[tuple(r[k] for k in keys)].append(r)
removed=set();merged={}
for g in groups.values():
 g.sort(key=lambda r:(r['created_at'],r['id']));keep=None
 for r in g:
  if keep and (datetime.datetime.fromisoformat(r['created_at'])-datetime.datetime.fromisoformat(keep['created_at'])).total_seconds()<=cfg['duplicate_window_seconds']:
   removed.add(r['id']);merged.setdefault(keep['id'],[]).append(r['id'])
  else:keep=r
def year(v):
 if v in (None,'','null'):return None
 m=re.search(r'\b(?:19|20)\d{2}\b',str(v));return m.group() if m else str(v)
rows=[];rec=collections.Counter();unmatched=[]
for r in x['alumni']:
 if r['id'] in removed|test_ids:continue
 for n in notes[r['id']] or [None]:
  uid=n['user_id'] if n else codes.get(r['invite_code']);u=users.get(uid,{})
  method='小程序提交' if n else '由推荐码提交' if uid else '未关联推荐人'
  if uid:rec[(uid,method)]+=1
  else:unmatched.append(r['id'])
  rows.append([r['name'],method,u.get('nickname'),str(u['username']) if u.get('username') is not None else None,u.get('department'),u.get('phone'),r['category'],r['region'],r['company'],r['position'],year(r['entry_year']),year(r['graduation_year']),r['education'],r['department'],r['major'],r['phone'],r['deeds'],r['created_at']])
excluded=set(cfg['excluded_usernames']);rev=collections.defaultdict(list)
for r in x['reviews']:
 if r['created_at']>cfg['start_exclusive'] and users[r['user_id']]['username'] not in excluded:rev[r['user_id']].append(r)
base=openpyxl.load_workbook(args.template,data_only=True)
order=[]
for r in list(base.worksheets[1].values)[1:]:
 if r[0] and str(r[1]) not in excluded and str(r[1]) not in order:order.append(str(r[1]))
for uid in sorted({k[0] for k in rec}|set(rev)):
 k=str(users[uid]['username'])
 if k not in excluded and k not in order:order.append(k)
by_staff={str(u['username']):u for u in users.values()};recommend=[];confirm=[]
active_staff={str(users[uid]['username']) for uid in ({k[0] for k in rec}|set(rev))}
order=[k for k in order if k in active_staff and k in by_staff]
for staff in order:
 u=by_staff[staff];uid=u['id'];g=rev[uid];c=collections.Counter(r['result'] for r in g)
 assert not set(c)-{'是校友','非校友','不确定'}
 recommend.append([u['nickname'],staff,u['department'],u['position'],u['phone'],None,rec[(uid,'小程序提交')],rec[(uid,'由推荐码提交')]])
 confirm.append([u['nickname'],staff,u['department'],u['phone'],None,c['是校友'],c['非校友'],c['不确定'],len({r['alum_id'] for r in g})])
active_staff={str(users[uid]['username']) for uid in ({k[0] for k in rec}|set(rev))}
recommend=[r for r in recommend if r[1] in active_staff]
confirm=[r for r in confirm if r[1] in active_staff]
order=[k for k in order if k in active_staff]
cmap={r[1]:r for r in confirm}
border=[str(r[1]) for r in list(base.worksheets[2].values)[1:] if r[0] and str(r[1]) in cmap]
confirm=[cmap[k] for k in border]+[r for r in confirm if r[1] not in border]
audit={'snapshot':x['meta']['snapshot_at'],'raw_alumni':len(x['alumni']),'removed_ids':sorted(removed),'merged':merged,'unmatched_ids':unmatched,'test_ids':sorted(test_ids),'users':len(order),'start_exclusive':cfg['start_exclusive'],'excluded_usernames':cfg['excluded_usernames'],'recommend_count':sum(r[6]+r[7] for r in recommend),'code_count':sum(r[7] for r in recommend),'review_count':sum(sum(r[5:8]) for r in confirm)}
Path(args.output).parent.mkdir(parents=True,exist_ok=True)
json.dump({'detail':rows,'recommend':recommend,'confirm':confirm,'audit':audit},open(args.output,'w',encoding='utf-8'),ensure_ascii=False)
print(json.dumps({**audit,'removed_ids':len(removed),'merged':len(merged),'detail_count':len(rows)},ensure_ascii=False))
