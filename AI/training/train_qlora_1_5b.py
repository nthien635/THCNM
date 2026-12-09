"""NetAI 1.5B: local QLoRA training, isolated smoke test and assistant-only loss."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path

os.environ['TOKENIZERS_PARALLELISM'] = 'false'
import torch
from datasets import Dataset
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import AutoTokenizer, AutoModelForCausalLM, Trainer, TrainingArguments, set_seed, BitsAndBytesConfig

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / 'model/Qwen2.5-1.5B-Instruct'
DATA = ROOT / 'dataset/v3/processed'
MAX_LENGTH = 512
SEED = 42


def load(path, expected):
    rows = [json.loads(x) for x in path.read_text(encoding='utf-8-sig').splitlines() if x.strip()]
    if len(rows) != expected:
        raise ValueError(f'{path}: expected {expected}, got {len(rows)}')
    return rows


def encode(row, tokenizer):
    messages = row['messages']
    roles = [m['role'] for m in messages]
    if len(roles) < 3 or roles != ['system'] + ['user', 'assistant'] * ((len(roles)-1)//2):
        raise ValueError('Invalid role order')
    rendered = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=False)
    spans = []
    for i, m in enumerate(messages):
        if m['role'] != 'assistant':
            continue
        prefix = tokenizer.apply_chat_template(messages[:i], tokenize=False, add_generation_prompt=True)
        completed = tokenizer.apply_chat_template(messages[:i+1], tokenize=False, add_generation_prompt=False)
        if not rendered.startswith(prefix) or not rendered.startswith(completed) or not completed.startswith(prefix):
            raise ValueError('Unexpected chat template prefix')
        end = len(completed.rstrip('\n'))
        if not completed[:end].endswith(tokenizer.eos_token):
            raise ValueError('Missing assistant EOS')
        spans.append((len(prefix), end))
    enc = tokenizer(rendered, add_special_tokens=False, return_offsets_mapping=True, truncation=False)
    ids = enc['input_ids']
    if ids != tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=False):
        raise ValueError('Chat template token mismatch')
    if len(ids) > MAX_LENGTH:
        raise ValueError(f'Length {len(ids)} exceeds {MAX_LENGTH}; no truncation allowed')
    labels = [-100] * len(ids)
    for start, end in spans:
        selected = [j for j, (a,b) in enumerate(enc['offset_mapping']) if b > a and a >= start and b <= end]
        if not selected or ids[selected[-1]] != tokenizer.eos_token_id or len(selected) < 2:
            raise ValueError('Assistant target missing content or EOS')
        for j in selected:
            labels[j] = ids[j]
    return {'input_ids': ids, 'attention_mask': [1]*len(ids), 'labels': labels}


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--smoke', action='store_true')
    mode.add_argument('--train', action='store_true')
    args = parser.parse_args()
    if False and args.train:
        raise SystemExit("Full training is disabled in this smoke-test version.")
    tag = 'smoke_qlora_1_5b' if args.smoke else 'checkpoints_qlora_1_5b'
    ckpt = ROOT / 'training' / tag
    out = ROOT / ('training/smoke_adapter_qlora_1_5b' if args.smoke else 'model/NetAI-QLoRA-1.5B-v4')
    if any(p.exists() and (not p.is_dir() or any(p.iterdir())) for p in (ckpt,out)):
        raise SystemExit('Output already exists. Archive it before starting a new run; nothing overwritten.')
    if not torch.cuda.is_available():
        raise SystemExit('CUDA not available')
    set_seed(SEED)
    print('Mode:', 'SMOKE' if args.smoke else 'FULL', flush=True)
    print('GPU:', torch.cuda.get_device_name(0))
    free,total = torch.cuda.mem_get_info()
    print(f'Free VRAM: {free/1024**3:.2f} / {total/1024**3:.2f} GiB')
    train_path = DATA / 'train_v3.jsonl'
    val_path = DATA / 'validation_v3.jsonl'
    train = load(train_path,1596)
    val = load(val_path,199)
    tokenizer = AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True,use_fast=True)
    if not tokenizer.is_fast or not tokenizer.chat_template or tokenizer.pad_token_id is None:
        raise ValueError('Expected fast Qwen tokenizer with template and padding token')
    train_enc = [encode(row,tokenizer) for row in train]
    val_enc = [encode(row,tokenizer) for row in val]
    print('Validated train / validation:', len(train_enc),len(val_enc))
    print('Max tokens train / validation:',max(len(x['input_ids']) for x in train_enc),max(len(x['input_ids']) for x in val_enc))
    print('Assistant target tokens:',sum(sum(y != -100 for y in x['labels']) for x in train_enc))
    if args.smoke:
        # Stress-test longest rows first; no official model is produced.
        train_enc = sorted(train_enc,key=lambda x:len(x['input_ids']),reverse=True)[:64]
        val_enc = sorted(val_enc,key=lambda x:len(x['input_ids']),reverse=True)[:8]
    def collate(features):
        n = max(len(x['input_ids']) for x in features)
        return {k:torch.tensor([x[k]+[pad]*(n-len(x[k])) for x in features],dtype=torch.long) for k,pad in [('input_ids',tokenizer.pad_token_id),('attention_mask',0),('labels',-100)]}
    bf16 = torch.cuda.is_bf16_supported()
    dtype = torch.bfloat16 if bf16 else torch.float16
    print('Precision:',str(dtype),flush=True)
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=dtype)
    torch.cuda.reset_peak_memory_stats()
    model = AutoModelForCausalLM.from_pretrained(str(MODEL), local_files_only=True, torch_dtype=dtype, quantization_config=quant, device_map={'':0}, low_cpu_mem_usage=True)
    if not model.is_loaded_in_4bit:
        raise RuntimeError('Expected 4-bit model')
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True, gradient_checkpointing_kwargs={'use_reentrant':False})
    print('Loaded NF4 model; prepared for k-bit training', flush=True)
    model.config.use_cache = False
    model = get_peft_model(model,LoraConfig(r=16,lora_alpha=32,lora_dropout=0.05,target_modules=['q_proj','k_proj','v_proj','o_proj'],bias='none',task_type='CAUSAL_LM'))
    for p in model.parameters():
        if p.requires_grad:
            p.data = p.data.float()
    if any(p.requires_grad and 'lora_' not in n for n,p in model.named_parameters()):
        raise RuntimeError('Unexpected trainable base parameter')
    model.print_trainable_parameters()
    training_args = TrainingArguments(output_dir=str(ckpt),num_train_epochs=1 if args.smoke else 3,max_steps=8 if args.smoke else -1,per_device_train_batch_size=1,per_device_eval_batch_size=1,gradient_accumulation_steps=8,learning_rate=1e-4,fp16=not bf16,bf16=bf16,gradient_checkpointing=True,gradient_checkpointing_kwargs={'use_reentrant':False},optim='adamw_torch',lr_scheduler_type='linear',warmup_ratio=0.03,weight_decay=0.01,max_grad_norm=1.0,logging_steps=1 if args.smoke else 10,logging_nan_inf_filter=False,eval_strategy='no' if args.smoke else 'epoch',save_strategy='no' if args.smoke else 'epoch',save_total_limit=2,load_best_model_at_end=not args.smoke,metric_for_best_model='eval_loss',greater_is_better=False,prediction_loss_only=True,report_to='none',seed=SEED,data_seed=SEED,dataloader_num_workers=0,remove_unused_columns=False,label_names=['labels'])
    trainer = Trainer(model=model,args=training_args,train_dataset=Dataset.from_list(train_enc),eval_dataset=Dataset.from_list(val_enc),data_collator=collate)
    baseline = trainer.evaluate()
    if not math.isfinite(baseline['eval_loss']):
        raise RuntimeError('Non-finite baseline loss')
    print('Initial validation loss:',baseline['eval_loss'],flush=True)
    result = trainer.train()
    final = trainer.evaluate()
    if not all(math.isfinite(x) for x in (result.metrics['train_loss'],final['eval_loss'])):
        raise RuntimeError('Non-finite training or validation loss')
    for name,p in model.named_parameters():
        if p.requires_grad and not torch.isfinite(p).all().item():
            raise RuntimeError(f'Non-finite adapter: {name}')
    if not any(p.requires_grad and 'lora_B' in name and torch.count_nonzero(p).item()>0 for name,p in model.named_parameters()):
        raise RuntimeError('No nonzero LoRA B weights: training did not update adapter')
    bad_grad_logs = sum(not math.isfinite(float(x['grad_norm'])) for x in trainer.state.log_history if x.get('grad_norm') is not None)
    bad_loss_logs = sum(not math.isfinite(float(x['loss'])) for x in trainer.state.log_history if x.get('loss') is not None)
    if bad_grad_logs:
        raise RuntimeError('Non-finite gradient norm observed; inspect before saving')
    if bad_loss_logs:
        raise RuntimeError('Non-finite loss observed; inspect training before saving')
    metrics = {'mode':'smoke' if args.smoke else 'train','base_model':str(MODEL),'train_samples':len(train_enc),'validation_samples':len(val_enc),'max_length':MAX_LENGTH,'lora_rank':16,'lora_alpha':32,'lora_dropout':0.05,'learning_rate':1e-4,'epochs':1 if args.smoke else 3,'quantization':'nf4','double_quantization':True,'gradient_accumulation':8,'seed':SEED,'precision':str(dtype),'baseline_metrics':baseline,'training_metrics':result.metrics,'final_metrics':final,'log_history':trainer.state.log_history,'best_checkpoint':trainer.state.best_model_checkpoint,'nonfinite_gradient_logs':bad_grad_logs,'peak_allocated_gib':round(torch.cuda.max_memory_allocated()/1024**3,3),'peak_reserved_gib':round(torch.cuda.max_memory_reserved()/1024**3,3),'train_sha256':hashlib.sha256(train_path.read_bytes()).hexdigest(),'validation_sha256':hashlib.sha256(val_path.read_bytes()).hexdigest()}
    def clean(v):
        if isinstance(v,dict): return {k:clean(x) for k,x in v.items()}
        if isinstance(v,list): return [clean(x) for x in v]
        if isinstance(v,float) and not math.isfinite(v): return None
        return v
    model.config.use_cache = True
    trainer.save_model(str(out))
    tokenizer.save_pretrained(str(out))
    (out/'training_metrics.json').write_text(json.dumps(clean(metrics),ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print('\nNETAI 1.5B QLORA', 'SMOKE COMPLETED' if args.smoke else 'TRAINING COMPLETED')
    print('Initial validation loss:',baseline['eval_loss'])
    print('Training loss:',result.metrics['train_loss'])
    print('Final validation loss:',final['eval_loss'])
    print('Non-finite gradient logs:',bad_grad_logs)
    print('Adapter parameters: All finite; LoRA B updated')
    print('Peak allocated GiB:',metrics['peak_allocated_gib'])
    print('Peak reserved GiB:',metrics['peak_reserved_gib'])
    print('Saved:',out)

if __name__ == '__main__':
    main()

