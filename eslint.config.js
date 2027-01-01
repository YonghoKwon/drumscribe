import js from '@eslint/js'
import hooks from 'eslint-plugin-react-hooks'
import ts from 'typescript-eslint'

const ban = (patterns, message) => ({ 'no-restricted-imports': ['error', { patterns: [{ group: patterns, message }] }] })
const strictComments = {
  create: (context) => ({
    Program() {
      for (const c of context.sourceCode.getAllComments()) {
        if (c.type === 'Block' && c.value.startsWith('*') && c.loc.start.line === c.loc.end.line) continue
        context.report({ loc: c.loc, message: '한 줄 문서 주석만 쓴다. 설명이 더 필요하면 코드를 고친다.' })
      }
    },
  }),
}
const noEffect = { name: 'react', importNames: ['useEffect', 'useLayoutEffect', 'useInsertionEffect'], message: 'src/ui/hooks의 훅을 쓴다.' }
const timers = '/^(setTimeout|setInterval|requestAnimationFrame)$/'
const network = ['XMLHttpRequest', 'WebSocket', 'EventSource']
const throughWindow = ['window', 'globalThis', 'self'].flatMap((object) => ['fetch', 'localStorage', ...network].map((property) => ({ object, property })))

export default ts.config(
  { ignores: ['**/*', '!src', '!src/**', '!tests', 'tests/*', '!tests/ui', '!tests/ui/**', '!*.config.*', '!scripts', 'scripts/*', '!scripts/check-size.mjs'] },
  { linterOptions: { noInlineConfig: true, reportUnusedDisableDirectives: 'error' }, plugins: { local: { rules: { 'strict-comments': strictComments } } } },
  js.configs.recommended,
  ...ts.configs.strict,
  hooks.configs.flat['recommended-latest'],
  { rules: { '@typescript-eslint/no-non-null-assertion': 'off', '@typescript-eslint/ban-ts-comment': 'error' } },
  { files: ['scripts/**', 'tests/**', '*.config.*'], languageOptions: { globals: { process: 'readonly', console: 'readonly', URL: 'readonly' } } },
  { files: ['src/domain/**'], rules: ban(['react', 'react-dom', '**/data/*', '**/audio/*', '**/features/*', '**/ui/*'], 'domain은 화면, 소리, 통신을 모르는 순수 규칙이다.') },
  { files: ['src/data/**', 'src/audio/**'], rules: ban(['**/features/*', '**/ui/*'], '화면을 모른다.') },
  { files: ['src/features/**', 'src/ui/**', 'src/*.tsx'], ignores: ['src/ui/hooks/**'], rules: { 'no-restricted-imports': ['error', { paths: [noEffect] }] } },
  { files: ['src/**'], ignores: ['src/ui/hooks/**', 'src/audio/**'], rules: { 'no-restricted-syntax': ['error',
    { selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']", message: 'HTML을 직접 넣지 않는다.' },
    { selector: `CallExpression[callee.name=${timers}]`, message: '타이머는 src/ui/hooks에서만 만든다.' },
    { selector: `CallExpression[callee.property.name=${timers}]`, message: '타이머는 src/ui/hooks에서만 만든다.' }] } },
  {
    files: ['src/**'],
    rules: {
      'local/strict-comments': 'error',
      'no-restricted-globals': ['error', { name: 'fetch', message: '통신은 src/data에서만 한다.' }, { name: 'localStorage', message: 'src/data/prefs.ts를 쓴다.' }, ...network],
      'no-restricted-properties': ['error', { object: 'navigator', property: 'sendBeacon' }, ...throughWindow],
    },
  },
  { files: ['src/data/**'], rules: { 'no-restricted-globals': ['error', ...network] } },
)
