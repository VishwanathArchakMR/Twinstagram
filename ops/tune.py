"""Train a small last-block adapter on synthetic memory categorization examples only."""
import argparse
import json
import math
import sys
from pathlib import Path

import torch
from torch import nn
from transformers import AutoModelForCausalLM, AutoTokenizer
from safetensors.torch import save_file, load_file

MODEL="HuggingFaceTB/SmolLM2-135M-Instruct"
REVISION="12fd25f77366fa6b3b4b768ec3050bf629380bac"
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


def run(output,classify=False):
    torch.manual_seed(12)
    torch.set_num_threads(2)
    tokenizer=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False)
    tokenizer.pad_token=tokenizer.eos_token
    model=AutoModelForCausalLM.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False,use_safetensors=True)
    model.requires_grad_(False)
    model.eval()
    final=model.model.layers[-1].self_attn
    final.v_proj=Adapter(final.v_proj)
    final.o_proj=Adapter(final.o_proj)
    # A pooled readout can use evidence anywhere in the note, without
    # depending on how the tokenizer splits a category name.
    model.category=nn.Linear(model.config.hidden_size,3,bias=False)
    params={k:v for k,v in model.named_parameters() if v.requires_grad}
    opt=torch.optim.AdamW(params.values(),lr=0.002)
    labels=list(TRAIN)

    def batch(data):
        pairs=[(text,i) for i,k in enumerate(labels) for text in data[k]]
        prompts=[x for x,_ in pairs]
        enc=tokenizer(prompts,padding=True,return_tensors="pt")
        targets=torch.tensor([i for _,i in pairs])
        return enc,targets

    def pool(inputs):
        enc,targets=inputs
        h=model.model(**enc,use_cache=False).last_hidden_state
        mask=enc.attention_mask.unsqueeze(-1)
        return nn.functional.normalize((h*mask).sum(1)/mask.sum(1))

    def score(inputs):
        targets=inputs[1]
        h=nn.functional.normalize(pool(inputs)-model.center)
        logits=12*h@nn.functional.normalize(model.category.weight).T
        return nn.functional.cross_entropy(logits,targets),int((logits.argmax(1)==targets).sum())

    if classify:
        note=sys.stdin.read(181).strip()
        if not 1<=len(note)<=180:
            raise ValueError("Supply a single 1–180 character note on stdin")
        weights=load_file(str(output/"memory.safetensors"))
        with torch.no_grad():
            for k,param in params.items():
                param.copy_(weights[k])
            sample=batch({"Goal":[note],"Skill":[],"Project":[]})
            h=nn.functional.normalize(pool(sample)-weights["center"])
            similarities=h@nn.functional.normalize(model.category.weight).T
            print(json.dumps({"suggestion":labels[similarities.argmax().item()],"requires_review":True}))
        return
    train,test=batch(TRAIN),batch(HOLDOUT)
    with torch.no_grad():
        frozen=pool(train)
        model.register_buffer("center",frozen.mean(0))
        model.category.weight.copy_(torch.stack([(frozen[train[1]==i]-model.center).mean(0) for i in range(3)]))
        baseline,hits=score(test)
    best=float("inf")
    output.mkdir(exist_ok=False,parents=True)
    path=output/"memory.safetensors"
    for step in range(20):
        opt.zero_grad()
        loss,_=score(train)
        if not math.isfinite(loss.item()):
            raise ValueError("Diverged")
        if loss.item()<best:
            best=loss.item()
            save_file({**{k:v.detach() for k,v in params.items()},"center":model.center},str(path),metadata={"model":MODEL,"revision":model.config._commit_hash or "unknown"})
        loss.backward()
        nn.utils.clip_grad_norm_(list(params.values()),1.)
        opt.step()
    with torch.no_grad():
        for k,v in load_file(str(path)).items():
            (model.center if k=="center" else params[k]).copy_(v)
        tuned,correct=score(test)
        audit=batch({"Goal":["I aspire to run a bakery","My ambition is to explore space","I want to study law"],
                     "Skill":["I can repair bicycles","I speak French","I know graphic design"],
                     "Project":["I made an app for commuters","Building a new robot","I created an educational website"]})
        _,audit_hits=score(audit)
    print(json.dumps(dict(base=MODEL,revision=model.config._commit_hash,training=18,held_out=9,
        trainable=sum(p.numel() for p in params.values()),before=hits,after=correct,
        additional_test_hits=audit_hits,additional_test_size=9,baseline_loss=baseline.item(),validation_loss=tuned.item(),train_loss=best)))
    if not math.isfinite(tuned.item()) or not any(p.count_nonzero() for k,p in params.items() if ".up." in k):
        raise ValueError("No valid update")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--classify",action="store_true")
    args=parser.parse_args()
    run(args.output,args.classify)
