import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { cashEntriesApi } from '../../api'
import { apiError } from '../../api/client'
import { useAuth } from '../../context/AuthContext'
import PageHeader from '../../components/ui/PageHeader'
import SummaryTile from '../../components/ui/SummaryTile'
import Pagination from '../../components/ui/Pagination'
import ExportXlsxButton from '../../components/ui/ExportXlsxButton'
import DataVisibility from '../../components/ui/DataVisibility'
import EmptyState from '../../components/ui/EmptyState'
import StatusBadge from '../../components/ui/StatusBadge'
import ClientSelect from '../../components/form/ClientSelect'
import { ErrorBlock, LoadingBlock } from '../../components/ui/Feedback'
import useDebouncedValue from '../../hooks/useDebouncedValue'
import { formatBRL, formatDate, formatNumber } from '../../utils/format'
import MobileFilterDisclosure from '../../components/ui/MobileFilterDisclosure'

const SORTS = [
  { value: 'entry_date', label: 'Data do lançamento' },
  { value: 'code', label: 'Código' },
  { value: 'description', label: 'Nome/descrição' },
  { value: 'kind', label: 'Tipo' },
  { value: 'status', label: 'Situação' },
  { value: 'amount', label: 'Valor' },
  { value: 'created_at', label: 'Criado em' },
]

const KIND_OPTIONS = [
  { value: '', label: 'Todos os tipos' },
  { value: 'RECEITA', label: 'Receita' },
  { value: 'DESPESA', label: 'Despesa' },
]

const STATUS_OPTIONS = [
  { value: '', label: 'Todas as situações' },
  { value: 'PAGO', label: 'Pago' },
  { value: 'PENDENTE', label: 'Pendente' },
  { value: 'CANCELADO', label: 'Cancelado' },
]

const LIST_KEYS = ['search', 'kind', 'status', 'client_id', 'category', 'payment_method', 'date_from', 'date_to']

