import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import test from 'node:test'
import vm from 'node:vm'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const pluginPath = path.join(root, 'desktop', 'plugin.js')

function loadPlugin() {
  let source = fs.readFileSync(pluginPath, 'utf8')
  source = source.replace(
    "import { host, PALETTE_AREA } from '@hermes/plugin-sdk'",
    'const { host, PALETTE_AREA } = globalThis.__sdk'
  )
  source = source.replace('export default {', 'globalThis.__plugin = {')

  const listeners = new Map()
  const disposers = []
  const restCalls = []
  const notifications = []
  const contributions = []
  let focusedSessionId = 'focused-session'
  let activeSessionId = 'focused-session'

  const host = {
    state: {
      focusedSessionId: { get: () => focusedSessionId },
      activeSessionId: { get: () => activeSessionId }
    },
    onEvent(type, callback) {
      listeners.set(type, callback)
      return () => listeners.delete(type)
    },
    notify(message) {
      notifications.push(message)
    }
  }

  const ctx = {
    onDispose(disposer) {
      disposers.push(disposer)
    },
    registerMany(items) {
      contributions.push(...items)
      return () => {}
    },
    rest(route, options = {}) {
      restCalls.push({ route, options })
      if (route === '/status') {
        return Promise.resolve({
          ok: true,
          status: { supported: true, connected: true, enabled: true, intensity: 60 }
        })
      }
      return Promise.resolve({ ok: true })
    }
  }

  const sandbox = {
    __sdk: { host, PALETTE_AREA: 'palette' },
    console,
    setTimeout,
    clearTimeout
  }
  vm.runInNewContext(source, sandbox, { filename: pluginPath })
  sandbox.__plugin.register(ctx)

  return {
    listeners,
    disposers,
    restCalls,
    notifications,
    contributions,
    setFocused(value) {
      focusedSessionId = value
    },
    setActive(value) {
      activeSessionId = value
    }
  }
}

const flushPromises = () => new Promise(resolve => setImmediate(resolve))

test('focused session completion stays silent', async () => {
  const harness = loadPlugin()
  harness.listeners.get('message.complete')({ session_id: 'focused-session' })
  await flushPromises()
  assert.equal(harness.restCalls.length, 0)
})

test('background completion requests one complete pattern', async () => {
  const harness = loadPlugin()
  harness.listeners.get('message.complete')({ payload: { session_id: 'background-session' } })
  await flushPromises()
  assert.equal(harness.restCalls.length, 1)
  assert.equal(harness.restCalls[0].route, '/buzz')
  assert.equal(harness.restCalls[0].options.body.pattern, 'complete')
  assert.equal(harness.restCalls[0].options.body.source, 'message.complete')
})

test('attention event requests the double-pulse pattern', async () => {
  const harness = loadPlugin()
  harness.listeners.get('clarify.request')({ session_id: 'focused-session' })
  await flushPromises()
  assert.equal(harness.restCalls.length, 1)
  assert.equal(harness.restCalls[0].options.body.pattern, 'attention')
  assert.equal(harness.restCalls[0].options.body.source, 'clarify.request')
})

test('duplicate event is suppressed inside the debounce window', async () => {
  const harness = loadPlugin()
  const event = { session_id: 'background-session', payload: { request_id: 'same' } }
  harness.listeners.get('message.complete')(event)
  harness.listeners.get('message.complete')(event)
  await flushPromises()
  assert.equal(harness.restCalls.length, 1)
})

test('manual status command reports readiness', async () => {
  const harness = loadPlugin()
  const command = harness.contributions.find(item => item.id === 'show-status')
  assert.ok(command)
  command.data.run()
  await flushPromises()
  assert.equal(harness.notifications[0].kind, 'success')
  assert.equal(harness.notifications[0].message, 'MX4 Haptic: connected · intensity 60%')
})

test('disposing the plugin unregisters every event listener', () => {
  const harness = loadPlugin()
  assert.equal(harness.listeners.size, 6)
  for (const dispose of harness.disposers) dispose()
  assert.equal(harness.listeners.size, 0)
})
