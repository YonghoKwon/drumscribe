"""Incremental inference adapted from Pierfrancesco/ADT_STR v1.0.0 (CC BY-SA 4.0).
https://huggingface.co/Pierfrancesco/adt-str • https://creativecommons.org/licenses/by-sa/4.0/
"""
from typing import NamedTuple

import numpy as np
import torch
from torch.nn import functional as F


def heads(x, attention):
    return x.unflatten(-1, (attention.num_heads, attention.head_dim)).transpose(1, 2)


def attend(attention, q, k, v, mask=None):
    y = F.scaled_dot_product_attention(q, k, v, attn_mask=mask)
    return attention.out_proj(y.transpose(1, 2).flatten(2))


class LayerCache(NamedTuple):
    q: torch.Tensor
    k: torch.Tensor
    v: torch.Tensor
    maxima: torch.Tensor
    output: torch.Tensor


def replace_suffix(previous, start, suffix, axis):
    if start == 0:
        return suffix
    return torch.cat((previous.narrow(axis, 0, start), suffix), dim=axis)


def repair_start(old, k, start, scale):
    """Find earlier queries whose softmax can see an edited or appended future key.

    The upstream additive mask is finite. Its -10000 bias can be dwarfed by
    first-layer logits. A float32 softmax contribution more than 128 below its
    maximum underflows to zero. Leave additional room for GEMM rounding.
    """
    if start == 0:
        return 0
    q = old.q[:, :, :start]
    new_scores = (q @ k[:, :, start:].transpose(-1, -2)).amax(-1)
    if start < old.k.size(2):
        old_scores = (q @ old.k[:, :, start:].transpose(-1, -2)).amax(-1)
        new_scores = torch.maximum(new_scores, old_scores)
    maxima = old.maxima[:, :, :start]
    visible = new_scores * scale - 10000 >= maxima - 128 - maxima.abs() * .0001
    changed = visible.any(dim=(0, 1)).nonzero()
    return int(changed[0, 0]) if len(changed) else start


def advance(layer, x, start, old, memory_kv, mask):
    attn = layer.self_attn
    projected = F.linear(x[:, start:], attn.in_proj_weight, attn.in_proj_bias)
    q, k, v = (heads(t, attn) for t in projected.chunk(3, dim=-1))
    if old is not None:
        q = replace_suffix(old.q, start, q, 2)
        k = replace_suffix(old.k, start, k, 2)
        v = replace_suffix(old.v, start, v, 2)
    scale = attn.head_dim ** -.5
    start = repair_start(old, k, start, scale)
    bias = mask[start:x.size(1), :x.size(1)]
    scores = (q[:, :, start:] @ k.transpose(-1, -2)) * scale + bias
    maxima = scores.amax(-1)
    out = layer.norm1(x[:, start:] + attend(attn, q[:, :, start:], k, v, bias))
    attn = layer.multihead_attn
    query = F.linear(out, attn.in_proj_weight[:attn.embed_dim], attn.in_proj_bias[:attn.embed_dim])
    out = layer.norm2(out + attend(attn, heads(query, attn), *memory_kv))
    out = layer.norm3(out + layer.linear2(layer.activation(layer.linear1(out))))
    if old is not None:
        out = replace_suffix(old.output, start, out, 1)
        maxima = replace_suffix(old.maxima, start, maxima, 2)
    return LayerCache(q, k, v, maxima, out), start


@torch.inference_mode()
def sample(model, src, max_length, start_token, end_token):
    """Greedy decoding with cached cross projections and finite-mask prefix repair."""
    memory = model.encoder(model.project_to_mel(model.compute_spectrogram(src)))
    decoder = model.decoder
    layers = decoder.decoder.layers
    memory_kv = []
    for layer in layers:
        attn = layer.multihead_attn
        width = attn.embed_dim
        kv = F.linear(memory, attn.in_proj_weight[width:], attn.in_proj_bias[width:])
        memory_kv.append(tuple(heads(t, attn) for t in kv.chunk(2, dim=-1)))
    caches = [None] * len(layers)
    mask = memory.new_full((max_length, max_length), -10000).triu_(1)
    active = torch.arange(src.shape[0], device=src.device)
    output = active.new_full((len(active), max_length), end_token)
    output[:, 0] = start_token
    length = 1
    for pos in range(max_length - 1):
        x = decoder.tgt_tok_emb(output[active, :pos + 1])
        x = decoder.positional_encoding(x)
        start = pos
        for i, layer in enumerate(layers):
            caches[i], start = advance(layer, x, start, caches[i], memory_kv[i], mask)
            x = caches[i].output
        token = decoder.generator(x[:, -1]).argmax(dim=-1)
        length = pos + 2
        output[active, pos + 1] = token
        remaining = (token != end_token).nonzero().flatten()
        if not len(remaining):
            break
        if len(remaining) < len(active):
            active = active[remaining]
            caches = [LayerCache(*(t.index_select(0, remaining) for t in entry))
                      for entry in caches]
            memory_kv = [tuple(t.index_select(0, remaining) for t in kv) for kv in memory_kv]
    return output[:, :length]


def _sample_batch(helper, batch):
    src = torch.cat([chunk for _, _, chunk in batch])
    return sample(helper.model, src, helper.cfg.get('inference', {}).get('max_length', 1024),
                  helper.tokenizer.BOS_token, helper.tokenizer.EOS_token).cpu().numpy()


def decode_sources(helper, waves, batch_size):
    """Batch consecutive chunks across source boundaries and restore per-source offsets."""
    from adt_transcriber import _chunk_audio

    chunks = [(name, start, chunk) for name, wave in waves.items()
              for start, chunk in _chunk_audio(wave, helper.chunk_samples)]
    notes = {name: [] for name in waves}
    if not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError('transcription_batch_size must be a positive integer')
    start = 0
    while start < len(chunks):
        batch = chunks[start:start + batch_size]
        try:
            tokens = _sample_batch(helper, batch)
        except torch.cuda.OutOfMemoryError:
            if helper.device.type != 'cuda' or len(batch) == 1:
                raise
            batch_size = max(1, len(batch) // 2)
        else:
            for (name, offset, _), row in zip(batch, tokens):
                part = helper.tokenizer.decode(row)
                if part.numel():
                    part[:, :2] += offset / helper.sample_rate
                    notes[name].append(part)
            start += len(batch)
            continue
        # The exception traceback and its GPU temporaries have left scope.
        torch.cuda.empty_cache()
    return {name: torch.from_numpy(np.unique(torch.cat(parts).numpy(), axis=0))
            if parts else torch.zeros((0, 4)) for name, parts in notes.items()}