export default function CashEntriesList() {
  const { canWrite } = useAuth()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const get = (name) => params.get(name) || ''

  const page = Number(get('page') || 1)
  const search = get('search')
  const sort = get('sort') || 'entry_date'
  const order = get('order') || 'desc'

  const [searchInput, setSearchInput] = useState(search)
  const debouncedSearch = useDebouncedValue(searchInput, 350)
  const [advancedOpen, setAdvancedOpen] = useState(
    Boolean(get('date_from') || get('date_to') || get('category') || get('client_id')),
  )
  const [items, setItems] = useState([])
  const [meta, setMeta] = useState(null)
  const [totals, setTotals] = useState({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    setSearchInput(search)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search])

  useEffect(() => {
    if (debouncedSearch === search) return
    const next = new URLSearchParams(params)
    if (debouncedSearch) next.set('search', debouncedSearch)
    else next.delete('search')
    next.delete('page')
    setParams(next, { replace: true })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch])

  const setParam = (name, value) => {
    const next = new URLSearchParams(params)
    if (value === '' || value === null || value === undefined) next.delete(name)
    else next.set(name, String(value))
    if (name !== 'page') next.delete('page')
    setParams(next)
  }

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const requestParams = { page, per_page: 20, sort, order }
      LIST_KEYS.forEach((key) => {
        if (get(key)) requestParams[key] = get(key)
      })
      const { data } = await cashEntriesApi.list(requestParams)
      setItems(data.items || [])
      setMeta(data.meta)
      setTotals(data.totals || {})
    } catch (requestError) {
      setError(apiError(requestError).message)
    } finally {
      setLoading(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params, sort, order, page])

  useEffect(() => {
    load()
  }, [load])

  const clearFilters = () => {
    setSearchInput('')
    setParams(new URLSearchParams())
  }

  const advancedCount = ['date_from', 'date_to', 'category', 'client_id'].filter((key) => get(key)).length
  const hasFilters = Boolean(search || get('kind') || get('status') || get('client_id') || advancedCount)

  const exportParams = { sort, order }
  LIST_KEYS.forEach((key) => {
    if (get(key)) exportParams[key] = get(key)
  })

  const openDetail = (item) => navigate(`/receitas-despesas/${item.id}`)

  return (
    <div className="page">
      <PageHeader
        title="Receitas/Despesas"
        subtitle="Todos os valores são informados manualmente e gravados exatamente como digitados. Nenhum juro, desconto ou encargo é calculado pelo sistema."
        icon="bi-coin"
      >
        <ExportXlsxButton resource="cash-entries" params={exportParams} />
        <button type="button" className="btn btn-light" onClick={load} disabled={loading}>
          <i className={`bi ${loading ? 'arrow-repeat spin' : 'arrow-clockwise'}`} /> Atualizar
        </button>
        <Link to="/receitas-despesas/relatorio" className="btn btn-outline-primary">
          <i className="bi bi-graph-up-arrow" /> Relatório
        </Link>
        {canWrite ? (
          <Link to="/receitas-despesas/novo" className="btn btn-primary">
            <i className="bi bi-plus-lg" /> Novo lançamento
          </Link>
        ) : (
          <span className="btn btn-light disabled" title="Perfil consultor não pode registrar lançamentos">
            <i className="bi bi-eye" /> Somente leitura
          </span>
        )}
      </PageHeader>

      <div className="stats-strip">
        <SummaryTile
          label="Lançamentos encontrados"
          value={formatNumber(totals.count || 0)}
          icon="bi-list-check"
          hint="Conforme os filtros aplicados"
        />
        <SummaryTile
          label="Receitas"
          value={formatBRL(totals.income_amount || 0)}
          icon="bi-arrow-down-left-circle"
          tone="green"
          hint="Soma exata dos valores informados"
        />
        <SummaryTile
          label="Despesas"
          value={formatBRL(totals.expense_amount || 0)}
          icon="bi-arrow-up-right-circle"
          tone="danger"
          hint="Soma exata dos valores informados"
        />
        <SummaryTile
          label="Saldo"
          value={formatBRL(totals.balance_amount || 0)}
          icon="bi-cash-coin"
          tone="petroleum"
          hint="Receitas menos despesas informadas"
        />
        <SummaryTile
          label="Pendente"
          value={formatBRL(totals.pending_amount || 0)}
          icon="bi-hourglass-split"
          tone="warning"
          hint="Lançamentos com situação pendente"
        />
      </div>

      {loading && (
        <div className="processing-message" role="status" aria-live="polite">
          <i className="bi bi-arrow-repeat spin" /> Processando os dados, aguarde…
        </div>
      )}

        <div className="filters-spacer" />

      <MobileFilterDisclosure>
        <div className="filter-bar">
          <div className="filter-fields">
            <div className="filter-search">
              <i className="bi bi-search" />
              <input
                type="search"
                className="form-control fp-input"
                placeholder="Buscar por nome, código, categoria, cliente ou observações…"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                aria-label="Buscar em receitas e despesas"
              />
            </div>
            <label className="filter-select">
              <span>Tipo</span>
              <select
                className="form-select fp-input"
                value={get('kind')}
                onChange={(event) => setParam('kind', event.target.value)}
              >
                {KIND_OPTIONS.map((option) => (
                  <option key={option.value || 'all'} value={option.value}>{option.label}</option>
                ))}
              </select>
            </label>
            <label className="filter-select">
              <span>Situação</span>
              <select
                className="form-select fp-input"
                value={get('status')}
                onChange={(event) => setParam('status', event.target.value)}
              >
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value || 'all'} value={option.value}>{option.label}</option>
                ))}
              </select>
            </label>
            <button
              type="button"
              className={`btn ${advancedOpen ? 'btn-primary' : 'btn-outline-secondary'}`}
              onClick={() => setAdvancedOpen((open) => !open)}
            >
              <i className="bi bi-sliders" /> Filtros
              {advancedCount > 0 && <span className="filter-count">{advancedCount}</span>}
            </button>
            {hasFilters && (
              <button type="button" className="btn btn-link" onClick={clearFilters}>Limpar</button>
            )}
          </div>

          {advancedOpen && (
            <div className="advanced-filters">
              <label className="filter-field">
                <span>Lançamento de</span>
                <input
                  type="date"
                  className="form-control fp-input"
                  value={get('date_from')}
                  onChange={(event) => setParam('date_from', event.target.value)}
                />
              </label>
              <label className="filter-field">
                <span>Lançamento até</span>
                <input
                  type="date"
                  className="form-control fp-input"
                  value={get('date_to')}
                  onChange={(event) => setParam('date_to', event.target.value)}
                />
              </label>
              <label className="filter-field">
                <span>Categoria</span>
                <input
                  type="search"
                  className="form-control fp-input"
                  placeholder="Ex.: Aluguel, honorários…"
                  value={get('category')}
                  onChange={(event) => setParam('category', event.target.value)}
                />
              </label>
              <div className="filter-client">
                <ClientSelect
                  label="Cliente"
                  value={get('client_id') ? Number(get('client_id')) : null}
                  onChange={(client) => setParam('client_id', client?.id || '')}
                  required={false}
                  includeInactive
                  placeholder="Todos os clientes"
                />
              </div>
              <label className="filter-field">
                <span>Ordenar por</span>
                <select
                  className="form-select fp-input"
                  value={sort}
                  onChange={(event) => setParam('sort', event.target.value)}
                >
                  {SORTS.map((option) => (
                    <option key={option.value} value={option.value}>{option.label}</option>
                  ))}
                </select>
              </label>
              <label className="filter-field">
                <span>Ordem</span>
                <button
                  type="button"
                  className="btn btn-light w-100 justify-content-start"
                  onClick={() => setParam('order', order === 'desc' ? 'asc' : 'desc')}
                >
                  <i className={`bi bi-sort-${order === 'desc' ? 'down' : 'up'}-alt`} />
                  {order === 'desc' ? 'Decrescente' : 'Crescente'}
                </button>
              </label>
            </div>
          )}
        </div>
      </MobileFilterDisclosure>

      {loading && !items.length ? (
        <LoadingBlock label="Carregando lançamentos…" />
      ) : error ? (
        <ErrorBlock message={error} onRetry={load} />
      ) : items.length === 0 ? (
        <div className="fp-panel">
          <EmptyState
            icon="bi-coin"
            title={hasFilters ? 'Nenhum lançamento encontrado' : 'Nenhum lançamento registrado'}
            message={
              hasFilters
                ? 'Ajuste os filtros para ampliar a busca.'
                : 'Registre a primeira receita ou despesa informando nome, tipo e valor.'
            }
          >
            {hasFilters ? (
              <button type="button" className="btn btn-light" onClick={clearFilters}>
                <i className="bi bi-x-circle" /> Limpar filtros
              </button>
            ) : (
              canWrite && (
                <Link to="/receitas-despesas/novo" className="btn btn-primary">
                  <i className="bi bi-plus-lg" /> Novo lançamento
                </Link>
              )
            )}
          </EmptyState>
        </div>
      ) : (
        <DataVisibility id="cash-entries-saved-data" label="receitas e despesas">
          <div className={`fp-panel table-panel ${loading ? 'is-refreshing' : ''}`}>
            <div className="table-responsive fp-table-wrap d-none d-lg-block">
              <table className="table fp-table align-middle">
                <thead>
                  <tr>
                    <th>Código</th>
                    <th>Nome</th>
                    <th>Tipo</th>
                    <th>Data</th>
                    <th>Categoria</th>
                    <th>Cliente</th>
                    <th className="text-end">Valor</th>
                    <th>Situação</th>
                    <th aria-label="Abrir" />
                  </tr>
                </thead>
                <tbody>
                  {items.map((item) => (
                    <tr
                      key={item.id}
                      className="doc-row"
                      onClick={() => openDetail(item)}
                      tabIndex={0}
                      role="link"
                      onKeyDown={(event) => {
                        if (event.key === 'Enter' || event.key === ' ') {
                          event.preventDefault()
                          openDetail(item)
                        }
                      }}
                    >
                      <td>
                        <span className="doc-code">
                          <i className="bi bi-coin" /> {item.code}
                        </span>
                      </td>
                      <td>
                        <span className="cell-strong">{item.description}</span>
                        {item.payment_method && <span className="cell-sub">{item.payment_method}</span>}
                      </td>
                      <td>
                        <span className={`type-chip ${item.kind === 'RECEITA' ? 'cash-income' : 'cash-expense'}`}>
                          {item.kind_label}
                        </span>
                      </td>
                      <td className="nowrap">
                        {formatDate(item.entry_date)}
                        {item.due_date && (
                          <span className="cell-sub">Vence {formatDate(item.due_date)}</span>
                        )}
                      </td>
                      <td>{item.category || '—'}</td>
                      <td>
                        <span className="cell-strong">{item.client?.name || '—'}</span>
                        {item.client?.code && <span className="cell-sub">{item.client.code}</span>}
                      </td>
                      <td className={`text-end money-cell ${item.kind === 'RECEITA' ? 'cash-income-text' : 'cash-expense-text'}`}>
                        {item.kind === 'DESPESA' ? '− ' : '+ '}{formatBRL(item.amount)}
                      </td>
                      <td><StatusBadge status={item.status} size="sm" /></td>
                      <td className="text-end"><i className="bi bi-chevron-right row-chevron" /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="doc-cards d-lg-none">
              {items.map((item) => (
                <button type="button" key={item.id} className="doc-card" onClick={() => openDetail(item)}>
                  <div className="doc-card-head">
                    <span className="doc-code"><i className="bi bi-coin" /> {item.code}</span>
                    <StatusBadge status={item.status} size="sm" />
                  </div>
                  <div className="doc-card-client">
                    <strong>{item.description}</strong>
                    <small>
                      {item.kind_label} · {formatDate(item.entry_date)}
                      {item.category ? ` · ${item.category}` : ''}
                    </small>
                  </div>
                  <div className="loan-card-values">
                    <span>
                      Valor informado
                      <strong className={item.kind === 'RECEITA' ? 'cash-income-text' : 'cash-expense-text'}>
                        {formatBRL(item.amount)}
                      </strong>
                    </span>
                    <span>
                      Cliente
                      <strong>{item.client?.name || '—'}</strong>
                    </span>
                  </div>
                </button>
              ))}
            </div>

            <Pagination meta={meta} onChange={(nextPage) => setParam('page', String(nextPage))} />
          </div>
        </DataVisibility>
      )}
    </div>
  )
}
