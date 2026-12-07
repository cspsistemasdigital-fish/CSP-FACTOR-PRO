import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { alertsApi } from '../../api'
import { useToast } from '../../context/ToastContext'
import { formatBRL } from '../../utils/format'

const DISMISS_KEY = 'factorpro-alerts-dismissed'
let startupToastShown = false

/** Persistent overdue notice, shown on every app open until dismissed in this session. */
export default function GlobalAlerts() {
  const toast = useToast()
  const [alerts, setAlerts] = useState(null)
  const [dismissed, setDismissed] = useState(() => sessionStorage.getItem(DISMISS_KEY) === '1')
  const [notificationsOpen, setNotificationsOpen] = useState(false)

  useEffect(() => {
    let active = true
    alertsApi
      .list()
      .then(({ data }) => {
        if (!active) return
        setAlerts(data)
        setNotificationsOpen((open) => open || (data.due_today_count || 0) > 0)
        if (data.client_count > 0 && !startupToastShown) {
          startupToastShown = true
          const count = data.overdue_count ?? data.document_count
          const countLabel = count === 1 ? 'item vencido' : 'itens vencidos'
          toast.warning(
            'Clientes inadimplentes',
            `${data.client_count} cliente(s), ${count} ${countLabel} · ${formatBRL(data.total_amount)}`,
          )
        }
      })
      .catch(() => {
        /* the banner is advisory: never block the application if it fails */
      })
    return () => {
      active = false
    }
  }, [toast])

  const dismiss = () => {
    sessionStorage.setItem(DISMISS_KEY, '1')
    setDismissed(true)
  }

  const closeNotifications = () => setNotificationsOpen(false)

  const overdueCount = alerts?.overdue_count ?? alerts?.document_count ?? 0
  const overdueLabel = overdueCount === 1 ? 'item vencido' : 'itens vencidos'

  return (
    <>
      {alerts?.due_today_count > 0 && (
        <>
          <button
            type="button"
            className="fp-notification-reopen"
            onClick={() => setNotificationsOpen(true)}
            aria-label={`Reabrir notificações de vencimentos de hoje (${alerts.due_today_count})`}
            title="Reabrir notificações de hoje"
          >
            <i className="bi bi-bell-fill" />
            <span>{alerts.due_today_count}</span>
          </button>
          {notificationsOpen && (
            <section className="fp-due-notifications" role="dialog" aria-label="Vencimentos de hoje">
              <header className="fp-due-notifications-head">
                <div><i className="bi bi-calendar-event" /><span><strong>Vencimentos de hoje</strong><small>{alerts.due_today_count} item(ns) · cheques, boletos e empréstimos</small></span></div>
                <button type="button" onClick={closeNotifications} aria-label="Fechar todas as notificações" title="Fechar todas"><i className="bi bi-x-lg" /></button>
              </header>
              <div className="fp-due-notifications-list">
                {alerts.due_today.map((item, index) => (
                  <article className="fp-due-notification" key={`${item.kind}-${item.code}-${index}`}>
                    <div className="fp-due-notification-main">
                      <span className="fp-due-notification-type">{item.label}</span>
                      <strong>{item.client_name}</strong>
                      <small>{item.code}{item.phone ? ` · ${item.phone}` : ''}</small>
                    </div>
                    <strong className="fp-due-notification-amount">{formatBRL(item.amount)}</strong>
                    <Link to={item.url} onClick={closeNotifications} aria-label={`Abrir ${item.label} ${item.code}`} title="Abrir cadastro"><i className="bi bi-box-arrow-up-right" /></Link>
                  </article>
                ))}
              </div>
              <footer className="fp-due-notifications-footer">
                <span>Fechar tudo mantém o botão de sino disponível para reabrir.</span>
                <button type="button" className="btn btn-primary btn-sm" onClick={closeNotifications}>Fechar todas</button>
              </footer>
            </section>
          )}
        </>
      )}
      {alerts && alerts.client_count > 0 && !dismissed && (
        <div className="fp-global-alerts" role="status" aria-live="polite">
          <span className="fp-global-alerts-icon" aria-hidden="true"><i className="bi bi-exclamation-triangle-fill" /></span>
          <div className="fp-global-alerts-body">
            <strong>{alerts.client_count} cliente(s) inadimplente(s) · {formatBRL(alerts.total_amount)} em atraso</strong>
            <span>{overdueCount} {overdueLabel}. O sistema apenas informa: a decisão de bloquear novos lançamentos é sua.</span>
          </div>
          <Link className="fp-global-alerts-link" to="/clientes?overdue=1">Ver clientes <i className="bi bi-arrow-right" /></Link>
          <button type="button" className="fp-global-alerts-close" onClick={dismiss} aria-label="Dispensar aviso de inadimplentes" title="Dispensar aviso"><i className="bi bi-x-lg" /></button>
        </div>
      )}
    </>
  )
}
