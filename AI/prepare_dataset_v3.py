import json, random, hashlib
from pathlib import Path
from collections import Counter, defaultdict
root = Path('dataset/v3')
p = root/'processed'
r = root/'review'
source = p/'dataset_v3_cleaned_preliminary.jsonl'
def read(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8-sig').splitlines() if x.strip()]
records = read(source)
assert len(records)==1999
quarantine = {1187,1342,1683,1286,1290}
expected = {1187:'Router-on-a-stick hoạt động ra sao?',1342:'Lệnh ipconfig /flushdns có làm đổi IP máy tính không?',1683:'Sau khi chuyển sang phòng học khác, laptop vẫn giữ IP tĩnh cũ.',1286:'Wi-Fi báo không có Internet, tôi nên bắt đầu thế nào?',1290:'Máy nhận IP 169.254.77.8 và không có gateway.'}
for i,q in expected.items():
    assert records[i-1]['messages'][1]['content']==q, f'ID mismatch: {i}'
active = set(range(1,2000))-quarantine
# Similarity report uses original 2000-record IDs, before deletion of 1343.
def current(i):
    return None if i==1343 else i-int(i>1343)
parent={i:i for i in active}
def find(i):
    while parent[i]!=i:
        parent[i]=parent[parent[i]]; i=parent[i]
    return i
report=json.loads((r/'similarity_report_v3.json').read_text(encoding='utf-8-sig'))
assert report['total_samples']==2000 and len(report['pairs'])==363
edges=[]
for pair in report['pairs']:
    a,b=current(pair['sample_a']),current(pair['sample_b'])
    if a not in active or b not in active: continue
    for i,key,turn in [(a,'question_a','turn_a'),(b,'question_b','turn_b')]:
        assert records[i-1]['messages'][2*pair[turn]-1]['content']==pair[key], f'Similarity ID mismatch: {i}'
    parent[find(a)]=find(b); edges.append((a,b))
groups=defaultdict(list)
for i in sorted(active): groups[find(i)].append(i)
rng=random.Random(42)
blocks=list(groups.values()); rng.shuffle(blocks); blocks.sort(key=len,reverse=True)
target={'train':1596,'validation':199,'test':199}
splits={k:[] for k in target}
for block in blocks:
    k=max(target,key=lambda k:(target[k]-len(splits[k]))/target[k])
    splits[k].extend(block)
owner={i:k for k,ids in splits.items() for i in ids}
assert len(owner)==1994 and set(owner)==active and sum(map(len,splits.values()))==1994
assert all(owner[a]==owner[b] for a,b in edges)
def write(path,ids):
    path.write_text(''.join(json.dumps(records[i-1],ensure_ascii=False)+'\n' for i in ids),encoding='utf-8')
for k,ids in splits.items():
    rng.shuffle(ids); write(p/f'{k}_v3.jsonl',ids)
write(p/'dataset_v3_final.jsonl',sorted(active))
write(r/'quarantine_v3.jsonl',sorted(quarantine))
result={'seed':42,'input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'quarantine_cleaned_ids':sorted(quarantine),'similarity_edges_kept':len(edges),'groups':len(groups),'largest_group':max(map(len,blocks)),'cross_split_candidate_pairs':0,'splits':{k:{'count':len(ids),'cleaned_ids':ids,'multi_turn':sum(len(records[i-1]['messages'])>3 for i in ids)} for k,ids in splits.items()}}
(r/'split_report_v3.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('Input:',len(records),'Quarantined:',len(quarantine),'Final:',len(active))
for k,v in result['splits'].items(): print(k,':',v['count'],'| multi-turn:',v['multi_turn'])
print('Groups:',len(groups),'Largest group:',result['largest_group'])
print('Cross-split flagged pairs: 0')
print('Raw and preliminary data unchanged.')
