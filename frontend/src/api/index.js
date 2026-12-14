import api from './client'

export const authApi = {
  login: (email, password) => api.post('/auth/login', { email, password }),
  register: (payload) => api.post('/auth/register', payload),
  verifyEmail: (token) => api.post('/auth/verify-email', { token }),
  logout: () => api.post('/auth/logout'),
  me: () => api.get('/auth/me'),
  changePassword: (current_password, new_password) =>
    api.post('/auth/change-password', { current_password, new_password }),
  forgotPassword: (email) => api.post('/auth/forgot-password', { email }),
  resetPassword: (token, new_password) => api.post('/auth/reset-password', { token, new_password }),
}

export const dashboardApi = {
  summary: (params) => api.get('/dashboard/summary', { params }),
}

export const agendaApi = {
  list: (params) => api.get('/agenda', { params }),
  create: (payload) => api.post('/agenda', payload),
  update: (id, payload) => api.put(`/agenda/${id}`, payload),
  remove: (id) => api.delete(`/agenda/${id}`),
}

export const alertsApi = {
  list: () => api.get('/alerts'),
}

export const quickEntriesApi = {
  list: () => api.get('/quick-entries'),
  create: (payload) => api.post('/quick-entries', payload),
  complete: (id, entity_id) => api.patch(`/quick-entries/${id}/complete`, { entity_id }),
  remove: (id) => api.delete(`/quick-entries/${id}`),
}

export const clientsApi = {
  list: (params) => api.get('/clients', { params }),
  options: (search, onlyActive = true) =>
    api.get('/clients/options', { params: { search, only_active: onlyActive ? 1 : 0 } }),
  get: (id) => api.get(`/clients/${id}`),
  history: (id) => api.get(`/clients/${id}/history`),
  create: (payload) => api.post('/clients', payload),
  update: (id, payload) => api.put(`/clients/${id}`, payload),
  setBlocked: (id, blocked, reason) => api.patch(`/clients/${id}/block`, { blocked, reason }),
  remove: (id) => api.delete(`/clients/${id}`),
}

