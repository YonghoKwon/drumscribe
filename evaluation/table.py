from pathlib import Path


def markdown(report):
    gate = 'G3' if report['set'].startswith('drums_only') else 'G4'
    micro, per_class, mean = report['thresholds']
    rows = [f"# {report['set']} — raw onset evaluation", '',
            '| Gate / metric | Measured | Required | Result |',
            '|---|---:|---:|---|',
            f"| {gate} overall | {report['track_count']} tracks | coverage + all thresholds | {report['gate']} |",
            f"| micro-F1 | {report['micro']['f1']:.6f} | ≥ {micro:.2f} | {'PASS' if report['micro']['f1']>=micro else 'FAIL'} |"]
    for name, values in report['per_class'].items():
        rows.append(f"| {name} F1 | {values['f1']:.6f} | ≥ {per_class:.2f} | {'PASS' if values['f1']>=per_class else 'FAIL'} |")
    rows.append(f"| track mean F1 | {report['track_mean_f1']:.6f} | ≥ {mean:.2f} | {'PASS' if report['track_mean_f1']>=mean else 'FAIL'} |")
    for name, values in report['detail'].items():
        if report['set'].startswith('drums_only'):
            status = 'PASS' if values['reference']>=30 and values['f1']>=.60 else 'FAIL'
            requirement = 'F1 ≥ 0.60; n ≥ 30'
        else:
            status,requirement = 'REPORT ONLY','not gated for band_mix'
        rows.append(f"| detail {name} | {values['f1']:.6f}; n={values['reference']} | {requirement} | {status} |")
    if info := report.get('reference_velocity_ge_32'):
        rows += ['', '| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |',
                 '|---|---:|---:|',
                 f"| micro | {report['micro']['f1']:.6f} | {info['micro']['f1']:.6f} |",
                 f"| track mean | {report['track_mean_f1']:.6f} | {info['track_mean_f1']:.6f} |"]
        for key in ('per_class', 'detail', 'individual_toms'):
            for name, values in report[key].items():
                rows.append(f"| {key} {name} | {values['f1']:.6f} | {info[key][name]['f1']:.6f} |")
        rows += ['', info['policy'] + '. PASS/FAIL always uses all reference hits.']
    rows += ['', 'All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.', '']
    return '\n'.join(rows)
