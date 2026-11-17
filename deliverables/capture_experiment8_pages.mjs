import fs from 'node:fs/promises'
import path from 'node:path'

const endpoint = process.env.EXP8_CDP_ENDPOINT || 'http://127.0.0.1:9222'
const outputRoot = process.env.EXP8_SCREENSHOT_DIR || 'D:/ai-scenic-guide/deliverables/实验8截图'
await fs.mkdir(outputRoot, { recursive: true })

const targets = await fetch(`${endpoint}/json`).then((response) => response.json())
const target = targets.find((item) => item.type === 'page')
if (!target?.webSocketDebuggerUrl) throw new Error('No debuggable Edge page found')

const socket = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((resolve, reject) => {
  socket.addEventListener('open', resolve, { once: true })
  socket.addEventListener('error', reject, { once: true })
})

let nextId = 1
const pending = new Map()
socket.addEventListener('message', (event) => {
  const message = JSON.parse(String(event.data))
  if (!message.id || !pending.has(message.id)) return
  const { resolve, reject } = pending.get(message.id)
  pending.delete(message.id)
  if (message.error) reject(new Error(message.error.message))
  else resolve(message.result)
})

function send(method, params = {}) {
  const id = nextId++
  const promise = new Promise((resolve, reject) => pending.set(id, { resolve, reject }))
  socket.send(JSON.stringify({ id, method, params }))
  return promise
}

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function evaluate(expression) {
  const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.text)
  return result.result?.value
}

async function navigate(url, waitMs = 2500) {
  await send('Page.navigate', { url })
  await delay(waitMs)
}

async function waitFor(expression, timeoutMs = 80000) {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    if (await evaluate(expression)) return
    await delay(500)
  }
  throw new Error(`Timed out waiting for: ${expression}`)
}

async function screenshot(filename, captureBeyondViewport = true) {
  const { data } = await send('Page.captureScreenshot', {
    format: 'png',
    captureBeyondViewport,
    fromSurface: true,
  })
  await fs.writeFile(path.join(outputRoot, filename), Buffer.from(data, 'base64'))
  console.log(filename)
}

async function ask(question) {
  await evaluate(`(() => {
    const input = document.querySelector('textarea');
    if (!input) throw new Error('textarea not found');
    input.value = ${JSON.stringify(question)};
    input.dispatchEvent(new Event('input', { bubbles: true }));
    document.querySelector('.send-button')?.click();
    return true;
  })()`)
}

await send('Page.enable')
await send('Runtime.enable')
await send('Network.enable')
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 980, deviceScaleFactor: 1, mobile: false })
await send('Storage.clearDataForOrigin', { origin: 'http://127.0.0.1:5173', storageTypes: 'local_storage' })

await navigate('http://127.0.0.1:5173/', 3500)
await screenshot('图3-2-游客端初始页面.png')

await ask('灵山胜境有哪些必看景点？')
await waitFor(`document.querySelectorAll('.message--guide.message--normal').length >= 2 && !document.querySelector('.message--loading')`)
await delay(800)
await screenshot('图3-3-真实RAG问答页面.png')

await send('Page.reload', { ignoreCache: true })
await delay(3000)
await screenshot('图3-6-刷新后会话恢复.png')

await ask('请帮我安排一条半日游路线。')
await waitFor(`Boolean(document.querySelector('.message--loading'))`, 5000)
await screenshot('图3-4-模型等待与取消入口.png')
await evaluate(`Array.from(document.querySelectorAll('button')).find((button) => button.textContent.includes('取消等待'))?.click()`)
await waitFor(`Boolean(document.querySelector('.message--cancelled'))`, 5000)
await screenshot('图3-7-取消等待后的状态.png')

await send('Network.setBlockedURLs', { urls: ['*://127.0.0.1:8000/api/v1/chat'] })
await ask('网络异常时还能继续操作吗？')
await waitFor(`Boolean(document.querySelector('.message--error'))`, 8000)
await delay(1000)
await evaluate(`(() => {
  const list = document.querySelector('.message-list');
  if (list) list.scrollTop = list.scrollHeight;
  document.querySelector('.message--error')?.scrollIntoView({ block: 'center' });
})()`)
await delay(500)
await screenshot('图3-8-网络错误与重试页面.png', false)
await send('Network.setBlockedURLs', { urls: [] })

await navigate('http://127.0.0.1:5173/admin', 3500)
await screenshot('图3-10-管理后台运行页面.png')

await navigate('http://127.0.0.1:8000/docs', 2500)
await screenshot('图3-11-FastAPI接口文档.png')

socket.close()
