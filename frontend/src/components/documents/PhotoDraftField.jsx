import { useEffect, useRef } from 'react'
import { useToast } from '../../context/ToastContext'

export default function PhotoDraftField({ files, onChange }) {
  const toast = useToast()
  const filesRef = useRef(files)

  useEffect(() => { filesRef.current = files }, [files])
  useEffect(() => () => filesRef.current.forEach((entry) => URL.revokeObjectURL(entry.preview)), [])

  const addFiles = (fileList) => {
    const selected = Array.from(fileList || [])
    const images = selected.filter((file) => file.type.startsWith('image/'))
    if (images.length !== selected.length) toast.warning('Arquivo ignorado', 'Escolha somente imagens.')
    if (images.length) onChange((current) => [...current, ...images.map((file) => ({ file, preview: URL.createObjectURL(file), key: `${Date.now()}-${Math.random()}` }))])
  }

  const fileInput = (capture) => ({
    type: 'file', accept: 'image/*', multiple: !capture, capture: capture ? 'environment' : undefined,
    hidden: true,
    onChange: (event) => { addFiles(event.target.files); event.target.value = '' },
  })

  return (
    <section className="photo-draft-field span-2" aria-label="Imagens do documento">
      <div className="photo-draft-heading">
        <div><strong>Imagens do documento</strong><small>Você pode tirar uma foto ou selecionar imagens para enviar ao salvar.</small></div>
        <span className="fp-badge fp-badge-neutral">{files.length} selecionada(s)</span>
      </div>
      <div className="photo-capture-controls">
        <label className="btn btn-outline-primary fp-photo-button"><i className="bi bi-camera-fill" /> Tirar foto<input {...fileInput(true)} aria-label="Tirar foto do documento" /></label>
        <label className="btn btn-light fp-photo-button"><i className="bi bi-images" /> Anexar imagens<input {...fileInput(false)} aria-label="Anexar imagens do documento" /></label>
      </div>
      {files.length > 0 && <div className="photo-grid">{files.map((entry) => (
        <div className="photo-tile" key={entry.key}>
          <img src={entry.preview} alt={`Prévia ${entry.file.name}`} />
          <span className="photo-tile-name">{entry.file.name}</span>
          <button type="button" className="photo-tile-remove" aria-label={`Remover ${entry.file.name}`} onClick={() => { URL.revokeObjectURL(entry.preview); onChange((current) => current.filter((item) => item.key !== entry.key)) }}><i className="bi bi-x-lg" /></button>
        </div>
      ))}</div>}
    </section>
  )
}
