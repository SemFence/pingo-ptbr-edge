import sys, json, time, os, contextlib, io, re
import numpy as np, torch, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ct2whisper import read, D
from transformers import WhisperConfig, WhisperForConditionalGeneration, WhisperFeatureExtractor
from tokenizers import Tokenizer
run = sys.argv[1]; dev = "mps"
_, _, _, w = read(); nl = lambda p: len({k.split("/")[1] for k in w if k.startswith(p + "/layer_") and k.split("/")[1] != "layer_norm"})
cfg = WhisperConfig(vocab_size=51866, num_mel_bins=128, d_model=1280, encoder_layers=nl("encoder"), decoder_layers=nl("decoder"), encoder_attention_heads=int(w["encoder/num_heads"]), decoder_attention_heads=int(w["decoder/num_heads"]),
    encoder_ffn_dim=5120, decoder_ffn_dim=5120, max_source_positions=1500, max_target_positions=448, activation_function="gelu", pad_token_id=50257, bos_token_id=50257, eos_token_id=50257, decoder_start_token_id=50258)
sd = {}; T = lambda a: torch.from_numpy(np.array(a))
def lin(dst, src): sd[dst + ".weight"] = T(w[src + "/weight"]); sd[dst + ".bias"] = T(w[src + "/bias"])
def ln(dst, src): sd[dst + ".weight"] = T(w[src + "/gamma"]); sd[dst + ".bias"] = T(w[src + "/beta"])
def split(dsts, src):
    for a in ("weight", "bias"):
        for d, x in zip(dsts, np.split(w[src + "/" + a], len(dsts), 0)): sd[d + "." + a] = T(x)
for side in ("encoder", "decoder"):
    M = "model." + side
    sd[M + ".embed_positions.weight"] = T(w[side + "/position_encodings/encodings"]); ln(M + ".layer_norm", side + "/layer_norm")
    for i in range(nl(side)):
        a, b = f"{M}.layers.{i}", f"{side}/layer_{i}"
        split([f"{a}.self_attn.{q}_proj" for q in "qkv"], b + "/self_attention/linear_0"); lin(a + ".self_attn.out_proj", b + "/self_attention/linear_1"); ln(a + ".self_attn_layer_norm", b + "/self_attention/layer_norm")
        if side == "decoder":
            lin(a + ".encoder_attn.q_proj", b + "/attention/linear_0"); split([f"{a}.encoder_attn.{q}_proj" for q in "kv"], b + "/attention/linear_1"); lin(a + ".encoder_attn.out_proj", b + "/attention/linear_2"); ln(a + ".encoder_attn_layer_norm", b + "/attention/layer_norm")
        lin(a + ".fc1", b + "/ffn/linear_0"); lin(a + ".fc2", b + "/ffn/linear_1"); ln(a + ".final_layer_norm", b + "/ffn/layer_norm")
for c in ("conv1", "conv2"): lin("model.encoder." + c, "encoder/" + c)
sd["model.decoder.embed_tokens.weight"] = T(w["decoder/embeddings/weight"]); sd["proj_out.weight"] = T(w["decoder/projection/weight"])
m = WhisperForConditionalGeneration(cfg).half(); r = m.load_state_dict(sd, strict=False); print("faltando", [k for k in r.missing_keys if "k_proj.bias" not in k], "k_bias max", max(float(sd[k].abs().max()) for k in sd if "k_proj.bias" in k), "sobrando", [k for k in r.unexpected_keys if "k_proj.bias" not in k])
m = m.to(dev).eval(); fe = WhisperFeatureExtractor(feature_size=128); tok = Tokenizer.from_file(D + "tokenizer.json")
P = [tok.token_to_id(t) for t in ("<|startoftranscript|>", "<|pt|>", "<|transcribe|>", "<|notimestamps|>")]; EOT = tok.token_to_id("<|endoftext|>"); assert None not in P, P
@torch.no_grad()
def transcribe(wavs):
    x = fe([sf.read(p, dtype="float32")[0] for p in wavs], sampling_rate=16000, return_tensors="pt").input_features.to(dev).half()
    enc = m.model.encoder(x); ids = torch.tensor([P] * len(wavs), device=dev); past = None; cur = ids; out = [[] for _ in wavs]; done = [False] * len(wavs)
    for _ in range(224):
        o = m(encoder_outputs=enc, decoder_input_ids=cur, past_key_values=past, use_cache=True); past = o.past_key_values
        lg = o.logits[:, -1].float(); lg[:, EOT + 1:] = -1e9; n = lg.argmax(-1).tolist()
        for i, t in enumerate(n):
            if done[i]: continue
            if t == EOT: done[i] = True
            else: out[i].append(t)
        if all(done): break
        cur = torch.tensor([[t] for t in n], device=dev)
    return [tok.decode(o).strip() for o in out]
rows = json.load(open(f"{run}/manifest.json")); t0 = time.time()
for v in ("F_s4", "M_sm4"):
    mine = [r for r in rows if r["voice"] == v]; os.makedirs(f"{run}/scores/{v}", exist_ok=True)
    for i in range(0, len(mine), 10):
        for r, p in zip(mine[i:i + 10], transcribe([r["wav"] for r in mine[i:i + 10]])): r["pred_text"] = p
    with open(f"{run}/scores/{v}/minimax_pt.jsonl", "w") as f:
        for r in mine: d = sf.info(r["wav"]).duration; f.write(json.dumps({"audio_filepath": r["wav"], "duration": d, "time": d / 150, "text": r["text"], "pred_text": r["pred_text"]}, ensure_ascii=False) + "\n")
print(run, f"transcrito em {time.time()-t0:.0f} s")
sys.path.insert(0, os.path.expanduser("~/Projects/fun/open-tts-leaderboard"))
from normalizer import eval_utils
for v in ("F_s4", "M_sm4"):
    b = io.StringIO()
    with contextlib.redirect_stdout(b): eval_utils.score_results(f"{run}/scores/{v}", language="pt")
    print(run, v, re.findall(r"WER = [\d.]+ %", b.getvalue()))
