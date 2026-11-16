"""Process-local allocator guard plus Windows dedicated-VRAM sampled evidence."""
import os
import subprocess


def dedicated_bytes():
    if os.name!='nt':return None
    code=("$m=(Get-Counter '\\GPU Process Memory(*)\\Dedicated Usage').CounterSamples | "
          f"Where-Object InstanceName -Like 'pid_{os.getpid()}_*' | Measure-Object CookedValue -Sum; "
          "if($m.Count -gt 0){[long]$m.Sum}")
    try:
        value=subprocess.check_output(['powershell.exe','-NoProfile','-Command',code],
               stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW,timeout=15,text=True).strip()
        return int(value) if value else None
    except (OSError,ValueError,subprocess.SubprocessError):return None


def check(cfg):
    import torch
    value=dedicated_bytes()
    if torch.cuda.max_memory_reserved()>cfg['gpu_budget_gb']*1_000_000_000:
        raise RuntimeError('PyTorch GPU memory budget exceeded')
    if value is not None and value>cfg['gpu_budget_gb']*1_000_000_000:
        raise RuntimeError(f'Windows process dedicated VRAM {value} exceeds9GB')
    return value
