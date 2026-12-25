"""Run one open-suite condition locally. No model downloads or hosted inference."""
import argparse
import hashlib
import json
import os
import sys
from importlib.metadata import version
from pathlib import Path

import open_suite


MODELS = {
    "qwen3": ("Qwen/Qwen2.5-3B-Instruct", "aa8e72537993ba99e69dfaafa59ed015b17504d1"),
    "qwen7": ("Qwen/Qwen2.5-7B-Instruct", "a09a35458c702b33eeacc393d103063234e8bc28"),
    "phi35": ("microsoft/Phi-3.5-mini-instruct", "2fe192450127e6a83f7441aef6e3ca586c338b77"),
    "mistral7": ("mistralai/Mistral-7B-Instruct-v0.3", "c170c708c41dac9275d15a8fff4eca08d52bab71"),
}
# Isolated lowercase yes and no, encoded without special tokens.
CHOICE_IDS = {"qwen3": (9693, 2152), "qwen7": (9693, 2152),
              "phi35": (4874, 694), "mistral7": (5849, 1476)}
LIMIT = 32
ROOT = Path(__file__).resolve().parent


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def output_file(path):
    path = Path(path).resolve()
    if path.is_relative_to(ROOT) or any((p / ".git").exists() for p in path.parents):
        raise ValueError("Select a new output file outside any Git checkout")
    if path.exists():
        raise FileExistsError(path)
    return path


def new_output(path):
    try:
        return output_file(path)
    except FileExistsError as error:
        raise argparse.ArgumentTypeError(f"File already exists: {path}") from error


def setup(name, precision):
    os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      TOKENIZERS_PARALLELISM="false")
    import torch
    from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig,
                              GenerationConfig)

    model_id, revision = MODELS[name]
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("This runner requires CUDA and bfloat16 support")
    torch.manual_seed(0)
    local = dict(revision=revision, local_files_only=True, trust_remote_code=False)
    tokenizer = AutoTokenizer.from_pretrained(model_id, **local)
    quant = {}
    if precision == "nf4":
        quant["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=False,
            bnb_4bit_compute_dtype=torch.bfloat16)
    model = AutoModelForCausalLM.from_pretrained(
        model_id, **local, use_safetensors=True, dtype=torch.bfloat16, device_map={"": 0},
        attn_implementation="sdpa", **quant).eval()
    layers = sum(type(m).__name__ == "Linear4bit" for m in model.modules())
    if (layers > 0) != (precision == "nf4"):
        raise ValueError("Unexpected quantization")
    eos = model.generation_config.eos_token_id
    stops = [eos] if isinstance(eos, int) else list(eos)
    pad = tokenizer.pad_token_id
    model.generation_config = GenerationConfig(
        do_sample=False, num_beams=1, max_new_tokens=LIMIT, use_cache=True,
        eos_token_id=stops, pad_token_id=stops[0] if pad is None else pad,
        return_dict_in_generate=True, output_logits=True)
    packages = ("torch", "transformers", "bitsandbytes", "accelerate", "tokenizers",
                "huggingface-hub", "safetensors", "numpy")
    meta = dict(python=sys.version.split()[0], packages={p: version(p) for p in packages},
                gpu=torch.cuda.get_device_name(0), cuda=torch.version.cuda, layers_nf4=layers,
                stops=stops, pad=model.generation_config.pad_token_id)
    return torch, tokenizer, model, meta


def generate(torch, tokenizer, model, prompt, stops):
    chat = [{"role": "user", "content": prompt}]
    encoded = tokenizer.apply_chat_template(chat, add_generation_prompt=True,
                                             tokenize=True, return_dict=True, return_tensors="pt")
    ids = encoded["input_ids"].to("cuda")
    with torch.inference_mode():
        result = model.generate(input_ids=ids, attention_mask=encoded["attention_mask"].to("cuda"))
    tokens = result.sequences[0, ids.shape[1]:].tolist()
    if tokens != [int(logits[0].argmax()) for logits in result.logits]:
        raise RuntimeError("Detected non-greedy output")
    # Drop only the actual terminal token. Keep any other markup visible to the scorer.
    content = tokens[:-1] if tokens and tokens[-1] in stops else tokens
    reply = tokenizer.decode(content, skip_special_tokens=False, clean_up_tokenization_spaces=False)
    return dict(reply=reply, tokens=tokens, input_ids_sha256=digest(json.dumps(ids[0].tolist())))


def stimulus(text, order):
    if order == "original":
        return text
    intro, first, second, third, questions, response = text.split("\n\n")
    return "\n\n".join([intro, third, second, first, questions, response])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("order", choices=("original", "reversed"))
    parser.add_argument("output", type=new_output)
    parser.add_argument("--precision", choices=("nf4", "bf16"), default="nf4")
    args = parser.parse_args()
    rows = [(i, stimulus(p, args.order)) for i, p, _ in open_suite.build()]
    torch, tokenizer, model, meta = setup(args.model, args.precision)
    info = dict(suite=open_suite.VERSION, checkpoint=MODELS[args.model][0],
                revision=MODELS[args.model][1], precision=args.precision,
                order=args.order, limit=LIMIT, **meta)
    print(json.dumps(info, sort_keys=True), flush=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        for n, (case_id, prompt) in enumerate(rows, 1):
            try:
                result = generate(torch, tokenizer, model, prompt, meta["stops"])
            except Exception as exc:
                # A runtime failure stops the run. Never regenerate a malformed answer.
                stream.write(json.dumps(dict(id=case_id, reply=None, error=type(exc).__name__,
                                             run=info, prompt_sha256=digest(prompt))) + "\n")
                raise
            row = dict(id=case_id, prompt_sha256=digest(prompt), run=info, **result)
            stream.write(json.dumps(row, sort_keys=True) + "\n")
            stream.flush()
            if n % 12 == 0:
                print(f"{n}/{len(rows)}", flush=True)


if __name__ == "__main__":
    main()
