import { useCallback, useEffect, useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { clientsApi, quickEntriesApi } from '../api'
import { apiError } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import PageHeader from '../components/ui/PageHeader'
import Panel from '../components/ui/Panel'
import CurrencyField from '../components/form/CurrencyField'
import { ErrorBlock, LoadingBlock } from '../components/ui/Feedback'
import { formatBRL, formatDate, todayISO } from '../utils/format'

const KINDS = [
  { value: 'CHEQUE', label: 'Cheque', icon: 'bi-journal-check', path: '/cheques/novo' },
  { value: 'BOLETO', label: 'Boleto', icon: 'bi-receipt', path: '/boletos/novo' },
  { value: 'EMPRESTIMO', label: 'Empréstimo', icon: 'bi-cash-stack', path: '/emprestimos/novo' },
]

export default function QuickAccess() {
  const { canWrite } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams] = useSearchParams()
  const initialKind = KINDS.some((item) => item.value === searchParams.get('tipo'))
    ? searchParams.get('tipo')
    : 'CHEQUE'
  const [kind, setKind] = useState(initialKind)
  const [clientName, setClientName] = useState('')
  const [selectedClientId, setSelectedClientId] = useState(null)
  const [suggestions, setSuggestions] = useState([])
  const [amount, setAmount] = useState('')
  const [receivedAmount, setReceivedAmount] = useState('')
  const [entryDate, setEntryDate] = useState(todayISO())
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [formErrors, setFormErrors] = useState({})
  const selectedKind = KINDS.find((item) => item.value === kind) || KINDS[0]
  const receivedField = kind === 'EMPRESTIMO' ? 'received_amount' : 'net_amount'
  const receivedLabel = kind === 'EMPRESTIMO' ? 'Valor recebido pelo cliente' : 'Valor líquido pago ao cliente'

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const { data } = await quickEntriesApi.list()
      setItems(data.items || [])
      setError('')
    } catch (requestError) {
      setError(apiError(requestError).message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])
  useEffect(() => {
    const value = clientName.trim()
    if (value.length < 2) { setSuggestions([]); return undefined }
    let active = true
    const timer = window.setTimeout(async () => {
      try {
        const { data } = await clientsApi.options(value)
        if (active) setSuggestions(data.items || [])
      } catch {
        if (active) setSuggestions([])
      }
    }, 220)
    return () => { active = false; window.clearTimeout(timer) }
  }, [clientName])

  const save = async (event) => {
    event.preventDefault()
    if (!canWrite || saving) return
    setSaving(true)
    try {
      const { data } = await quickEntriesApi.create({
        kind,
        client_name: clientName.trim(),
        client_id: selectedClientId,
        amount,
        [receivedField]: receivedAmount,
        entry_date: entryDate,
      })
      toast.success('Acesso rápido salvo', `${data.item.code} ficou disponível para completar depois.`)
      setClientName('')
      setSelectedClientId(null)
      setAmount('')
      setReceivedAmount('')
      setEntryDate(todayISO())
      setFormErrors({})
      await load()
      // Keep the selected destination visible in the address for quick repeat entries.
      navigate(`/acesso-rapido?tipo=${kind}`, { replace: true, state: { from: location.pathname } })
    } catch (requestError) {
      const parsed = apiError(requestError)
      setFormErrors(parsed.errors || {})
      toast.error('Não foi possível salvar', parsed.message)
    } finally {
      setSaving(false)
    }
  }

  const complete = (item) => {
    const target = KINDS.find((kindOption) => kindOption.value === item.kind) || KINDS[0]
    navigate(target.path, { state: { quickEntry: item } })
  }

  const remove = async (item) => {
    try {
      await quickEntriesApi.remove(item.id)
      toast.success('Rascunho removido', `${item.code} foi removido da fila.`)
      load()
    } catch (requestError) {
      toast.error('Não foi possível remover', apiError(requestError).message)
    }
  }

  return (
    <div className="page quick-access-page">
      <PageHeader
        title="Acesso Rápido"
        subtitle="Registre os dados essenciais agora e complete o cadastro quando estiver no escritório."
        icon="bi-lightning-charge-fill"
      />

      <Panel title="Novo lançamento provisório" subtitle="O nome fica guardado como texto e não cria um cliente com documento fictício." icon="bi-plus-circle">
        <form className="quick-access-form" onSubmit={save}>
          <div className="quick-kind-options" role="group" aria-label="Onde salvar">
            {KINDS.map((option) => (
              <button type="button" key={option.value} className={`quick-kind-option ${kind === option.value ? 'active' : ''}`} onClick={() => setKind(option.value)} aria-pressed={kind === option.value}>
                <i className={`bi ${option.icon}`} /> {option.label}
              </button>
            ))}
          </div>
          <div className="quick-entry-grid">
            <div className="quick-client-field">
              <label htmlFor="quick-client-name">Nome do cliente</label>
              <input id="quick-client-name" className={`form-control fp-input ${formErrors.client_name ? 'is-invalid' : ''}`} value={clientName} onChange={(event) => { setClientName(event.target.value); setSelectedClientId(null); setFormErrors((current) => ({ ...current, client_name: undefined })) }} placeholder="Buscar cliente ou digitar nome provisório" required maxLength={180} autoComplete="off" />
              {formErrors.client_name && <small className="text-danger">{formErrors.client_name}</small>}
              {suggestions.length > 0 && (
                <div className="quick-client-suggestions">
                  {suggestions.map((client) => (
                    <button type="button" key={client.id} onClick={() => { setClientName(client.name); setSelectedClientId(client.id); setSuggestions([]) }}>
                      <strong>{client.name}</strong><small>{client.code} · {client.document}</small>
                    </button>
                  ))}
                </div>
              )}
              {clientName.trim() && !selectedClientId && (
                <small className="quick-provisional-hint">Se não estiver cadastrado, o nome será salvo provisoriamente.</small>
              )}
            </div>
            <CurrencyField label={kind === 'CHEQUE' ? 'Valor nominal' : kind === 'BOLETO' ? 'Valor original' : 'Valor do empréstimo'} value={amount} onChange={(value) => { setAmount(value); setFormErrors((current) => ({ ...current, amount: undefined })) }} required error={formErrors.amount} />
            <CurrencyField label={receivedLabel} value={receivedAmount} onChange={(value) => { setReceivedAmount(value); setFormErrors((current) => ({ ...current, [receivedField]: undefined })) }} required error={formErrors[receivedField]} />
            <label className="quick-date-field">
              <span>{kind === 'EMPRESTIMO' ? 'Data do empréstimo' : 'Data de vencimento'}</span>
              <input className={`form-control fp-input ${formErrors.entry_date ? 'is-invalid' : ''}`} type="date" value={entryDate} onChange={(event) => { setEntryDate(event.target.value); setFormErrors((current) => ({ ...current, entry_date: undefined })) }} required />
              {formErrors.entry_date && <small className="text-danger">{formErrors.entry_date}</small>}
            </label>
          </div>
          <div className="quick-entry-actions">
            <button type="submit" className="btn btn-primary" disabled={!canWrite || saving}>
              {saving ? <><span className="spinner-border spinner-border-sm me-2" /> Salvando…</> : <><i className="bi bi-cloud-check" /> Salvar provisoriamente em {selectedKind.label}</>}
            </button>
            <span>Os valores são guardados exatamente como informados.</span>
          </div>
        </form>
      </Panel>

      <Panel title="Aguardando complemento" subtitle="Abra um rascunho para levar os dados ao formulário completo." icon="bi-hourglass-split" padded={false}>
        {loading ? <LoadingBlock label="Carregando rascunhos…" /> : error ? <ErrorBlock message={error} onRetry={load} /> : items.length === 0 ? (
          <div className="quick-entry-empty">Nenhum lançamento provisório pendente.</div>
        ) : (
          <div className="quick-entry-list">
            {items.map((item) => {
              const option = KINDS.find((entry) => entry.value === item.kind) || KINDS[0]
              return (
                <article className="quick-entry-row" key={item.id}>
                  <div className="quick-entry-kind"><i className={`bi ${option.icon}`} /><span>{option.label}</span></div>
                  <div className="quick-entry-info"><strong>{item.client_name}</strong><small>{item.code} · {formatDate(item.entry_date)}</small></div>
                  <strong className="quick-entry-amount">
                    <span>{formatBRL(item.amount)}</span>
                    {item.received_amount !== null && item.received_amount !== undefined && (
                      <small>{option.value === 'EMPRESTIMO' ? 'Recebido pelo cliente' : 'Líquido pago ao cliente'}: {formatBRL(item.received_amount)}</small>
                    )}
                  </strong>
                  <div className="quick-entry-row-actions">
                    <button type="button" className="btn btn-sm btn-primary" onClick={() => complete(item)} disabled={!canWrite} title={!canWrite ? 'Seu perfil não pode completar cadastros.' : undefined}><i className="bi bi-pencil-square" /> Completar cadastro</button>
                    {canWrite && <button type="button" className="btn btn-sm btn-light text-danger" onClick={() => remove(item)} aria-label={`Remover ${item.code}`} title="Remover rascunho"><i className="bi bi-trash3" /></button>}
                  </div>
                </article>
              )
            })}
          </div>
        )}
      </Panel>
    </div>
  )
}
