import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { cashEntriesApi } from '../../api'
import { apiError } from '../../api/client'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import PageHeader from '../../components/ui/PageHeader'
import Panel from '../../components/ui/Panel'
import SummaryTile from '../../components/ui/SummaryTile'
import StatusBadge from '../../components/ui/StatusBadge'
import ConfirmDialog from '../../components/ui/ConfirmDialog'
import EmptyState from '../../components/ui/EmptyState'
import { ErrorBlock, LoadingBlock } from '../../components/ui/Feedback'
import { formatBRL, formatDate, formatDateTime, formatNumber } from '../../utils/format'

const STATUS_OPTIONS = [
  { value: 'PAGO', label: 'Pago' },
  { value: 'PENDENTE', label: 'Pendente' },
  { value: 'CANCELADO', label: 'Cancelado' },
]

const STATUS_LABELS = { PAGO: 'Pago', PENDENTE: 'Pendente', CANCELADO: 'Cancelado' }
const FIELD_LABELS = {
  kind: 'Tipo',
  description: 'Nome',
  category: 'Categoria',
  amount: 'Valor',
  entry_date: 'Data do lançamento',
  due_date: 'Vencimento',
  payment_method: 'Forma de pagamento',
  status: 'Situação',
  notes: 'Observações',
  client_id: 'Cliente',
  code: 'Código',
}

function actionMeta(action) {
  switch (action) {
    case 'CREATE': return { label: 'Criação', variant: 'success' }
    case 'UPDATE': return { label: 'Atualização', variant: 'warning' }
    case 'DELETE': return { label: 'Exclusão', variant: 'danger' }
    case 'STATUS_CHANGE': return { label: 'Situação', variant: 'petroleum' }
    default: return { label: action || 'Evento', variant: 'neutral' }
  }
}

function formatAuditValue(value, key) {
  if (value === null || value === undefined || value === '') return '—'
  if (key === 'status') return STATUS_LABELS[value] || String(value)
  if (key === 'amount') return formatBRL(value)
  if (key === 'entry_date' || key === 'due_date') return formatDate(value) || String(value)
  if (key === 'kind') return value === 'RECEITA' ? 'Receita' : value === 'DESPESA' ? 'Despesa' : String(value)
  if (key === 'client_id') return `Cliente #${value}`
  if (typeof value === 'boolean') return value ? 'Sim' : 'Não'
  return String(value)
}

function formatChangeValue(value, key) {
  if (Array.isArray(value) && value.length === 2) {
    return `${formatAuditValue(value[0], key)} → ${formatAuditValue(value[1], key)}`
  }
  if (Array.isArray(value)) {
    const items = value.filter((item) => item !== null && item !== undefined && item !== '')
    return items.length ? items.map((item) => formatAuditValue(item, key)).join(', ') : '—'
  }
  if (value && typeof value === 'object') return JSON.stringify(value)
  return formatAuditValue(value, key)
}

