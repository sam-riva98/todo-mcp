import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { TaskView } from '../types'

const PANE = 'todo'
const BASE = 'http://localhost:8765'
const REFRESH_MS = 15000
// uv cercato nel PATH; su macOS anche nei percorsi di installazione abituali, che un'app avviata dal Finder non ha nel PATH
const UV_MAC = ['uv', '.local/bin/uv', '/opt/homebrew/bin/uv', '/usr/local/bin/uv']

const PRIO: Record<string, number> = { urgente: 1, alta: 2, media: 3, bassa: 4 }
const COLORE = { urgente: 'error', alta: 'warning', media: 'suggestion', bassa: 'inactive' } as const

const tasks = atom({ plugin: 'todo-panel', key: 'tasks' } as const, [])
const category = atom({ plugin: 'todo-panel', key: 'category' } as const, '')
const project = atom({ plugin: 'todo-panel', key: 'project' } as const, '')
const showAll = atom({ plugin: 'todo-panel', key: 'showAll' } as const, false)
const error = atom({ plugin: 'todo-panel', key: 'error' } as const, '')


const normalizza = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, '')
const oggi = () => new Date().toISOString().slice(0, 10)

async function aggiorna($: EngineInterface) {
  try {
    const res = await $.http.fetch(`${BASE}/api/task`)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const dati = JSON.parse(res.text) as { task: TaskView[] }
    const aperti = dati.task.filter(t => t.stato !== 'chiuso')
    const nome = normalizza(await read($, project))
    const trovata = dati.task.find(t => nome !== '' && normalizza(t.categoria) === nome)
    await update($, tasks, () => aperti)
    await update($, category, () => trovata?.categoria ?? '')
    await update($, error, () => '')
  } catch {
    await update($, error, () => 'Server todo non raggiungibile: premi d per avviarlo.')
  }
}

