"""Train a small last-block adapter on synthetic memory categorization examples only."""
import argparse
import json
import math
from pathlib import Path

import torch
from torch import nn
from transformers import AutoModelForCausalLM, AutoTokenizer
from safetensors.torch import save_file, load_file

MODEL="HuggingFaceTB/SmolLM2-135M-Instruct"
TRAIN={
    "Goal":["I want to learn Python","My aim is to graduate","Planning to run a race","I hope to start a company","I want to study biology","I plan to learn painting"],
    "Skill":["I can teach algebra","I know Java","Experienced in illustration","I can translate text","I am proficient in calculus","I know how to solder"],
    "Project":["I built a weather app","Designing an irrigation system","I developed a calculator","I am building a telescope","I created a language course","Our team built a drone"],
}
HOLDOUT={
    "Goal":["I want to learn robotics","I plan to finish a novel","I hope to master cycling"],
    "Skill":["I know Rust","I can edit videos","I am proficient in music theory"],
    "Project":["I built a water filter","I developed a game","I am building a chatbot"],
}


class Adapter(nn.Module):
    def __init__(self,base):
        super().__init__()
        self.base=base
        self.down=nn.Linear(base.in_features,8,bias=False)
        self.up=nn.Linear(8,base.out_features,bias=False)
        nn.init.zeros_(self.up.weight)

    def forward(self,x):
        return self.base(x)+self.up(self.down(x))


def run(output):
    torch.manual_seed(12)
    torch.set_num_threads(2)
    tokenizer=AutoTokenizer.from_pretrained(MODEL,trust_remote_code=False)
    tokenizer.pad_token=tokenizer.eos_token
    model=AutoModelForCausalLM.from_pretrained(MODEL,trust_remote_code=False,use_safetensors=True)
    model.requires_grad_(False)
    model.eval()
    final=model.model.layers[-1].self_attn
    final.v_proj=Adapter(final.v_proj)
    final.o_proj=Adapter(final.o_proj)
    params={k:v for k,v in model.named_parameters() if v.requires_grad}
    opt=torch.optim.AdamW(params.values(),lr=0.001)
    labels=list(TRAIN)
    codes=[tokenizer.encode(" "+k,add_special_tokens=False)[0] for k in labels]
    assert len(set(codes))==3

    def batch(data):
        pairs=[(text,i) for i,k in enumerate(labels) for text in data[k]]
        prompts=["Choose Goal, Skill or Project. Note: "+x+"\nCategory:" for x,_ in pairs]
        enc=tokenizer(prompts,padding=True,return_tensors="pt")
        targets=torch.tensor([i for _,i in pairs])
        return enc,targets

    def score(inputs):
        enc,targets=inputs
        h=model.model(**enc,use_cache=False).last_hidden_state
        h=h[torch.arange(len(targets)),enc.attention_mask.sum(1)-1]
        logits=h@model.lm_head.weight[codes].T
        return nn.functional.cross_entropy(logits,targets),int((logits.argmax(1)==targets).sum())

    train,test=batch(TRAIN),batch(HOLDOUT)
    with torch.no_grad():
        baseline,hits=score(test)
    best=float("inf")
    output.mkdir(exist_ok=False,parents=True)
    path=output/"memory.safetensors"
    for step in range(12):
        opt.zero_grad()
        loss,_=score(train)
        if not math.isfinite(loss.item()):
            raise ValueError("Diverged")
        if loss.item()<best:
            best=loss.item()
            save_file({k:v.detach() for k,v in params.items()},str(path),metadata={"model":MODEL,"revision":model.config._commit_hash or "unknown"})
        loss.backward()
        nn.utils.clip_grad_norm_(list(params.values()),1.)
        opt.step()
    with torch.no_grad():
        for k,v in load_file(str(path)).items():
            params[k].copy_(v)
        tuned,correct=score(test)
    print(json.dumps(dict(base=MODEL,revision=model.config._commit_hash,training=18,held_out=9,
        trainable=sum(p.numel() for p in params.values()),before=hits,after=correct,
        baseline_loss=baseline.item(),validation_loss=tuned.item(),train_loss=best)))
    if not math.isfinite(tuned.item()) or not any(p.count_nonzero() for k,p in params.items() if ".up." in k):
        raise ValueError("No valid update")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
