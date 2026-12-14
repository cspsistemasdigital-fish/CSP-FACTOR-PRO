import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import Chart from 'react-apexcharts'
import { cashEntriesApi } from '../../api'
import { apiError } from '../../api/client'
import { useAuth } from '../../context/AuthContext'
import { useBrand } from '../../context/BrandContext'
import { useTheme } from '../../context/ThemeContext'
import { useToast } from '../../context/ToastContext'
import PageHeader from '../../components/ui/PageHeader'
import StatCard from '../../components/ui/StatCard'
import Panel from '../../components/ui/Panel'
import StatusBadge from '../../components/ui/StatusBadge'
import EmptyState from '../../components/ui/EmptyState'
import Pagination from '../../components/ui/Pagination'
import Modal from '../../components/ui/Modal'
import ClientSelect from '../../components/form/ClientSelect'
import { ErrorBlock, LoadingBlock } from '../../components/ui/Feedback'
import {
  describePeriod,
  formatBRL,
  formatDate,
  formatDateTime,
  formatNumber,
  presetRange,
} from '../../utils/format'
import MobileFilterDisclosure from '../../components/ui/MobileFilterDisclosure'

const PAGE_SIZE = 25

const PRESETS = [
  { key: 'all', label: 'Tudo' },
  { key: 'hoje', label: 'Hoje' },
  { key: '7d', label: '7 dias' },
  { key: '30d', label: '30 dias' },
  { key: 'mes_atual', label: 'Mês atual' },
  { key: 'mes_anterior', label: 'Mês anterior' },
  { key: 'ano_atual', label: 'Ano atual' },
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

const TABS = [
  { key: 'geral', label: 'Visão geral', icon: 'bi-grid-1x2' },
  { key: 'categorias', label: 'Categorias', icon: 'bi-tags' },
  { key: 'lancamentos', label: 'Lançamentos', icon: 'bi-list-check' },
]

const STATUS_COLORS = {
  PAGO: '#16845B',
  PENDENTE: '#E0A106',
  CANCELADO: '#7C8C86',
}

function initialFilters() {
  const range = presetRange('mes_atual')
  return {
    date_from: range.from,
    date_to: range.to,
    client: null,
    kind: '',
    status: '',
    payment_method: '',
    category: '',
    search: '',
  }
}

function emptyReport() {
  return {
    cards: {},
    by_kind: [],
    by_status: [],
    by_month: [],
    by_category: [],
    entries: [],
    counts: {},
    filters: {},
    period_label: 'Todo o período',
    generated_at: null,
  }
}

function buildQuery(filters) {
  const params = {}
  if (filters.date_from) params.date_from = filters.date_from
  if (filters.date_to) params.date_to = filters.date_to
  if (filters.client?.id) params.client_id = filters.client.id
  if (filters.kind) params.kind = filters.kind
  if (filters.status) params.status = filters.status
  if (filters.payment_method?.trim()) params.payment_method = filters.payment_method.trim()
  if (filters.category?.trim()) params.category = filters.category.trim()
  if (filters.search?.trim()) params.search = filters.search.trim()
  return params
}

function useLocalPage(rows) {
  const [page, setPage] = useState(1)
  const total = rows.length
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const current = Math.min(page, pages)
  const meta = total ? { page: current, pages, total, per_page: PAGE_SIZE } : null
  return {
    meta,
    setPage,
    slice: rows.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE),
  }
}

