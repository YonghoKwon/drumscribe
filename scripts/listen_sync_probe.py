"""Compare scheduled attacks with the rendered cursor on the AudioContext clock."""
import argparse
from bisect import bisect_left
from statistics import median

from playwright.sync_api import sync_playwright


def measure(page, first=None, last=None):
    loop = first is not None
    if loop:
        for bar in (first, last):
            page.locator(f'.bar-targets [data-bar="{bar}"]').click()
        page.click('#rangeListen')
        page.wait_for_function("lapNumber.textContent==='4회째'", timeout=180000)
    else:
        if page.locator('#dockOptions').is_hidden():
            page.click('#dockToggle')
        page.click('#liveListen')
        page.wait_for_timeout(10000)
    data = page.evaluate("""() => ({notes:liveTelemetry.scoreNotes, samples:liveTelemetry.cursorSamples,
        length:liveTest.plan.segments.reduce((_, s) => s.beat*4 +
            (liveTest.plan.endTime-s.time)*s.bpm/15, 0)})""")
    samples = data['samples']
    times = [row['ctxTime'] for row in samples]
    # Unwrap the cursor so interpolation also measures the downbeat at each wrap.
    def position(row):
        return row['tick'] + (row['lap']-1)*data['length'] if loop else row['tick']
    errors = []
    laps = []
    for note in data['notes']:
        if loop and note['lap'] > 3:
            continue
        i = bisect_left(times, note['time'])
        if not 0 < i < len(samples):
            if loop:
                raise AssertionError(f"Missing cursor samples around {note}")
            continue
        a, b = samples[i-1:i+1]
        fraction = (note['time']-times[i-1])/(times[i]-times[i-1])
        errors.append(position(a)+fraction*(position(b)-position(a))-position(note))
        laps.append(note['lap'])
    if not errors:
        raise AssertionError("No scheduled drum attacks with cursor samples in the chosen range")
    result = dict(attacks=len(errors), laps=sorted(set(laps)), median=median(errors),
                  maximum=max(map(abs, errors)))
    print(result, flush=True)
    if loop:
        assert result['laps'] == [1, 2, 3]
        assert abs(result['median']) < 1e-10 and result['maximum'] <= .05, result
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('song', nargs='?', default='시작')
    parser.add_argument('--url', default='http://127.0.0.1:8000')
    parser.add_argument('--bars', type=int, nargs=2)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', args=['--disable-gpu'])
        page = browser.new_page(viewport=dict(width=393, height=660))
        page.goto(args.url+'/live.html')
        option = page.locator('#liveReference option').filter(has_text=args.song).first
        page.select_option('#liveReference', option.get_attribute('value'))
        page.wait_for_selector('.bar-targets button')
        measure(page, *(args.bars or ()))
        browser.close()
