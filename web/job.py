"""The two jobs of the web edition, run by Pyodide in a worker: read a PDF score, analyse a recording.

Everything that decides a result is the PC app's own code; this only stands in for its server.
"""
import importlib.abc
import importlib.machinery
import io
import json
import sys
import traceback
import types


class Locked(Exception):
    pass


class _Refusing(type):
    def __getattr__(cls, name):  # algorithms.AES and the like
        cls.refuse()


class _Absent(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Stand-ins for packages that are imported but not here.

    pypdfium2 and PIL only draw pages. cryptography brings the whole runtime down when it
    loads in Pyodide; pdfminer calls it for encrypted PDFs alone.
    """

    def find_spec(self, name, path, target=None):
        if name.split('.')[0] in ('cryptography', 'pypdfium2', 'PIL'):
            return importlib.machinery.ModuleSpec(name, self, is_package=True)

    def create_module(self, spec):
        module = types.ModuleType(spec.name)

        def refuse(*_, **__):
            raise Locked if spec.name.startswith('cryptography') else RuntimeError(spec.name)

        def attribute(name):
            if name.startswith('__'):
                raise AttributeError(name)
            return _Refusing(name, (), {'__new__': refuse, 'refuse': refuse})
        module.__getattr__ = attribute
        return module

    def exec_module(self, module):
        pass


sys.meta_path.insert(0, _Absent())

LOCKED = '잠긴 PDF예요. 암호나 보안 설정을 푼 PDF로 다시 저장해서 넣어 주세요.'
SCANNED = '스캔하거나 사진으로 찍은 악보는 여기서 읽지 못해요. 악보 프로그램에서 바로 저장한 PDF를 넣어 주세요.'
NO_NOTES = '이 PDF에서 드럼 악보를 찾지 못했어요. 오선과 음표가 있는 드럼 악보 PDF인지 확인해 주세요.'
BROKEN = 'PDF를 읽지 못했어요. 파일이 깨졌는지 확인하고 다시 저장해서 넣어 주세요.'


def _causes(error):
    """The error with everything behind it; pdfplumber wraps pdfminer's in its own."""
    seen, waiting = [], [error]
    while waiting:
        e = waiting.pop()
        if isinstance(e, BaseException) and e not in seen:
            seen.append(e)
            waiting += [e.__cause__, e.__context__, *e.args]
    return seen


def _why(error):
    from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect, PDFTextExtractionNotAllowed
    from backend.app.scores.importer import NoNotes, UnsupportedPDF
    causes = _causes(error)
    if any(isinstance(e, (Locked, PDFEncryptionError, PDFPasswordIncorrect, PDFTextExtractionNotAllowed)) for e in causes):
        return LOCKED
    if any(isinstance(e, ModuleNotFoundError) and (e.name or '').endswith('.scan') for e in causes):
        return SCANNED
    if isinstance(error, NoNotes):
        return NO_NOTES
    return str(error) if isinstance(error, UnsupportedPDF) else BROKEN


def read_score(data, progress):
    """JSON: the score as the practice code takes it, or `error`, or `needs` when packages have to be loaded first."""
    from backend.app.scores import importer
    from backend.app.scores.notation import write_score
    try:
        score = importer.read_pdf(io.BytesIO(data.to_bytes()), retain_notation=True, progress=progress)
    except MemoryError:
        raise
    except Exception as error:
        missing = next((e.name for e in _causes(error) if isinstance(e, ModuleNotFoundError)), '') or ''
        if missing.split('.')[0] in ('numpy', 'scipy'):
            return json.dumps({'needs': ['analysis']})
        traceback.print_exception(error)
        return json.dumps({'error': _why(error)})
    bars, known = score['bars'], {q['id'] for q in score.get('questions', [])}
    for number, bar in enumerate(bars, 1):
        bar['number'] = number
    xml = io.BytesIO()
    write_score(score, xml)
    checks = {b['number']: list(dict.fromkeys(r['reason'] for r in importer.shown_reviews(b, known))) for b in bars}
    return json.dumps({
        'bpm': score['bpm'], 'measure_count': len(bars), 'xml': xml.getvalue().decode('utf-8'),
        'score': {'events': importer.events(score), 'notation': importer.practice_notation(score)},
        'checks': [{'bar': bar, 'reasons': reasons} for bar, reasons in checks.items() if reasons],
    }, ensure_ascii=False, allow_nan=False)


def analyse(samples, rate, options, chosen, copied):
    """JSON: what the tempo check shows. `chosen` is '' or {score, xml, title, revision}. `copied` lets go of `samples`."""
    import numpy as np
    from backend.app.practice import take
    from backend.app.practice.file_alignment import with_bar_lengths
    score = None
    if chosen:
        row = json.loads(chosen)
        score = with_bar_lengths(row['score'], row['xml'].encode('utf-8')), row['title'], row['revision']
    audio = np.frombuffer(samples.to_memoryview(), dtype=np.float32)
    copied()
    return json.dumps(take.analyse(audio, rate, json.loads(options), score), ensure_ascii=False, allow_nan=False)
