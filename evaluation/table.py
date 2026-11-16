from pathlib import Path


def markdown(report):
    gate = 'G3' if report['set'] == 'drums_only' else 'G4'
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
        status = 'PASS' if values['reference']>=30 and values['f1']>=.60 else 'FAIL'
        rows.append(f"| G7 {name} | {values['f1']:.6f}; n={values['reference']} | F1 ≥ 0.60; n ≥ 30 | {status} |")
    rows += ['', 'All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.', '']
    return '\n'.join(rows)