export default function RelatorioReceitasDespesas() {
  const { canWrite } = useAuth()
  const { appName } = useBrand()
  const { isDark } = useTheme()
  const toast = useToast()

  const [tab, setTab] = useState('geral')
  const [preset, setPreset] = useState('mes_atual')
  const [draft, setDraft] = useState(initialFilters)
  const [applied, setApplied] = useState(initialFilters)
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [exporting, setExporting] = useState('')

  const [whatsappOpen, setWhatsappOpen] = useState(false)
  const [whatsappLoading, setWhatsappLoading] = useState(false)
  const [whatsappData, setWhatsappData] = useState(null)
  const [whatsappMessage, setWhatsappMessage] = useState('')
  const [whatsappError, setWhatsappError] = useState('')

  const [emailOpen, setEmailOpen] = useState(false)
  const [emailTo, setEmailTo] = useState('')
  const [emailMessage, setEmailMessage] = useState('')
  const [emailSending, setEmailSending] = useState(false)
  const [emailResult, setEmailResult] = useState(null)
  const [emailError, setEmailError] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const response = await cashEntriesApi.report(buildQuery(applied))
      setData(response.data)
    } catch (requestError) {
      const parsed = apiError(requestError)
      setError(parsed.message)
      toast.error('Falha ao carregar o relatório', parsed.message)
    } finally {
      setLoading(false)
    }
  }, [applied, toast])

  useEffect(() => {
    load()
  }, [load])

  const report = data || emptyReport()
  const cards = report.cards || {}
  const entries = report.entries || []
  const categories = report.by_category || []

  const entriesPage = useLocalPage(entries)
  const categoriesPage = useLocalPage(categories)

  const chartsTheme = isDark ? 'dark' : 'light'
  const textColor = isDark ? '#DCE9E3' : '#3B4F48'
  const mutedLine = isDark ? 'rgba(255,255,255,.10)' : '#E4ECE8'

  const monthlyOptions = useMemo(
    () => ({
      chart: {
        type: 'bar',
        background: 'transparent',
        fontFamily: 'inherit',
        toolbar: { show: false },
      },
      theme: { mode: chartsTheme },
      colors: ['#16845B', '#C45252', '#173B57'],
      plotOptions: { bar: { columnWidth: '55%', borderRadius: 5, borderRadiusApplication: 'end' } },
      dataLabels: { enabled: false },
      grid: { borderColor: mutedLine, strokeDashArray: 4 },
      xaxis: {
        categories: report.by_month.map((item) => item.label),
        labels: { style: { colors: textColor }, rotate: -35, rotateAlways: false },
        axisBorder: { show: false },
        axisTicks: { show: false },
      },
      yaxis: {
        labels: {
          style: { colors: textColor },
          formatter: (value) =>
            value >= 1000000
              ? `R$ ${(value / 1000000).toFixed(1)} mi`
              : value >= 1000
                ? `R$ ${(value / 1000).toFixed(0)} mil`
                : `R$ ${value}`,
        },
      },
      legend: { labels: { colors: textColor }, position: 'top', horizontalAlign: 'left' },
      tooltip: { y: { formatter: (value) => formatBRL(value) } },
      noData: { text: 'Nenhum lançamento no período', style: { color: textColor } },
    }),
    [chartsTheme, report.by_month, textColor, mutedLine],
  )

  const monthlySeries = useMemo(
    () => [
      { name: 'Receitas', data: report.by_month.map((item) => Number(item.income_amount || 0)) },
      { name: 'Despesas', data: report.by_month.map((item) => Number(item.expense_amount || 0)) },
      { name: 'Saldo', data: report.by_month.map((item) => Number(item.balance_amount || 0)) },
    ],
    [report.by_month],
  )

  const statusOptions = useMemo(
    () => ({
      chart: { type: 'donut', background: 'transparent', fontFamily: 'inherit' },
      theme: { mode: chartsTheme },
      labels: report.by_status.map((item) => item.label),
      colors: report.by_status.map((item) => STATUS_COLORS[item.status] || '#7C8C86'),
      legend: {
        position: 'bottom',
        labels: { colors: textColor },
        fontSize: '13px',
        markers: { size: 6 },
      },
      dataLabels: { enabled: false },
      stroke: { colors: [isDark ? '#16241F' : '#FFFFFF'], width: 3 },
      tooltip: { y: { formatter: (value) => `${formatNumber(value)} lançamento(s)` } },
      plotOptions: {
        pie: {
          donut: {
            size: '66%',
            labels: {
              show: true,
              total: {
                show: true,
                label: 'Lançamentos',
                color: textColor,
                formatter: () => formatNumber(cards.entries_count || 0),
              },
              value: { color: textColor, fontSize: '22px', fontWeight: 700 },
            },
          },
        },
      },
      noData: { text: 'Nenhum lançamento no período', style: { color: textColor } },
    }),
    [chartsTheme, report.by_status, cards.entries_count, textColor, isDark],
  )

  const statusSeries = useMemo(
    () => report.by_status.map((item) => Number(item.count || 0)),
    [report.by_status],
  )

  const categoryOptions = useMemo(
    () => ({
      chart: {
        type: 'bar',
        background: 'transparent',
        fontFamily: 'inherit',
        toolbar: { show: false },
      },
      theme: { mode: chartsTheme },
      colors: ['#16845B', '#C45252'],
      plotOptions: { bar: { horizontal: true, barHeight: '62%', borderRadius: 4 } },
      dataLabels: { enabled: false },
      grid: { borderColor: mutedLine, strokeDashArray: 4 },
      xaxis: {
        categories: report.by_category.slice(0, 10).map((item) => item.category),
        labels: {
          style: { colors: textColor },
          formatter: (value) => {
            const number = Number(value)
            if (!Number.isFinite(number)) return value
            return number >= 1000 ? `${(number / 1000).toFixed(1)} mil` : String(number)
          },
        },
      },
      yaxis: {
        labels: {
          style: { colors: textColor, fontSize: '11px' },
          maxWidth: 180,
          formatter: (value) => (String(value).length > 28 ? `${String(value).slice(0, 27)}…` : value),
        },
      },
      legend: { labels: { colors: textColor }, position: 'top', horizontalAlign: 'left' },
      tooltip: { y: { formatter: (value) => formatBRL(value) } },
      noData: { text: 'Nenhuma categoria no período', style: { color: textColor } },
    }),
    [chartsTheme, report.by_category, textColor, mutedLine],
  )

  const categorySeries = useMemo(
    () => [
      {
        name: 'Receitas',
        data: report.by_category.slice(0, 10).map((item) => Number(item.income_amount || 0)),
      },
      {
        name: 'Despesas',
        data: report.by_category.slice(0, 10).map((item) => Number(item.expense_amount || 0)),
      },
    ],
    [report.by_category],
  )

  const applyPreset = (key) => {
    setPreset(key)
    if (key === 'all') {
      const next = { ...draft, date_from: '', date_to: '' }
      setDraft(next)
      setApplied({ ...next })
      return
    }
    const range = presetRange(key)
    const next = { ...draft, date_from: range.from, date_to: range.to }
    setDraft(next)
    setApplied({ ...next })
  }

  const applyFilters = (event) => {
    event.preventDefault()
    if (draft.date_from && draft.date_to && draft.date_from > draft.date_to) {
      toast.warning('Período inválido', 'A data inicial não pode ser maior que a data final.')
      return
    }
    setPreset('custom')
    setApplied({ ...draft })
  }

  const clearFilters = () => {
    const next = {
      date_from: '',
      date_to: '',
      client: null,
      kind: '',
      status: '',
      payment_method: '',
      category: '',
      search: '',
    }
    setPreset('all')
    setDraft(next)
    setApplied({ ...next })
  }

  const exportReport = async (format) => {
    setExporting(format)
    try {
      const query = buildQuery(applied)
      if (format === 'pdf') await cashEntriesApi.exportPdf(query)
      else await cashEntriesApi.exportXlsx(query)
      toast.success(
        `Relatório em ${format.toUpperCase()} gerado`,
        'A exportação foi registrada na auditoria do sistema.',
      )
    } catch (requestError) {
      toast.error('Não foi possível exportar', apiError(requestError).message)
    } finally {
      setExporting('')
    }
  }

  const openWhatsApp = async () => {
    setWhatsappOpen(true)
    setWhatsappLoading(true)
    setWhatsappError('')
    setWhatsappData(null)
    setWhatsappMessage('')
    try {
      const response = await cashEntriesApi.whatsapp(buildQuery(applied))
      setWhatsappData(response.data.item)
      setWhatsappMessage(response.data.item.message || '')
    } catch (requestError) {
      setWhatsappError(apiError(requestError).message)
    } finally {
      setWhatsappLoading(false)
    }
  }

  const closeWhatsApp = () => {
    setWhatsappOpen(false)
    setWhatsappData(null)
    setWhatsappMessage('')
    setWhatsappError('')
  }

  const whatsappUrl = useMemo(() => {
    if (!whatsappData?.url || !whatsappMessage.trim()) return null
    return `https://wa.me/?text=${encodeURIComponent(whatsappMessage)}`
  }, [whatsappData, whatsappMessage])

  const openEmail = () => {
    setEmailOpen(true)
    setEmailError('')
    setEmailResult(null)
    setEmailTo('')
    setEmailMessage('')
  }

  const sendEmail = async () => {
    if (!emailTo.trim()) {
      toast.warning('Informe o destinatário', 'Digite um e-mail válido para enviar o resumo.')
      return
    }
    setEmailSending(true)
    setEmailError('')
    setEmailResult(null)
    try {
      const response = await cashEntriesApi.sendEmail(
        { to: emailTo.trim(), message: emailMessage.trim() || undefined },
        buildQuery(applied),
      )
      setEmailResult(response.data)
      setEmailMessage(response.data.preview || '')
      toast.success('Envio processado', response.data.message)
      load()
    } catch (requestError) {
      const parsed = apiError(requestError)
      setEmailError(parsed.errors?.to || parsed.message)
    } finally {
      setEmailSending(false)
    }
  }

  const copyMessage = async (text) => {
    try {
      await navigator.clipboard.writeText(text)
      toast.success('Mensagem copiada', 'Cole no aplicativo de sua preferência.')
    } catch {
      toast.warning('Não foi possível copiar', 'Selecione o texto e copie manualmente.')
    }
  }

  const periodLabel = describePeriod(applied.date_from, applied.date_to)
  const activeFilterCount = [
    applied.client?.id,
    applied.kind,
    applied.status,
    applied.payment_method?.trim(),
    applied.category?.trim(),
    applied.search?.trim(),
    applied.date_from || applied.date_to,
  ].filter(Boolean).length

  const tabCounts = {
    categorias: categories.length,
    lancamentos: entries.length,
  }

  return (
    <div className="page">
      <div className="no-print">
        <PageHeader
          title="Relatório de Receitas/Despesas"
          subtitle="Resumo por período, tipo, situação, categoria e cliente. Valores informados manualmente — nada é recalculado."
          icon="bi-graph-up-arrow"
        >
          <button type="button" className="btn btn-light" onClick={load} disabled={loading}>
            <i className={`bi ${loading ? 'arrow-repeat spin' : 'arrow-clockwise'}`} /> Atualizar
          </button>
          <button type="button" className="btn btn-outline-secondary" onClick={() => window.print()}>
            <i className="bi bi-printer" /> Imprimir
          </button>
          <button
            type="button"
            className="btn btn-outline-primary"
            onClick={() => exportReport('pdf')}
            disabled={Boolean(exporting)}
          >
            <i className={`bi ${exporting === 'pdf' ? 'arrow-repeat spin' : 'file-earmark-pdf'}`} /> PDF
          </button>
          <button
            type="button"
            className="btn btn-outline-primary"
            onClick={() => exportReport('xlsx')}
            disabled={Boolean(exporting)}
          >
            <i className={`bi ${exporting === 'xlsx' ? 'arrow-repeat spin' : 'file-earmark-spreadsheet'}`} /> Planilha
          </button>
        </PageHeader>

        {/* Filtros rápidos apenas em desktop (PC/Notebook) */}
        <div className="d-none d-lg-block dashboard-quick-filters">
          <button type="button" className="btn btn-light" onClick={load} disabled={loading}>
            <i className={`bi ${loading ? 'arrow-repeat spin' : 'arrow-clockwise'}`} /> Atualizar
          </button>
          <label className="filter-select quick-filter">
            <span>Mês</span>
            <select
              className="form-select fp-input"
              value={draft.date_from.slice(5, 7) || ''}
              onChange={(event) => {
                const month = event.target.value
                const year = draft.date_from.slice(0, 4) || new Date().getFullYear()
                const from = `${year}-${month.padStart(2, '0')}-01`
                const d = new Date(year, month, 0)
                const to = `${year}-${String(month).padStart(2, '0')}-${d.getDate()}`
                setDraft({ ...draft, date_from: from, date_to: to })
              }}
            >
              <option value="">Todos</option>
              {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((m) => (
                <option key={m} value={String(m).padStart(2, '0')}>
                  {m}
                </option>
              ))}
            </select>
          </label>
          <label className="filter-select quick-filter">
            <span>Ano</span>
            <select
              className="form-select fp-input"
              value={draft.date_from.slice(0, 4) || ''}
              onChange={(event) => {
                const year = event.target.value
                const month = draft.date_from.slice(5, 7) || '01'
                const from = `${year}-${month}-01`
                const to = `${year}-12-31`
                setDraft({ ...draft, date_from: from, date_to: to })
              }}
            >
              <option value="">Todos</option>
              {[2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028, 2029, 2030].map((y) => (
                <option key={y} value={String(y)}>
                  {y}
                </option>
              ))}
            </select>
          </label>
          <label className="filter-field quick-filter">
            <span>Período de</span>
            <input
              type="date"
              className="form-control fp-input"
              value={draft.date_from}
              max={draft.date_to || undefined}
              onChange={(event) => setDraft({ ...draft, date_from: event.target.value })}
            />
            <span className="cell-sub" style={{ marginLeft: '6px', color: '#666' }}>até</span>
            <input
              type="date"
              className="form-control fp-input"
              value={draft.date_to}
              min={draft.date_from || undefined}
              onChange={(event) => setDraft({ ...draft, date_to: event.target.value })}
            />
          </label>
          <button type="button" className="btn btn-outline-primary" onClick={applyFilters}>
            <i className="bi bi-funnel" /> Aplicar
          </button>
        </div>

        <MobileFilterDisclosure>
          <form className="filter-bar" onSubmit={applyFilters}>
            <div className="preset-row" role="group" aria-label="Períodos rápidos">
              {PRESETS.map((item) => (
                <button
                  type="button"
                  key={item.key}
                  className={`preset-chip ${preset === item.key ? 'active' : ''}`}
                  onClick={() => applyPreset(item.key)}
                >
                  {item.label}
                </button>
              ))}
            </div>

            <div className="filter-fields">
              <label className="filter-date">
                <span>De</span>
                <input
                  type="date"
                  className="form-control fp-input"
                  value={draft.date_from}
                  max={draft.date_to || undefined}
                  onChange={(event) => setDraft({ ...draft, date_from: event.target.value })}
                />
              </label>
              <label className="filter-date">
                <span>Até</span>
                <input
                  type="date"
                  className="form-control fp-input"
                  value={draft.date_to}
                  min={draft.date_from || undefined}
                  onChange={(event) => setDraft({ ...draft, date_to: event.target.value })}
                />
              </label>
              <div className="filter-client">
                <ClientSelect
                  label="Cliente (opcional)"
                  value={draft.client?.id || null}
                  initialClient={draft.client}
                  onChange={(client) => setDraft({ ...draft, client })}
                  required={false}
                  includeInactive
                  placeholder="Todos os clientes"
                />
              </div>
              <label className="filter-select">
                <span>Tipo</span>
                <select
                  className="form-select fp-input"
                  value={draft.kind}
                  onChange={(event) => setDraft({ ...draft, kind: event.target.value })}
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
                  value={draft.status}
                  onChange={(event) => setDraft({ ...draft, status: event.target.value })}
                >
                  {STATUS_OPTIONS.map((option) => (
                    <option key={option.value || 'all'} value={option.value}>{option.label}</option>
                  ))}
                </select>
              </label>
              <label className="filter-field">
                <span>Forma de pagamento</span>
                <input
                  type="search"
                  className="form-control fp-input"
                  placeholder="Ex.: Pix, TED, dinheiro, boleto…"
                  value={draft.payment_method}
                  onChange={(event) => setDraft({ ...draft, payment_method: event.target.value })}
                />
              </label>
              <label className="filter-field">
                <span>Categoria</span>
                <input
                  type="search"
                  className="form-control fp-input"
                  placeholder="Todas as categorias"
                  value={draft.category}
                  onChange={(event) => setDraft({ ...draft, category: event.target.value })}
                />
              </label>
              <div className="filter-search">
                <i className="bi bi-search" />
                <input
                  type="search"
                  className="form-control fp-input"
                  placeholder="Buscar por nome, código, cliente, CPF/CNPJ…"
                  value={draft.search}
                  onChange={(event) => setDraft({ ...draft, search: event.target.value })}
                  aria-label="Buscar no relatório de receitas e despesas"
                />
              </div>
              <button type="submit" className="btn btn-outline-primary">
                <i className="bi bi-funnel" /> Aplicar
              </button>
              <button type="button" className="btn btn-light" onClick={clearFilters}>Limpar</button>
            </div>

            <div className="filter-summary">
              <i className="bi bi-calendar3" />
              <span>Período: <strong>{periodLabel}</strong></span>
              {applied.client?.name && (
                <span className="filter-summary-client">
                  <i className="bi bi-person" /> {applied.client.name}
                </span>
              )}
              <span><i className="bi bi-list-check" /> {activeFilterCount} critério(s) ativo(s)</span>
              {report.generated_at && (
                <span className="report-generated">
                  <i className="bi bi-clock" /> Gerado em {formatDateTime(report.generated_at)}
                </span>
              )}
            </div>
          </form>
        </MobileFilterDisclosure>

        {error && !loading && <ErrorBlock message={error} onRetry={load} />}

        {loading && !data ? (
          <LoadingBlock label="Consolidando o relatório de receitas e despesas…" />
        ) : (
          <>
            <div className="stat-grid">
              <StatCard
                label="Lançamentos"
                value={formatNumber(cards.entries_count || 0)}
                hint={`${formatNumber(cards.categories_count || 0)} categoria(s) no período.`}
                icon="bi-list-check"
                tone="petroleum"
                loading={loading}
              />
              <StatCard
                label="Receitas"
                value={formatBRL(cards.income_total || 0)}
                hint="Soma exata dos valores informados."
                icon="bi-arrow-down-left-circle"
                tone="green"
                loading={loading}
              />
              <StatCard
                label="Despesas"
                value={formatBRL(cards.expense_total || 0)}
                hint="Soma exata dos valores informados."
                icon="bi-arrow-up-right-circle"
                tone="danger"
                loading={loading}
              />
              <StatCard
                label="Saldo"
                value={formatBRL(cards.balance_total || 0)}
                hint="Receitas menos despesas informadas."
                icon="bi-cash-coin"
                tone="petroleum"
                loading={loading}
              />
              <StatCard
                label="Pendente"
                value={formatBRL(cards.pending_total || 0)}
                hint="Apenas informativo; nenhuma baixa automática."
                icon="bi-hourglass-split"
                tone="warning"
                loading={loading}
              />
            </div>

            <div className="fp-panel settings-shell">
              <div className="fp-tabs" role="tablist" aria-label="Seções do relatório de receitas e despesas">
                {TABS.map((item) => (
                  <button
                    type="button"
                    key={item.key}
                    role="tab"
                    aria-selected={tab === item.key}
                    className={`fp-tab ${tab === item.key ? 'active' : ''}`}
                    onClick={() => setTab(item.key)}
                  >
                    <i className={`bi ${item.icon}`} />
                    {item.label}
                    {tabCounts[item.key] !== undefined && (
                      <span className="tab-count">{formatNumber(tabCounts[item.key])}</span>
                    )}
                  </button>
                ))}
              </div>

              <div className="tab-body">
                {tab === 'geral' && (
                  <div className="report-stack">
                    <div className="dash-grid-2">
                      <Panel title="Movimento mensal" subtitle="Receitas, despesas e saldo apurados pela soma dos lançamentos." icon="bi-bar-chart">
                        <Chart
                          key={`cash-monthly-${chartsTheme}-${report.by_month.length}`}
                          options={monthlyOptions}
                          series={monthlySeries}
                          type="bar"
                          height={300}
                        />
                      </Panel>
                      <Panel title="Situação dos lançamentos" subtitle="Quantidade por situação informada." icon="bi-pie-chart">
                        <Chart
                          key={`cash-status-${chartsTheme}-${report.by_status.length}`}
                          options={statusOptions}
                          series={statusSeries}
                          type="donut"
                          height={300}
                        />
                      </Panel>
                    </div>
                    <Panel title="Por categoria" subtitle="Receitas e despesas informadas nas categorias mais relevantes." icon="bi-tags">
                      <Chart
                        key={`cash-category-${chartsTheme}-${categories.length}`}
                        options={categoryOptions}
                        series={categorySeries}
                        type="bar"
                        height={Math.max(260, Math.min(480, categories.slice(0, 10).length * 44))}
                      />
                    </Panel>
                  </div>
                )}

                {tab === 'categorias' && (
                  <Panel
                    title="Categorias"
                    subtitle="Resumo derivado dos valores informados, sem recálculo."
                    icon="bi-tags"
                    padded={false}
                  >
                    {categories.length === 0 ? (
                      <EmptyState icon="bi-tags" title="Nenhuma categoria no período" message="Ajuste os filtros para ver categorias." />
                    ) : (
                      <>
                        <div className="table-responsive fp-table-wrap">
                          <table className="table fp-table align-middle report-table">
                            <thead>
                              <tr>
                                <th>Categoria</th>
                                <th className="text-center">Lançamentos</th>
                                <th className="text-end">Receitas</th>
                                <th className="text-end">Despesas</th>
                                <th className="text-end">Saldo</th>
                              </tr>
                            </thead>
                            <tbody>
                              {categoriesPage.slice.map((row) => (
                                <tr key={row.category}>
                                  <td><span className="cell-strong">{row.category}</span></td>
                                  <td className="text-center">{formatNumber(row.count)}</td>
                                  <td className="text-end money-cell cash-income-text">{formatBRL(row.income_amount)}</td>
                                  <td className="text-end money-cell cash-expense-text">{formatBRL(row.expense_amount)}</td>
                                  <td className="text-end money-cell">{formatBRL(row.balance_amount)}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                        <Pagination meta={categoriesPage.meta} onChange={categoriesPage.setPage} />
                      </>
                    )}
                  </Panel>
                )}

                {tab === 'lancamentos' && (
                  <Panel
                    title="Lançamentos"
                    subtitle="Registros conforme os filtros aplicados."
                    icon="bi-list-check"
                    padded={false}
                  >
                    {entries.length === 0 ? (
                      <EmptyState
                        icon="bi-coin"
                        title="Nenhum lançamento no período"
                        message="Ajuste os filtros ou registre uma receita ou despesa."
                      />
                    ) : (
                      <>
                        <div className="table-responsive fp-table-wrap">
                          <table className="table fp-table align-middle report-table">
                            <thead>
                              <tr>
                                <th>Código</th>
                                <th>Data</th>
                                <th>Nome</th>
                                <th>Tipo</th>
                                <th>Categoria</th>
                                <th>Cliente</th>
                                <th className="text-end">Valor</th>
                                <th>Situação</th>
                                <th aria-label="Abrir" />
                              </tr>
                            </thead>
                            <tbody>
                              {entriesPage.slice.map((row) => (
                                <tr key={row.id}>
                                  <td>
                                    <span className="doc-code"><i className="bi bi-coin" /> {row.code}</span>
                                  </td>
                                  <td className="nowrap">{formatDate(row.entry_date)}</td>
                                  <td>
                                    <span className="cell-strong">{row.description}</span>
                                    {row.payment_method && <span className="cell-sub">{row.payment_method}</span>}
                                  </td>
                                  <td>
                                    <span className={`type-chip ${row.kind === 'RECEITA' ? 'cash-income' : 'cash-expense'}`}>
                                      {row.kind_label}
                                    </span>
                                  </td>
                                  <td>{row.category || '—'}</td>
                                  <td>{row.client?.name || '—'}</td>
                                  <td className="text-end money-cell">
                                    {formatBRL(row.amount)}
                                  </td>
                                  <td><StatusBadge status={row.status} size="sm" /></td>
                                  <td className="text-end">
                                    <Link
                                      to={`/receitas-despesas/${row.id}`}
                                      className="btn btn-link btn-sm p-0 ms-1"
                                      aria-label={`Abrir lançamento ${row.code}`}
                                    >
                                      Abrir
                                    </Link>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                        <Pagination meta={entriesPage.meta} onChange={entriesPage.setPage} />
                      </>
                    )}
                  </Panel>
                )}
              </div>
            </div>

            <div className="report-share-bar">
              <div>
                <i className="bi bi-share" />
                <span>Compartilhar este resumo</span>
              </div>
              <div className="report-share-actions">
                <button type="button" className="btn btn-outline-success" onClick={openWhatsApp}>
                  <i className="bi bi-whatsapp" /> WhatsApp
                </button>
                {canWrite && (
                  <button type="button" className="btn btn-outline-primary" onClick={openEmail}>
                    <i className="bi bi-envelope-paper" /> Enviar por e-mail
                  </button>
                )}
                <Link to="/receitas-despesas" className="btn btn-light">
                  <i className="bi bi-arrow-left" /> Voltar aos lançamentos
                </Link>
              </div>
            </div>
          </>
        )}
      </div>

      <div className="report-print-only">
        <article className="print-sheet">
          <section className="print-page">
            <header className="loan-print-company print-section">
              <div>
                <strong>{appName}</strong>
                <span>Relatório de Receitas e Despesas</span>
              </div>
            </header>
            <div className="loan-print-title print-section">
              <div>
                <span>Resumo gerado em {formatDateTime(report.generated_at)}</span>
                <h1>Relatório de Receitas e Despesas</h1>
              </div>
              <div className="loan-print-number">
                <span>Período</span>
                <strong>{report.period_label || periodLabel}</strong>
              </div>
            </div>
            <div className="print-metrics print-section">
              <div className="print-metric"><span>Receitas</span><strong>{formatBRL(cards.income_total || 0)}</strong></div>
              <div className="print-metric"><span>Despesas</span><strong>{formatBRL(cards.expense_total || 0)}</strong></div>
              <div className="print-metric"><span>Saldo</span><strong>{formatBRL(cards.balance_total || 0)}</strong></div>
              <div className="print-metric"><span>Lançamentos</span><strong>{formatNumber(cards.entries_count || 0)}</strong></div>
            </div>
            <h2 className="print-section">Por categoria</h2>
            <table className="print-table print-section">
              <thead>
                <tr><th>Categoria</th><th>Lançamentos</th><th>Receitas</th><th>Despesas</th><th>Saldo</th></tr>
              </thead>
              <tbody>
                {categories.map((row) => (
                  <tr key={row.category}>
                    <td>{row.category}</td>
                    <td>{formatNumber(row.count)}</td>
                    <td>{formatBRL(row.income_amount)}</td>
                    <td>{formatBRL(row.expense_amount)}</td>
                    <td>{formatBRL(row.balance_amount)}</td>
                  </tr>
                ))}
                {categories.length === 0 && (
                  <tr><td colSpan={5}>Nenhuma categoria no período.</td></tr>
                )}
              </tbody>
            </table>
            <h2 className="print-section">Lançamentos</h2>
            <table className="print-table print-section">
              <thead>
                <tr><th>Código</th><th>Data</th><th>Nome</th><th>Tipo</th><th>Categoria</th><th>Cliente</th><th>Valor</th><th>Situação</th></tr>
              </thead>
              <tbody>
                {entries.map((row) => (
                  <tr key={row.id}>
                    <td>{row.code}</td>
                    <td>{formatDate(row.entry_date)}</td>
                    <td>{row.description}</td>
                    <td>{row.kind_label}</td>
                    <td>{row.category || '—'}</td>
                    <td>{row.client?.name || '—'}</td>
                    <td>{formatBRL(row.amount)}</td>
                    <td>{row.status_label}</td>
                  </tr>
                ))}
                {entries.length === 0 && (
                  <tr><td colSpan={8}>Nenhum lançamento no período.</td></tr>
                )}
              </tbody>
            </table>
            <p className="loan-print-foot print-section">
              Valores informados no sistema. {appName} não calcula juros, descontos ou encargos automaticamente.
            </p>
          </section>
        </article>
      </div>

      <Modal
        open={whatsappOpen}
        onClose={closeWhatsApp}
        title="Compartilhar resumo no WhatsApp"
        subtitle="Texto editável — nada é enviado automaticamente."
        icon="bi-whatsapp"
        size="lg"
        footer={
          <>
            <button type="button" className="btn btn-light" onClick={closeWhatsApp}>Fechar</button>
            <button
              type="button"
              className="btn btn-outline-secondary"
              onClick={() => copyMessage(whatsappMessage)}
              disabled={!whatsappMessage.trim()}
            >
              <i className="bi bi-clipboard" /> Copiar texto
            </button>
            {whatsappUrl && (
              <a className="btn btn-success" href={whatsappUrl} target="_blank" rel="noreferrer">
                <i className="bi bi-whatsapp" /> Abrir WhatsApp
              </a>
            )}
          </>
        }
      >
        {whatsappLoading ? (
          <LoadingBlock label="Preparando mensagem…" />
        ) : whatsappError ? (
          <ErrorBlock message={whatsappError} onRetry={openWhatsApp} />
        ) : (
          <>
            <p className="panel-hint">Revise o resumo antes de compartilhar.</p>
            <textarea
              className="form-control fp-input"
              rows={10}
              value={whatsappMessage}
              onChange={(event) => setWhatsappMessage(event.target.value)}
              aria-label="Mensagem do WhatsApp"
            />
          </>
        )}
      </Modal>

      <Modal
        open={emailOpen}
        onClose={() => setEmailOpen(false)}
        title="Enviar resumo por e-mail"
        subtitle="O texto pode ser editado antes do envio."
        icon="bi-envelope-paper"
        size="lg"
        footer={
          <>
            <button type="button" className="btn btn-light" onClick={() => setEmailOpen(false)}>Cancelar</button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={sendEmail}
              disabled={emailSending}
            >
              {emailSending ? (
                <>
                  <span className="spinner-border spinner-border-sm me-2" aria-hidden="true" /> Enviando…
                </>
              ) : (
                <>
                  <i className="bi bi-send" /> Enviar
                </>
              )}
            </button>
          </>
        }
      >
        <div className="form-grid">
          <label className="fp-field span-2">
            <span className="fp-label">Destinatário</span>
            <input
              type="email"
              className="form-control fp-input"
              value={emailTo}
              onChange={(event) => setEmailTo(event.target.value)}
              placeholder="nome@empresa.com.br"
            />
            {emailError && <span className="fp-field-error" role="alert">{emailError}</span>}
          </label>
          <label className="fp-field span-2">
            <span className="fp-label">Mensagem</span>
            <textarea
              className="form-control fp-input"
              rows={10}
              value={emailMessage}
              onChange={(event) => setEmailMessage(event.target.value)}
              placeholder="Deixe em branco para usar o resumo gerado automaticamente."
            />
          </label>
          {emailResult && (
            <div className="inline-alert info span-2">
              <i className="bi bi-info-circle-fill" />
              <span>{emailResult.message}</span>
            </div>
          )}
        </div>
      </Modal>
    </div>
  )
}