async function chiudi($: EngineInterface, t: TaskView) {
  const res = await $.http.fetch(`${BASE}/api/task/${t.id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ stato: 'chiuso' }),
  })
  $.ui.toast(res.ok ? `Task #${t.id} chiuso: ${t.titolo}` : `Chiusura di #${t.id} non riuscita (HTTP ${res.status})`)
  await aggiorna($)
}

// collegamento "Todo": avvia il server se serve e apre la finestra della dashboard.
// Lo script è in ~/progetti/todo-mcp (il plugin installato è una copia in cache), salvo TODO_MCP_SCRIPT.
async function apriDashboard($: EngineInterface) {
  const windows = (await $.env.get('OS')) === 'Windows_NT'
  const home = (windows ? await $.env.get('USERPROFILE') : await $.env.get('HOME')) ?? ''
  const sep = windows ? '\\' : '/'
  const server = (await $.env.get('TODO_MCP_SCRIPT')) ?? [home, 'progetti', 'todo-mcp', 'todo_mcp.py'].join(sep)

  // uvw su Windows non apre una console
  const candidati = windows ? ['uvw'] : UV_MAC.map(p => (p.startsWith('.') ? `${home}/${p}` : p))
  let uv: string | undefined
  for (const exe of candidati) {
    const ok = await $.process.run([exe, '--version']).then(r => r.exitCode === 0, () => false)
    if (ok) {
      uv = exe
      break
    }
  }
  if (!uv) {
    $.ui.toast('uv non trovato: installalo per avviare la dashboard')
    return
  }
  // il processo resta vivo solo se deve servire la dashboard; non lo aspettiamo
  $.process.spawn({ argv: [uv, 'run', '--script', server, '--app'] }).result.catch(() => {
    $.ui.toast('Impossibile avviare la dashboard')
  })
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'todo', description: 'Mostra o nasconde il pannello dei TODO' })
    const cwd = await $.session.cwd()
    await update($, project, () => cwd.split(/[\\/]/).filter(Boolean).pop() ?? '')
    await aggiorna($)
    $.clock.every(REFRESH_MS, () => void aggiorna($))

    // si apre da solo solo se il progetto corrente ha task aperti
    const cat = await read($, category)
    if (cat && (await read($, tasks)).some(t => t.categoria === cat)) {
      void $.ui.open({ id: PANE, title: 'Todo' })
    }

    return next(e)
  })

  on('command.run', { command: 'todo' }, async $ => {
    const aperto = (await $.ui.panes()).some(p => p.id === PANE)
    if (aperto) {
      await $.ui.close({ id: PANE })
      return { text: 'Pannello TODO chiuso.' }
    }
    await aggiorna($)
    await $.ui.open({ id: PANE, title: 'Todo' })
    return { text: 'Pannello TODO aperto.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    const lista = await read($, tasks)
    const cat = await read($, category)
    const tutti = (await read($, showAll)) || !cat
    const err = await read($, error)
    const larghezza = Math.max(20, e.props.bodyColumns ?? 40)

    const visibili = (tutti ? lista : lista.filter(t => t.categoria === cat)).slice().sort(
      (a, b) =>
        (tutti ? a.categoria.localeCompare(b.categoria) : 0) ||
        (PRIO[a.priorita] ?? 3) - (PRIO[b.priorita] ?? 3) ||
        (a.scadenza ?? '9999').localeCompare(b.scadenza ?? '9999') ||
        a.id - b.id,
    )
    const taglia = (s: string, n: number) => (s.length > n ? s.slice(0, Math.max(1, n - 1)) + '…' : s)

    const righe = []
    let gruppo = ''
    for (const t of visibili) {
      if (tutti && t.categoria !== gruppo) {
        gruppo = t.categoria
        righe.push(
          <Box key={`g-${gruppo}`} marginTop={righe.length ? 1 : 0}>
            <Text weight="bold">{gruppo}</Text>
          </Box>,
        )
      }
      const scaduto = t.scadenza !== null && t.scadenza < oggi()
      const meta = [
        t.stato === 'in_corso' ? 'in corso' : '',
        t.scadenza ? `scad. ${t.scadenza}` : '',
        t.riferimento,
      ].filter(Boolean)
      righe.push(
        <Box key={`t-${t.id}`} flexDirection="column">
          <Box flexDirection="row">
            <Button key={`c-${t.id}`} plain label="○" onPress={() => void chiudi($, t)} />
            <Text color={COLORE[t.priorita as keyof typeof COLORE] ?? 'text'}> ● </Text>
            <Text>{taglia(t.titolo, larghezza - 5)}</Text>
          </Box>
          {meta.length > 0 && (
            <Text dimColor={!scaduto} color={scaduto ? 'error' : undefined}>
              {'     '}#{t.id} · {taglia(meta.join(' · '), larghezza - 12)}
            </Text>
          )}
        </Box>,
      )
    }

    return (
      <Box flexDirection="column">
        <Text weight="bold">
          {tutti ? 'Tutti i progetti' : cat} <Text dimColor>· {visibili.length} aperti</Text>
        </Text>
        <Box flexDirection="row">
          {cat !== '' && (
            <Button key="scope" plain hotkey="a" onPress={() => void update($, showAll, v => !v)}>
              {tutti ? `solo ${cat}` : 'tutti'}
            </Button>
          )}
          <Text> </Text>
          <Button key="refresh" plain hotkey="r" onPress={() => void aggiorna($)} label="aggiorna" />
          <Text> </Text>
          <Button key="dashboard" plain hotkey="d" onPress={() => void apriDashboard($)} label="dashboard" />
        </Box>
        <Box flexDirection="column" marginTop={1}>
          {err !== '' && <Text color="warning">{err}</Text>}
          {err === '' && visibili.length === 0 && <Text dimColor>Nessun task aperto. ✓</Text>}
          {righe}
        </Box>
      </Box>
    )
  })
}
