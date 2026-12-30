import test from 'node:test'
import assert from 'node:assert/strict'
import vm from 'node:vm'
import { readFileSync } from 'node:fs'

test('注册计数器并按可见字符统计组合字符、表情、中文及换行', () => {
  let plugin, component
  const window = { __ModuleLoader__: { load(def) { plugin = def } } }
  vm.runInNewContext(readFileSync(new URL('./client.js', import.meta.url), 'utf8'), { window })
  assert.equal(plugin.id, '@local/composer-counter')
  const react = { createElement: (tag, props, ...children) => ({ tag, props, children }) }
  plugin.factory(() => react).apply({ effect() {}, slots: {
    inject(name, register) { assert.equal(name, 'conversation.composer.dock'); register() },
    register(config, render) { component = render },
  } })
  for (const [draft, count] of [['', 0], ['中', 1], ['e\u0301', 1], ['👨‍👩‍👧‍👦', 1], ['甲\r\n 乙', 4]]) {
    const node = component({ useInput: pick => pick({ draft }), t: (key, values) => values?.count ?? key })
    assert.equal(node.children.at(-1).children[0], count)
  }
})
