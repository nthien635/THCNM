import argparse, json, csv, time, gc, hashlib, re
from pathlib import Path
from collections import Counter
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, GenerationConfig, BitsAndBytesConfig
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
base15 = ROOT / 'model/Qwen2.5-1.5B-Instruct'
models = [('base',base,None,False),('v2',base,'NetAI-LoRA-v2',False),('v3',base,'NetAI-LoRA-v3',False),('base15_nf4',base15,None,True),('v4',base15,'NetAI-QLoRA-1.5B-v4',True)]
names = [x[0] for x in models]
out = ROOT / 'training' / ('evaluation_v4_quick' if a.quick else 'evaluation_v4_full')
out.mkdir(parents=True, exist_ok=True)
# Remove stale summary before a new run; individual results are overwritten.
for f in ('summary.json','comparison.csv'):
    (out/f).unlink(missing_ok=True)
summary = {'test_sha256': hashlib.sha256(raw).hexdigest(), 'conversations':len(records), 'history_mode':'generated assistant history', 'precision':str(dtype), 'max_new_tokens':256, 'system':SYSTEM, 'models':{}}

def repetition(text):
    words = re.findall(r'\w+',text.casefold())
    grams = list(zip(words,words[1:],words[2:]))
    return round(1-len(set(grams))/len(grams),4) if grams else 0.0

for name, base_path, adapter, nf4 in models:
    print('\nLoading:',name,flush=True)
    tok = AutoTokenizer.from_pretrained(str(base_path), local_files_only=True)
    assert tok.chat_template
    kwargs = dict(torch_dtype=dtype, local_files_only=True, low_cpu_mem_usage=True)
    if nf4:
        kwargs.update(quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=dtype), device_map={'':0})
    model = AutoModelForCausalLM.from_pretrained(str(base_path), **kwargs)
    if nf4:
        assert model.is_loaded_in_4bit
    else:
        model.to(device)
    if adapter:
        model = PeftModel.from_pretrained(model,str(ROOT/'model'/adapter),is_trainable=False)
    model.eval()
    torch.cuda.reset_peak_memory_stats()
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
    stats.update(base_model=base_path.name, adapter=adapter, quantization='nf4_double_quant' if nf4 else 'none', peak_allocated_gib=round(torch.cuda.max_memory_allocated()/1024**3,3), peak_reserved_gib=round(torch.cuda.max_memory_reserved()/1024**3,3))
    summary['models'][name]=stats
    print(name,stats,flush=True)
    with (out/'summary.json').open('w',encoding='utf-8') as f: json.dump(summary,f,ensure_ascii=False,indent=2)
    del model; gc.collect(); torch.cuda.empty_cache()
# Align results for manual review, refusing incomplete or mismatched runs.
all_rows = {name:[json.loads(l) for l in (out/f'{name}.jsonl').read_text(encoding='utf-8').splitlines()] for name in names}
expected = sum((len(obj['messages'])-1)//2 for obj in records)
assert all(len(rows)==expected for rows in all_rows.values())
with (out/'comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:
    keys=['sample_id','turn','question','reference']
    fields=keys+names+['score_'+name for name in names]+['notes']
    writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader()
    for group in zip(*(all_rows[name] for name in names)):
        assert all(all(row[k]==group[0][k] for k in keys) for row in group)
        writer.writerow({**{k:group[0][k] for k in keys}, **{name:row['answer'] for name,row in zip(names,group)}})
print('Evaluation completed:',out)
print('Accuracy requires manual review; repetition flags are heuristic.')
