import sys,getpass,json,os,argparse
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--profile',default=str(Path(__file__).resolve().parents[1]/'profile.json'));args=p.parse_args();cfg=json.load(open(args.profile,encoding='utf-8'))
if os.environ.get('ALUMNI_PYTHON_DEPS'):sys.path.insert(0,os.environ['ALUMNI_PYTHON_DEPS'])
import pymysql
p=os.environ.get('ALUMNI_DB_PASSWORD') or getpass.getpass('Database password: ')
c=pymysql.connect(host=cfg['host'],port=cfg['port'],user=cfg['user'],password=p,database=cfg['database'],charset='utf8mb4',connect_timeout=10,read_timeout=30,cursorclass=pymysql.cursors.DictCursor)
out={}
with c.cursor() as q:
 q.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
 q.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
 q.execute('SELECT NOW() AS snapshot_at, @@session.time_zone AS timezone')
 out['meta']=q.fetchone()
 q.execute("SELECT COUNT(*) AS n,MIN(created_at) AS earliest,MAX(created_at) AS latest,SUM(created_at>%s) AS after_dec1 FROM review_note", (cfg['start_exclusive'],))
 out['review_scope']=q.fetchone()
 q.execute("SELECT * FROM applied_alumni WHERE created_at > %s ORDER BY created_at,id", (cfg['start_exclusive'],))
 out['alumni']=q.fetchall()
 q.execute("SELECT an.id,an.user_id,an.alum_id FROM apply_note an JOIN applied_alumni aa ON aa.id=an.alum_id WHERE aa.created_at > %s ORDER BY an.id", (cfg['start_exclusive'],))
 out['apply']=q.fetchall()
 q.execute('SELECT user_id,invite_code FROM invitation')
 out['invitations']=q.fetchall()
 q.execute("SELECT id,alum_id,user_id,result,created_at FROM review_note WHERE created_at > %s ORDER BY id", (cfg['start_exclusive'],))
 out['reviews']=q.fetchall()
 q.execute('SELECT id,nickname,username,phone,department,position FROM users WHERE id IN (SELECT user_id FROM apply_note UNION SELECT user_id FROM invitation UNION SELECT user_id FROM review_note)')
 out['users']=q.fetchall()
Path(args.output).parent.mkdir(parents=True,exist_ok=True)
with open(args.output,'w',encoding='utf-8') as f:json.dump(out,f,ensure_ascii=False,default=str)
print(json.dumps({'meta':out['meta'],'review_scope':out['review_scope'],'rows':{k:len(v) for k,v in out.items() if isinstance(v,list)}},ensure_ascii=True,default=str))
c.rollback();c.close()
