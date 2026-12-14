import { spawnSync } from 'node:child_process'
import { setTimeout as sleep } from 'node:timers/promises'
import fs from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import {
  evaluate,
  gotoRoute,
  launchChrome,
  waitFor,
  PAGE_HELPERS,
} from './lib/cdp.mjs'

const BASE = process.env.SMOKE_BASE || 'http://127.0.0.1:5000'
const CHROME =
  process.env.CHROME_PATH || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
const DEBUG_PORT = Number(process.env.SMOKE_CDP_PORT || 9300 + Math.floor(Math.random() * 500))
const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '..')
const OUT = process.env.SMOKE_OUTPUT_DIR || path.join(HERE, 'screenshots')
const PROFILE = path.join(os.tmpdir(), `factorpro-smoke-${process.pid}`)

const ADMIN_EMAIL = 'admin@factorpro.com.br'
const ADMIN_PASSWORD = 'Admin@12345'
const NEW_PASSWORD = 'FpSmoke@2026'

/* ------------------------------------------------------------------ helpers */

let failures = 0
const results = []

function check(label, ok, detail = '') {
  results.push({ label, ok, detail })
  if (!ok) failures += 1
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${label}${detail ? ` -> ${detail}` : ''}`)
}

const goto = (cdp, route, options) => gotoRoute(cdp, BASE, route, options)

async function verifySavedDataVisibility(cdp, label, id) {
  const selector = `button[aria-controls="${id}"]`
  await waitFor(
    cdp,
    `!!document.querySelector(${JSON.stringify(selector)}) || !!document.querySelector(".fp-empty")`,
    `${label}: lista carregada`,
  )
  const controlExists = await evaluate(cdp, `!!document.querySelector(${JSON.stringify(selector)})`)
  if (!controlExists) {
    const emptyState = await evaluate(cdp, '!!document.querySelector(".fp-empty")')
    check(`${label} sem registros exibe o estado vazio`, emptyState)
    return
  }

  const initial = await evaluate(
    cdp,
    `(() => {
      const button = document.querySelector(${JSON.stringify(selector)});
      const content = document.getElementById(${JSON.stringify(id)});
      return Boolean(button && content && button.getAttribute('aria-expanded') === 'false' && content.hidden);
    })()`,
  )
  check(`${label} inicia com os dados salvos ocultos`, initial)

  await evaluate(cdp, `__click(${JSON.stringify(selector)})`)
  await waitFor(
    cdp,
    `document.querySelector(${JSON.stringify(selector)})?.getAttribute('aria-expanded') === 'true' &&
      !document.getElementById(${JSON.stringify(id)})?.hidden`,
    `${label}: exibir dados salvos`,
  )
  check(`${label} permite exibir os dados salvos`, true)

  await evaluate(cdp, `__click(${JSON.stringify(selector)})`)
  await waitFor(
    cdp,
    `document.querySelector(${JSON.stringify(selector)})?.getAttribute('aria-expanded') === 'false' &&
      document.getElementById(${JSON.stringify(id)})?.hidden`,
    `${label}: ocultar dados salvos`,
  )
  check(`${label} permite ocultar novamente os dados salvos`, true)
  await evaluate(cdp, `__click(${JSON.stringify(selector)})`)
  await waitFor(
    cdp,
    `document.querySelector(${JSON.stringify(selector)})?.getAttribute('aria-expanded') === 'true'`,
    `${label}: reexibir dados salvos`,
  )
}

const AUDIT_JS = `(() => {
  function parseColor(value) {
    if (!value || value === 'transparent') return [0, 0, 0, 0];
    const m = value.match(/rgba?\\(([^)]+)\\)/);
    if (!m) return null;
    const parts = m[1].split(',').map((n) => parseFloat(n));
    return [parts[0], parts[1], parts[2], parts.length > 3 ? parts[3] : 1];
  }
  function over(fg, bg) {
    const a = fg[3];
    return [fg[0] * a + bg[0] * (1 - a), fg[1] * a + bg[1] * (1 - a), fg[2] * a + bg[2] * (1 - a), 1];
  }
  function lum(c) {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
  }
  function ratio(a, b) {
    const l1 = lum(a), l2 = lum(b);
    const hi = Math.max(l1, l2), lo = Math.min(l1, l2);
    return (hi + 0.05) / (lo + 0.05);
  }
  function backgroundOf(el) {
    const layers = [];
    let node = el;
    let gradient = false;
    while (node && node !== document.documentElement) {
      const style = getComputedStyle(node);
      if (style.backgroundImage && style.backgroundImage !== 'none') gradient = true;
      const c = parseColor(style.backgroundColor);
      if (c && c[3] > 0) {
        layers.push(c);
        if (c[3] >= 0.99) break;
      }
      node = node.parentElement;
    }
    let base = [255, 255, 255, 1];
    const rootBg = parseColor(getComputedStyle(document.body).backgroundColor);
    if (rootBg && rootBg[3] > 0.99) base = rootBg;
    for (let i = layers.length - 1; i >= 0; i--) base = over(layers[i], base);
    return { color: base, gradient };
  }
  const out = { contrast: [], clipped: [], tap: [] };
  const seen = new Set();
  for (const el of document.querySelectorAll('h1,h2,h3,h4,h5,p,span,strong,small,a,button,td,th,label,li,dt,dd')) {
    if (seen.has(el)) continue;
    seen.add(el);
    const style = getComputedStyle(el);
    if (style.visibility === 'hidden' || style.display === 'none') continue;
    if (el.closest('[aria-hidden="true"]')) continue;
    if (parseFloat(style.opacity || '1') < 0.3) continue;
    if (!el.offsetParent && style.position !== 'fixed') continue;
    const rect = el.getBoundingClientRect();
    if (rect.width < 2 || rect.height < 2) continue;
    if (rect.right < 0 || rect.left > window.innerWidth) continue;
    const text = (el.innerText || '').trim();
    if (!text || text.length < 2) continue;
    if ([...el.children].some((child) => (child.innerText || '').trim().length > 1)) continue;
    const bg = backgroundOf(el);
    if (bg.gradient) continue;
    const fgRaw = parseColor(style.color);
    if (!fgRaw) continue;
    const fg = over(fgRaw, bg.color);
    const value = ratio(fg, bg.color);
    const size = parseFloat(style.fontSize);
    const weight = parseInt(style.fontWeight, 10) || 400;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    const min = large ? 3 : 4.5;
    if (value < min - 0.05) {
      out.contrast.push({
        text: text.slice(0, 48).replace(/\\s+/g, ' '),
        ratio: Math.round(value * 100) / 100,
        min,
        size,
        weight,
        color: style.color,
        bg: 'rgb(' + bg.color.slice(0, 3).map(Math.round).join(',') + ')',
        cls: typeof el.className === 'string' ? el.className.slice(0, 60) : '',
        tag: el.tagName,
      });
    }
    if (
      el.scrollWidth > el.clientWidth + 4 &&
      style.overflowX === 'hidden' &&
      style.textOverflow !== 'ellipsis' &&
      !el.title
    ) {
      out.clipped.push({
        text: text.slice(0, 40).replace(/\\s+/g, ' '),
        cls: typeof el.className === 'string' ? el.className.slice(0, 60) : '',
        tag: el.tagName,
        delta: el.scrollWidth - el.clientWidth,
      });
    }
  }
  if (window.innerWidth < 700) {
    for (const el of document.querySelectorAll('.icon-btn,.btn,.side-link,.fp-tab,.user-trigger,.page-link')) {
      const rect = el.getBoundingClientRect();
      if (rect.width < 2 || rect.height < 2 || rect.right < 0 || rect.left > window.innerWidth) continue;
      if (rect.height < 32) {
        out.tap.push({
          text: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 28),
          height: Math.round(rect.height),
          cls: typeof el.className === 'string' ? el.className.slice(0, 50) : '',
        });
      }
    }
  }
  return {
    contrastCount: out.contrast.length,
    clippedCount: out.clipped.length,
    tapCount: out.tap.length,
    contrast: out.contrast.slice(0, 60),
    clipped: out.clipped.slice(0, 10),
    tap: out.tap.slice(0, 10),
  };
})()`

async function audit(cdp, name) {
  const report = await evaluate(cdp, AUDIT_JS)
  const summary = `contraste=${report.contrastCount} corte=${report.clippedCount} toque=${report.tapCount}`
  console.log(`AUDIT ${name}: ${summary}`)
  if (report.contrastCount) {
    const groups = new Map()
    for (const item of report.contrast) {
      const key = `${item.cls || item.tag}|${item.color}|${item.bg}|${item.min}`
      if (!groups.has(key)) groups.set(key, { ...item, count: 0 })
      groups.get(key).count += 1
    }
    for (const group of groups.values()) {
      console.log(
        `  CONTRASTE ${group.ratio}:1 (min ${group.min}) ${group.cls || group.tag} ` +
          `cor=${group.color} fundo=${group.bg} ${group.size}px/${group.weight} x${group.count} :: ${group.text}`,
      )
    }
  }
  if (report.clippedCount) {
    for (const item of report.clipped) {
      console.log(`  CORTE ${item.tag}.${item.cls} +${item.delta}px :: ${item.text}`)
    }
  }
  if (report.tapCount) {
    for (const item of report.tap) {
      console.log(`  TOQUE ${item.height}px ${item.cls} :: ${item.text}`)
    }
  }
  check(`contraste AA em ${name}`, report.contrastCount === 0, `${report.contrastCount} violacoes`)
  check(`sem texto cortado em ${name}`, report.clippedCount === 0, `${report.clippedCount} casos`)
  if (report.tapCount) check(`alvos de toque >= 32px em ${name}`, false, `${report.tapCount} abaixo`)
  return report
}

async function shot(cdp, name) {
  const { data } = await cdp.send('Page.captureScreenshot', { format: 'png' })
  const file = path.join(OUT, `${name}.png`)
  await fs.writeFile(file, Buffer.from(data, 'base64'))
  const info = await evaluate(
    cdp,
    `(() => ({
      path: location.pathname,
      w: window.innerWidth,
      h: window.innerHeight,
      scrollW: document.documentElement.scrollWidth,
      scrollH: document.documentElement.scrollHeight,
      theme: document.documentElement.getAttribute('data-theme')
    }))()`,
  )
  const overflow = info.scrollW > info.w + 1
  check(`sem overflow horizontal em ${name}`, !overflow, JSON.stringify(info))
  console.log(`SHOT  ${name}  (${info.path}, ${info.w}x${info.h}, ${info.theme})`)
  return info
}

async function shotFull(cdp, name) {
  const height = await evaluate(cdp, 'document.documentElement.scrollHeight')
  const { data } = await cdp.send('Page.captureScreenshot', {
    format: 'png',
    captureBeyondViewport: true,
    clip: { x: 0, y: 0, width: 1440, height: Math.min(height, 6000), scale: 1 },
  })
  await fs.writeFile(path.join(OUT, `${name}.png`), Buffer.from(data, 'base64'))
  console.log(`SHOT  ${name} (full, altura ${height}px)`)
}

async function apiLogin() {
  const response = await fetch(`${BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: ADMIN_EMAIL, password: ADMIN_PASSWORD }),
  })
  if (!response.ok) {
    throw new Error(
      `Login de API falhou (${response.status}). Rode "flask reset-admin-password --email ${ADMIN_EMAIL} --password ${ADMIN_PASSWORD}".`,
    )
  }
  const data = await response.json()
  return data
}

