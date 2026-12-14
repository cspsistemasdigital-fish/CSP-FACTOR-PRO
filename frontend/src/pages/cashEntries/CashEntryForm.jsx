import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { cashEntriesApi } from '../../api'
import { apiError } from '../../api/client'
import { useToast } from '../../context/ToastContext'
import PageHeader from '../../components/ui/PageHeader'
import Panel from '../../components/ui/Panel'
import Field from '../../components/form/Field'
import CurrencyField from '../../components/form/CurrencyField'
import ClientSelect from '../../components/form/ClientSelect'
import { ErrorBlock, LoadingBlock } from '../../components/ui/Feedback'
import { currencyToInput, todayISO } from '../../utils/format'

const KIND_OPTIONS = [
  { value: 'RECEITA', label: 'Receita' },
  { value: 'DESPESA', label: 'Despesa' },
]

const STATUS_OPTIONS = [
  { value: 'PAGO', label: 'Pago' },
  { value: 'PENDENTE', label: 'Pendente' },
  { value: 'CANCELADO', label: 'Cancelado' },
]

function emptyForm(kind = 'RECEITA') {
  return {
    kind,
    description: '',
    category: '',
    amount: '',
    entry_date: todayISO(),
    due_date: '',
    payment_method: kind === 'DESPESA' ? '' : '',
    status: kind === 'DESPESA' ? 'PAGO' : 'PAGO',
    notes: '',
    client_id: null,
  }
}

function toForm(item) {
  return {
    kind: item.kind || 'RECEITA',
    description: item.description || '',
    category: item.category || '',
    amount: currencyToInput(item.amount),
    entry_date: item.entry_date || todayISO(),
    due_date: item.due_date || '',
    payment_method: item.payment_method || '',
    status: item.status || 'PAGO',
    notes: item.notes || '',
    client_id: item.client_id || null,
  }
}

