export default {
  rules: {
    'color-no-hex': true,
    'function-disallowed-list': ['rgb', 'rgba', 'hsl', 'hsla'],
    'color-named': 'never',
    'declaration-property-value-disallowed-list': { outline: ['none', '0'] },
    'property-no-unknown': true,
    'block-no-empty': true,
  },
  overrides: [{ files: ['src/styles/tokens.css'], rules: { 'color-no-hex': null } }],
}