async function apiGet(token, route) {
  const response = await fetch(`${BASE}/api${route}`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  if (!response.ok) throw new Error(`GET ${route} -> ${response.status}`)
  return response.json()
}

/**
 * O teste altera a senha do administrador. Para poder ser reexecutado, se a
 * senha esperada nao funcionar o script redefine o admin via CLI do Flask
 * (o que tambem devolve o estado de primeiro acesso).
 */
async function ensureAdmin() {
  let session = null
  try {
    session = await apiLogin()
  } catch (error) {
    console.log(`Login inicial falhou (${error.message.split('\n')[0]}).`)
  }
  if (session?.user?.must_change_password) return session
  console.log('Restaurando o estado de primeiro acesso do administrador via CLI do Flask...')
  resetAdminCli()
  return await apiLogin()
}

function resetAdminCli() {
  const cli = path.join(ROOT, 'backend', '.venv', 'Scripts', 'flask.exe')
  const result = spawnSync(
    cli,
    ['reset-admin-password', '--email', ADMIN_EMAIL, '--password', ADMIN_PASSWORD],
    { cwd: path.join(ROOT, 'backend'), encoding: 'utf8' },
  )
  console.log(`${result.stdout || ''}${result.stderr || ''}`.trim())
}

/* --------------------------------------------------------------------- main */

async function main() {
  await fs.rm(PROFILE, { recursive: true, force: true })
  await fs.mkdir(OUT, { recursive: true })

  console.log(`Base: ${BASE}`)
  console.log('Coletando ids via API...')
  const apiSession = await ensureAdmin()
  const token = apiSession.access_token
  const clients = await apiGet(token, '/clients?per_page=1')
  const cheques = await apiGet(token, '/cheques?per_page=1')
  const boletos = await apiGet(token, '/boletos?per_page=1')
  const clientId = clients.items[0]?.id
  const chequeId = cheques.items[0]?.id
  const boletoId = boletos.items[0]?.id
  console.log(`ids: cliente=${clientId} cheque=${chequeId} boleto=${boletoId}`)
  check('dados de demonstracao disponiveis', Boolean(clientId && chequeId && boletoId))

  let session
  let cdp
  try {
    session = await launchChrome({
      chromePath: CHROME,
      port: DEBUG_PORT,
      profileDir: PROFILE,
      width: 1440,
      height: 960,
    })
    cdp = session.cdp

    const consoleErrors = []
    const failedRequests = []
    const requestUrls = new Map()
    cdp.on((message) => {
      const { method, params } = message
      if (method === 'Runtime.consoleAPICalled' && params.type === 'error') {
        consoleErrors.push(
          params.args.map((arg) => arg.value ?? arg.description ?? arg.type).join(' '),
        )
      }
      if (method === 'Runtime.exceptionThrown') {
        consoleErrors.push(
          `EXCEPTION: ${
            params.exceptionDetails.exception?.description || params.exceptionDetails.text
          }`,
        )
      }
      if (method === 'Log.entryAdded' && params.entry.level === 'error') {
        const url = params.entry.url || ''
        // Boot sem sessao: o app consulta /api/auth/refresh e recebe 401 de
        // proposito (visitante nao autenticado). Nao e erro de aplicacao.
        const expected = url.includes('/api/auth/refresh') && /401/.test(params.entry.text)
        if (!expected) consoleErrors.push(`LOG: ${params.entry.text} ${url}`)
      }
      if (method === 'Network.requestWillBeSent') {
        requestUrls.set(params.requestId, params.request.url)
      }
      if (method === 'Network.loadingFailed' && !/ERR_ABORTED/.test(params.errorText)) {
        failedRequests.push(`${params.errorText} ${requestUrls.get(params.requestId) || ''}`)
      }
    })

    await cdp.send('Page.navigate', { url: `${BASE}/` })
    await waitFor(cdp, "document.readyState === 'complete'", 'primeiro load')
    await sleep(900)
    await evaluate(cdp, PAGE_HELPERS)
    await waitFor(cdp, '!!document.querySelector(".home-page")', 'homepage pública')
    check(
      'homepage apresenta chamada para login',
      /Mais clareza/.test(await evaluate(cdp, 'document.body.innerText')) &&
        (await evaluate(cdp, 'document.querySelector(".home-nav-cta")?.getAttribute("href")')) === '/login',
    )
    const initialHomeTheme = await evaluate(cdp, 'document.documentElement.getAttribute("data-theme")')
    await evaluate(cdp, '__click(".home-theme-toggle")')
    await waitFor(
      cdp,
      `document.documentElement.getAttribute("data-theme") !== ${JSON.stringify(initialHomeTheme)}`,
      'alternância do tema na homepage',
    )
    check('homepage alterna entre os temas claro e escuro', true)
    await evaluate(cdp, '__click(".home-theme-toggle")')
    await waitFor(
      cdp,
      `document.documentElement.getAttribute("data-theme") === ${JSON.stringify(initialHomeTheme)}`,
      'restauração do tema inicial',
    )
    await audit(cdp, 'homepage')

    /* ---------------------------------------------------------------- login */
    await goto(cdp, '/login', { authenticated: false, ready: '!!document.querySelector("#field-email")' })
    check('login exibe titulo do produto', /FACTOR PRO/.test(await evaluate(cdp, 'document.body.innerText')))
    await shot(cdp, '01-login-claro')
    await audit(cdp, 'login')

    await evaluate(cdp, '__setValue("#field-email", "admin@factorpro.com.br")')
    await evaluate(cdp, '__setValue("#field-password", "Admin@12345")')
    await evaluate(cdp, '__click(\'button[type="submit"]\')')
    await waitFor(cdp, "location.pathname === '/trocar-senha'", 'redirecionamento para troca de senha', 20000)
    await waitFor(cdp, '!!document.querySelector("#field-current_password")', 'form de troca de senha')
    await sleep(400)
    await shot(cdp, '02-troca-de-senha-obrigatoria')

    await evaluate(cdp, '__setValue("#field-current_password", "Admin@12345")')
    await evaluate(cdp, '__setValue("#field-new_password", "FpSmoke@2026")')
    await evaluate(cdp, '__setValue("#field-confirm_password", "FpSmoke@2026")')
    await evaluate(cdp, '__click(\'button[type="submit"]\')')
    await waitFor(cdp, "location.pathname === '/dashboard'", 'entrada no dashboard', 20000)
    await waitFor(cdp, "document.querySelectorAll('.stat-grid > *').length >= 4", 'cards do dashboard', 20000)
    await sleep(900)
    check('dashboard mostra o nome do usuario', /Administrador/.test(await evaluate(cdp, 'document.querySelector(".topbar").innerText')))
    await shot(cdp, '03-dashboard-claro')
    await shotFull(cdp, '03b-dashboard-claro-full')
    await audit(cdp, 'dashboard-claro')

    /* ---------------------------------------------------------------- tema */
    await evaluate(cdp, '__click(\'button[aria-label="Ativar tema escuro"]\')')
    await sleep(700)
    check(
      'tema escuro aplicado',
      (await evaluate(cdp, 'document.documentElement.getAttribute("data-theme")')) === 'dark',
    )
    await shot(cdp, '04-dashboard-escuro')
    await audit(cdp, 'dashboard-escuro')

    await goto(cdp, '/dashboard', { ready: "document.querySelectorAll('.stat-grid > *').length >= 4" })
    check(
      'preferencia de tema persiste apos recarregar',
      (await evaluate(cdp, 'document.documentElement.getAttribute("data-theme")')) === 'dark',
    )

    const cadastroOrder = await evaluate(
      cdp,
      'Array.from(document.querySelectorAll(".side-section")[1].querySelectorAll(".side-label")).map((item) => item.innerText)',
    )
    check(
      'menu de cadastros segue a ordem solicitada',
      JSON.stringify(cadastroOrder) === JSON.stringify([
        'Clientes',
        'Empréstimos',
        'Cheques',
        'Boletos',
        'Receitas/Despesas',
      ]),
    )
    await goto(cdp, '/agenda', { ready: '!!document.querySelector(".agenda-calendar")' })
    check(
      'agenda oferece visoes mensal, semanal e diaria',
      await evaluate(cdp, 'document.querySelectorAll(".agenda-view-switch button").length') === 3,
    )
    await evaluate(cdp, '__click(\'.agenda-view-switch button:nth-child(2)\')')
    check('agenda renderiza semana com sete dias', await evaluate(cdp, 'document.querySelectorAll(".agenda-calendar .agenda-day").length') === 7)
    await evaluate(cdp, '__click(\'.agenda-view-switch button:nth-child(3)\')')
    check('agenda renderiza visao diaria', await evaluate(cdp, 'document.querySelectorAll(".agenda-calendar .agenda-day").length') === 1)
    await evaluate(cdp, '__click(\'.agenda-view-switch button:nth-child(1)\')')
    check('agenda renderiza grade mensal', await evaluate(cdp, 'document.querySelectorAll(".agenda-calendar .agenda-day").length') === 42)
    await audit(cdp, 'agenda')
    await evaluate(cdp, '__click(".page-head-actions .btn")')
    await waitFor(cdp, '!!document.querySelector(".agenda-modal")', 'formulário de compromisso')
    check('agenda permite iniciar novo compromisso', await evaluate(cdp, '!!document.querySelector(".agenda-modal input[placeholder]")'))
    await evaluate(cdp, '__click(".agenda-modal-head .agenda-icon-button")')

    /* --------------------------------------------------------------- listas */
    await goto(cdp, '/clientes', {
      ready: '!!document.querySelector("#clients-saved-data")',
    })
    await verifySavedDataVisibility(cdp, 'clientes', 'clients-saved-data')
    const clientRows = await evaluate(cdp, "document.querySelectorAll('tbody tr').length")
    check('lista de clientes renderiza linhas', clientRows >= 3, `${clientRows} linhas`)
    await shot(cdp, '05-clientes-escuro')
    await audit(cdp, 'clientes-escuro')
    await evaluate(cdp, '__click(\'button[aria-label="Ativar tema claro"]\')')
    await sleep(600)
    await shot(cdp, '05b-clientes-claro')
    await audit(cdp, 'clientes-claro')

    await goto(cdp, `/clientes/${clientId}`, { ready: '!!document.querySelector(".detail-main")' })
    check('detalhe do cliente exibe codigo', /CLI-/.test(await evaluate(cdp, 'document.body.innerText')))
    await shot(cdp, '06-cliente-detalhe')
    await shotFull(cdp, '06b-cliente-detalhe-full')

    await goto(cdp, `/clientes/${clientId}/editar`, {
      ready: '!!document.querySelector("#client-form")',
    })
    check(
      'formulario de cliente preenchido',
      (await evaluate(cdp, 'document.querySelector("#field-name").value.length')) > 0,
    )
    await shot(cdp, '07-cliente-editar')

    await goto(cdp, '/clientes/novo', { ready: '!!document.querySelector("#client-form")' })
    await shot(cdp, '08-cliente-novo')
    await audit(cdp, 'cliente-novo')

    await goto(cdp, '/cheques', { ready: '!!document.querySelector("#cheques-saved-data")' })
    await verifySavedDataVisibility(cdp, 'cheques', 'cheques-saved-data')
    await shot(cdp, '09-cheques')
    await goto(cdp, `/cheques/${chequeId}`, { ready: '!!document.querySelector(".detail-main")' })
    check(
      'detalhe do cheque exibe integridade dos valores',
      /valor nominal/i.test(await evaluate(cdp, 'document.body.innerText')) &&
        /integridade dos valores/i.test(await evaluate(cdp, 'document.body.innerText')),
    )
    await shot(cdp, '10-cheque-detalhe')
    await shotFull(cdp, '10b-cheque-detalhe-full')
    await audit(cdp, 'cheque-detalhe')
    await goto(cdp, `/cheques/${chequeId}/editar`, { ready: '!!document.querySelector("#cheque-form")' })
    await shot(cdp, '11-cheque-editar')
    await goto(cdp, '/cheques/novo', { ready: '!!document.querySelector("#cheque-form")' })
    await shot(cdp, '12-cheque-novo')
    await shotFull(cdp, '12b-cheque-novo-full')
    await audit(cdp, 'cheque-novo')

    await goto(cdp, '/boletos', { ready: '!!document.querySelector("#boletos-saved-data")' })
    await verifySavedDataVisibility(cdp, 'boletos', 'boletos-saved-data')
    await shot(cdp, '13-boletos')
    await goto(cdp, `/boletos/${boletoId}`, { ready: '!!document.querySelector(".detail-main")' })
    await shot(cdp, '14-boleto-detalhe')
    await audit(cdp, 'boleto-detalhe')
    await goto(cdp, '/boletos/novo', { ready: '!!document.querySelector("#boleto-form")' })
    await shot(cdp, '15-boleto-novo')

    /* ------------------------------------------- receitas e despesas */
    await goto(cdp, '/receitas-despesas', {
      ready: '!!document.querySelector(".stats-strip") && document.body.innerText.includes("Receitas/Despesas")',
    })
    check(
      'receitas e despesas mostra os totais informados',
      /receitas/i.test(await evaluate(cdp, 'document.querySelector(".stats-strip").innerText')) &&
        /despesas/i.test(await evaluate(cdp, 'document.querySelector(".stats-strip").innerText')),
    )
    await shot(cdp, '15b-receitas-despesas')
    await audit(cdp, 'receitas-despesas')
    await goto(cdp, '/receitas-despesas/novo', { ready: '!!document.querySelector("#cash-entry-form")' })
    const cashFormText = await evaluate(cdp, 'document.querySelector("#cash-entry-form").innerText')
    check(
      'formulario de receitas/despesas traz tipo, nome e valor',
      ['Tipo', 'Nome', 'Valor'].every((label) => cashFormText.includes(label)),
    )
    await shot(cdp, '15c-receitas-despesas-novo')
    await audit(cdp, 'receitas-despesas-novo')
    await goto(cdp, '/receitas-despesas/relatorio', {
      ready: "document.querySelectorAll('.stat-grid > *').length >= 4",
    })
    check(
      'relatorio de receitas/despesas traz abas e cards',
      (await evaluate(cdp, 'document.querySelectorAll(".fp-tab").length')) === 3,
    )
    await shot(cdp, '15d-receitas-despesas-relatorio')
    await audit(cdp, 'receitas-despesas-relatorio')

    /* ------------------------------------------- modulos das etapas 2 e 3 */
    await goto(cdp, '/operacoes', { ready: '!!document.querySelector(".filter-bar")' })
    await verifySavedDataVisibility(cdp, 'operações', 'operations-saved-data')
    check(
      'operacoes exibe a tela implementada',
      /operações/i.test(await evaluate(cdp, 'document.querySelector(".page").innerText')),
    )
    await shot(cdp, '16-operacoes')
    await shotFull(cdp, '16b-operacoes-full')
    await audit(cdp, 'operacoes')
    await goto(cdp, '/operacoes/novo', { ready: '!!document.querySelector("#operacao-form")' })
    check(
      'formulario de operacoes permite incluir emprestimos',
      /Empréstimos vinculados/.test(await evaluate(cdp, 'document.body.innerText')),
    )

    await goto(cdp, '/recebimentos', { ready: '!!document.querySelector(".filter-bar")' })
    await verifySavedDataVisibility(cdp, 'recebimentos', 'receipts-saved-data')
    check(
      'recebimentos exibe a tela implementada',
      /recebimentos/i.test(await evaluate(cdp, 'document.querySelector(".page").innerText')),
    )
    await shot(cdp, '17-recebimentos')
    await audit(cdp, 'recebimentos')

    await goto(cdp, '/relatorios', {
      ready: 'document.querySelectorAll(".fp-tabs .fp-tab").length >= 5',
    })
    const reportTabs = await evaluate(cdp, 'document.querySelectorAll(".fp-tabs .fp-tab").length')
    check('relatorios exibe as cinco secoes', reportTabs >= 5, `${reportTabs} abas`)
    check(
      'relatorios mostra resumo derivado',
      /títulos no período/i.test(await evaluate(cdp, 'document.querySelector(".page").innerText')),
    )
    const reportRange = await evaluate(cdp, `(() => {
      const inputs = [...document.querySelectorAll('.filter-date input[type="date"]')];
      return inputs.map((input) => input.value);
    })()`)
    const currentMonth = await evaluate(cdp, `(() => {
      const now = new Date();
      return \`\${now.getFullYear()}-\${String(now.getMonth() + 1).padStart(2, '0')}\`;
    })()`)
    check(
      'relatorio geral abre filtrado pelo mes atual',
      reportRange.length === 2 &&
        reportRange[0] === `${currentMonth}-01` &&
        reportRange[1].startsWith(`${currentMonth}-`),
      reportRange.join(' a '),
    )
    await shot(cdp, '18-relatorios')
    await shotFull(cdp, '18b-relatorios-full')
    await audit(cdp, 'relatorios')

    const selectCarets = await evaluate(cdp, `(() => {
      const selects = [...document.querySelectorAll('select.form-select')];
      return {
        total: selects.length,
        bad: selects.filter((el) => {
          const style = getComputedStyle(el);
          const images = (style.backgroundImage.match(/url\\(/g) || []).length;
          return style.appearance !== 'none' || images !== 1;
        }).map((el) => el.outerHTML.slice(0, 90)),
      };
    })()`)
    check(
      'selects exibem uma unica seta',
      selectCarets.total > 0 && selectCarets.bad.length === 0,
      `${selectCarets.total} select(s) - ${JSON.stringify(selectCarets.bad.slice(0, 2))}`,
    )

    await goto(cdp, '/emprestimos', { ready: '!!document.querySelector(".stats-strip")' })
    await verifySavedDataVisibility(cdp, 'empréstimos', 'loans-saved-data')
    check(
      'emprestimos exibe a tela implementada',
      /emprest/i.test(await evaluate(cdp, 'document.querySelector(".page").innerText')),
    )
    await shot(cdp, '18c-emprestimos')
    await audit(cdp, 'emprestimos')

    await goto(cdp, '/emprestimos/novo', { ready: '!!document.querySelector("#loan-form")' })
    const profitInputType = await evaluate(cdp, 'document.querySelector(".loan-profit-field input")?.type')
    check('lucro do emprestimo inicia oculto', profitInputType === 'password', profitInputType)
    await evaluate(cdp, '__click(".loan-profit-toggle")')
    check(
      'botao de lucro alterna mostrar e ocultar',
      (await evaluate(cdp, 'document.querySelector(".loan-profit-field input")?.type')) === 'text',
    )
    await evaluate(cdp, '__click(".loan-profit-toggle")')
    check(
      'lucro volta a ficar oculto apos alternar',
      (await evaluate(cdp, 'document.querySelector(".loan-profit-field input")?.type')) === 'password',
    )
    check(
      'formulario oferece cadastro de cliente e minuta',
      /Cadastrar cliente/.test(await evaluate(cdp, 'document.body.innerText')) &&
        /Gerar promissória/.test(await evaluate(cdp, 'document.body.innerText')),
    )
    await shot(cdp, '18d-emprestimo-novo')
    await audit(cdp, 'emprestimo-novo')

    await goto(cdp, '/emprestimos/relatorio', {
      ready: 'document.querySelectorAll(".stat-grid > *").length >= 6',
    })
    check(
      'relatorio de emprestimos exibe os cards',
      (await evaluate(cdp, 'document.querySelectorAll(".stat-grid > *").length')) >= 6,
    )
    await shot(cdp, '18e-emprestimo-relatorio')
    await audit(cdp, 'emprestimo-relatorio')

    await goto(cdp, '/configuracoes', { ready: '!!document.querySelector(".topbar")' })
    await shot(cdp, '19-configuracoes')
    await shotFull(cdp, '19b-configuracoes-full')
    await audit(cdp, 'configuracoes')
    await evaluate(cdp, '__click(\'button[aria-label="Ativar tema escuro"]\')')
    await sleep(700)
    await shot(cdp, '19c-configuracoes-escuro')
    await audit(cdp, 'configuracoes-escuro')
    await evaluate(cdp, '__click(\'button[aria-label="Ativar tema claro"]\')')
    await sleep(700)

    await goto(cdp, '/administracao', {
      ready: 'document.querySelectorAll(".user-card").length > 0',
    })
    check(
      'administracao lista o usuario administrador',
      /Administrador/i.test(await evaluate(cdp, 'document.body.innerText')),
    )
    await shot(cdp, '20-administracao')
    await shotFull(cdp, '20b-administracao-full')
    await audit(cdp, 'administracao')

    // Aba de auditoria (registros reais das acoes do teste)
    await evaluate(cdp, 'document.querySelectorAll(\'[role="tab"]\')[1].click()')
    await waitFor(cdp, 'document.querySelectorAll(".audit-row").length > 0', 'lista de auditoria', 20000)
    await sleep(400)
    await shot(cdp, '20c-administracao-auditoria')
    await audit(cdp, 'administracao-auditoria')

    await goto(cdp, '/rota-inexistente', { ready: '!!document.querySelector(".topbar")' })
    const notFoundText = await evaluate(cdp, 'document.body.innerText')
    check('rota inexistente mostra 404', /404|não encontrada|nao encontrada/i.test(notFoundText))
    await shot(cdp, '21-404')
    await audit(cdp, '404')

    /* ---------------------------------------------------------------- mobile */
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 390,
      height: 844,
      deviceScaleFactor: 2,
      mobile: true,
    })
    await cdp.send('Emulation.setTouchEmulationEnabled', { enabled: true })
    await goto(cdp, '/dashboard', { ready: "document.querySelectorAll('.stat-grid > *').length >= 4" })
    check(
      'menu mobile recolhido por padrao',
      !(await evaluate(cdp, '!!document.querySelector(".sidebar.mobile-open")')),
    )
    await shot(cdp, '22-mobile-dashboard')
    await audit(cdp, 'mobile-dashboard')
    await evaluate(cdp, '__click(\'button[aria-label="Abrir menu"]\')')
    await waitFor(cdp, '!!document.querySelector(".sidebar.mobile-open")', 'menu mobile aberto')
    await sleep(500)
    await shot(cdp, '23-mobile-menu')
    await audit(cdp, 'mobile-menu')
    await evaluate(cdp, '__click(".sidebar-backdrop")')
    await sleep(500)
    await goto(cdp, '/clientes', { ready: '!!document.querySelector("#clients-saved-data")' })
    await verifySavedDataVisibility(cdp, 'clientes no celular', 'clients-saved-data')
    check(
      'cartões de clientes aparecem ao revelar dados no celular',
      await evaluate(
        cdp,
        'getComputedStyle(document.querySelector("#clients-saved-data .d-lg-none")).display !== "none"',
      ),
    )
    await shot(cdp, '24-mobile-clientes')
    await audit(cdp, 'mobile-clientes')
    await goto(cdp, '/cheques/novo', { ready: '!!document.querySelector("#cheque-form")' })
    await shot(cdp, '25-mobile-cheque-novo')
    await shotFull(cdp, '25b-mobile-cheque-novo-full')
    await audit(cdp, 'mobile-cheque-novo')

    /* ---------------------------------------------------------------- logout */
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1440,
      height: 960,
      deviceScaleFactor: 1,
      mobile: false,
    })
    await cdp.send('Emulation.setTouchEmulationEnabled', { enabled: false })
    await goto(cdp, '/dashboard', { ready: "document.querySelectorAll('.stat-grid > *').length >= 4" })
    await evaluate(cdp, '__click(".user-trigger")')
    await waitFor(cdp, '!!document.querySelector(".user-menu")', 'menu do usuario')
    await evaluate(cdp, '__click(\'.user-menu-item.danger\')')
    await waitFor(cdp, "location.pathname === '/login'", 'logout redireciona para login', 20000)
    await shot(cdp, '26-logout-login')

    const relevantFailures = failedRequests.filter((entry) => !/favicon/i.test(entry))
    check('sem erros de console', consoleErrors.length === 0, consoleErrors.slice(0, 5).join(' | '))
    check('sem requisicoes falhas', relevantFailures.length === 0, relevantFailures.slice(0, 5).join(' | '))

    console.log('\nRestaurando senha provisoria do administrador...')
    resetAdminCli()
  } finally {
    await session?.close()
    await sleep(600)
    await fs.rm(PROFILE, { recursive: true, force: true }).catch(() => {})
  }

  console.log('\n================ RESUMO ================')
  const passed = results.filter((entry) => entry.ok).length
  console.log(`${passed}/${results.length} verificacoes OK`)
  if (failures) {
    console.log('Falhas:')
    for (const entry of results.filter((item) => !item.ok)) {
      console.log(` - ${entry.label} ${entry.detail}`)
    }
  }
  console.log(`Screenshots em ${OUT}`)
  process.exitCode = failures ? 1 : 0
}

main().catch((error) => {
  console.error('\nSMOKE TEST FALHOU:', error.message)
  process.exitCode = 1
})
