"""Reference time coordinates, including declared measure tempo changes.

No detector output is used. Matching windows and explicit exclusions are the
ROUND-07 rules. The constant-tempo path stays byte-for-byte mathematical policy.
"""
import bisect

def variable_tempo(ref):
    return any(b.get('bpm',ref['bpm'])!=ref['bpm'] for b in ref['bars'])

def timeline(ref):
    cursor=ref['first_downbeat_seconds'];rows=[]
    for b in ref['bars']:
        bpm=b.get('bpm',ref['bpm']);n,d=map(int,b.get('time_signature',ref.get('time_signature','4/4')).split('/'))
        duration=n*240/d/bpm
        rows.append(dict(number=b['number'],start=cursor,end=cursor+duration,bpm=bpm,bar=b))
        cursor+=duration
    return rows

def union_times(ref):
    if not variable_tempo(ref):
        from scripts.round07_live_prepare import union_times as original_union_times
        return original_union_times(ref)
    values=[]
    for row in timeline(ref):
        for h in row['bar']['hits']:
            if h.get('tick') is not None and not h.get('exclude_from_grid') and not h.get('uncertain'):
                values.append(row['start']+h['tick']*15/row['bpm'])
    groups=[]
    for value in sorted(set(values)):
        if groups and value-groups[-1][0]<=.030:groups[-1].append(value)
        else:groups.append([value])
    return [sum(g)/len(g) for g in groups]

def selected_time(ref,time):
    first=ref['first_downbeat_seconds']
    if time<first-.05:return False
    selected=set(ref['selected_measures'])
    if not variable_tempo(ref):return int((time-first)/(15/ref['bpm'])//16)+1 in selected
    rows=timeline(ref);i=bisect.bisect_right([r['start'] for r in rows],time)-1
    return i>=0 and time<rows[i]['end'] and rows[i]['number'] in selected
