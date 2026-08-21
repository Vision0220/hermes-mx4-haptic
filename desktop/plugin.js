import { host, PALETTE_AREA } from '@hermes/plugin-sdk'

const ATTENTION_EVENTS = [
  'clarify.request',
  'approval.request',
  'sudo.request',
  'secret.request',
  'mcp.setup.request'
]

const DUPLICATE_WINDOW_MS = 2500
const RECENT_TTL_MS = 10000

function asRecord(value) {
  return value && typeof value === 'object' ? value : {}
}

function eventSessionId(event) {
  const payload = asRecord(event?.payload)
  return event?.session_id ?? payload.session_id ?? ''
}

export default {
  id: 'mx4-haptic',
  name: 'MX4 Haptic Alerts',
  description: 'Vibrate an MX Master 4 when a background session completes or Hermes needs input.',
  defaultEnabled: false,
  register(ctx) {
    const recent = new Map()

    const eventKey = (type, event) => {
      const payload = asRecord(event?.payload)
      const requestId = payload.request_id ?? payload.tool_id ?? ''
      return [
        type,
        event?.connectionId ?? '',
        event?.profile ?? '',
        eventSessionId(event),
        String(requestId)
      ].join(':')
    }

    const shouldTrigger = (type, event) => {
      const now = Date.now()
      for (const [key, at] of recent.entries()) {
        if (now - at > RECENT_TTL_MS) {
          recent.delete(key)
        }
      }

      const key = eventKey(type, event)
      const previous = recent.get(key) ?? 0
      if (now - previous < DUPLICATE_WINDOW_MS) {
        return false
      }
      recent.set(key, now)
      return true
    }

    const callBackend = (pattern, source) =>
      ctx
        .rest('/buzz', {
          method: 'POST',
          body: { pattern, source },
          timeoutMs: 8000
        })
        .then(result => {
          if (!result?.ok) {
            console.debug('[mx4-haptic] request skipped', result?.error ?? 'unknown')
          }
          return result
        })
        .catch(error => {
          console.debug('[mx4-haptic] backend unavailable', String(error))
          return null
        })

    const fireForEvent = (pattern, type, event) => {
      if (!shouldTrigger(type, event)) {
        return
      }
      void callBackend(pattern, type)
    }

    const showStatus = () =>
      ctx
        .rest('/status', { timeoutMs: 5000 })
        .then(result => {
          if (!result?.ok) {
            host.notify({
              kind: 'warning',
              message: `MX4 Haptic: ${result?.error ?? 'status unavailable'}`
            })
            return
          }

          const status = asRecord(result.status)
          const ready = status.supported && status.connected && status.enabled
          const message = !status.supported
            ? 'unsupported on this platform'
            : !status.connected
              ? 'mouse not connected'
              : !status.enabled
                ? 'haptics disabled in device settings'
                : `connected · intensity ${status.intensity ?? '?'}%`
          host.notify({ kind: ready ? 'success' : 'warning', message: `MX4 Haptic: ${message}` })
        })
        .catch(error => {
          console.debug('[mx4-haptic] status unavailable', String(error))
          host.notify({ kind: 'warning', message: 'MX4 Haptic backend unavailable' })
        })

    ctx.onDispose(
      host.onEvent('message.complete', event => {
        const sessionId = eventSessionId(event)
        if (!sessionId) {
          return
        }

        const focusedSessionId =
          host.state.focusedSessionId.get() ?? host.state.activeSessionId.get()
        if (focusedSessionId && focusedSessionId === sessionId) {
          return
        }
        fireForEvent('complete', 'message.complete', event)
      })
    )

    for (const type of ATTENTION_EVENTS) {
      ctx.onDispose(
        host.onEvent(type, event => {
          fireForEvent('attention', type, event)
        })
      )
    }

    ctx.registerMany([
      {
        id: 'show-status',
        area: PALETTE_AREA,
        data: {
          id: 'mx4-haptic.show-status',
          label: 'MX4 Haptic: show device status',
          keywords: ['mx4', 'mouse', 'haptic', 'status'],
          run: () => void showStatus()
        }
      },
      {
        id: 'test-complete',
        area: PALETTE_AREA,
        data: {
          id: 'mx4-haptic.test-complete',
          label: 'MX4 Haptic: test single pulse',
          keywords: ['mx4', 'mouse', 'haptic', 'test', 'single'],
          run: () => void callBackend('complete', 'palette.complete')
        }
      },
      {
        id: 'test-attention',
        area: PALETTE_AREA,
        data: {
          id: 'mx4-haptic.test-attention',
          label: 'MX4 Haptic: test double pulse',
          keywords: ['mx4', 'mouse', 'haptic', 'test', 'double'],
          run: () => void callBackend('attention', 'palette.attention')
        }
      }
    ])
  }
}
