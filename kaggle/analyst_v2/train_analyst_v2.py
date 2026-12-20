"""A5 v2 fallback: LoRA fine-tune of Qwen3.5-2B on a free Kaggle T4 (AutoScientist v2 stalled).
Same hyperparameters as the AutoScientist v1 winner: r=16 alpha=32 dropout=.05, all attn+MLP proj, 3 epochs,
lr 1e-4 cosine, completion-only loss. T4 has no bf16 -> fp16 autocast with fp32 LoRA weights + GradScaler."""
import glob, json, math, os, random, subprocess, sys, time
os.environ.setdefault("USE_HUB_KERNELS", "NO")
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "transformers>=5", "peft"], check=False)
import pandas as pd, torch
from transformers import AutoModelForImageTextToText, AutoTokenizer
from peft import LoraConfig, get_peft_model

csv = glob.glob("/kaggle/input/**/canopy_analyst_train.csv", recursive=True)[0]
df = pd.read_csv(csv)
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-2B")
ex = []
for p, c in zip(df.prompt, df.completion):
    pr = tok.apply_chat_template([{"role": "user", "content": p}], tokenize=False, add_generation_prompt=True, enable_thinking=False)
    pi = tok(pr, add_special_tokens=False)["input_ids"]
    ci = tok(c + "<|im_end|>\n", add_special_tokens=False)["input_ids"]
    ex.append((pi + ci, [-100] * len(pi) + ci))
L = [len(x[0]) for x in ex]
print("rows", len(ex), "max/mean tokens", max(L), sum(L) / len(L), flush=True)
print(repr(pr[-80:]), flush=True)

model = AutoModelForImageTextToText.from_pretrained("Qwen/Qwen3.5-2B", dtype=torch.float16, device_map={"": 0})
model.gradient_checkpointing_enable()
model.enable_input_require_grads()
cfg = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                 target_modules=r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)")
model = get_peft_model(model, cfg)
for n, p in model.named_parameters():
    if p.requires_grad:
        p.data = p.data.float()
model.print_trainable_parameters()
params = [p for p in model.parameters() if p.requires_grad]
opt = torch.optim.AdamW(params, lr=1e-4, weight_decay=0.0)
BS, ACC, EP = 4, 4, 3
steps_total = EP * math.ceil(len(ex) / (BS * ACC))
sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: 0.5 * (1 + math.cos(math.pi * min(s, steps_total) / steps_total)) if s >= 10 else (s + 1) / 11)
scaler = torch.amp.GradScaler("cuda")
model.train()
t0, step = time.time(), 0
random.seed(0)
for ep in range(EP):
    idx = list(range(len(ex))); random.shuffle(idx)
    batches = [idx[i:i + BS] for i in range(0, len(idx), BS)]
    for bi, b in enumerate(batches):
        m = max(len(ex[i][0]) for i in b)
        ids = torch.tensor([ex[i][0] + [tok.pad_token_id] * (m - len(ex[i][0])) for i in b]).cuda()
        lab = torch.tensor([ex[i][1] + [-100] * (m - len(ex[i][1])) for i in b]).cuda()
        att = torch.tensor([[1] * len(ex[i][0]) + [0] * (m - len(ex[i][0])) for i in b]).cuda()
        with torch.autocast("cuda", dtype=torch.float16):
            loss = model(input_ids=ids, attention_mask=att, labels=lab).loss
        scaler.scale(loss / ACC).backward()
        if (bi + 1) % ACC == 0 or bi == len(batches) - 1:
            scaler.unscale_(opt); torch.nn.utils.clip_grad_norm_(params, 1.0)
            scaler.step(opt); scaler.update(); opt.zero_grad(set_to_none=True); sched.step(); step += 1
            if step % 5 == 0:
                print(f"ep {ep} step {step}/{steps_total} loss {loss.item():.4f} {time.time() - t0:.0f}s", flush=True)
out = "/kaggle/working/canopy_analyst_v2"
model.save_pretrained(out); tok.save_pretrained(out)
json.dump({"train_seconds": round(time.time() - t0), "rows": len(ex), "steps": step, "final_loss": loss.item()}, open("/kaggle/working/run_info.json", "w"))
print("done", time.time() - t0, flush=True)