export default function CashEntryForm() {
  const { id } = useParams()
  const editing = Boolean(id)
  const navigate = useNavigate()
  const toast = useToast()
  const [searchParams] = useSearchParams()
  const presetKind = searchParams.get('tipo') === 'DESPESA' ? 'DESPESA' : 'RECEITA'

  const [form, setForm] = useState(() => emptyForm(presetKind))
  const [clientInfo, setClientInfo] = useState(null)
  const [errors, setErrors] = useState({})
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(editing)
  const [loadError, setLoadError] = useState('')
  const [saving, setSaving] = useState(false)

  // Para Receita, os campos Forma de pagamento e Situação não se aplicam.
  const showPaymentAndStatus = form.kind !== 'RECEITA'

  useEffect(() => {
    if (!editing) return undefined
    let active = true
    ;(async () => {
      setLoading(true)
      try {
        const { data } = await cashEntriesApi.get(id)
        if (!active) return
        setForm(toForm(data.item))
        setClientInfo(data.item.client || null)
      } catch (requestError) {
        if (active) setLoadError(apiError(requestError).message)
      } finally {
        if (active) setLoading(false)
      }
    })()
    return () => { active = false }
  }, [editing, id])

  useEffect(() => {
    // Quando o tipo muda para Receita, remove os campos que não se aplicam.
    if (form.kind === 'RECEITA') {
      setForm((current) => ({ ...current, payment_method: '', status: 'PAGO' }))
    }
  }, [form.kind])

  const setField = (field) => (value) => {
    setForm((current) => ({ ...current, [field]: value }))
    setErrors((current) => ({ ...current, [field]: undefined }))
    setMessage('')
  }

  const handleChange = (field) => (event) => setField(field)(event.target.value)

  const validate = () => {
    const nextErrors = {}
    if (!form.kind) nextErrors.kind = 'Selecione o tipo do lançamento.'
    if (!form.description.trim()) nextErrors.description = 'Informe o nome/descrição do lançamento.'
    if (!form.amount || Number(form.amount) <= 0) nextErrors.amount = 'Informe o valor maior que zero.'
    if (!form.entry_date) nextErrors.entry_date = 'Informe a data do lançamento.'
    if (!form.status) nextErrors.status = 'Selecione a situação.'
    return nextErrors
  }

  const submit = async (event) => {
    event.preventDefault()
    const nextErrors = validate()
    setErrors(nextErrors)
    if (Object.keys(nextErrors).length) {
      toast.warning('Revise os campos', 'Existem informações obrigatórias ou inconsistentes.')
      return
    }
    setSaving(true)
    setMessage('')
    try {
      const payload = {
        kind: form.kind,
        description: form.description.trim(),
        category: form.category.trim(),
        amount: form.amount,
        entry_date: form.entry_date,
        due_date: form.due_date || null,
        payment_method: form.payment_method.trim(),
        status: form.status,
        notes: form.notes.trim(),
        client_id: form.client_id || null,
      }
      const response = editing
        ? await cashEntriesApi.update(id, payload)
        : await cashEntriesApi.create(payload)
      toast.success(editing ? 'Lançamento atualizado' : 'Lançamento registrado', response.data.message)
      navigate(`/receitas-despesas/${response.data.item.id}`, { replace: true })
    } catch (requestError) {
      const parsed = apiError(requestError)
      setErrors(parsed.errors || {})
      setMessage(parsed.message)
      toast.error('Não foi possível salvar', parsed.message)
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="page">
        <LoadingBlock label="Carregando lançamento…" />
      </div>
    )
  }

  if (loadError) {
    return (
      <div className="page">
        <ErrorBlock message={loadError} onRetry={() => navigate('/receitas-despesas')} />
      </div>
    )
  }

  return (
    <div className="page">
      <PageHeader
        title={editing ? 'Editar Receita/Despesa' : 'Nova Receita/Despesa'}
        subtitle="Informe o valor exatamente como ele aconteceu. O sistema não calcula juros, descontos, taxas ou encargos."
        icon="bi-coin"
      >
        <Link to={editing ? `/receitas-despesas/${id}` : '/receitas-despesas'} className="btn btn-light">
          <i className="bi bi-arrow-left" /> Cancelar
        </Link>
        <button type="submit" form="cash-entry-form" className="btn btn-primary" disabled={saving}>
          {saving ? (
            <>
              <span className="spinner-border spinner-border-sm me-2" aria-hidden="true" /> Salvando…
            </>
          ) : (
            <>
              <i className="bi bi-check2" /> {editing ? 'Salvar alterações' : 'Cadastrar lançamento'}
            </>
          )}
        </button>
      </PageHeader>

      {message && (
        <div className="alert alert-danger fp-alert" role="alert">
          <i className="bi bi-exclamation-octagon-fill" /> {message}
        </div>
      )}

      <form id="cash-entry-form" onSubmit={submit} className="form-layout" noValidate>
        <div className="form-main">
          <Panel title="Dados do lançamento" subtitle="Nome, tipo, valor, vencimento e situação informados pelo usuário." icon="bi-card-list">
            <div className="form-grid">
              <Field label="Tipo" error={errors.kind} required>
                <select
                  id="field-kind"
                  className="form-select fp-input"
                  value={form.kind}
                  onChange={handleChange('kind')}
                >
                  {KIND_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>{option.label}</option>
                  ))}
                </select>
              </Field>
              <Field
                label="Nome / descrição"
                name="description"
                icon="bi-card-text"
                placeholder="Ex.: Honorários de factoring, aluguel, energia…"
                value={form.description}
                onChange={handleChange('description')}
                error={errors.description}
                maxLength={180}
                required
              />
              <Field
                label="Categoria"
                name="category"
                icon="bi-tags"
                placeholder="Ex.: Receita operacional, despesa fixa…"
                value={form.category}
                onChange={handleChange('category')}
                error={errors.category}
                hint="Opcional — usada nos filtros e no resumo por categoria."
                maxLength={80}
              />
              <CurrencyField
                label="Valor"
                value={form.amount}
                onChange={setField('amount')}
                error={errors.amount}
                hint="Gravado exatamente como digitado."
                required
              />
              <Field
                label="Data do lançamento"
                name="entry_date"
                type="date"
                icon="bi-calendar3"
                value={form.entry_date}
                onChange={handleChange('entry_date')}
                error={errors.entry_date}
                required
              />
              <Field
                label="Data de vencimento"
                name="due_date"
                type="date"
                icon="bi-calendar2-week"
                value={form.due_date}
                onChange={handleChange('due_date')}
                error={errors.due_date}
                hint="Opcional — apenas conferência, sem cálculo automático."
              />
              {showPaymentAndStatus && (
                <>
                  <Field
                    label="Forma de pagamento"
                    name="payment_method"
                    icon="bi-credit-card"
                    placeholder="Ex.: Pix, TED, dinheiro, boleto…"
                    value={form.payment_method}
                    onChange={handleChange('payment_method')}
                    error={errors.payment_method}
                    maxLength={40}
                  />
                  <Field label="Situação" error={errors.status} required>
                    <select
                      id="field-status"
                      className="form-select fp-input"
                      value={form.status}
                      onChange={handleChange('status')}
                    >
                      {STATUS_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>{option.label}</option>
                      ))}
                    </select>
                  </Field>
                </>
              )}
              <ClientSelect
                label="Cliente (opcional)"
                value={form.client_id}
                initialClient={clientInfo}
                onChange={(client) => {
                  setField('client_id')(client?.id || null)
                  setClientInfo(client)
                }}
                error={errors.client_id}
                required={false}
                includeInactive
                placeholder="Busque por nome, código ou CPF/CNPJ…"
                className="span-2"
              />
              <Field
                as="textarea"
                label="Observações"
                name="notes"
                value={form.notes}
                onChange={handleChange('notes')}
                error={errors.notes}
                rows={4}
                maxLength={2000}
                className="span-2"
              />
            </div>

            <div className="inline-alert info span-2">
              <i className="bi bi-info-circle-fill" />
              <span>
                Os totais do relatório são apenas a soma dos valores informados. Nenhuma receita, despesa,
                juro, desconto ou encargo é calculado automaticamente pelo sistema.
              </span>
            </div>
          </Panel>
        </div>
      </form>
    </div>
  )
}
