export type TaskView = {
  id: number
  titolo: string
  categoria: string
  priorita: string
  stato: string
  scadenza: string | null
  riferimento: string
}

declare module 'claude-code' {
  interface PluginState {
    'todo-panel': {
      /** task non chiusi, come li restituisce GET /api/task */
      tasks: TaskView[]
      /** categoria che corrisponde al progetto corrente, '' se nessuna */
      category: string
      /** nome della cartella di lavoro della sessione */
      project: string
      /** true: mostra i task di tutte le categorie */
      showAll: boolean
      /** ultimo errore di collegamento al server, '' se nessuno */
      error: string
    }
  }
}
