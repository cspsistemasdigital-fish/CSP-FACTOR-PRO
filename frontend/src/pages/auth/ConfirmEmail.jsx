import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { authApi } from '../../api'
import { apiError } from '../../api/client'
import AuthLayout from '../../components/layout/AuthLayout'

export default function ConfirmEmail() {
  const [searchParams] = useSearchParams()
  const token = searchParams.get('token') || ''
  const [status, setStatus] = useState('loading')
  const [message, setMessage] = useState('Confirmando seu endereço de e-mail…')

  useEffect(() => {
    let active = true
    if (!token) {
      setStatus('error')
      setMessage('Link de confirmação inválido. Faça o cadastro novamente para receber outro link.')
      return () => { active = false }
    }
    authApi.verifyEmail(token)
      .then(({ data }) => {
        if (!active) return
        setStatus('success')
        setMessage(data.message || 'E-mail confirmado. Você já pode entrar.')
      })
      .catch((error) => {
        if (!active) return
        setStatus('error')
        setMessage(apiError(error).message || 'Não foi possível confirmar o e-mail. Solicite um novo link.')
      })
    return () => { active = false }
  }, [token])

  return <AuthLayout footer={<span>Precisa de ajuda? <Link to="/cadastre-se">Voltar ao cadastro</Link></span>}>
    <div className="auth-card-title">
      <span className="auth-badge">Confirmação de e-mail</span>
      <h2>{status === 'success' ? 'Cadastro confirmado' : status === 'error' ? 'Não foi possível confirmar' : 'Confirmando…'}</h2>
      <p>{message}</p>
    </div>
    {status === 'loading' && <div className="text-center my-4"><span className="spinner-border text-primary" role="status" aria-label="Confirmando e-mail" /></div>}
    {status === 'success' && <Link className="btn btn-primary btn-lg w-100 auth-submit" to="/login">Ir para o login</Link>}
    {status === 'error' && <Link className="btn btn-outline-primary btn-lg w-100 auth-submit" to="/cadastre-se">Tentar novamente</Link>}
  </AuthLayout>
}