function documentApi(base) {
  return {
    list: (params) => api.get(base, { params }),
    banks: () => api.get(`${base}/banks`),
    get: (id) => api.get(`${base}/${id}`),
    create: (payload) => api.post(base, payload),
    update: (id, payload) => api.put(`${base}/${id}`, payload),
    changeStatus: (id, status) => api.patch(`${base}/${id}/status`, { status }),
    remove: (id) => api.delete(`${base}/${id}`),
    uploadAttachment: (id, file) => {
      const form = new FormData()
      form.append('file', file)
      return api.post(`${base}/${id}/attachment`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    },
    attachmentUrl: (id) => `${base}/${id}/attachment`,
    removeAttachment: (id) => api.delete(`${base}/${id}/attachment`),
    photos: (id) => api.get(`${base}/${id}/photos`),
    uploadPhotos: (id, files) => {
      const form = new FormData()
      files.forEach((file) => form.append('files', file))
      return api.post(`${base}/${id}/photos`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    },
    photoUrl: (id, photoId) => `${base}/${id}/photos/${photoId}`,
    removePhoto: (id, photoId) => api.delete(`${base}/${id}/photos/${photoId}`),
  }
}

export const chequesApi = documentApi('/cheques')
export const boletosApi = documentApi('/boletos')

export const cashEntriesApi = {
  list: (params) => api.get('/cash-entries', { params }),
  options: () => api.get('/cash-entries/options'),
  get: (id) => api.get(`/cash-entries/${id}`),
  create: (payload) => api.post('/cash-entries', payload),
  update: (id, payload) => api.put(`/cash-entries/${id}`, payload),
  changeStatus: (id, status) => api.patch(`/cash-entries/${id}/status`, { status }),
  remove: (id) => api.delete(`/cash-entries/${id}`),
  report: (params) => api.get('/cash-entries/report/summary', { params }),
  whatsapp: (params) => api.get('/cash-entries/report/whatsapp', { params }),
  sendEmail: (payload, params) => api.post('/cash-entries/report/email', payload, { params }),
  exportPdf: (params) =>
    downloadProtectedFile('/cash-entries/report/export/pdf', 'receitas-despesas.pdf', params),
  exportXlsx: (params) =>
    downloadProtectedFile('/cash-entries/report/export/xlsx', 'receitas-despesas.xlsx', params),
}

export const operationsApi = {
  list: (params) => api.get('/operations', { params }),
  availableDocuments: (params) => api.get('/operations/available-documents', { params }),
  availableLoans: (params) => api.get('/operations/available-loans', { params }),
  get: (id) => api.get(`/operations/${id}`),
  create: (payload) => api.post('/operations', payload),
  update: (id, payload) => api.put(`/operations/${id}`, payload),
  changeStatus: (id, status) => api.patch(`/operations/${id}/status`, { status }),
  remove: (id) => api.delete(`/operations/${id}`),
}

export const loansApi = {
  list: (params) => api.get('/loans', { params }),
  get: (id) => api.get(`/loans/${id}`),
  duplicata: (id) => api.get(`/loans/${id}/duplicata`),
  create: (payload) => api.post('/loans', payload),
  update: (id, payload) => api.put(`/loans/${id}`, payload),
  changeStatus: (id, status) => api.patch(`/loans/${id}/status`, { status }),
  changeInstallmentStatus: (id, installmentId, status) =>
    api.patch(`/loans/${id}/installments/${installmentId}/status`, { status }),
  remove: (id) => api.delete(`/loans/${id}`),
  report: (params) => api.get('/loans/report/summary', { params }),
  whatsapp: (clientId, params) =>
    api.get('/loans/report/whatsapp', { params: { ...params, client_id: clientId } }),
  sendEmail: (payload, params) => api.post('/loans/report/email', payload, { params }),
  exportPdf: (params) =>
    downloadProtectedFile('/loans/report/export/pdf', loanExportFilename('pdf'), params),
  exportXlsx: (params) =>
    downloadProtectedFile('/loans/report/export/xlsx', loanExportFilename('xlsx'), params),
}

function loanExportFilename(extension) {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  const stamp = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}`
  return `emprestimos-factor-pro-${stamp}.${extension}`
}

export const receiptsApi = {
  list: (params) => api.get('/receipts', { params }),
  openDocuments: (params) => api.get('/receipts/open-documents', { params }),
  get: (id) => api.get(`/receipts/${id}`),
  recibo: (id) => api.get(`/receipts/${id}/recibo`),
  create: (payload) => api.post('/receipts', payload),
  update: (id, payload) => api.put(`/receipts/${id}`, payload),
  remove: (id) => api.delete(`/receipts/${id}`),
  uploadAttachment: (id, file) => {
    const form = new FormData()
    form.append('file', file)
    return api.post(`/receipts/${id}/attachment`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  attachmentUrl: (id) => `/receipts/${id}/attachment`,
  removeAttachment: (id) => api.delete(`/receipts/${id}/attachment`),
  photos: (id) => api.get(`/receipts/${id}/photos`),
  uploadPhotos: (id, files) => {
    const form = new FormData()
    files.forEach((file) => form.append('files', file))
    return api.post(`/receipts/${id}/photos`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  photoUrl: (id, photoId) => `/receipts/${id}/photos/${photoId}`,
  removePhoto: (id, photoId) => api.delete(`/receipts/${id}/photos/${photoId}`),
}

export const usersApi = {
  list: () => api.get('/users'),
  create: (payload) => api.post('/users', payload),
  update: (id, payload) => api.put(`/users/${id}`, payload),
  resetPassword: (id, password) => api.post(`/users/${id}/reset-password`, { password }),
  auditLogs: (params) => api.get('/users/audit-logs', { params }),
}

export const settingsApi = {
  get: () => api.get('/settings/company'),
  update: (payload) => api.put('/settings/company', payload),
  brand: () => api.get('/settings/brand'),
  uploadLogo: (file) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/settings/company/logo', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  removeLogo: () => api.delete('/settings/company/logo'),
  backupStatus: () => api.get('/settings/backup'),
  saveBackup: (payload) => api.put('/settings/backup', payload),
  runBackup: () => api.post('/settings/backup/run?download=1', null, { responseType: 'blob' }),
  exportBackup: (format) =>
    api.get(`/settings/backup/export/${format}`, { responseType: 'blob' }),
  downloadBackup: (name, format = 'zip') =>
    downloadProtectedFile(
      `/settings/backup/${encodeURIComponent(name)}/download`,
      `${name.replace(/\.zip$/i, '')}.${format}`,
      format === 'zip' ? undefined : { format },
    ),
  importBackup: (file) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/settings/backup/import', form)
  },
  deleteBackup: (name) => api.delete(`/settings/backup/${encodeURIComponent(name)}`),
}

export const reportsApi = {
  summary: (params) => api.get('/reports/summary', { params }),
  whatsapp: (clientId, params) =>
    api.get('/reports/whatsapp', { params: { ...params, client_id: clientId } }),
  exportPdf: (params) =>
    downloadProtectedFile('/reports/export/pdf', exportFilename('pdf'), params),
  exportXlsx: (params) =>
    downloadProtectedFile('/reports/export/xlsx', exportFilename('xlsx'), params),
  filters: () => api.get('/reports/filters'),
  saveFilter: (payload) => api.post('/reports/filters', payload),
  removeFilter: (id) => api.delete(`/reports/filters/${id}`),
}

/** Export the saved records of a list (same filters, no pagination). */
export const listExportApi = {
  exportXlsx: (resource, params) =>
    downloadProtectedFile(`/export/${resource}/xlsx`, `${resource}-factor-pro.xlsx`, params),
}

function exportFilename(extension) {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  const stamp = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}`
  return `relatorio-factor-pro-${stamp}.${extension}`
}

export async function downloadProtectedFile(url, filename, params) {
  const response = await api.get(url, { responseType: 'blob', params })
  const blobUrl = window.URL.createObjectURL(new Blob([response.data]))
  const anchor = document.createElement('a')
  anchor.href = blobUrl
  anchor.download = serverFilename(response) || filename || 'anexo'
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  setTimeout(() => window.URL.revokeObjectURL(blobUrl), 2000)
}

/** Prefer the branded filename supplied by the server's Content-Disposition header. */
function serverFilename(response) {
  const disposition = response.headers?.['content-disposition']
  if (!disposition) return null
  const utf8 = disposition.match(/filename\*=UTF-8''([^;]+)/i)
  if (utf8) {
    try {
      return decodeURIComponent(utf8[1])
    } catch {
      return utf8[1]
    }
  }
  const plain = disposition.match(/filename="?([^";]+)"?/i)
  return plain ? plain[1].trim() : null
}

/** Open an authenticated file (attachment) in a new tab without exposing the token. */
export async function openProtectedFile(url) {
  const response = await api.get(url, { responseType: 'blob' })
  const blobUrl = window.URL.createObjectURL(new Blob([response.data], { type: response.headers['content-type'] }))
  const opened = window.open(blobUrl, '_blank', 'noopener,noreferrer')
  if (!opened) {
    window.URL.revokeObjectURL(blobUrl)
    throw new Error('O navegador bloqueou a nova aba. Permita pop-ups para visualizar o anexo.')
  }
  setTimeout(() => window.URL.revokeObjectURL(blobUrl), 60000)
}
