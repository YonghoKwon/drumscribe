"""Run the existing timing probes on the isolated U1 port, with evidence under var/."""
import ast
import re
import subprocess
import sys
from pathlib import Path

from scripts.round_u1_browser import OUT, URL


def run(name, *args):
    path = Path('scripts')/(name+'_probe.py')
    source = path.read_text(encoding='utf8').replace('http://127.0.0.1:8000',URL)
    source = source.replace("args=['--autoplay","args=['--disable-gpu','--autoplay")
    if name == 'note_highlight':
        source = re.sub(r'^out=.*$',f"out='{OUT.as_posix()}/'",source,flags=re.MULTILINE)
    result=subprocess.run([sys.executable,'-c',source,*args],capture_output=True,
                          encoding='utf8',timeout=240)
    suffix='-loop' if args else ''
    (OUT/f'{name}{suffix}.log').write_text(result.stdout+result.stderr,encoding='utf8')
    result.check_returncode()
    return result.stdout


def main():
    regular=ast.literal_eval(run('listen_sync').strip())
    assert regular['attacks'] and abs(regular['median']) < 1e-10 and regular['maximum'] <= .05
    run('listen_sync','그대만 있다면','--bars','33','34')
    listening=run('loop_listen')
    assert "['6', '7', True]" in listening and 'errors []' in listening
    assert float(re.search(r'after change tick .*?\) ([\d.]+)',listening)[1]) >= 80
    assert 'bpm at 80% 86.4' in listening and 'speed default 100 빠르기' in listening
    reset=run('loop_reset')
    assert reset.count('loop False scrollTop 0')==2 and 'errors []' in reset
    assert all(float(value)<16*2 for value in re.findall(r'after reset tick ([\d.]+)',reset))
    scroll=run('loop_scroll')
    start,first,second=map(int,re.search(r'before (\d+) after first tap (\d+) after second (\d+)',scroll).groups())
    manual,end=map(int,re.search(r'scrolled to 40 -> (\d+) after selecting 40-41 -> (\d+)',scroll).groups())
    assert start==first==second and start>0 and manual==end and end>0 and 'errors []' in scroll
    highlight=run('note_highlight')
    assert max(ast.literal_eval(re.search(r'lit counts (\[.*?\])',highlight)[1]))>0 and 'errors []' in highlight
    playback=run('scroll_while_playing')
    positions=ast.literal_eval(playback.split('errors []',1)[1].strip())
    assert positions['want']==positions['kept'] and positions['kept']>0
    print('Six existing probe scripts passed (seven runs).')


if __name__=='__main__':
    main()