export default function CashEntryDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const { canWrite, isAdmin } = useAuth()
  const [item, setItem] = useState(null)
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')
  const [updatingStatus, setUpdatingStatus] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await cashEntriesApi.get(id)
      setItem(data.item)
      setHistory(data.history || [])
      setStatus(data.item.status)
    } catch (requestError) {
      setError(apiError(requestError).message)
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    load()
  }, [load])

  const applyStatus = async () => {
    if (!status || status === item.status) return
    setUpdatingStatus(true)
    try {
      const { data } = await cashEntriesApi.changeStatus(item.id, status)
      setItem(data.item)
      toast.success('Situação atualizada', data.message)
      load()
    } catch (requestError) {
      const parsed = apiError(requestError)
      toast.error('Não foi possível alterar', parsed.errors?.status || parsed.message)
      setStatus(item.status)
    } finally {
      setUpdatingStatus(false)
    }
  }

  const removeEntry = async () => {
    setDeleting(true)
    try {
      await cashEntriesApi.remove(item.id)
      toast.success('Lançamento excluído', 'A exclusão lógica foi registrada na auditoria.')
      navigate('/receitas-despesas', { replace: true })
    } catch (requestError) {
      toast.error('Não foi possível excluir', apiError(requestError).message)
      setConfirmDelete(false)
    } finally {
      setDeleting(false)
    }
  }

  if (loading) {
    return (
      <div className="page">
        <LoadingBlock label="Carregando lançamento…" />
      </div>
    )
  }

  if (error || !item) {
    return (
      <div className="page">
        <ErrorBlock message={error || 'Lançamento não encontrado.'} onRetry={load} />
      </div>
    )
  }

  const isIncome = item.kind === 'RECEITA'

  return (
    <div className="page">
      <PageHeader
        title={`${item.kind_label} ${item.code}`}
        subtitle={`${item.description} · ${formatDate(item.entry_date)}`}
        icon={isIncome ? 'bi-arrow-down-left-circle' : 'bi-arrow-up-right-circle'}
        badge={<StatusBadge status={item.status} />}
      >
        <Link to="/receitas-despesas" className="btn btn-light">
          <i className="bi bi-arrow-left" /> Voltar
        </Link>
        {canWrite && (
          <Link to={`/receitas-despesas/${item.id}/editar`} className="btn btn-outline-primary">
            <i className="bi bi-pencil" /> Editar
          </Link>
        )}
        {isAdmin && (
          <button type="button" className="btn btn-outline-danger" onClick={() => setConfirmDelete(true)}>
            <i className="bi bi-trash3" /> Excluir
          </button>
        )}
      </PageHeader>

      <div className="stats-strip">
        <SummaryTile
          label="Valor informado"
          value={formatBRL(item.amount)}
          icon="bi-cash-coin"
          tone={isIncome ? 'green' : 'danger'}
          hint="Gravado exatamente como digitado"
        />
        <SummaryTile
          label="Tipo"
          value={item.kind_label}
          icon={isIncome ? 'bi-arrow-down-left-circle' : 'bi-arrow-up-right-circle'}
          tone="petroleum"
          hint="Definido no cadastro"
        />
        <SummaryTile
          label="Situação"
          value={item.status_label}
          icon="bi-check2-circle"
          tone={item.status === 'PENDENTE' ? 'warning' : 'green'}
          hint="Alterada manualmente, com auditoria"
        />
        <SummaryTile
          label="Categoria"
          value={item.category || '—'}
          icon="bi-tags"
          hint="Usada apenas nos filtros e resumos"
        />
      </div>

      <div className="detail-layout">
        <div className="detail-main">
          <Panel title="Dados do lançamento" subtitle="Informações gravadas no cadastro." icon="bi-card-list">
            <dl className="detail-grid">
              <div>
                <dt>Código</dt>
                <dd>{item.code}</dd>
              </div>
              <div>
                <dt>Cliente</dt>
                <dd>
                  {item.client ? (
                    <Link to={`/clientes/${item.client.id}`} className="inline-link">
                      {item.client.code} · {item.client.name}
                    </Link>
                  ) : (
                    'Não vinculado'
                  )}
                </dd>
              </div>
              <div>
                <dt>Data do lançamento</dt>
                <dd>{formatDate(item.entry_date)}</dd>
              </div>
              <div>
                <dt>Data de vencimento</dt>
                <dd>{item.due_date ? formatDate(item.due_date) : '—'}</dd>
              </div>
              <div>
                <dt>Forma de pagamento</dt>
                <dd>{item.payment_method || '—'}</dd>
              </div>
              <div>
                <dt>Situação</dt>
                <dd><StatusBadge status={item.status} size="sm" /></dd>
              </div>
              <div className="span-2">
                <dt>Observações</dt>
                <dd>{item.notes || '—'}</dd>
              </div>
              <div>
                <dt>Criado por</dt>
                <dd>
                  {item.created_by || '—'}
                  <span className="cell-sub">{formatDateTime(item.created_at)}</span>
                </dd>
              </div>
              <div>
                <dt>Última atualização</dt>
                <dd>
                  {item.updated_by || '—'}
                  <span className="cell-sub">{formatDateTime(item.updated_at)}</span>
                </dd>
              </div>
            </dl>
          </Panel>

          <Panel title="Histórico e auditoria" subtitle="Registro imutável das alterações deste lançamento." icon="bi-clock-history">
            {history.length ? (
              <ol className="timeline compact">
                {history.map((entry) => {
                  const meta = actionMeta(entry.action)
                  return (
                    <li className="timeline-item" key={entry.id}>
                      <span className="timeline-dot"><i className="bi bi-shield-check" /></span>
                      <div className="timeline-content">
                        <div className="timeline-head">
                          <strong>{entry.description || entry.action}</strong>
                          <span className={`fp-badge fp-badge-${meta.variant} fp-badge-sm`}>{meta.label}</span>
                          <span className="timeline-date">{formatDateTime(entry.created_at)}</span>
                        </div>
                        <p>
                          por {entry.user || 'sistema'}
                          {entry.ip_address ? ` · IP ${entry.ip_address}` : ''}
                        </p>
                        {entry.changes && Object.keys(entry.changes).length > 0 && (
                          <ul className="audit-changes">
                            {Object.entries(entry.changes).slice(0, 8).map(([key, value]) => (
                              <li key={key}>
                                <span>{FIELD_LABELS[key] || key}</span>
                                <strong>{formatChangeValue(value, key)}</strong>
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    </li>
                  )
                })}
              </ol>
            ) : (
              <EmptyState icon="bi-clock-history" title="Sem eventos registrados" message="As alterações aparecerão aqui." />
            )}
          </Panel>
        </div>

        <aside className="detail-side">
          {canWrite && (
            <Panel title="Alterar situação" icon="bi-arrow-repeat">
              <p className="panel-hint">
                A mudança de situação é manual e auditada. Nenhum valor é recalculado.
              </p>
              <select
                className="form-select fp-input"
                value={status}
                onChange={(event) => setStatus(event.target.value)}
                aria-label="Nova situação"
              >
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>{option.label}</option>
                ))}
              </select>
              <button
                type="button"
                className="btn btn-primary w-100 mt-2"
                disabled={updatingStatus || status === item.status}
                onClick={applyStatus}
              >
                {updatingStatus ? (
                  <>
                    <span className="spinner-border spinner-border-sm me-2" aria-hidden="true" /> Atualizando…
                  </>
                ) : (
                  <>
                    <i className="bi bi-check2" /> Aplicar situação
                  </>
                )}
              </button>
            </Panel>
          )}

          <Panel title="Conferência" icon="bi-info-circle">
            <dl className="side-summary">
              <div>
                <dt>Lançamentos no histórico</dt>
                <dd>{formatNumber(history.length)}</dd>
              </div>
              <div>
                <dt>Valor informado</dt>
                <dd className={isIncome ? 'cash-income-text' : 'cash-expense-text'}>{formatBRL(item.amount)}</dd>
              </div>
            </dl>
            <p className="panel-hint">
              O relatório soma os valores gravados. Não há cálculo de juros, descontos, taxas ou encargos.
            </p>
          </Panel>
        </aside>
      </div>

      <ConfirmDialog
        open={confirmDelete}
        title="Excluir lançamento"
        message={`A exclusão lógica de ${item.code} será registrada na auditoria e o lançamento deixará de aparecer nas listagens e relatórios. Deseja continuar?`}
        confirmLabel="Excluir"
        loading={deleting}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={removeEntry}
      />
    </div>
  )
}
