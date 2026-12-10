import { useState } from 'react'
import { Link } from 'react-router-dom'
import { authApi } from '../../api'
import { apiError } from '../../api/client'
import Field from '../../components/form/Field'
import AuthLayout from '../../components/layout/AuthLayout'

export default function Register() {
  const [form, setForm] = useState({ name: '', email: '', password: '', confirmPassword: '' })
  const [errors, setErrors] = useState({})
  const [message, setMessage] = useState('')
  const [completed, setCompleted] = useState(false)
  const [loading, setLoading] = useState(false)

  const update = (field) => (event) => {
    setForm((current) => ({ ...current, [field]: event.target.value }))
    setErrors((current) => ({ ...current, [field]: undefined }))
    setMessage('')
  }

  const submit = async (event) => {
    event.preventDefault()
    const nextErrors = {}
    if (!form.name.trim()) nextErrors.name = 'Informe seu nome.'
    if (!form.email.trim()) nextErrors.email = 'Informe seu e-mail.'
    if (form.password.length < 8) nextErrors.password = 'Use pelo menos 8 caracteres.'
    else if (!/[A-Za-z]/.test(form.password) || !/\d/.test(form.password)) nextErrors.password = 'A senha deve conter letras e números.'
    if (form.password !== form.confirmPassword) nextErrors.confirmPassword = 'As senhas não coincidem.'
    setErrors(nextErrors)
    if (Object.keys(nextErrors).length) return

    setLoading(true)
    try {
      const { data } = await authApi.register({
        name: form.name.trim(),
        email: form.email.trim().toLowerCase(),
        password: form.password,
      })
      setMessage(data.message || 'Confira seu e-mail para confirmar o cadastro.')
      setCompleted(true)
    } catch (requestError) {
      const parsed = apiError(requestError)
      setErrors(parsed.errors || {})
      setMessage(parsed.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout footer={<span>Já tem uma conta? <Link to="/login">Voltar para o login</Link></span>}>
      <div className="auth-card-title">
        <span className="auth-badge">Novo acesso</span>
        <h2>Cadastre-se</h2>
        <p>Confirme seu e-mail. O acesso será liberado após aprovação do administrador.</p>
      </div>
      {message && <div className={`alert fp-alert ${completed ? 'alert-success' : 'alert-danger'}`} role={completed ? 'status' : 'alert'}>
        <i className={`bi ${completed ? 'bi-envelope-check-fill' : 'bi-exclamation-octagon-fill'}`} /> {message}
      </div>}
      {!completed && <form onSubmit={submit} noValidate>
        <Field label="Nome" name="name" icon="bi-person" autoComplete="name" value={form.name} onChange={update('name')} error={errors.name} required />
        <Field label="E-mail" name="email" type="email" icon="bi-envelope" autoComplete="email" value={form.email} onChange={update('email')} error={errors.email} required />
        <Field label="Senha" name="password" type="password" icon="bi-lock" autoComplete="new-password" hint="Mínimo de 8 caracteres, com letras e números." value={form.password} onChange={update('password')} error={errors.password} required />
        <Field label="Confirmar senha" name="confirmPassword" type="password" icon="bi-lock-fill" autoComplete="new-password" value={form.confirmPassword} onChange={update('confirmPassword')} error={errors.confirmPassword} required />
        <button type="submit" className="btn btn-primary btn-lg w-100 auth-submit" disabled={loading}>
          {loading ? <><span className="spinner-border spinner-border-sm me-2" aria-hidden="true" /> Cadastrando…</> : <><i className="bi bi-person-plus" /> CADASTRE-SE</>}
        </button>
      </form>}
    </AuthLayout>
  )
}
