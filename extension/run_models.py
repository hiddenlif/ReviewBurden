"""Local inference with pinned weights. Inputs contain prompts only."""
import os, sys, hashlib, argparse, json, time, platform
from pathlib import Path
from importlib.metadata import version

PINS = {
    "smol17": ("HuggingFaceTB/SmolLM2-1.7B-Instruct","31b70e2e869a7173562077fd711b654946d38674"),
    "qwen15": ("Qwen/Qwen2.5-1.5B-Instruct","989aa7980e4cf806f80c7fef2b1adb7bc71aa306"),
    "qwen3": ("Qwen/Qwen2.5-3B-Instruct","aa8e72537993ba99e69dfaafa59ed015b17504d1"),
    "phi35": ("microsoft/Phi-3.5-mini-instruct","2fe192450127e6a83f7441aef6e3ca586c338b77"),
    "mistral7": ("mistralai/Mistral-7B-Instruct-v0.3","c170c708c41dac9275d15a8fff4eca08d52bab71"),
    "qwen7": ("Qwen/Qwen2.5-7B-Instruct","a09a35458c702b33eeacc393d103063234e8bc28"),
}
def sha(data):
    return hashlib.sha256(data).hexdigest()

def run(task,name,folder):
    os.environ.update(HF_HUB_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
                      HF_HUB_DISABLE_PROGRESS_BARS="1",TOKENIZERS_PARALLELISM="false")
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig,GenerationConfig
    model,rev=PINS[name]
    src=folder/(task+'.json')
    records=json.loads(src.read_bytes())
    assert all(set(x)<=set(('text','id','tier','family')) for x in records)
    local=dict(revision=rev,trust_remote_code=False,local_files_only=True)
    tok=AutoTokenizer.from_pretrained(model,**local)
    tok.padding_side="left"
    if tok.pad_token_id is None:tok.pad_token=tok.eos_token
    nf4=name.endswith('7')
    if name=='smol17':nf4=False
    options={}
    if nf4:
        options["quantization_config"]=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=False,bnb_4bit_compute_dtype=torch.bfloat16)
    torch.manual_seed(0)
    llm=AutoModelForCausalLM.from_pretrained(model,**local,**options,use_safetensors=True,dtype=torch.bfloat16,
            device_map={"":0},attn_implementation="sdpa").eval()
    classes=[tok.encode(s,add_special_tokens=False) for s in ['no','yes']]
    if task=='review':assert [len(t) for t in classes]==[1,1],classes
    meta=dict(model=model,revision=rev,precision='nf4' if nf4 else 'bf16',device=torch.cuda.get_device_name(),
              cuda=torch.version.cuda,python=platform.python_version(),classes=classes,source=sha(src.read_bytes()),
              versions={k:version(k) for k in ('transformers','torch','bitsandbytes','accelerate','tokenizers','safetensors')})
    batch=8 if task=='quality' else 16
    meta.update(batch=batch,script=sha(Path(__file__).read_bytes()))
    start=time.time()
    with torch.inference_mode(),(folder/(task+'-'+name+'.jsonl')).open('x',encoding='utf8') as out:
        print(json.dumps({'meta':meta}),file=out,flush=True)
        for seed in ([0,29,71] if task=='quality' else [0]):
            torch.manual_seed(seed)
            for lo in range(0,len(records),batch):
                rows=records[lo:lo+batch]
                texts=[tok.apply_chat_template([{"role":"user","content":r['text']}],tokenize=False,add_generation_prompt=True)for r in rows]
                enc=tok(texts,padding=True,return_tensors='pt',add_special_tokens=False)
                ids=enc.input_ids.to('cuda')
                mask=enc.attention_mask.to('cuda')
                if task=='quality':
                    sampling=dict(do_sample=True,temperature=.25,top_p=.95,top_k=0) if seed else dict(do_sample=False)
                    cfg=GenerationConfig(**sampling,max_new_tokens=128,use_cache=True,
                          pad_token_id=tok.pad_token_id,eos_token_id=llm.generation_config.eos_token_id)
                    seq=llm.generate(input_ids=ids,attention_mask=mask,generation_config=cfg)
                    result=[dict(text=tok.decode(t,skip_special_tokens=True,clean_up_tokenization_spaces=False),tokens=t.tolist())for t in seq[:,ids.shape[1]:]]
                else:
                    pos=mask.long().cumsum(-1)-1
                    pos.masked_fill_(mask==0,0)
                    logits=llm(input_ids=ids,attention_mask=mask,position_ids=pos,use_cache=False,logits_to_keep=1).logits
                    vals=logits[:,-1,[t[0] for t in classes]].float().tolist()
                    result=[dict(no=u,yes=v)for u,v in vals]
                for r,output in zip(rows,result,strict=True):
                    print(json.dumps(dict(id=r['id'],seed=seed,prompt_sha=sha(r['text'].encode()),**output)),file=out)
                out.flush()
                if lo%128==0 or lo+batch>=len(records):print(name,seed,min(lo+batch,len(records)),round(time.time()-start,1),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument("task",choices=['quality','review'])
    ap.add_argument("model",choices=PINS)
    ap.add_argument("folder",type=Path)
    args=ap.parse_args()
    run(args.task,args.model,args.folder)
