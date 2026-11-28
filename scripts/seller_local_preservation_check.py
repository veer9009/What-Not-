"""Read-only comparison of preexisting critical records after synthetic API checks."""
from pathlib import Path
import hashlib
import json
import sys
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from seller_local_database_readiness import target,connect
from psycopg import sql
path=Path(sys.argv[1]);report=json.loads(path.read_text(encoding='utf-8'))
cutoff=datetime.strptime(path.parent.name,'seller-%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc)
results={}
with connect(target()) as connection:
    for table,names in report['columns'].items():
        # Quota buckets are operational request counters, intentionally changed by tests.
        if table=='request_quotas':continue
        query=sql.SQL('SELECT {} FROM public.{}').format(sql.SQL(',').join(map(sql.Identifier,names)),sql.Identifier(table))
        params=()
        seq=connection.execute('SELECT pg_get_serial_sequence(%s,%s)',('public.'+table,'id')).fetchone()[0] if 'id' in names else None
        if seq:
            state=report['sequence_states'].get(seq.split('.')[-1]);assert state is not None
            query+=sql.SQL(' WHERE id <= %s');params=(state[0] if state[1] else state[0]-1,)
        elif 'created_at' in names:
            query+=sql.SQL(' WHERE created_at < %s');params=(cutoff,)
        elif report['before'][table]['count']==0:
            results[table]={'preexisting_count':0,'preserved':True};continue
        rows=sorted(json.dumps(row,default=str,sort_keys=True) for row in connection.execute(query,params))
        actual={'count':len(rows),'sha256':hashlib.sha256('\n'.join(rows).encode()).hexdigest()}
        results[table]={'preexisting_count':actual['count'],'preserved':actual==report['before'][table]}
    counts={t:connection.execute(sql.SQL('SELECT count(*) FROM public.{}').format(sql.Identifier(t))).fetchone()[0] for t in ('users','seller_profiles','products','creative_listings','orders','order_payments','seller_businesses','seller_bookings','product_reviews')}
folder=ROOT/'docs/security/evidence/seller-local-2026-11-28'
output={'critical_record_checks':results,'all_preexisting_checked_rows_preserved':all(r['preserved'] for r in results.values()),'current_counts_including_synthetic_data':counts,'request_quotas':'Excluded from unchanged-record assertion: operational request counters.'}
(folder/'preservation-after-workflows.json').write_text(json.dumps(output,indent=2),encoding='utf-8')
print(json.dumps(output,indent=2))
assert output['all_preexisting_checked_rows_preserved']
