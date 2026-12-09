import argparse, json, csv, time, gc, hashlib, re
from pathlib import Path
from collections import Counter
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, GenerationConfig
from peft import PeftModel

ROOT = Path(__file__).resolve().parent.parent
SYSTEM = 'Bạn là NetAI, trợ lý học tập và chẩn đoán mạng máy tính dành cho sinh viên. Trả lời bằng tiếng Việt, chính xác, rõ ràng và không suy đoán khi thiếu dữ liệu.'
p = argparse.ArgumentParser()
p.add_argument('--quick', action='store_true', help='First 20 test conversations, deterministic pilot')
a = p.parse_args()
source = ROOT / 'dataset/v3/processed/test_v3.jsonl'
raw = source.read_bytes()
records = [json.loads(x) for x in raw.decode('utf-8-sig').splitlines() if x.strip()]
assert len(records) == 199
if a.quick: records = records[:20]
base = ROOT / 'model/Qwen2.5-0.5B-Instruct'
assert torch.cuda.is_available(), 'CUDA unavailable'
device = 'cuda'
dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
tok = AutoTokenizer.from_pretrained(str(base), local_files_only=True)
assert tok.chat_template
out = ROOT / 'training' / ('evaluation_v3_quick' if a.quick else 'evaluation_v3_full')
out.mkdir(parents=True, exist_ok=True)
summary = {'test_sha256': hashlib.sha256(raw).hexdigest(), 'conversations':len(records), 'history_mode':'generated assistant history', 'precision':str(dtype), 'max_new_tokens':256, 'system':SYSTEM, 'models':{}}

def repetition(text):
    words = re.findall(r'\w+',text.casefold())
    grams = list(zip(words,words[1:],words[2:]))
    return round(1-len(set(grams))/len(grams),4) if grams else 0.0

for name, adapter in [('base',None),('v2','NetAI-LoRA-v2'),('v3','NetAI-LoRA-v3')]:
    print('\nLoading:',name,flush=True)
    model = AutoModelForCausalLM.from_pretrained(str(base),torch_dtype=dtype,local_files_only=True)
    if adapter:
        model = PeftModel.from_pretrained(model,str(ROOT/'model'/adapter),is_trainable=False)
    model.to(device).eval()
    config = GenerationConfig(do_sample=False,max_new_tokens=256,repetition_penalty=1.0,pad_token_id=tok.pad_token_id,eos_token_id=tok.eos_token_id)
    rows=[]
    with (out/f'{name}.jsonl').open('w',encoding='utf-8') as f:
        for i,obj in enumerate(records,1):
            msgs=obj['messages']; roles=[m['role'] for m in msgs]
            assert roles == ['system']+['user','assistant']*((len(msgs)-1)//2)
            history=[{'role':'system','content':SYSTEM}]
            for j in range(1,len(msgs),2):
                history.append(msgs[j])
                prompt=tok.apply_chat_template(history,tokenize=False,add_generation_prompt=True)
                inputs=tok(prompt,return_tensors='pt',add_special_tokens=False).to(device)
                if inputs['input_ids'].shape[1]>2048: raise RuntimeError('Context exceeds 2048 tokens')
                torch.cuda.synchronize(); start=time.perf_counter()
                with torch.inference_mode():
                    output=model.generate(**inputs,generation_config=config)
                torch.cuda.synchronize(); elapsed=time.perf_counter()-start
                generated=output[0,inputs['input_ids'].shape[1]:]
                answer=tok.decode(generated,skip_special_tokens=True).strip()
                row={'model':name,'sample_id':i,'turn':(j+1)//2,'question':msgs[j]['content'],'reference':msgs[j+1]['content'],'answer':answer,'seconds':round(elapsed,4),'generated_tokens':len(generated),'token_limit':len(generated)>=256 and int(generated[-1])!=tok.eos_token_id,'trigram_repeat_ratio':repetition(answer)}
                rows.append(row); f.write(json.dumps(row,ensure_ascii=False)+'\n'); f.flush()
                history.append({'role':'assistant','content':answer})
                del inputs,output,generated
            if i%10==0 or i==len(records): print(name,i,'/',len(records),flush=True)
    n=len(rows)
    stats={'turns':n,'mean_seconds':round(sum(r['seconds'] for r in rows)/n,3),'mean_tokens':round(sum(r['generated_tokens'] for r in rows)/n,2),'token_limit_count':sum(r['token_limit'] for r in rows),'repetition_flag_count':sum(r['trigram_repeat_ratio']>=0.30 for r in rows)}
    summary['models'][name]=stats
    print(name,stats,flush=True)
    with (out/'summary.json').open('w',encoding='utf-8') as f: json.dump(summary,f,ensure_ascii=False,indent=2)
    del model; gc.collect(); torch.cuda.empty_cache()
# One row per conversation turn, aligned for manual review.
all_rows={name:[json.loads(l) for l in (out/f'{name}.jsonl').read_text(encoding='utf-8').splitlines()] for name in ('base','v2','v3')}
with (out/'comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:
    fields=['sample_id','turn','question','reference','base','v2','v3','score_base','score_v2','score_v3','notes']
    writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader()
    for b,v2,v3 in zip(all_rows['base'],all_rows['v2'],all_rows['v3']):
        assert (b['sample_id'],b['turn'])==(v2['sample_id'],v2['turn'])==(v3['sample_id'],v3['turn'])
        writer.writerow({**{k:b[k] for k in fields[:4]},'base':b['answer'],'v2':v2['answer'],'v3':v3['answer']})
print('Evaluation completed:',out)
print('Accuracy requires manual review; repetition flags are heuristic.')
